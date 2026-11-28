#!/usr/bin/env python3
"""Read-only usage ledger: spend and tool calls against isotope *creation*.

`rotation.py` prices a verified answer (a rotation). This prices the moment an
isotope comes into existence, and says which tools were in the room. Two creation
events are recognised:

* **spec isotope** — a `kind: spec` record in brine's store, with its `created_at`;
* **intent isotope** — the first rotation of a named intent in the mirror log.

Neither is a rotation. A penny is still one rotation (`rotation.py`), so this
report quotes dollars and tool mix, not pennies. The join is a time bucket, as in
`rotation.py`: spend and calls inside a creation's bucket are shared equally
among the creations in that bucket. It is an estimate for ratios, not an invoice.

Tool calls come from `session_message.data.content` in the opencode store. Code
Mode nests MCP calls inside an `execute` call's `code` string, so those calls are
extracted too; the extraction is syntactic and may miss a dynamically built name.

Usage:
    python3 scripts/lab/usage.py                     # all sections
    python3 scripts/lab/usage.py creation            # creation events and their cost
    python3 scripts/lab/usage.py tools               # every tool call ever made
    python3 scripts/lab/usage.py gap                 # exposed tools never called
    python3 scripts/lab/usage.py --since 7 --json
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cost  # noqa: E402
import rotation  # noqa: E402

DEFAULT_BRINE = HERE.parents[1] / "projects" / "scripts" / "brine"
DEFAULT_LOG = rotation.DEFAULT_LOG
DEFAULT_INVENTORY = HERE / "tool-inventory.json"
DEFAULT_BUCKET = 60

# Native tools and misspelled/legacy names are not part of the MCP inventory.
NATIVE = {"shell", "bash", "read", "write", "edit", "patch", "grep", "glob", "execute",
          "question", "skill", "subagent", "webfetch", "websearch", "search", "gh"}

# tools.adhd.adhd_status()  /  tools["open-knowledge"].audit()
# tools.qdrant["qdrant-find"]()  /  tools["qdrant-kb"]["qdrant-find"]()
PATTERNS = [
    re.compile(r"tools\.([A-Za-z_][\w-]*)\.([A-Za-z_][\w-]*)\s*\("),
    re.compile(r"tools\[[\"']([^\"']+)[\"']\]\.([A-Za-z_][\w-]*)\s*\("),
    re.compile(r"tools\[[\"']([^\"']+)[\"']\]\s*\[[\"']([^\"']+)[\"']\]\s*\("),
    re.compile(r"tools\.([A-Za-z_][\w-]*)\s*\[[\"']([^\"']+)[\"']\]\s*\("),
]


def parse_ts(value: str) -> int | None:
    try:
        stamp = time.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError):
        return None
    return int(calendar.timegm(stamp) * 1000)


def nested_calls(code: str) -> list[tuple[str, str]]:
    """(tool name, argument text) for each call inside a Code Mode block."""
    out: list[tuple[str, str]] = []
    for pattern in PATTERNS:
        for match in pattern.finditer(code or ""):
            parts = [part for part in match.groups() if part]
            if len(parts) != 2:
                continue
            name = ".".join(parts)
            start = match.end()  # just after the opening paren
            depth, i = 1, start
            while i < len(code) and depth:
                if code[i] == "(":
                    depth += 1
                elif code[i] == ")":
                    depth -= 1
                i += 1
            args = code[start:i - 1] if depth == 0 else code[start:start + 400]
            out.append((name, args))
    return out


def nested_tools(code: str) -> list[str]:
    return [name for name, _ in nested_calls(code)]


# ADHD proxy calls: the wrapper itself, project-scoped `*call` tools minted by
# cluster.join, and peer-prefixed aliases of the adhd family.
ADHD_PROXY_NAME = re.compile(
    r"^(?:adhd\..*proxy.*|adhd\..*\.[Cc]all|adhd\..*_call)$", re.I)
PEER_ADHD_NAME = re.compile(r"^([A-Za-z0-9_-]+)\.adhd_([A-Za-z0-9_-]+)$")


def proxied_call(event: dict[str, Any]) -> tuple[str, dict[str, Any], str] | None:
    """Unwrap an ADHD proxy call into the tool it actually invoked."""
    name = str(event.get("name") or "")
    alias = PEER_ADHD_NAME.match(name)
    if alias and alias.group(1).lower() != "adhd":
        name = f"adhd.adhd_{alias.group(2)}"
    if not ADHD_PROXY_NAME.match(name):
        return None
    inp = event.get("input")
    if not isinstance(inp, dict):
        return None
    call = inp.get("call") if isinstance(inp.get("call"), dict) else {}
    method = call.get("method") or inp.get("method") or ""
    params = (call.get("params") if isinstance(call.get("params"), dict)
              else (inp.get("params") if isinstance(inp.get("params"), dict) else {}))
    method = str(method).lower()
    if method == "tools/call" and params.get("name"):
        args = params.get("arguments") or {}
        return str(params["name"]), args if isinstance(args, dict) else {}, method
    if method == "tools/list":
        return "tools/list", dict(params), method
    return None


def normalize_proxied_names(events: list[dict[str, Any]], inventory: Path) -> None:
    """Map a bare proxy target such as `synapse_search_codebase` to its dotted name."""
    names = {tool["name"] for tool in
             (json.loads(inventory.read_text(encoding="utf-8")).get("tools") or [])}
    names.update(str(event["name"]) for event in events)
    suffixes: dict[str, set[str]] = defaultdict(set)
    for full in names:
        if "." in full:
            suffixes[full.split(".", 1)[1]].add(full)
    lookup = {suffix: next(iter(fulls)) for suffix, fulls in suffixes.items()
              if len(fulls) == 1}
    for event in events:
        if event.get("proxied") and event["name"] in lookup:
            event["name"] = lookup[event["name"]]


def read_spec_creations(brine_dir: Path, since_ms: int | None = None) -> list[dict[str, Any]]:
    """First `created_at` of every spec isotope in brine's store."""
    out = []
    if not brine_dir.is_dir():
        return out
    for path in sorted(brine_dir.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(record, dict) or record.get("kind") != "spec":
            continue
        ms = parse_ts(record.get("created_at") or "")
        if ms is None or (since_ms is not None and ms < since_ms):
            continue
        out.append({"isotope": record.get("isotope_id") or path.stem,
                    "ms": ms, "source": "brine", "at": record["created_at"]})
    out.sort(key=lambda row: row["ms"])
    return out


def read_intent_creations(log: Path, since_ms: int | None = None) -> list[dict[str, Any]]:
    """First rotation of each named intent — the mirror never registered it before."""
    first: dict[str, dict[str, Any]] = {}
    for rot in rotation.read_rotations(log):  # no since: the first must be the real first
        iso = rot["isotope"] or "(unnamed)"
        if iso not in first or rot["ms"] < first[iso]["ms"]:
            first[iso] = {"isotope": iso, "ms": rot["ms"], "source": "mirror",
                          "at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                              time.gmtime(rot["ms"] / 1000))}
    out = [row for row in first.values()
           if since_ms is None or row["ms"] >= since_ms]
    out.sort(key=lambda row: row["ms"])
    return out


def read_calls(db: Path, since_ms: int | None = None) -> tuple[list[dict[str, Any]], dict[str, list], list[dict[str, Any]]]:
    """Assistant spend, tool-call times, and the calls themselves (with input)."""
    conn = cost.connect(db)
    messages: list[dict[str, Any]] = []
    calls: dict[str, list] = defaultdict(list)
    events: list[dict[str, Any]] = []
    inventory = Path(__file__).with_name("tool-inventory.json")

    def add(event: dict[str, Any]) -> None:
        events.append(event)
        alias = PEER_ADHD_NAME.match(str(event["name"]))
        if alias and alias.group(1).lower() != "adhd":
            event["aliasOf"] = f"adhd.adhd_{alias.group(2)}"
        proxied = proxied_call(event)
        if proxied:
            target, args, method = proxied
            events.append({"session": event["session"], "ms": event["ms"],
                           "message": event.get("message"),
                           "name": target, "input": args,
                           "status": event.get("status"), "nested": True,
                           "proxied": True, "proxyTool": event["name"],
                           "proxyMethod": method, "args": ""})

    try:
        where = "type = 'assistant'"
        params: list[Any] = []
        if since_ms is not None:
            where += " and time_created >= ?"
            params.append(since_ms)
        for message_id, sid, created, data in conn.execute(
            f"select id, session_id, time_created, data from session_message where {where}", params
        ):
            try:
                msg = json.loads(data)
            except ValueError:
                continue
            model = msg.get("model") or {}
            messages.append({"id": message_id, "ms": created,
                             "cost": (msg.get("cost") or 0.0),
                             "session": sid, "agent": msg.get("agent") or "",
                             "model": model.get("id") or "",
                             "provider": model.get("providerID") or ""})
            content = msg.get("content") or []
            tool_count = sum(1 for item in content if item.get("type") == "tool")
            for item in content:
                if item.get("type") != "tool":
                    continue
                ms = (item.get("time") or {}).get("created") or created
                name = " ".join((item.get("name") or "(unnamed)").split())
                inp = (item.get("state") or {}).get("input") or {}
                share = (msg.get("cost") or 0.0) / max(1, tool_count)
                add({"session": sid, "ms": ms, "message": message_id, "name": name,
                     "input": inp, "cost": share,
                     "status": item.get("status") or (item.get("state") or {}).get("status"),
                     "error": (item.get("state") or {}).get("error")})
                if name != "execute":
                    continue
                # The execute metadata records every nested call with its real
                # input and status. Parsing the code alone misses calls built
                # through helpers, so prefer the metadata when it is present.
                recorded = list(((item.get("state") or {}).get("metadata") or {})
                                .get("toolCalls") or [])
                if recorded:
                    for nested_call in recorded:
                        nested = " ".join(str(nested_call.get("tool") or "(unnamed)").split())
                        add({"session": sid, "ms": ms, "message": message_id,
                             "name": nested,
                             "input": nested_call.get("input") or {},
                             "status": nested_call.get("status"),
                             "nested": True, "args": ""})
                else:
                    for nested, args in nested_calls(inp.get("code") or ""):
                        add({"session": sid, "ms": ms, "message": message_id,
                             "name": nested, "input": {}, "nested": True, "args": args})
    finally:
        conn.close()
    normalize_proxied_names(events, inventory)
    calls = defaultdict(list)
    for event in events:
        calls[event["name"]].append(event["ms"])
    return messages, calls, events


def creation_economics(messages: list[dict[str, Any]], calls: dict[str, list],
                       creations: list[dict[str, Any]], bucket_s: int) -> dict[str, Any]:
    """Share a bucket's spend and tool mix among the creations that closed in it."""
    span = max(1, bucket_s) * 1000
    spend: dict[int, float] = defaultdict(float)
    counts: dict[int, int] = defaultdict(int)
    for msg in messages:
        b = msg["ms"] // span
        spend[b] += msg["cost"]
        counts[b] += 1
    tools_by_bucket: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for name, times in calls.items():
        for ms in times:
            tools_by_bucket[ms // span][name] += 1

    buckets: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in creations:
        buckets[row["ms"] // span].append(row)

    rows = []
    for bucket, group in buckets.items():
        each = spend.get(bucket, 0.0) / len(group)
        mix = sorted(tools_by_bucket.get(bucket, {}).items(), key=lambda kv: -kv[1])[:5]
        for row in group:
            rows.append({**row,
                         "cost_usd": round(each, 6),
                         "messages": round(counts.get(bucket, 0) / len(group), 2),
                         "top_tools": [name for name, _ in mix],
                         "bucket_ms": bucket * span})
    rows.sort(key=lambda row: row["ms"])
    priced = sum(each * len(group) for bucket, group in buckets.items()
                 for each in [spend.get(bucket, 0.0) / len(group)])
    return {"events": rows, "priced_spend_usd": round(priced, 6),
            "bucket_s": bucket_s}


def gap_report(inventory_path: Path, calls: dict[str, list],
               events: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    used_names = set(calls)
    used_names.update(str(e.get("aliasOf")) for e in (events or [])
                      if e.get("aliasOf"))
    by_family: dict[str, dict[str, Any]] = {}
    for tool in inventory["tools"]:
        fam = by_family.setdefault(tool["family"], {"used": [], "unused": []})
        (fam["used"] if tool["name"] in used_names else fam["unused"]).append(tool["name"])
    total = sum(len(v["used"]) + len(v["unused"]) for v in by_family.values())
    used = sum(len(v["used"]) for v in by_family.values())
    return {"captured": inventory.get("captured"), "total": total, "used": used,
            "families": by_family,
            "extra_seen": sorted(name for name in calls
                                 if name not in NATIVE and "." in name and
                                 name not in {t["name"] for t in inventory["tools"]})}


def proxy_report(events: list[dict[str, Any]]) -> dict[str, Any]:
    """ADHD proxy wrappers, the tools they invoked, and peer-family aliases."""
    wrappers = [e for e in events if e.get("proxyTool")]
    targets = [e for e in events if e.get("proxied")]
    aliases = [e for e in events if e.get("aliasOf")]
    target_counts = Counter(str(e["name"]) for e in targets)
    alias_counts = Counter((str(e["name"]), str(e["aliasOf"])) for e in aliases)
    times = [e["ms"] for e in wrappers] + [e["ms"] for e in targets]
    return {
        "wrappers": len(wrappers),
        "wrapperTools": dict(sorted(Counter(str(e["proxyTool"]) for e in wrappers).items())),
        "proxiedCalls": len(targets),
        "methods": dict(sorted(Counter(str(e.get("proxyMethod")) for e in targets).items())),
        "targets": [{"tool": name, "calls": count}
                    for name, count in sorted(target_counts.items(), key=lambda kv: (-kv[1], kv[0]))],
        "peerAliases": [{"name": name, "aliasOf": alias, "calls": count}
                        for (name, alias), count in
                        sorted(alias_counts.items(), key=lambda kv: (-kv[1], kv[0][0]))],
        "first": (time.strftime("%Y-%m-%d", time.gmtime(min(times) / 1000))
                  if times else None),
        "last": (time.strftime("%Y-%m-%d", time.gmtime(max(times) / 1000))
                 if times else None),
    }


SHELL_COMMANDS = {
    "cd": "change directory", "git": "git", "python3": "run python", "python": "run python",
    "node": "run node", "npm": "run npm", "npx": "run npm", "sqlite3": "read database",
    "cat": "grab a file", "head": "grab a file", "tail": "grab a file",
    "sed": "grab a file", "less": "grab a file", "find": "find files",
    "ls": "list files", "grep": "search text", "rg": "search text",
    "curl": "fetch URL", "jq": "parse JSON", "plutil": "inspect plist",
    "gh": "github CLI", "tsc": "typecheck", "make": "build",
}
TOOL_VERBS = {
    "read": "grab a file", "write": "write a file", "edit": "edit a file",
    "patch": "patch a file", "grep": "search code", "glob": "find files",
    "question": "ask the user", "skill": "load a skill", "subagent": "delegate",
    "webfetch": "fetch a URL", "websearch": "search the web", "execute": "run Code Mode",
}
NESTED_FAMILIES = {
    "audit": "validate a document", "lint": "validate a document",
    "checkpoint": "version a document", "history": "version a document",
    "restore": "version a document",
    "search": "search an index", "find": "search an index",
    "store": "remember a fact",
    "edit": "write a document", "write": "write a document", "modify": "write a document",
    "inspect": "read source", "read": "read source", "exec": "read a document",
    "rung": "negotiate trust", "path": "negotiate trust", "cluster": "negotiate trust",
    "status": "inspect state", "list": "inspect state", "config": "inspect state",
    "models": "discover capability", "resources": "discover capability",
}


def classify(event: dict[str, Any]) -> tuple[str, str]:
    """One verb per call: what the tool actually did, not which tool did it."""
    name = event["name"]
    inp = event["input"]
    if name == "shell":
        cmd = str(inp.get("command") or "")
        head = cmd.strip().split(maxsplit=1)[0] if cmd.strip() else ""
        return SHELL_COMMANDS.get(head, "run shell command"), cmd
    if name in TOOL_VERBS:
        detail = (inp.get("path") or inp.get("pattern") or inp.get("id")
                  or inp.get("url") or inp.get("query") or inp.get("description") or "")
        return TOOL_VERBS[name], str(detail)
    if event.get("nested"):
        verb = next((label for needle, label in NESTED_FAMILIES.items()
                     if needle in name), "call an MCP tool")
        return verb, name
    return "other", name


def patterns_report(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Verb frequencies, common two-call sequences, and context modifiers."""
    counts: dict[str, int] = defaultdict(int)
    example: dict[str, str] = {}
    modifiers: dict[str, int] = defaultdict(int)
    for event in events:
        verb, detail = classify(event)
        counts[verb] += 1
        example.setdefault(verb, " ".join(detail.split())[:100])
        if event["input"].get("workdir"):
            modifiers["explicit workdir"] += 1
        if event.get("nested"):
            modifiers["nested in execute"] += 1
        cmd = str(event["input"].get("command") or "")
        if "-readonly" in cmd or "mode=ro" in cmd:
            modifiers["read-only database"] += 1

    ordered = sorted(events, key=lambda e: (e["session"], e["ms"]))
    pairs: dict[tuple[str, str], int] = defaultdict(int)
    by_session: dict[str, list[str]] = defaultdict(list)
    for event in ordered:
        by_session[event["session"]].append(classify(event)[0])
    for verbs in by_session.values():
        for first, second in zip(verbs, verbs[1:]):
            pairs[(first, second)] += 1

    total = max(1, len(events))
    return {
        "calls": len(events),
        "verbs": [
            {"verb": verb, "calls": n, "share": round(n / total, 4), "example": example[verb]}
            for verb, n in sorted(counts.items(), key=lambda kv: -kv[1])
        ],
        "sequences": [
            {"pair": f"{first} → {second}", "count": n}
            for (first, second), n in sorted(pairs.items(), key=lambda kv: -kv[1])[:10]
        ],
        "modifiers": [{"name": name, "calls": n}
                      for name, n in sorted(modifiers.items(), key=lambda kv: -kv[1])],
    }


LINE_SCOPED = re.compile(r"\b(sed -n|nl -ba|grep -n|awk\s+['\"]?NR|head -n|tail -n)\b")
IDENTIFIER = re.compile(r"^[A-Za-z_][\w.:/-]{1,80}$")

MOTIVE_PROMPTS = {
    "spot-check": "does this file have value at line …?",
    "sweep": "did I miss something in this likely file over here?",
    "batch-edit": "I need to add six things to this file in the next five min",
    "other": "everything else the ledger cannot name",
}


def edit_bursts(events: list[dict[str, Any]], size: int = 6, minutes: int = 5
                ) -> tuple[dict[tuple[str, str], list[tuple[int, int]]], dict[str, Any]]:
    """Maximal runs of edits to one file with gaps under the window."""
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for event in events:
        path = event["input"].get("path")
        if event["name"] in ("edit", "write", "patch") and path:
            groups[(event["session"], str(path))].append(event["ms"])
    bursts: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
    sizes: list[int] = []
    example = ""
    for key, times in groups.items():
        times.sort()
        run = [times[0]]
        for ms in times[1:]:
            if ms - run[-1] <= minutes * 60_000:
                run.append(ms)
            else:
                if len(run) >= size:
                    bursts[key].append((run[0], run[-1]))
                    sizes.append(len(run))
                    if len(run) == max(sizes):
                        example = f"{key[1]} ×{len(run)}"
                run = [ms]
        if len(run) >= size:
            bursts[key].append((run[0], run[-1]))
            sizes.append(len(run))
            if len(run) == max(sizes):
                example = f"{key[1]} ×{len(run)}"
    return bursts, {"bursts": len(sizes), "calls": sum(sizes),
                    "longest": max(sizes) if sizes else 0, "example": example}


def motive_of(event: dict[str, Any],
              bursts: dict[tuple[str, str], list[tuple[int, int]]]) -> tuple[str, str]:
    """The question the caller was answering, inferred from the call arguments."""
    name, inp = event["name"], event["input"]
    path = str(inp.get("path") or "")
    ranges = bursts.get((event["session"], path), [])
    if name in ("edit", "write", "patch") and any(a <= event["ms"] <= b for a, b in ranges):
        return "batch-edit", f"{path} (burst)"
    if name == "read":
        if inp.get("offset") or inp.get("limit"):
            return "spot-check", f"{path}:{inp.get('offset') or 0} (+{inp.get('limit') or '?'})"
        return "sweep", path
    if name == "grep":
        pattern = str(inp.get("pattern") or "")
        if inp.get("literal") or IDENTIFIER.fullmatch(pattern):
            return "spot-check", pattern
        return "sweep", pattern
    if name == "glob":
        return "sweep", str(inp.get("pattern") or "")
    if name == "shell":
        cmd = str(inp.get("command") or "")
        head = cmd.strip().split(maxsplit=1)[0] if cmd.strip() else ""
        if LINE_SCOPED.search(cmd):
            return "spot-check", cmd
        if head in ("find", "ls"):
            return "sweep", cmd
        return "other", cmd
    if event.get("nested"):
        args = event.get("args") or ""
        low = args.lower()
        if "read_chunk" in low:
            return "spot-check", f"{name} (read_chunk)"
        action = re.search(r"action:\s*[\"'](\w+)", low)
        query = re.search(r"query:\s*[\"']([^\"']+)", args)
        if action and action.group(1) == "regex" and query and IDENTIFIER.fullmatch(query.group(1)):
            return "spot-check", f"{name}: {query.group(1)}"
        command = re.search(r"command:\s*[\"']([^\"']+)", args)
        if LINE_SCOPED.search(command.group(1) if command else ""):
            return "spot-check", command.group(1) if command else name
        if any(word in low for word in ("search", "find", "ls -a", "read_files", "outline")):
            return "sweep", f"{name}: {(query.group(1) if query else '')[:60]}"
    return "other", name


def motives_report(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Break the verbs into the three questions a caller was actually asking."""
    bursts, burst_stats = edit_bursts(events)
    counts: dict[str, int] = defaultdict(int)
    example: dict[str, str] = {}
    cross: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for event in events:
        motive, detail = motive_of(event, bursts)
        counts[motive] += 1
        example.setdefault(motive, " ".join(detail.split())[:100])
        cross[classify(event)[0]][motive] += 1
    total = max(1, len(events))
    keys = ["spot-check", "sweep", "batch-edit", "other"]
    return {
        "calls": len(events),
        "window": {"edits": 6, "minutes": 5},
        "motives": [
            {"key": key, "prompt": MOTIVE_PROMPTS[key], "calls": counts[key],
             "share": round(counts[key] / total, 4), "example": example.get(key, "")}
            for key in keys
        ],
        "batches": burst_stats,
        "byVerb": [
            {"verb": verb, **{key: table[key] for key in keys},
             "calls": sum(table.values())}
            for verb, table in sorted(cross.items(), key=lambda kv: -sum(kv[1].values()))[:8]
        ],
    }


def error_target(event: dict[str, Any]) -> str | None:
    """The file an error was about, from its input or its message."""
    if event["input"].get("path"):
        return str(event["input"]["path"])
    msg = str((event.get("error") or {}).get("message") or "")
    match = re.search(r"(/Users/[^\s\"']+|/private/var/folders/\S+)", msg)
    if match:
        return match.group(1)
    match = re.search(r"\b([\w./-]+\.(?:go|md|py|ts|tsx|json|yaml|yml|sh))\b", msg)
    return match.group(1) if match else None


def precision_report(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Error rate, median edit price and error→repair chains, by month."""
    months: dict[str, dict[str, int]] = defaultdict(
        lambda: {"calls": 0, "errors": 0, "edits": 0, "edit_errors": 0,
                 "reads": 0, "precise_reads": 0, "greps": 0, "precise_greps": 0})
    edit_cost: dict[str, list[float]] = defaultdict(list)
    ordered = sorted(events, key=lambda e: (e["session"], e["ms"]))
    edits: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in ordered:
        if event["name"] in ("edit", "write", "patch") and event["input"].get("path"):
            edits[event["session"]].append(event)

    repaired, repair_examples = 0, []
    for event in ordered:
        month = time.strftime("%Y-%m", time.gmtime(event["ms"] / 1000))
        row = months[month]
        row["calls"] += 1
        failed = event.get("status") == "error"
        row["errors"] += failed
        name, inp = event["name"], event["input"]
        if name in ("edit", "write", "patch"):
            row["edits"] += 1
            row["edit_errors"] += failed
            edit_cost[month].append(float(event.get("cost") or 0))
        if name == "read":
            row["reads"] += 1
            row["precise_reads"] += bool(inp.get("offset") or inp.get("limit"))
        if name == "grep":
            row["greps"] += 1
            row["precise_greps"] += bool(inp.get("literal") or
                                         IDENTIFIER.fullmatch(str(inp.get("pattern") or "")))
        if failed and name in ("edit", "write", "patch"):
            target = error_target(event)
            fix = next((e for e in edits[event["session"]]
                        if e["ms"] >= event["ms"] and e["ms"] - event["ms"] <= 600_000
                        and target and str(e["input"].get("path")) == target), None)
            if fix:
                repaired += 1
                if len(repair_examples) < 3:
                    repair_examples.append({"file": redact(str(target)),
                                            "seconds": round((fix["ms"] - event["ms"]) / 1000, 1)})

    questions = [e for e in ordered if e["name"] == "question"]
    q_errors = [e for e in questions if e.get("status") == "error"]
    quoted = lambda e: r'\"' in json.dumps(e["input"])
    malformed = []
    for event in questions:
        if (event.get("error") or {}).get("type") != "tool.input-json":
            continue
        retry = next((e for e in questions
                      if e["session"] == event["session"] and e["ms"] >= event["ms"]
                      and e["ms"] - event["ms"] <= 60_000 and e is not event), None)
        malformed.append({
            "retrySeconds": round((retry["ms"] - event["ms"]) / 1000, 1) if retry else None,
            "retryQuoted": quoted(retry) if retry else None,
        })
    question_stats = {
        "calls": len(questions), "errors": len(q_errors),
        "types": dict(sorted(Counter(
            str((e.get("error") or {}).get("type") or "unknown") for e in q_errors).items())),
        "quotedCalls": sum(quoted(e) for e in questions),
        "quotedErrors": sum(quoted(e) for e in q_errors),
        "malformedJson": malformed,
    }

    rows = []
    for month in sorted(months):
        row = months[month]
        rows.append({
            "month": month,
            "calls": row["calls"], "errors": row["errors"],
            "errorRate": round(row["errors"] / max(1, row["calls"]), 5),
            "edits": row["edits"], "editErrors": row["edit_errors"],
            "editErrorRate": round(row["edit_errors"] / max(1, row["edits"]), 5),
            "medianEditCostUsd": (round(statistics.median(edit_cost[month]), 6)
                                  if edit_cost[month] else None),
            "readPrecision": round(row["precise_reads"] / max(1, row["reads"]), 4),
            "grepPrecision": round(row["precise_greps"] / max(1, row["greps"]), 4),
        })
    return {"months": rows,
            "repairs": {"errors": sum(r["editErrors"] for r in rows), "repaired": repaired,
                        "rate": round(repaired / max(1, sum(r["editErrors"] for r in rows)), 4),
                        "examples": repair_examples},
            "questions": question_stats}


def task_signature(event: dict[str, Any]) -> tuple[str, ...]:
    """A repeatable task proxy: the tool and the thing it acted on."""
    name, inp = event["name"], event["input"]
    if name in ("read", "write", "edit", "patch"):
        return (name, redact(str(inp.get("path") or "")))
    if name == "grep":
        return (name, str(inp.get("pattern") or "")[:60],
                redact(str(inp.get("path") or ""))[:60])
    if name == "glob":
        return (name, str(inp.get("pattern") or "")[:60])
    if name == "shell":
        cmd = redact(str(inp.get("command") or ""))
        return (name, cmd.split(maxsplit=1)[0] if cmd else "", cmd[:100])
    return (name, redact(str(inp.get("path") or inp.get("query") or ""))[:60])


def learning_report(events: list[dict[str, Any]], log: Path, db: Path,
                    since_ms: int | None, bucket: int) -> dict[str, Any]:
    """Does the same task get cheaper? Two proxies, one of them deliberately negative."""
    sigs: dict[tuple[str, ...], list[tuple[int, float]]] = defaultdict(list)
    for event in events:
        if not event.get("nested"):
            sigs[task_signature(event)].append((event["ms"], float(event.get("cost") or 0)))
    ratios: list[tuple[float, tuple[str, ...], int, float, float]] = []
    for signature, rows in sigs.items():
        if len(rows) < 10 or rows[-1][0] - rows[0][0] < 7 * 86_400_000:
            continue
        rows.sort()
        third = len(rows) // 3
        if not third:
            continue
        early = statistics.mean(cost for _, cost in rows[:third])
        late = statistics.mean(cost for _, cost in rows[-third:])
        if early > 0:
            ratios.append((late / early, signature, len(rows), early, late))
    ratios.sort()
    signatures = {
        "eligible": len(ratios),
        "dropping": sum(1 for ratio, *_ in ratios if ratio < 1),
        "rising": sum(1 for ratio, *_ in ratios if ratio > 1),
        "medianLateOverEarly": (round(statistics.median(r for r, *_ in ratios), 4)
                                if ratios else None),
        "cheaper": [{"signature": " | ".join(sig), "ratio": round(r, 3), "calls": n}
                    for r, sig, n, _, _ in ratios[:3]],
        "dearer": [{"signature": " | ".join(sig), "ratio": round(r, 3), "calls": n}
                   for r, sig, n, _, _ in ratios[-3:]],
    }

    rots = rotation.read_rotations(log, since_ms)
    msgs = rotation.read_messages(db, since_ms)
    by_iso: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rot in rots:
        by_iso[rot["isotope"] or "(unnamed)"].append(rot)
    rotations: list[dict[str, Any]] = []
    for iso, items in by_iso.items():
        if len(items) < 6:
            continue
        items.sort(key=lambda r: r["ms"])
        mid = len(items) // 2
        early = rotation.economics(items[:mid], msgs, bucket)
        late = rotation.economics(items[mid:], msgs, bucket)
        er = next((r for r in early["isotopes"] if r["isotope"] == iso), None)
        lr = next((r for r in late["isotopes"] if r["isotope"] == iso), None)
        if not er or not lr or er["cost_per_rotation"] is None or lr["cost_per_rotation"] is None:
            continue
        ec, lc = er["cost_per_rotation"], lr["cost_per_rotation"]
        rotations.append({
            "isotope": iso, "earlyRotations": mid, "lateRotations": len(items) - mid,
            "earlyCostUsd": ec, "lateCostUsd": lc,
            "ratio": round(lc / ec, 4) if ec else None,
            "pennyUsdEarly": early["penny_price_usd"],
            "pennyUsdLate": late["penny_price_usd"],
        })
    rotations.sort(key=lambda row: (row["ratio"] is None, row["ratio"] or 0))
    return {"signatures": signatures, "rotations": rotations}


def redact(text: str) -> str:
    """The pitch is public: replace local home/tmp paths before baking them in."""
    text = re.sub(r"/Users/[^/\s]+", "~", text or "")
    text = re.sub(r"/private/var/folders/\S+", "<tmp>", text)
    return text


def pitch_report(report: dict[str, Any], calls: dict[str, list]) -> dict[str, Any]:
    """Shape the ledger for the hweat-penny pitch page (src/data/usage.json)."""
    cre = report["creation"]
    days: dict[str, int] = defaultdict(int)
    for row in cre["events"]:
        if row["source"] == "brine":
            days[row["at"][:10]] += 1
    bulk_day, bulk_n = max(days.items(), key=lambda kv: kv[1]) if days else (None, 0)
    gap = report["gap"]
    synapse = calls.get("synapse.synapse_search_codebase") or []
    return {
        "measuredAt": time.strftime("%Y-%m-%d", time.gmtime()),
        "source": "scripts/lab/usage.py — opencode.db, brine store, mirror JSONL",
        "unit": "a penny is one rotation; a creation is not a rotation",
        "creation": {
            "spec": report["spec_creations"], "intent": report["intent_creations"],
            "bulkDay": bulk_day, "bulkCount": bulk_n,
            "totalSpendUsd": report["spend_usd"],
            "messages": report["messages"],
            "pricedSpendUsd": cre["priced_spend_usd"],
            "pricedShare": round(cre["priced_spend_usd"] / max(report["spend_usd"], 1e-9), 4),
        },
        "adoption": {
            "exposed": gap["total"], "used": gap["used"], "unused": gap["total"] - gap["used"],
            "adhdUsed": len(gap["families"]["adhd"]["used"]),
            "adhdTotal": len(gap["families"]["adhd"]["used"]) + len(gap["families"]["adhd"]["unused"]),
            "synapseLast": (time.strftime("%Y-%m-%d", time.gmtime(max(synapse) / 1000))
                            if synapse else None),
            "catalog": "4/22 adhd and 2/19 open-knowledge tools advertised in Code Mode",
        },
        "patterns": {
            **report["patterns"],
            "verbs": [{**row, "example": redact(row["example"])}
                      for row in report["patterns"]["verbs"]],
        },
        "motives": {
            **report["motives"],
            "motives": [{**row, "example": redact(row["example"])}
                        for row in report["motives"]["motives"]],
            "batches": {**report["motives"]["batches"],
                        "example": redact(report["motives"]["batches"]["example"])},
        },
        "precision": report["precision"],
        "proxy": report["proxy"],
        "learning": {
            **report["learning"],
            "signatures": {
                **report["learning"]["signatures"],
                "cheaper": [{**row, "signature": redact(row["signature"])}
                            for row in report["learning"]["signatures"]["cheaper"]],
                "dearer": [{**row, "signature": redact(row["signature"])}
                           for row in report["learning"]["signatures"]["dearer"]],
            },
        },
        "rotation": {
            "rotations": report["rotation"]["rotations"],
            "pennyPriceUsd": report["rotation"]["penny_price_usd"],
            "pricedSpendUsd": report["rotation"]["priced_spend_usd"],
            "ledger": report["rotation"]["ledger"],
            "isotopes": [
                {"isotope": row["isotope"], "rotations": row["rotations"],
                 "pennies": row["price_in_pennies"], "class": row["class"]}
                for row in report["rotation"]["isotopes"][:4]
            ],
        },
        "note": ("Tool calls are reconstructed from opencode.db, including Code Mode-nested "
                 "MCP calls. Spend is joined by time bucket: a ratio, not an invoice."),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("section", nargs="?",
                        choices=["all", "creation", "tools", "gap", "proxy", "patterns",
                                 "motives", "learning", "precision"],
                        default="all")
    parser.add_argument("--brine", type=Path, default=DEFAULT_BRINE)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--db", type=Path, default=cost.DEFAULT_DB)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--since", type=float, help="days back from now")
    parser.add_argument("--bucket", type=int, default=DEFAULT_BUCKET)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--pitch", action="store_true",
                        help="emit the hweat-penny src/data/usage.json payload")
    args = parser.parse_args(argv)

    since_ms = int((time.time() - args.since * 86_400) * 1000) if args.since else None
    spec_creations = read_spec_creations(args.brine, since_ms)
    intent_creations = read_intent_creations(args.log, since_ms)
    messages, calls, events = read_calls(args.db, since_ms)
    creations = spec_creations + intent_creations
    report: dict[str, Any] = {
        "spec_creations": len(spec_creations),
        "intent_creations": len(intent_creations),
        "messages": len(messages),
        "spend_usd": round(sum(m["cost"] for m in messages), 6),
    }
    if args.pitch or args.section in ("all", "creation"):
        report["creation"] = creation_economics(messages, calls, creations, args.bucket)
    if args.pitch or args.section in ("all", "tools"):
        report["tools"] = [
            {"tool": name, "calls": len(times),
             "first": time.strftime("%Y-%m-%d", time.gmtime(min(times) / 1000)),
             "last": time.strftime("%Y-%m-%d", time.gmtime(max(times) / 1000))}
            for name, times in sorted(calls.items(), key=lambda kv: -len(kv[1]))
        ]
    if args.pitch or args.section in ("all", "gap"):
        report["gap"] = gap_report(args.inventory, calls, events)
    if args.pitch or args.section in ("all", "proxy"):
        report["proxy"] = proxy_report(events)
    if args.pitch or args.section in ("all", "patterns"):
        report["patterns"] = patterns_report(events)
    if args.pitch or args.section in ("all", "motives"):
        report["motives"] = motives_report(events)
    if args.pitch or args.section in ("all", "learning"):
        report["learning"] = learning_report(events, args.log, args.db, since_ms, args.bucket)
    if args.pitch or args.section in ("all", "precision"):
        report["precision"] = precision_report(events)
    if args.pitch:
        # The site's command is `--since 60`; price a penny over that same window.
        rot_since = since_ms if since_ms is not None else time.time() * 1000 - 60 * 86_400_000
        report["rotation"] = rotation.economics(
            rotation.read_rotations(args.log, rot_since),
            rotation.read_messages(args.db, rot_since),
            args.bucket,
        )

    if args.pitch:
        print(json.dumps(pitch_report(report, calls), indent=2))
        return 0

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"usage ledger  ({report['spec_creations']} spec + "
          f"{report['intent_creations']} intent creations, "
          f"${report['spend_usd']:,.2f} over {report['messages']:,} messages)")
    if "creation" in report:
        cre = report["creation"]
        print(f"\ncreation  ({cre['bucket_s']}s buckets, "
              f"${cre['priced_spend_usd']:,.4f} landed on a creation)")
        by_day: dict[str, dict[str, float]] = {}
        for row in cre["events"]:
            day = by_day.setdefault(row["at"][:10], {"n": 0, "cost": 0.0})
            day["n"] += 1
            day["cost"] += row["cost_usd"]
        for day, stats in sorted(by_day.items()):
            print(f"  {day}  {int(stats['n']):3d} creation(s)  ${stats['cost']:.6f}")
        print(f"  {'isotope':24} {'kind':7} {'created':10} {'$':>10}  top tools")
        for row in sorted(cre["events"], key=lambda r: -r["cost_usd"])[:args.top]:
            print(f"  {row['isotope'][:24]:24} {row['source']:7} {row['at'][:10]:10} "
                  f"{row['cost_usd']:10.6f}  {', '.join(row['top_tools'][:3])}")
        if len(cre["events"]) > args.top:
            print(f"  … {len(cre['events']) - args.top} more (--json for all)")
    if "tools" in report:
        print(f"\ntools  ({len(report['tools'])} distinct names, nested MCP calls included)")
        print(f"  {'tool':48} {'calls':>7}  first       last")
        for row in report["tools"][:args.top]:
            print(f"  {row['tool'][:48]:48} {row['calls']:7d}  "
                  f"{row['first']:10}  {row['last']}")
    if "gap" in report:
        gap = report["gap"]
        print(f"\ngap  ({gap['used']}/{gap['total']} exposed MCP tools ever called, "
              f"inventory {gap['captured']})")
        for fam, row in sorted(gap["families"].items()):
            print(f"  {fam:22} {len(row['used']):2}/{len(row['used']) + len(row['unused']):2} used"
                  f"  unused: {', '.join(row['unused']) or '-'}")
        if gap["extra_seen"]:
            print(f"  also seen, not in inventory: {', '.join(gap['extra_seen'])}")
    if "proxy" in report:
        proxy = report["proxy"]
        print(f"\nproxy  ({proxy['wrappers']} ADHD wrappers, "
              f"{proxy['proxiedCalls']} calls unwrapped, "
              f"{proxy['first'] or '—'} .. {proxy['last'] or '—'})")
        print(f"  wrappers: {proxy['wrapperTools'] or '-'}")
        print(f"  methods: {proxy['methods'] or '-'}")
        for row in proxy["targets"]:
            print(f"    {row['tool'][:48]:48} {row['calls']:5d}")
        for row in proxy["peerAliases"]:
            print(f"    peer alias {row['name']} -> {row['aliasOf']}  ({row['calls']})")
    if "patterns" in report:
        pat = report["patterns"]
        print(f"\npatterns  ({pat['calls']:,} calls classified)")
        print(f"  {'verb':22} {'calls':>7} {'share':>7}  example")
        for row in pat["verbs"][:args.top]:
            print(f"  {row['verb'][:22]:22} {row['calls']:7d} "
                  f"{row['share'] * 100:6.1f}%  {row['example'][:54]}")
        print("  common pairs")
        for row in pat["sequences"][:5]:
            print(f"    {row['pair']:42} {row['count']:6d}")
        print("  context: " + ", ".join(
            f"{m['name']} {m['calls']:,}" for m in pat["modifiers"]))
    if "motives" in report:
        mot = report["motives"]
        print(f"\nmotives  ({mot['calls']:,} calls, edit bursts ≥{mot['window']['edits']} "
              f"in {mot['window']['minutes']} min)")
        print(f"  {'motive':12} {'prompt':56} {'calls':>7} {'share':>7}")
        for row in mot["motives"]:
            print(f"  {row['key']:12} {row['prompt'][:56]:56} "
                  f"{row['calls']:7d} {row['share'] * 100:6.1f}%")
        bat = mot["batches"]
        print(f"  batches: {bat['bursts']:,} bursts, {bat['calls']:,} calls, "
              f"longest {bat['longest']}")
        print("  by verb")
        print(f"    {'verb':22} {'spot':>7} {'sweep':>7} {'batch':>7} {'other':>7}")
        for row in mot["byVerb"]:
            print(f"    {row['verb'][:22]:22} {row['spot-check']:7d} {row['sweep']:7d} "
                  f"{row['batch-edit']:7d} {row['other']:7d}")
    if "learning" in report:
        learn = report["learning"]
        sig = learn["signatures"]
        print(f"\nlearning  (repeated tool signatures: {sig['eligible']} eligible; "
              f"median late/early {sig['medianLateOverEarly']})")
        print(f"  cheaper {sig['dropping']:3d}   dearer {sig['rising']:3d}"
              "  — token dollars do not show a general drop")
        print("  per verified answer, first half -> second half")
        for row in learn["rotations"]:
            ratio = "—" if row["ratio"] is None else f"{row['ratio']:.3f}×"
            print(f"    {row['isotope']:18} {row['earlyRotations']:3d} rot "
                  f"${row['earlyCostUsd']:.6f} -> {row['lateRotations']:3d} rot "
                  f"${row['lateCostUsd']:.6f}   {ratio}")
    if "precision" in report:
        prec = report["precision"]
        print("\nprecision  (errors, frozen median price, repairs)")
        print(f"  {'month':8} {'errors':>12} {'edit errors':>14} {'median $/edit':>14} "
              f"{'readPrec':>10} {'grepPrec':>10}")
        for row in prec["months"]:
            print(f"  {row['month']:8} {row['errors']:5d}/{row['calls']:<6d} "
                  f"{row['editErrors']:5d}/{row['edits']:<7d} "
                  f"${str(row['medianEditCostUsd']):>13} "
                  f"{row['readPrecision']:10.2f} {row['grepPrecision']:10.2f}")
        rep = prec["repairs"]
        print(f"  repairs: {rep['repaired']}/{rep['errors']} edit errors "
              f"({rep['rate'] * 100:.1f}%) led to a same-file edit inside 10 min")
        q = prec["questions"]
        print(f"  questions: {q['errors']}/{q['calls']} failed {q['types']}")
        plain_calls = q["calls"] - q["quotedCalls"]
        plain_errors = q["errors"] - q["quotedErrors"]
        print(f"  quotes: {q['quotedErrors']}/{q['quotedCalls']} quoted vs "
              f"{plain_errors}/{plain_calls} plain — quotation is not the dominant failure")
        for bad in q["malformedJson"]:
            print(f"  malformed JSON: re-asked after {bad['retrySeconds']}s "
                  f"(retry quoted: {bad['retryQuoted']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
