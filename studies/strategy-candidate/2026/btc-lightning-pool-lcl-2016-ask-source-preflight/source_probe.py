"""Fetch the three frozen public Lightning Pool source-preflight endpoints.

This script performs no wallet, node, account, payment, or order action.
It stores the exact response bytes plus a small acquisition manifest.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen


STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
USER_AGENT = "HalphaResearchSourcePreflight/1.0"
TIMEOUT_SECONDS = 30
ENDPOINTS = {
    "auction-terms": "https://pool.lightning.finance/v1/pool/auction/terms",
    "market-info": "https://pool.lightning.finance/v1/pool/market/info",
    "latest-batch": (
        "https://pool.lightning.finance/v1/pool/batch/snapshots"
        "?num_batches_back=1"
    ),
}
EXPECTED_TOP_LEVEL_KEYS = {
    "auction-terms": {"execution_fee"},
    "market-info": {"markets"},
    "latest-batch": {"batches"},
}


def main() -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, object]] = []

    for name, url in ENDPOINTS.items():
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != "pool.lightning.finance":
            raise ValueError(f"unexpected endpoint: {url}")

        acquired_at = datetime.now(UTC).isoformat()
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            payload = response.read()
            status = response.status
            content_type = response.headers.get("Content-Type", "")

        parsed_payload = json.loads(payload)
        if not isinstance(parsed_payload, dict):
            raise TypeError(f"{name} did not return a JSON object")
        missing = EXPECTED_TOP_LEVEL_KEYS[name] - parsed_payload.keys()
        if missing:
            raise KeyError(f"{name} missing keys: {sorted(missing)}")

        output_path = EVIDENCE_DIR / f"{name}.json"
        output_path.write_bytes(payload)
        records.append(
            {
                "name": name,
                "url": url,
                "acquired_at_utc": acquired_at,
                "http_status": status,
                "content_type": content_type,
                "bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
                "relative_path": output_path.relative_to(STUDY_DIR).as_posix(),
                "top_level_keys": sorted(parsed_payload),
            }
        )

    manifest = {
        "probe_kind": "INTEGRITY_AND_LATEST_SOURCE_PREFLIGHT",
        "user_agent": USER_AGENT,
        "records": records,
    }
    manifest_path = EVIDENCE_DIR / "source-probe-manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
