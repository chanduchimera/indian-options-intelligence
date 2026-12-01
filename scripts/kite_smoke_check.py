#!/usr/bin/env python3
# Run: python3 scripts/kite_smoke_check.py
"""Safe Kite Path A smoke check — never prints secret values."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.market_data.kite.client import KiteClient, KiteClientError  # noqa: E402
from app.modules.market_data.kite.credentials import load_kite_credentials  # noqa: E402
from app.modules.market_data.kite.instruments import KNOWN_LIMITATIONS, find_index  # noqa: E402


def main() -> int:
    creds = load_kite_credentials()
    out = {
        "credentials": creds.status_dict(),
        "limitations": KNOWN_LIMITATIONS,
        "orders_enabled": False,
    }
    client = KiteClient(creds)
    if not client.configured:
        out["probe"] = {"ok": False, "reason": "credentials_missing"}
        print(json.dumps(out, indent=2))
        return 2
    try:
        csv_text = client.fetch_instruments_csv("NSE")
        rows = client.parse_instruments(csv_text)
        nifty = find_index(rows, "NIFTY")
        out["probe"] = {
            "ok": True,
            "nse_rows": len(rows),
            "nifty": nifty.as_dict() if nifty else None,
        }
        print(json.dumps(out, indent=2))
        return 0
    except KiteClientError as exc:
        out["probe"] = {"ok": False, "reason": str(exc), "status_code": exc.status_code}
        print(json.dumps(out, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
