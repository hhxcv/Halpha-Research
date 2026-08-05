from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


BASE_URL = "https://data.binance.vision/data"
INTERVAL = "8h"
CONTRACTS = {
    "development": [
        "BTCUSDT_210326",
        "BTCUSDT_210625",
        "BTCUSDT_210924",
        "BTCUSDT_211231",
        "BTCUSDT_220325",
        "BTCUSDT_220624",
        "BTCUSDT_220930",
        "BTCUSDT_221230",
        "BTCUSDT_230331",
        "BTCUSDT_230630",
        "BTCUSDT_230929",
        "BTCUSDT_231229",
    ],
    "evaluation": [
        "BTCUSDT_240329",
        "BTCUSDT_240628",
        "BTCUSDT_240927",
        "BTCUSDT_241227",
        "BTCUSDT_250328",
        "BTCUSDT_250627",
        "BTCUSDT_250926",
        "BTCUSDT_251226",
    ],
    "confirmation": ["BTCUSDT_260327", "BTCUSDT_260626"],
}
AUTHORIZATION_PHASE = {"evaluation": "development", "confirmation": "evaluation"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_digest(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def delivery_time(symbol: str) -> datetime:
    suffix = symbol.rsplit("_", 1)[1]
    return datetime.strptime(suffix, "%y%m%d").replace(tzinfo=timezone.utc, hour=8)


def month_range(start: datetime, end: datetime) -> list[str]:
    cursor = datetime(start.year, start.month, 1, tzinfo=timezone.utc)
    final = datetime(end.year, end.month, 1, tzinfo=timezone.utc)
    values = []
    while cursor <= final:
        values.append(cursor.strftime("%Y-%m"))
        if cursor.month == 12:
            cursor = datetime(cursor.year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            cursor = datetime(cursor.year, cursor.month + 1, 1, tzinfo=timezone.utc)
    return values


def source_spec(market: str, symbol: str, month: str) -> dict[str, str]:
    filename = f"{symbol}-{INTERVAL}-{month}.zip"
    if market == "spot":
        relative_url = f"spot/monthly/klines/{symbol}/{INTERVAL}/{filename}"
        cache_relative_path = f"spot/{symbol}/{filename}"
    else:
        relative_url = f"futures/um/monthly/klines/{symbol}/{INTERVAL}/{filename}"
        cache_relative_path = f"futures-um/{symbol}/{filename}"
    url = f"{BASE_URL}/{relative_url}"
    return {
        "market": market,
        "symbol": symbol,
        "month": month,
        "url": url,
        "checksum_url": f"{url}.CHECKSUM",
        "cache_relative_path": cache_relative_path,
    }


def fetch_bytes(url: str, retries: int = 4) -> bytes | None:
    request = urllib.request.Request(url, headers={"User-Agent": "Halpha-research/1.0"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if attempt + 1 == retries:
                raise
        except (TimeoutError, urllib.error.URLError):
            if attempt + 1 == retries:
                raise
        time.sleep(1.5 * (attempt + 1))
    raise AssertionError("unreachable")


def parse_checksum(raw: bytes, filename: str) -> str:
    text = raw.decode("utf-8").strip()
    parts = text.split()
    if not parts or len(parts[0]) != 64:
        raise RuntimeError(f"invalid checksum response for {filename}: {text!r}")
    if len(parts) > 1 and parts[-1].lstrip("*") != filename:
        raise RuntimeError(f"checksum filename mismatch for {filename}: {text!r}")
    return parts[0].lower()


def materialize(cache: Path, spec: dict[str, str]) -> tuple[dict[str, object] | None, dict[str, str] | None]:
    filename = Path(spec["cache_relative_path"]).name
    checksum_raw = fetch_bytes(spec["checksum_url"])
    if checksum_raw is None:
        return None, {**spec, "reason": "official checksum object not found"}
    expected = parse_checksum(checksum_raw, filename)
    target = cache / spec["cache_relative_path"]
    if not target.exists() or sha256_path(target) != expected:
        raw = fetch_bytes(spec["url"])
        if raw is None:
            return None, {**spec, "reason": "official archive object not found"}
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            raise RuntimeError(f"checksum mismatch for {spec['url']}: expected {expected}, found {actual}")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".part")
        temporary.write_bytes(raw)
        os.replace(temporary, target)
    actual = sha256_path(target)
    if actual != expected:
        raise RuntimeError(f"cached archive mismatch for {target}")
    return {**spec, "sha256": actual, "bytes": target.stat().st_size}, None


def require_authorization(phase: str, authorization: Path | None) -> dict[str, object] | None:
    required = AUTHORIZATION_PHASE.get(phase)
    if required is None:
        return None
    if authorization is None:
        raise RuntimeError(f"{phase} data requires the {required} gate authorization")
    value = read_json(authorization)
    if not value.get("holdout_authorized") or value.get("phase") != required:
        raise RuntimeError(f"authorization does not release {phase}: {authorization}")
    return {
        "path": str(authorization.resolve()),
        "sha256": sha256_path(authorization),
        "content_digest": value.get("content_digest"),
    }


def build_specs(phase: str) -> tuple[list[dict[str, str]], list[dict[str, object]]]:
    specs: dict[str, dict[str, str]] = {}
    contracts = []
    for symbol in CONTRACTS[phase]:
        delivery = delivery_time(symbol)
        start = delivery - timedelta(days=61)
        end = delivery
        months = month_range(start, end)
        contracts.append(
            {
                "symbol": symbol,
                "delivery_time": delivery.isoformat().replace("+00:00", "Z"),
                "required_start": start.isoformat().replace("+00:00", "Z"),
                "required_exit": (delivery - timedelta(hours=24)).isoformat().replace("+00:00", "Z"),
                "archive_months": months,
            }
        )
        for month in months:
            for market, archive_symbol in (("spot", "BTCUSDT"), ("futures-um", symbol)):
                spec = source_spec("spot" if market == "spot" else "futures-um", archive_symbol, month)
                specs[spec["cache_relative_path"]] = spec
    return [specs[key] for key in sorted(specs)], contracts


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare checksum-pinned Binance quarterly-basis inputs")
    parser.add_argument("--phase", choices=tuple(CONTRACTS), required=True)
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument("--authorization")
    args = parser.parse_args()

    phase = args.phase
    cache = Path(args.cache_dir).resolve()
    authorization = require_authorization(phase, Path(args.authorization) if args.authorization else None)
    specs, contracts = build_specs(phase)
    archives = []
    missing = []
    for index, spec in enumerate(specs, start=1):
        item, absent = materialize(cache, spec)
        if item is not None:
            archives.append(item)
        if absent is not None:
            missing.append(absent)
        print(json.dumps({"archive": index, "total": len(specs), "path": spec["cache_relative_path"], "status": "missing" if absent else "verified"}))

    identity_payload = {
        "schema_version": 1,
        "phase": phase,
        "interval": INTERVAL,
        "contracts": contracts,
        "archives": archives,
        "missing_archives": missing,
    }
    manifest = {
        **identity_payload,
        "generated_at": utc_now(),
        "source": "Binance official data.binance.vision monthly archives and CHECKSUM objects",
        "cache_root": str(cache),
        "authorization": authorization,
        "content_identity": canonical_digest(identity_payload),
    }
    output = Path(args.manifest_out)
    write_json(output, manifest)
    print(
        json.dumps(
            {
                "phase": phase,
                "archives": len(archives),
                "missing": len(missing),
                "manifest": str(output.resolve()),
                "manifest_sha256": sha256_path(output),
                "content_identity": manifest["content_identity"],
            }
        )
    )


if __name__ == "__main__":
    main()
