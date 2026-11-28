#!/usr/bin/env python3
"""Unit economics of an intent: what one rotation costs.

A **rotation** is one verified answer to one **isotope** (intent) — the mirror
records it as `{"event":"rotation","isotope":…}`. A rotation is also the thing a
conversation spends messages to obtain. So the cost of an isotope is the spend
around its rotations, and the ratio says whether the intent is a cost centre
(expensive per verified answer) or a profit centre (cheap, and reused).

    python3 scripts/lab/rotation.py                    # all recorded rotations
    python3 scripts/lab/rotation.py --since 7          # last 7 days
    python3 scripts/lab/rotation.py --bucket 300       # 5-minute attribution
    python3 scripts/lab/rotation.py --json

The join is time, and it is stated rather than hidden: spend inside a bucket is
shared equally among the rotations completed in that bucket. It is an estimate,
appropriate for a *ratio between intents*, not a per-call invoice. The mirror
cannot name the client conversation that made a call unless the caller stamps
`x-agent-message` (and friends); `attribution.py` uses those stamps for the exact
join and falls back to tool + argument digest + time when they are absent.

A **witness** is the other source of rotations: a local, deterministic loop a
plane will happily pay a penny for (le.gume's `npm run build`). `penny.py` breaks
one such loop down — isotope = check name, rotation = verified subject, penny =
rotation — and prices it in both denominations, with the floor it can prove.
"""

from __future__ import annotations

import argparse
import calendar
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cost  # noqa: E402  (the read-only spend reader beside this file)

DEFAULT_LOG = Path.home() / "Library/Logs/kb-mirror.jsonl"
DEFAULT_BUCKET = 60  # seconds


def read_rotations(path: Path, since_ms: int | None = None) -> list[dict[str, Any]]:
    """Rotation records from the mirror's JSONL, in epoch milliseconds."""
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("event") != "rotation":
            continue
        try:
            ts = time.strptime(rec["ts"], "%Y-%m-%dT%H:%M:%SZ")
        except (KeyError, ValueError):
            continue
        ms = int(calendar.timegm(ts) * 1000)
        if since_ms is not None and ms < since_ms:
            continue
        out.append({
            "isotope": rec.get("isotope") or "", "tool": rec.get("tool") or "",
            "provider": rec.get("provider") or "",
            "rotation": rec.get("rotation") or "", "ms": ms, "ts": rec.get("ts") or "",
            "mirror": rec.get("mirror") or "", "kind": rec.get("kind") or "",
            # Attribution stamps are optional; absent means inferred, not free.
            "attribution_id": rec.get("attribution_id") or "",
            "agent_session": rec.get("agent_session") or "",
            "agent_message": rec.get("agent_message") or "",
            "agent": rec.get("agent") or "",
            "task": rec.get("task") or "",
            "isotope_claim": rec.get("isotope_claim") or "",
            "client_session": rec.get("client_session") or "",
            "rpc_id": rec.get("rpc_id") or "",
            "args_digest": rec.get("args_digest") or "",
            # Access context. `observed_peer` is the socket's; the rest are claims.
            "host": rec.get("host") or "",
            "host_role": rec.get("host_role") or "",
            "user": rec.get("user") or "",
            "access": rec.get("access") or "",
            "privilege": rec.get("privilege") or "",
            "observed_peer": rec.get("observed_peer") or "",
            "forwarded_for": rec.get("forwarded_for") or "",
        })
    return out


def ledger_gaps(rotations: list[dict[str, Any]]) -> dict[str, Any]:
    """Whether the keeper's id sequence is contiguous.

    lezz.go#72: a gap is ambiguous for a *caller's* counter — no rotation, or an
    unrecorded one — so the keeper owns the id and the gap becomes a finding. The
    mirror only advances an id after its line lands, so this should always be
    empty; if it is not, a record was lost after the fact.
    """
    numbers = []
    for rot in rotations:
        rid = rot.get("rotation") or ""
        if len(rid) > 1 and rid[0] == "r" and rid[1:].isdigit():
            numbers.append(int(rid[1:]))
    if not numbers:
        return {"records": 0, "first": None, "last": None, "gaps": []}
    low, high = min(numbers), max(numbers)
    present = set(numbers)
    return {
        "records": len(numbers),
        "first": f"r{low:06d}",
        "last": f"r{high:06d}",
        "gaps": [f"r{n:06d}" for n in range(low, high + 1) if n not in present],
    }


def read_messages(db: Path, since_ms: int | None = None) -> list[dict[str, Any]]:
    """Assistant message spend, in epoch milliseconds."""
    conn = cost.connect(db)
    try:
        where = "type = 'assistant'"
        params: list[Any] = []
        if since_ms is not None:
            where += " and time_created >= ?"
            params.append(since_ms)
        return [
            {"ms": ms, "cost": c or 0.0, "tokens_in": tin or 0, "tokens_out": tout or 0}
            for ms, c, tin, tout in conn.execute(
                f"""select time_created,
                           json_extract(data, '$.cost'),
                           json_extract(data, '$.tokens.input'),
                           json_extract(data, '$.tokens.output')
                      from session_message where {where}""",
                params,
            )
        ]
    finally:
        conn.close()


def economics(rotations: list[dict[str, Any]], messages: list[dict[str, Any]],
              bucket_s: int = DEFAULT_BUCKET) -> dict[str, Any]:
    """Attribute bucket spend to the rotations that closed in it, in pennies.

    A penny is one rotation. It is a *nominal* unit — nothing can be bought with
    it — so each 42i plane may price a penny differently while a penny stays the
    true cost of a rotation. The price of a penny in this window is therefore
    ``priced_spend / rotations``, and an isotope's cost is reported as a multiple
    of it: 3.2p is a cost centre in any plane, 0.4p a profit centre, and the
    multiple travels where the dollar figure does not.
    """
    bucket_ms = max(1, bucket_s) * 1000
    spend: dict[int, float] = defaultdict(float)
    for msg in messages:
        spend[msg["ms"] // bucket_ms] += msg["cost"]

    per: dict[str, dict[str, float]] = {}
    for rot in rotations:
        row = per.setdefault(rot["isotope"] or "(unnamed)", {
            "rotations": 0.0, "cost": 0.0})
        row["rotations"] += 1

    # A bucket's cost is shared equally among its rotations, then summed by isotope.
    by_bucket: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for rot in rotations:
        by_bucket[rot["ms"] // bucket_ms].append(rot)
    for bucket, rots in by_bucket.items():
        if not rots:
            continue
        each = spend.get(bucket, 0.0) / len(rots)
        for rot in rots:
            per[rot["isotope"] or "(unnamed)"]["cost"] += each

    # Spend that actually landed in a bucket holding a rotation. Spend elsewhere in
    # the file is someone else's work and must not make a rotation look cheap.
    priced_spend = sum(spend.get(bucket, 0.0) for bucket in by_bucket)
    priced_rotations = sum(1 for rot in rotations if rot["ms"] // bucket_ms in by_bucket)
    penny_price = (priced_spend / priced_rotations) if priced_rotations else None

    rows = []
    for isotope, row in per.items():
        n = row["rotations"]
        cost = row["cost"]
        per_rotation = (cost / n) if n else None
        multiple = (per_rotation / penny_price) if (per_rotation is not None and penny_price) else None
        rows.append({
            "isotope": isotope,
            "rotations": int(n),
            "cost_usd": round(cost, 6),
            "cost_per_rotation": round(per_rotation, 6) if per_rotation is not None else None,
            "price_in_pennies": round(multiple, 4) if multiple is not None else None,
        })
    rows.sort(key=lambda r: (r["price_in_pennies"] is None, -(r["price_in_pennies"] or 0)))

    for row in rows:
        m = row["price_in_pennies"]
        if not priced_spend or m is None:
            # No spend landed in the window: the ledger knows the rotations but not
            # their price. Say so instead of calling a free lunch a profit.
            row["class"] = "unpriced (no spend in window)"
        elif m > 1.05:
            row["class"] = "cost centre"
        elif m < 0.95:
            row["class"] = "profit centre"
        else:
            row["class"] = "at par"

    return {
        "rotations": len(rotations),
        "messages": len(messages),
        "spend_usd": round(sum(m["cost"] for m in messages), 6),
        "priced_spend_usd": round(priced_spend, 6),
        "penny_price_usd": (round(penny_price, 6)
                            if (penny_price and priced_spend) else None),
        "bucket_s": bucket_s,
        "isotopes": rows,
        "ledger": ledger_gaps(rotations),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--db", type=Path, default=cost.DEFAULT_DB)
    parser.add_argument("--since", type=float, help="days back from now")
    parser.add_argument("--bucket", type=int, default=DEFAULT_BUCKET,
                        help="attribution window in seconds (default 60)")
    parser.add_argument("--top", type=int, default=15)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    since_ms = None
    if args.since is not None:
        since_ms = int((time.time() - args.since * 86_400) * 1000)

    rotations = read_rotations(args.log, since_ms)
    messages = read_messages(args.db, since_ms)
    report = economics(rotations, messages, args.bucket)

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    if not report["rotations"]:
        print(f"no rotations recorded in {args.log}"
              + (f" since {args.since:g} days ago" if args.since is not None else ""))
        print("  a rotation is a verified answer to an isotope; make a call through")
        print("  the mirror (8587) and re-run — the mirror logs one per success.")
        return 0

    print(f"rotation economics  ({report['rotations']} rotations, "
          f"${report['spend_usd']:,.2f} recorded, {report['bucket_s']}s buckets)")
    if report["penny_price_usd"]:
        print(f"  a penny is one rotation, priced here at ${report['penny_price_usd']:.6f}")
    else:
        print("  a penny has no price in this window: no spend landed on a rotation")
    ledger = report["ledger"]
    if ledger["records"]:
        if ledger["gaps"]:
            print(f"  ledger: {ledger['records']} records, {len(ledger['gaps'])} GAP(S) "
                  f"— first {ledger['gaps'][0]}")
        else:
            print(f"  ledger: {ledger['records']} records, "
                  f"{ledger['first']}..{ledger['last']}, contiguous")
    print(f"  {'isotope':28} {'rotations':>9} {'pennies':>9} {'$ / rotation':>14}  class")
    for row in report["isotopes"][:args.top]:
        per = ("—" if row["cost_per_rotation"] is None
               else f"${row['cost_per_rotation']:.6f}")
        pennies = ("—" if row["price_in_pennies"] is None
                   else f"{row['price_in_pennies']:.3f}p")
        print(f"  {row['isotope']:28} {row['rotations']:9d} {pennies:>9} "
              f"{per:>14}  {row['class']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
