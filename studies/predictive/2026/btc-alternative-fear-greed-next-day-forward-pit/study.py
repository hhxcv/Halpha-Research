"""Forward-only capture for the Alternative.me Bitcoin Fear & Greed Index.

This collector deliberately does not download historical index values, fetch
future BTC returns, fit a model, or create a trading signal.  It preserves the
first bytes Halpha actually observed after the research checkpoint.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from urllib.request import Request, urlopen


REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from halpha_research_data import (  # noqa: E402
    RawDataRef,
    external_path,
    resolve_raw,
    store_verified_bytes,
)


STUDY_SLUG = "btc-alternative-fear-greed-next-day-forward-pit"
STUDY_ROOT = Path(__file__).resolve().parent
CHECKPOINT_PATH = STUDY_ROOT / "checkpoint.json"
API_URL = "https://api.alternative.me/fng/?limit=1&format=json"
IMAGE_URL_TEMPLATE = (
    "https://alternative.me/images/fng/"
    "crypto-fear-and-greed-index-{year}-{month}-{day}.png"
)
USER_AGENT = "HalphaResearch/1.0 (+local forward data integrity study)"
SELECTED_RESPONSE_HEADERS = (
    "date",
    "content-type",
    "content-length",
    "etag",
    "last-modified",
    "cache-control",
    "age",
)


class CaptureError(RuntimeError):
    """The current source response cannot become a forward observation."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _checkpoint() -> dict[str, Any]:
    if not CHECKPOINT_PATH.is_file():
        raise CaptureError(f"missing checkpoint: {CHECKPOINT_PATH}")
    checkpoint = json.loads(CHECKPOINT_PATH.read_text(encoding="utf-8"))
    expected = checkpoint.get("collector_sha256")
    actual = _sha256_file(Path(__file__))
    if expected != actual:
        raise CaptureError(
            "collector bytes no longer match checkpoint; record an allowed fix "
            "before collecting more observations"
        )
    return checkpoint


def _fetch(url: str) -> tuple[bytes, dict[str, Any]]:
    started = _utc_now()
    request = Request(
        url,
        headers={
            "Accept": "application/json,image/png;q=0.9,*/*;q=0.1",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )
    with urlopen(request, timeout=30) as response:
        payload = response.read()
        completed = _utc_now()
        headers = {
            key: response.headers.get(key)
            for key in SELECTED_RESPONSE_HEADERS
            if response.headers.get(key) is not None
        }
        metadata = {
            "request_started_at_utc": _iso_utc(started),
            "response_completed_at_utc": _iso_utc(completed),
            "http_status": response.status,
            "final_url": response.geturl(),
            "headers": headers,
        }
    if metadata["http_status"] != 200:
        raise CaptureError(f"unexpected HTTP status: {metadata['http_status']}")
    return payload, metadata


def _parse_api(payload: bytes) -> dict[str, Any]:
    try:
        document = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CaptureError("API response is not valid UTF-8 JSON") from exc
    if not isinstance(document, dict):
        raise CaptureError("API response root must be an object")
    if document.get("name") != "Fear and Greed Index":
        raise CaptureError("unexpected index identity")
    metadata = document.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("error") is not None:
        raise CaptureError("API metadata reports an error")
    data = document.get("data")
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise CaptureError("latest-value request must return exactly one data row")
    row = data[0]
    required = ("value", "value_classification", "timestamp", "time_until_update")
    if any(field not in row for field in required):
        raise CaptureError("latest row is missing a documented field")
    try:
        value = int(row["value"])
        provider_timestamp = int(row["timestamp"])
        time_until_update = int(row["time_until_update"])
    except (TypeError, ValueError) as exc:
        raise CaptureError("documented numeric fields are not integers") from exc
    if not 0 <= value <= 100:
        raise CaptureError("index value is outside [0, 100]")
    if provider_timestamp <= 0 or time_until_update < 0:
        raise CaptureError("timestamp fields are outside their valid range")
    classification = row["value_classification"]
    if not isinstance(classification, str) or not classification.strip():
        raise CaptureError("value_classification must be non-empty text")
    provider_time = datetime.fromtimestamp(provider_timestamp, timezone.utc)
    return {
        "value": value,
        "value_classification": classification,
        "provider_timestamp_epoch": provider_timestamp,
        "provider_time_utc": _iso_utc(provider_time),
        "provider_date": provider_time.date().isoformat(),
        "time_until_update_seconds": time_until_update,
    }


def _schema(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _schema(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [_schema(item) for item in value[:1]]
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    return type(value).__name__


def _schema_sha256(payload: bytes) -> str:
    document = json.loads(payload.decode("utf-8"))
    encoded = json.dumps(
        _schema(document),
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    return _sha256_bytes(encoded)


def _manifest_path() -> Path:
    return external_path("latest", STUDY_SLUG, "captures.jsonl")


def _read_manifest() -> list[dict[str, Any]]:
    path = _manifest_path()
    if not path.exists():
        return []
    entries: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as exc:
                raise CaptureError(
                    f"manifest line {line_number} is not valid JSON"
                ) from exc
            if not isinstance(entry, dict):
                raise CaptureError(f"manifest line {line_number} is not an object")
            entries.append(entry)
    return entries


def _append_manifest(entry: Mapping[str, Any]) -> None:
    path = _manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (
        json.dumps(
            entry,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode("utf-8")
    with path.open("ab") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())


def _raw_ref(
    payload: bytes,
    *,
    family: str,
    period: str,
    suffix: str,
    url: str,
) -> RawDataRef:
    return RawDataRef(
        source="alternative-me",
        venue="public-api",
        instrument="BTC",
        family=family,
        interval="1d",
        period=period,
        sha256=_sha256_bytes(payload),
        bytes=len(payload),
        suffix=suffix,
        url=url,
    )


def _revision_relation(
    prior: list[dict[str, Any]],
    parsed: Mapping[str, Any],
    api_sha256: str,
) -> str:
    same_date = [
        item
        for item in prior
        if item.get("provider_date") == parsed["provider_date"]
    ]
    if not same_date:
        return "FIRST_OBSERVED_VERSION"
    latest = same_date[-1]
    if latest.get("api_raw", {}).get("sha256") == api_sha256:
        return "REPEAT_IDENTICAL_BYTES"
    if (
        latest.get("value") == parsed["value"]
        and latest.get("value_classification") == parsed["value_classification"]
        and latest.get("provider_timestamp_epoch")
        == parsed["provider_timestamp_epoch"]
    ):
        return "SAME_VALUE_DIFFERENT_BYTES"
    return "OBSERVED_VALUE_REVISION"


def capture() -> dict[str, Any]:
    checkpoint = _checkpoint()
    prior = _read_manifest()
    api_payload, api_http = _fetch(API_URL)
    parsed = _parse_api(api_payload)
    provider_time = datetime.fromtimestamp(
        parsed["provider_timestamp_epoch"],
        timezone.utc,
    )
    image_url = IMAGE_URL_TEMPLATE.format(
        year=provider_time.year,
        month=provider_time.month,
        day=provider_time.day,
    )
    image_payload, image_http = _fetch(image_url)
    if not image_payload.startswith(b"\x89PNG\r\n\x1a\n"):
        raise CaptureError("fixed-date image is not a PNG")
    image_content_type = str(image_http["headers"].get("content-type", ""))
    if "image/png" not in image_content_type.casefold():
        raise CaptureError("fixed-date image content type is not image/png")

    completed = datetime.fromisoformat(
        api_http["response_completed_at_utc"].replace("Z", "+00:00")
    )
    period = completed.strftime("%Y-%m-%dT%H%M%SZ")
    api_ref = _raw_ref(
        api_payload,
        family="fear-greed-index-api",
        period=period,
        suffix=".json",
        url=API_URL,
    )
    image_ref = _raw_ref(
        image_payload,
        family="fear-greed-index-image",
        period=period,
        suffix=".png",
        url=image_url,
    )
    store_verified_bytes(api_ref, api_payload)
    store_verified_bytes(image_ref, image_payload)

    relation = _revision_relation(prior, parsed, api_ref.sha256)
    entry = {
        "schema_version": 1,
        "capture_id": f"{period}-{api_ref.sha256[:12]}",
        "checkpoint_sha256": _sha256_file(CHECKPOINT_PATH),
        "collector_sha256": _sha256_file(Path(__file__)),
        "api_schema_sha256": _schema_sha256(api_payload),
        "api_http": api_http,
        "image_http": image_http,
        "api_raw": api_ref.manifest_value(),
        "image_raw": image_ref.manifest_value(),
        **parsed,
        "revision_relation": relation,
        "research_use": "FORWARD_PREDICTOR_OBSERVATION_ONLY",
        "target_return_fetched": False,
        "product_effects": "NONE",
    }
    _append_manifest(entry)
    return {
        "status": "CAPTURED",
        "capture_id": entry["capture_id"],
        "provider_date": entry["provider_date"],
        "revision_relation": relation,
        "target_return_fetched": False,
        "product_effects": "NONE",
    }


def validate() -> dict[str, Any]:
    _checkpoint()
    entries = _read_manifest()
    revisions = 0
    repeated = 0
    dates: set[str] = set()
    for index, entry in enumerate(entries, 1):
        if entry.get("schema_version") != 1:
            raise CaptureError(f"manifest entry {index} has unsupported schema")
        api_ref = RawDataRef.from_manifest_value(entry["api_raw"])
        image_ref = RawDataRef.from_manifest_value(entry["image_raw"])
        api_path = resolve_raw(api_ref).path
        image_path = resolve_raw(image_ref).path
        parsed = _parse_api(api_path.read_bytes())
        for field in (
            "value",
            "value_classification",
            "provider_timestamp_epoch",
            "provider_time_utc",
            "provider_date",
            "time_until_update_seconds",
        ):
            if entry.get(field) != parsed[field]:
                raise CaptureError(
                    f"manifest entry {index} does not match API raw field {field}"
                )
        if not image_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
            raise CaptureError(f"manifest entry {index} image is not a PNG")
        relation = entry.get("revision_relation")
        revisions += relation == "OBSERVED_VALUE_REVISION"
        repeated += relation == "REPEAT_IDENTICAL_BYTES"
        dates.add(parsed["provider_date"])
        if entry.get("target_return_fetched") is not False:
            raise CaptureError(
                f"manifest entry {index} improperly claims a fetched target"
            )
    return {
        "status": "VALID",
        "capture_count": len(entries),
        "distinct_provider_dates": len(dates),
        "observed_value_revisions": revisions,
        "identical_repeats": repeated,
        "target_results_exposed": False,
        "product_effects": "NONE",
    }


def checkpoint_status() -> dict[str, Any]:
    checkpoint = _checkpoint()
    return {
        "status": "CHECKPOINT_VALID",
        "generated_at_utc": checkpoint["generated_at_utc"],
        "collector_sha256": checkpoint["collector_sha256"],
        "pre_checkpoint_target_result_exposure": checkpoint[
            "pre_checkpoint_target_result_exposure"
        ],
        "product_effects": checkpoint["product_effects"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=("checkpoint", "capture", "validate"),
    )
    args = parser.parse_args()
    if args.command == "checkpoint":
        result = checkpoint_status()
    elif args.command == "capture":
        result = capture()
    else:
        result = validate()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
