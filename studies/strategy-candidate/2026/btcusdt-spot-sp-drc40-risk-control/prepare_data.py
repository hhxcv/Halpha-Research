from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


BASE_URL = "https://data.binance.vision/data"
SYMBOL = "BTCUSDT"
INTERVAL = "1d"
PHASE_ENDS = {
    "development": date(2022, 2, 4),
    "evaluation": date(2025, 1, 1),
    "confirmation": date(2026, 7, 1),
}
ARCHIVE_START_MONTH = date(2017, 8, 1)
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


def next_month(value: date) -> date:
    if value.month == 12:
        return date(value.year + 1, 1, 1)
    return date(value.year, value.month + 1, 1)


def archive_spec(kind: str, label: str) -> dict[str, str]:
    filename = f"{SYMBOL}-{INTERVAL}-{label}.zip"
    relative_url = f"spot/{kind}/klines/{SYMBOL}/{INTERVAL}/{filename}"
    return {
        "kind": kind,
        "label": label,
        "url": f"{BASE_URL}/{relative_url}",
        "checksum_url": f"{BASE_URL}/{relative_url}.CHECKSUM",
        "cache_relative_path": f"spot/{kind}/{SYMBOL}/{INTERVAL}/{filename}",
    }


def build_specs(phase: str) -> list[dict[str, str]]:
    end = PHASE_ENDS[phase]
    cursor = ARCHIVE_START_MONTH
    specs: list[dict[str, str]] = []
    while next_month(cursor) <= end:
        specs.append(archive_spec("monthly", cursor.strftime("%Y-%m")))
        cursor = next_month(cursor)
    day_cursor = cursor
    while day_cursor <= end:
        specs.append(archive_spec("daily", day_cursor.isoformat()))
        day_cursor += timedelta(days=1)
    return specs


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


def verify_self_digest(value: dict[str, object], label: str) -> None:
    expected = canonical_digest(
        {key: item for key, item in value.items() if key not in {"generated_at", "content_digest"}}
    )
    if value.get("content_digest") != expected:
        raise RuntimeError(f"{label} content digest is invalid")


def require_authorization(
    phase: str,
    authorization: Path | None,
    authorization_result: Path | None,
) -> dict[str, object] | None:
    required = AUTHORIZATION_PHASE.get(phase)
    if required is None:
        return None
    if authorization is None or authorization_result is None:
        raise RuntimeError(f"{phase} data requires the {required} gate and bound result")
    value = read_json(authorization)
    result = read_json(authorization_result)
    verify_self_digest(value, f"{required} gate")
    verify_self_digest(result, f"{required} result")
    if not value.get("holdout_authorized") or value.get("phase") != required or result.get("phase") != required:
        raise RuntimeError(f"authorization does not release {phase}: {authorization}")
    if value.get("input_content_digest") != result.get("content_digest"):
        raise RuntimeError(f"{required} gate is not bound to the supplied result")
    return {
        "gate_path": str(authorization.resolve()),
        "gate_sha256": sha256_path(authorization),
        "gate_content_digest": value.get("content_digest"),
        "result_path": str(authorization_result.resolve()),
        "result_sha256": sha256_path(authorization_result),
        "result_content_digest": result.get("content_digest"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare checksum-pinned Binance Spot BTCUSDT daily inputs")
    parser.add_argument("--phase", choices=tuple(PHASE_ENDS), required=True)
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--manifest-out", required=True)
    parser.add_argument("--authorization")
    parser.add_argument("--authorization-result")
    args = parser.parse_args()

    cache = Path(args.cache_dir).resolve()
    authorization = require_authorization(
        args.phase,
        Path(args.authorization).resolve() if args.authorization else None,
        Path(args.authorization_result).resolve() if args.authorization_result else None,
    )
    specs = build_specs(args.phase)
    archives: list[dict[str, object]] = []
    missing: list[dict[str, str]] = []
    for index, spec in enumerate(specs, start=1):
        item, absent = materialize(cache, spec)
        if item is not None:
            archives.append(item)
        if absent is not None:
            missing.append(absent)
        print(
            json.dumps(
                {
                    "archive": index,
                    "total": len(specs),
                    "path": spec["cache_relative_path"],
                    "status": "missing" if absent else "verified",
                }
            )
        )

    identity_payload = {
        "schema_version": 1,
        "phase": args.phase,
        "symbol": SYMBOL,
        "interval": INTERVAL,
        "required_start": "2017-08-17T00:00:00Z",
        "required_end_inclusive": PHASE_ENDS[args.phase].isoformat() + "T00:00:00Z",
        "archives": archives,
        "missing_archives": missing,
    }
    manifest = {
        **identity_payload,
        "generated_at": utc_now(),
        "source": "Binance official data.binance.vision Spot monthly/daily archives and CHECKSUM objects",
        "cache_root": str(cache),
        "authorization": authorization,
        "content_identity": canonical_digest(identity_payload),
    }
    output = Path(args.manifest_out)
    write_json(output, manifest)
    print(
        json.dumps(
            {
                "phase": args.phase,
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
