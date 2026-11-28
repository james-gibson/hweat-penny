#!/usr/bin/env python3
"""Bake the le.* rebuild pitch from the measured rebuild ledger.

    python3 scripts/lab/rebuild-pitch.py \\
        > /Users/dev/projects/personal/hweat-penny/src/data/rebuild.json

Inputs, all measured elsewhere:

    fixtures/rebuild/le-sites-measurements.json   the two session windows
    ~/Library/Logs/kb-rebuild-le-sites.jsonl       the latest rebuild outcome
    ~/Library/Logs/kb-prices.jsonl                 the current price of the unit

The dollar figures are a translation of the agent spend; the penny is the unit.
Nothing here writes back to the logs.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import prices  # noqa: E402

DEFAULT_MEASUREMENTS = HERE / "fixtures/rebuild/le-sites-measurements.json"
DEFAULT_REBUILD_LOG = Path.home() / "Library/Logs/kb-rebuild-le-sites.jsonl"
DEFAULT_PRICE_LEDGER = prices.DEFAULT_LEDGER
UNIT = "le.sites/rebuild"


def latest_rebuild(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    latest = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("event") == "rebuild":
            latest = row
    return latest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--measurements", type=Path, default=DEFAULT_MEASUREMENTS)
    parser.add_argument("--rebuild-log", type=Path, default=DEFAULT_REBUILD_LOG)
    parser.add_argument("--prices", type=Path, default=DEFAULT_PRICE_LEDGER)
    args = parser.parse_args(argv)

    measured = json.loads(args.measurements.read_text(encoding="utf-8"))
    latest = latest_rebuild(args.rebuild_log)
    price = prices.current(prices.read_lines(args.prices), UNIT) or {}
    penny = price.get("penny_price_usd") or 0.000711
    first = measured["first"]
    repeat = measured["repeat"]
    repeat_pennies = price.get("pennies") or (repeat["cost_usd"] / penny)
    first_pennies = first["cost_usd"] / penny
    sites = latest.get("sites") or 12

    payload = {
        "measuredAt": measured.get("measured_at"),
        "source": "scripts/lab/rebuild-pitch.py — rebuild log, price ledger, measured session windows",
        "unit": UNIT,
        "sites": sites,
        "success": f"{latest.get('ok', sites)}/{sites}",
        "first": {
            **first,
            "pennies": round(first_pennies, 1),
        },
        "repeat": {
            **repeat,
            "pennies": round(repeat_pennies, 1),
        },
        "perSitePennies": round(repeat_pennies / sites, 2),
        "goalPennies": measured.get("goal_pennies", 1),
        "pennyUsd": penny,
        "priceLine": price.get("id"),
        "log": "~/Library/Logs/kb-rebuild-le-sites.jsonl",
        "command": "python3 scripts/lab/rebuild-le-sites.py --session <ses>",
        "note": ("A penny is one rotation. The first run pays for the restart and the "
                 "script; the repeat pays for the invoke and the read. A scheduler "
                 "removes the model messages and leaves one rotation."),
    }
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
