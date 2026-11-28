#!/usr/bin/env python3
"""What a unit costs, and when that answer went out of date.

A **penny is one rotation** and it is nominal, so a price is always *this plane,
this week*: a number with an owner, evidence and an expiry. This file keeps that
number as an append-only ledger of **price lines**, and treats a stale price the
way the pennies surface treats a stale penny — refused (`-32001`), not quietly
used.

Three classes, because "cheap" and "free" are not the same claim:

    priced    measured spend per rotation, denominated in the plane's penny
    witness   measured spend of zero: the floor. A local, deterministic loop that
              answers without spending (le.gume's publish loop). It is what the
              plane would happily pay one penny for, so it is the anchor, not a
              bargain.
    unpriced  no evidence, or spend without a penny price to divide by. Reported
              as unpriced, never as free.

Evidence has a kind and a digest, and the digest is what a price is bound to:

    witness   from `penny.py` — a plan plus a run, rotations and seconds
    api-cost  spend from the agent store (`cost.py`) over a window
    otel      spans from an OTLP/JSON export (`universe.edit`, `kb.qdrant-sync`)
    manual    a declared number, with the reference a human used

**Repricing is a rotation too.** Noticing that a unit has changed class costs
messages, so the ledger records what the repricing cost. That makes the decision
arithmetic instead of taste:

    accumulated mispricing = |new − old| × uses
    worth repricing        = accumulated > the cost of repricing

A unit that becomes free is the interesting case, and it is a *reclassification*
rather than a price of zero: a seed template that deploys without an agent is a
witness, and calling it a 0-penny rotation would break the unit ("a penny is one
rotation"). The reclassification is worth doing once the old price has been
wrong more often than the fix costs.

    python3 scripts/lab/prices.py list
    python3 scripts/lab/prices.py current --unit le.gume/publish-loop
    python3 scripts/lab/prices.py check --unit U --evidence evidence.json
    python3 scripts/lab/prices.py reprice --unit U --evidence evidence.json \\
        --penny-price 0.05 --uses 40 --repricing-cost 0.80
    python3 scripts/lab/prices.py reprice --unit le.gume/publish-loop \\
        --witness-plan scripts/lab/pennies/legume.json \\
        --witness-run scripts/lab/fixtures/penny/legume-loop.txt

Exit: 0 current or recorded · 1 the price is stale (`-32001`) · 2 the evidence
cannot be denominated (unpriced is not free) · 78 no ledger yet.
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

DEFAULT_LEDGER = Path.home() / "Library/Logs/kb-prices.jsonl"
DEFAULT_MAX_AGE_DAYS = 30.0

# The pennies surface's refusal, reused: a price that is not current cannot be
# spent, the same way `barista.path` cannot be spent on a stale penny.
REFUSE_STALE = -32001

PRICED, WITNESS, UNPRICED = "priced", "witness", "unpriced"


# --------------------------------------------------------------------------
# time, stated once (the mirror log is UTC; local time is a trap)
# --------------------------------------------------------------------------

def now_ms() -> int:
    return int(time.time() * 1000)


def stamp(ms: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ms / 1000))


def parse_stamp(text: str) -> int | None:
    try:
        return int(calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ")) * 1000)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------
# evidence
# --------------------------------------------------------------------------

def _canon(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def evidence_digest(kind: str, measurement: dict[str, Any]) -> str:
    return "sha256:" + hashlib.sha256(
        _canon({"kind": kind, **measurement}).encode("utf-8")).hexdigest()


def classify(measurement: dict[str, Any], penny_price_usd: float | None) -> tuple[str, float | None]:
    """`priced`, `witness` or `unpriced` — and the pennies, when they exist.

    Zero spend with rotations observed is a **witness**: the unit answers without
    spending, so its price is the floor the plane names, not a number to divide.
    Zero *rotations* is `unpriced`: nothing was observed, so nothing is claimed.
    """
    spins = measurement.get("rotations") or 0
    spend = measurement.get("spend_usd")
    if not spins:
        return UNPRICED, None
    if spend is None:
        return UNPRICED, None
    if spend <= 0:
        return WITNESS, None
    if not penny_price_usd:
        return UNPRICED, None
    return PRICED, round((spend / spins) / penny_price_usd, 4)


def evidence(kind: str, measurement: dict[str, Any],
             penny_price_usd: float | None = None, *, ref: str = "",
             window: dict[str, str] | None = None) -> dict[str, Any]:
    """A price's proof: what was measured, how, and where it can be re-read."""
    cls, pennies = classify(measurement, penny_price_usd)
    return {
        "kind": kind,
        "measurement": measurement,
        "digest": evidence_digest(kind, measurement),
        "class": cls,
        "pennies": pennies,
        "ref": ref,
        "window": window or {},
    }


def otel_evidence(path: Path, span: str,
                  penny_price_usd: float | None = None) -> dict[str, Any]:
    """Spans from an OTLP/JSON export, counted as rotations.

    A span is one rotation of the operation it names; the wall time in it is the
    loop's clock. Spend is read from a `cost.usd` attribute — OpenTelemetry has no
    semantic convention for cost, so the attribute is named here rather than
    assumed. A span with no cost attribute is a **witness**: the operation ran and
    nothing was billed for it.
    """
    payload = json.loads(path.read_text(encoding="utf-8"))
    spins = 0
    nanos = 0
    spend = 0.0
    seen_cost = False
    for resource in payload.get("resourceSpans", []):
        for scope in resource.get("scopeSpans", []):
            for span_row in scope.get("spans", []):
                if span_row.get("name") != span:
                    continue
                spins += 1
                start = int(span_row.get("startTimeUnixNano") or 0)
                end = int(span_row.get("endTimeUnixNano") or 0)
                nanos += max(0, end - start)
                for attr in span_row.get("attributes") or []:
                    if attr.get("key") != "cost.usd":
                        continue
                    value = attr.get("value") or {}
                    raw = value.get("doubleValue", value.get("intValue", value.get("stringValue")))
                    try:
                        spend += float(raw)
                        seen_cost = True
                    except (TypeError, ValueError):
                        continue
    measurement = {"span": span, "rotations": spins,
                   "seconds": round(nanos / 1e9, 6),
                   "spend_usd": round(spend, 6) if seen_cost else 0.0}
    return evidence("otel", measurement, penny_price_usd,
                    ref=str(path), window={"span": span})


def api_cost_evidence(spend_usd: float, rotations: int,
                      penny_price_usd: float | None = None, *,
                      ref: str = "", window: dict[str, str] | None = None) -> dict[str, Any]:
    """Spend over a window, divided by the rotations that closed in it.

    `cost.py` and `rotation.py` produce the two halves; this only joins them, so
    the join stays stated (a window is a window) rather than implied.
    """
    measurement = {"rotations": rotations, "spend_usd": round(spend_usd, 6)}
    return evidence("api-cost", measurement, penny_price_usd, ref=ref, window=window)


# --------------------------------------------------------------------------
# the ledger: append-only, ids written before they are counted
# --------------------------------------------------------------------------

def read_lines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("event") == "price":
            out.append(row)
    return out


def next_id(rows: list[dict[str, Any]]) -> str:
    numbers = [int(r["id"][1:]) for r in rows
               if str(r.get("id", "")).startswith("p") and str(r["id"])[1:].isdigit()]
    return f"p{(max(numbers) + 1) if numbers else 1:06d}"


def gaps(rows: list[dict[str, Any]]) -> list[str]:
    """A missing id is a finding, not a shorter history (lezz.go#72)."""
    numbers = sorted(int(r["id"][1:]) for r in rows
                     if str(r.get("id", "")).startswith("p") and str(r["id"])[1:].isdigit())
    if not numbers:
        return []
    present = set(numbers)
    return [f"p{n:06d}" for n in range(numbers[0], numbers[-1] + 1) if n not in present]


def append(path: Path, line: dict[str, Any]) -> str | None:
    """Write the line, then return its id — or `None` if it did not land.

    The order matters: an id that is counted before it is written makes a lost
    line invisible. A caller that gets `None` must report, not retry silently.

    Single writer by design — this is an agent's own ledger, not a service. Two
    concurrent writers would mint the same id; the mirror's golden rule for that
    is a lock, and one belongs here the day a second writer exists.
    """
    rows = read_lines(path)
    record = {"event": "price", "id": next_id(rows), "at": stamp(now_ms()), **line}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(_canon(record) + "\n")
    except OSError:
        return None
    return record["id"]


def current(rows: list[dict[str, Any]], unit: str) -> dict[str, Any] | None:
    latest = None
    for row in rows:
        if row.get("unit") == unit:
            latest = row
    return latest


def age_days(price: dict[str, Any], at_ms: int | None = None) -> float | None:
    written = parse_stamp(price.get("at", ""))
    if written is None:
        return None
    return round(((at_ms if at_ms is not None else now_ms()) - written) / 86_400_000, 3)


# --------------------------------------------------------------------------
# staleness and repricing
# --------------------------------------------------------------------------

def staleness(price: dict[str, Any], fresh: dict[str, Any],
              max_age_days: float = DEFAULT_MAX_AGE_DAYS,
              at_ms: int | None = None) -> dict[str, Any]:
    """Why this price cannot be spent right now, or that it can.

    Two independent reasons, both enforced: the evidence it was derived from has
    moved (`digest-moved`) and it has simply aged (`expired`). A class change is
    reported by `digest-moved` too — the digest covers the measurement, and a unit
    that stopped spending produces a different one.
    """
    reasons = []
    if price.get("evidence", {}).get("digest") != fresh.get("digest"):
        reasons.append("digest-moved")
    if price.get("class") != fresh.get("class"):
        reasons.append("class-moved")
    age = age_days(price, at_ms)
    if age is not None and age > max_age_days:
        reasons.append("expired")
    return {
        "stale": bool(reasons),
        "reasons": reasons,
        "code": REFUSE_STALE if reasons else 0,
        "age_days": age,
        "max_age_days": max_age_days,
    }


def reprice(price: dict[str, Any] | None, fresh: dict[str, Any], *,
            uses: int = 0, repricing_cost_usd: float | None = None,
            penny_price_usd: float | None = None) -> dict[str, Any]:
    """Decide whether to record a new price, and what the repair costs.

    `uses` is how often the unit rotated since the old price was written — the
    multiplier on the error. `repricing_cost_usd` is what *this* look-up spent, so
    the fix has a price of its own; a repricing that costs more than the drift it
    corrects is reported as not worth it, which is a finding rather than a problem.
    """
    if price is None:
        return {"action": "set", "class": fresh["class"], "pennies": fresh["pennies"],
                "drift": None, "accumulated": None, "fix": None, "worth_it": None,
                "reason": "no price on record"}

    old_class, new_class = price.get("class"), fresh["class"]
    old_pennies, new_pennies = price.get("pennies"), fresh["pennies"]

    if old_class == new_class and old_pennies == new_pennies:
        action, drift = "confirm", 0.0
    elif old_class == new_class:
        action = "revise"
        drift = abs((new_pennies or 0.0) - (old_pennies or 0.0))
    else:
        action = "reclassify"
        # A unit that became a witness was over-priced by its whole old price on
        # every use; a unit that stopped being one was under-priced by nothing we
        # can see, so the new price is the measure.
        drift = (old_pennies or 0.0) if new_class == WITNESS else (new_pennies or 0.0)

    accumulated = round(drift * uses, 4) if uses else None
    fix = (round(repricing_cost_usd / penny_price_usd, 4)
           if (repricing_cost_usd is not None and penny_price_usd) else None)
    if accumulated is None or fix is None:
        worth_it = None
    else:
        worth_it = accumulated > fix

    return {
        "action": action,
        "class": new_class,
        "pennies": new_pennies,
        "was": {"class": old_class, "pennies": old_pennies},
        "drift": drift,
        "accumulated": accumulated,
        "fix": fix,
        "repricing_cost_usd": repricing_cost_usd,
        "worth_it": worth_it,
        "uses": uses,
        "reason": {
            "confirm": "the evidence still supports the price",
            "revise": "the price moved within its class",
            "reclassify": "the unit changed class — the price is a different kind of claim",
        }[action],
    }


def record(price: dict[str, Any] | None, fresh: dict[str, Any],
           verdict: dict[str, Any], unit: str,
           *, penny_price_usd: float | None = None) -> dict[str, Any]:
    line = {
        "unit": unit,
        "isotope": price.get("isotope") if price else None,
        "class": fresh["class"],
        "pennies": fresh["pennies"],
        "evidence": {k: fresh[k] for k in ("kind", "digest", "measurement",
                                           "ref", "window")},
        "penny_price_usd": penny_price_usd,
        "supersedes": price.get("id") if price else None,
        "action": verdict["action"],
        "drift": verdict["drift"],
        "worth_it": verdict["worth_it"],
        "repriced_at_pennies": verdict["fix"],
    }
    return line


# --------------------------------------------------------------------------
# witness evidence, straight from penny.py
# --------------------------------------------------------------------------

def witness_evidence(plan_path: Path, run_path: Path | None,
                     penny_price_usd: float | None = None) -> dict[str, Any]:
    """A witness needs no spend: its own loop is the measurement.

    The first bid has to be a rotation, because the unit answers — and zero dollars
    is what a witness *is*. `penny.py` supplies the floor and the clock; a recorded
    run replaces the floor with a count.
    """
    import penny  # the sibling module, same directory

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    run = (penny.run_from_text(run_path.read_text(encoding="utf-8"))
           if run_path and run_path.exists() else None)
    money = penny.denominate(plan, run,
                             (plan.get("observations") or {}).get("seconds_per_loop"))
    rotations = money["measured_rotations"] or money["rotations_lower_bound"]
    measurement = {
        "rotations": rotations,
        "spend_usd": 0.0,
        "seconds": money["seconds_per_loop"],
        "loop": plan.get("loop"),
        "digest": plan["source"]["digest"],
    }
    return evidence("witness", measurement, penny_price_usd,
                    ref=f"{plan_path} + {run_path or 'no run'}",
                    window={"witness": plan.get("witness", "")})


# --------------------------------------------------------------------------
# cli
# --------------------------------------------------------------------------

def _row(price: dict[str, Any], at_ms: int | None = None) -> str:
    pennies = ("witness" if price["class"] == WITNESS
               else ("—" if price.get("pennies") is None else f"{price['pennies']:g}p"))
    age = age_days(price, at_ms)
    age_text = "?" if age is None else f"{age:g}d"
    return (f"  {price['unit']:34} {price['class']:8} {pennies:>8} "
            f"{price.get('evidence', {}).get('kind', '—'):9} {age_text:>7}  {price['id']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="command")

    def also_json(p: argparse.ArgumentParser) -> None:
        # Accept `--json` on either side of the subcommand; SUPPRESS keeps the
        # root value when the subcommand does not set it.
        p.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    also_json(sub.add_parser("list", help="every unit's current price"))

    current_p = sub.add_parser("current", help="one unit's current price")
    current_p.add_argument("--unit", required=True)
    also_json(current_p)

    check_p = sub.add_parser("check", help="is this price still spendable?")
    check_p.add_argument("--unit", required=True)
    check_p.add_argument("--evidence", type=Path, default=None)
    check_p.add_argument("--witness-plan", type=Path, default=None)
    check_p.add_argument("--witness-run", type=Path, default=None)
    check_p.add_argument("--max-age", type=float, default=DEFAULT_MAX_AGE_DAYS)
    check_p.add_argument("--penny-price", type=float, default=None)
    also_json(check_p)

    reprice_p = sub.add_parser("reprice", help="measure again and record the verdict")
    reprice_p.add_argument("--unit", required=True)
    reprice_p.add_argument("--evidence", type=Path)
    reprice_p.add_argument("--witness-plan", type=Path)
    reprice_p.add_argument("--witness-run", type=Path, default=None)
    reprice_p.add_argument("--penny-price", type=float, default=None)
    reprice_p.add_argument("--uses", type=int, default=0)
    reprice_p.add_argument("--repricing-cost", type=float, default=None)
    reprice_p.add_argument("--isotope", default=None)
    reprice_p.add_argument("--dry-run", action="store_true")
    also_json(reprice_p)

    args = parser.parse_args(argv)
    rows = read_lines(args.ledger)

    if args.command in (None, "list"):
        if not rows:
            print(f"no prices in {args.ledger}")
            print("  a price is a claim with evidence and an expiry; record one with")
            print("  `prices.py reprice --unit … --witness-plan …`")
            return 78 if args.command == "list" else 0
        latest = {}
        for row in rows:
            latest[row["unit"]] = row
        at = now_ms()
        print(f"prices  ({len(latest)} units, {len(rows)} lines, {args.ledger})")
        missing = gaps(rows)
        print(f"  ledger: {len(rows)} lines, "
              + (f"{len(missing)} GAP(S) — first {missing[0]}" if missing else "contiguous"))
        print(f"  {'unit':34} {'class':8} {'pennies':>8} {'evidence':9} {'age':>7}")
        for unit in sorted(latest):
            print(_row(latest[unit], at))
        return 0

    if args.command == "current":
        price = current(rows, args.unit)
        if price is None:
            print(f"no price for {args.unit} in {args.ledger}")
            return 78
        if args.json:
            print(json.dumps({**price, "age_days": age_days(price)}, indent=2))
        else:
            print(_row(price) + f"  ({price['evidence']['kind']}, "
                                f"{price['evidence']['digest'][:19]}…)")
        return 0

    fresh = None
    if args.command in ("check", "reprice"):
        if getattr(args, "witness_plan", None):
            fresh = witness_evidence(args.witness_plan, args.witness_run,
                                     args.penny_price)
        elif getattr(args, "evidence", None):
            payload = json.loads(args.evidence.read_text(encoding="utf-8"))
            if payload.get("kind") == "otel":
                fresh = otel_evidence(Path(payload["ref"]), payload["span"],
                                      args.penny_price)
            else:
                fresh = evidence(payload.get("kind", "manual"),
                                 payload.get("measurement", payload),
                                 args.penny_price,
                                 ref=str(args.evidence),
                                 window=payload.get("window"))
        else:
            print("prices: no evidence given — refusing to price from memory",
                  file=sys.stderr)
            return 2

    if args.command == "check":
        price = current(rows, args.unit)
        if price is None:
            print(f"prices: no price for {args.unit}; nothing to check",
                  file=sys.stderr)
            return 78
        verdict = staleness(price, fresh, args.max_age)
        if args.json:
            print(json.dumps({"unit": args.unit, **verdict,
                              "evidence": fresh["digest"]}, indent=2))
        elif verdict["stale"]:
            print(f"{args.unit}: STALE ({', '.join(verdict['reasons'])}) "
                  f"→ refuse with {verdict['code']}")
        else:
            print(f"{args.unit}: current ({fresh['class']}, "
                  f"{verdict['age_days']:g}d old)")
        return 1 if verdict["stale"] else 0

    # reprice
    price = current(rows, args.unit)
    verdict = reprice(price, fresh, uses=args.uses,
                      repricing_cost_usd=args.repricing_cost,
                      penny_price_usd=args.penny_price)
    if args.json:
        print(json.dumps({"unit": args.unit, "verdict": verdict,
                          "evidence": {k: fresh[k] for k in ("kind", "digest",
                                                             "class", "pennies",
                                                             "measurement")}},
                         indent=2))
    else:
        was = verdict.get("was")
        was_text = (f"{was['class']} {was['pennies'] if was['pennies'] is not None else ''}"
                    .strip() if was else "nothing")
        print(f"{args.unit}: {verdict['action']} — {was_text} → "
              f"{verdict['class']} "
              f"{(verdict['pennies'] if verdict['pennies'] is not None else '')}".rstrip())
        print(f"  evidence  {fresh['kind']} {fresh['digest'][:19]}… "
              f"({fresh['measurement']})")
        if verdict["accumulated"] is not None:
            print(f"  economics {verdict['drift']:g}p × {verdict['uses']} uses = "
                  f"{verdict['accumulated']:g}p mispriced; fix {verdict['fix']:g}p "
                  f"→ worth repricing: {verdict['worth_it']}")
    if args.dry_run:
        return 0
    if fresh["class"] == UNPRICED:
        print("prices: the evidence cannot be denominated — unpriced is not free, "
              "so nothing is recorded", file=sys.stderr)
        return 2
    line = record(price, fresh, verdict, args.unit, penny_price_usd=args.penny_price)
    if args.isotope:
        line["isotope"] = args.isotope
    new_id = append(args.ledger, line)
    if new_id is None:
        print(f"prices: could not write {args.ledger} — the price did not land",
              file=sys.stderr)
        return 2
    if not args.json:
        print(f"  recorded  {new_id} in {args.ledger}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
