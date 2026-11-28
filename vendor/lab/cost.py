#!/usr/bin/env python3
"""Read this machine's own agent spend out of the opencode store.

The ledger already exists: `~/.local/share/opencode/opencode.db` is SQLite, and
every assistant `session_message` carries a JSON `data` blob with `cost`,
`tokens.input` and `tokens.output`. This sums it, read-only.

Usage:
    python3 scripts/lab/cost.py                    # all time
    python3 scripts/lab/cost.py --since 7          # last 7 days
    python3 scripts/lab/cost.py --session ses_…    # one session
    python3 scripts/lab/cost.py --top 10 --json

`time_created` is milliseconds. The database is the agent client's own store, not
this vault's; nothing here writes to it.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

DEFAULT_DB = Path.home() / ".local/share/opencode/opencode.db"

ASSISTANT = "assistant"


def connect(path: Path) -> sqlite3.Connection:
    """Read-only; a writer holding the WAL is normal and must not be disturbed."""
    if not path.exists():
        raise SystemExit(f"{path}: no such store")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _where(since_ms: int | None, session: str | None) -> tuple[str, list[Any]]:
    clauses = ["type = ?"]
    params: list[Any] = [ASSISTANT]
    if since_ms is not None:
        clauses.append("time_created >= ?")
        params.append(since_ms)
    if session:
        clauses.append("session_id = ?")
        params.append(session)
    return " and ".join(clauses), params


def summarise(conn: sqlite3.Connection, since_ms: int | None = None,
              session: str | None = None, top: int = 5) -> dict[str, Any]:
    where, params = _where(since_ms, session)
    row = conn.execute(
        f"""select count(*),
                   coalesce(sum(json_extract(data, '$.cost')), 0),
                   coalesce(sum(json_extract(data, '$.tokens.input')), 0),
                   coalesce(sum(json_extract(data, '$.tokens.output')), 0)
              from session_message
             where {where}""",
        params,
    ).fetchone()
    messages, cost, tokens_in, tokens_out = row

    sessions = [
        {"session": sid, "cost": round(c, 4), "tokens_in": tin, "tokens_out": tout,
         "first_ms": first, "last_ms": last}
        for sid, c, tin, tout, first, last in conn.execute(
            f"""select session_id,
                       coalesce(sum(json_extract(data, '$.cost')), 0),
                       coalesce(sum(json_extract(data, '$.tokens.input')), 0),
                       coalesce(sum(json_extract(data, '$.tokens.output')), 0),
                       min(time_created), max(time_created)
                  from session_message
                 where {where}
                 group by session_id
                 order by 2 desc
                 limit ?""",
            params + [top],
        )
    ]

    return {
        "messages": messages,
        "cost_usd": round(cost or 0.0, 4),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_per_message": round((cost / messages), 6) if messages else 0.0,
        "top_sessions": sessions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--since", type=float, help="days back from now")
    parser.add_argument("--session", help="one session id")
    parser.add_argument("--top", type=int, default=5, help="sessions to list")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    since_ms = None
    if args.since is not None:
        since_ms = int((time.time() - args.since * 86_400) * 1000)

    report = summarise(connect(args.db), since_ms, args.session, args.top)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    window = f"last {args.since:g} days" if args.since is not None else "all time"
    if args.session:
        window += f", session {args.session}"
    print(f"agent spend ({window})")
    print(f"  messages     {report['messages']:,}")
    print(f"  cost         ${report['cost_usd']:,.2f}")
    print(f"  tokens       {report['tokens_in']:,} in / {report['tokens_out']:,} out")
    if report["messages"]:
        print(f"  per message  ${report['cost_per_message']:.4f}")
    if report["top_sessions"]:
        print(f"  {'session':34} {'cost':>9} {'in':>12} {'out':>10}")
        for row in report["top_sessions"]:
            print(f"  {row['session']:34} {row['cost']:9.4f} "
                  f"{row['tokens_in']:12,} {row['tokens_out']:10,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
