---
name: recalculate-hweat-penny
description: "Re-derive the hweat-penny site's baked-in numbers — live mirror state, rotation ledger, token costs, in-memory rotations — by searching the lab for the specific tools, then apply the pending updates and redeploy. Trigger on: recalculate hweat penny, refresh the penny site, update the live count, re-derive the isotope numbers, the penny went stale."
---

# recalculate-hweat-penny

The hweat-penny site (`james-gibson.github.io/hweat-penny`) bakes its numbers in
at build time. They go stale the moment the mirror mints a new rotation. This
skill re-derives them and applies whatever changed since the last build — the
"pending updates".

## Where the readers live

The readers are **not** in this repo's `scripts/` — they are the lab's, and they
live in the kb vault at `~/projects/kb/scripts/lab/` (the vault is not a git
repository at its root). For reproduction, the five the recalc needs are
vendored here at `vendor/lab/` with their hashes in `vendor/lab/README.md`.

- **vendored** — `vendor/lab/`, so a clone works without the vault;
- **live** — `~/projects/kb/scripts/lab/`, the source of truth. Mount it and set
  `LAB_DIR=/lab/kb/scripts/lab` to use it instead.

The evidence is still mounted: `~/Library/Logs/kb-mirror.jsonl` (the ledger),
`~/.local/share/opencode/opencode.db` (spend), and
`~/projects/kb/projects/scripts/brine/` (spec creations). The container
cheatsheet is `#/docker`.

## You will not be told these exist — search for them

A fresh agent has no memory of this lab. These are the things to search for, and
where they live:

| search for | you find | then do |
| --- | --- | --- |
| `lezz.go` | the keeper that owns rotation ids (`~/projects/personal/lezz.go`, `james-gibson/lezz.go`) | read how a gap becomes a finding (lezz.go#72) |
| `mirror.py` | the mirror that records rotations (`scripts/lab/proxy/mirror.py`, `127.0.0.1:8587`) | `curl -s http://127.0.0.1:8587/status` |
| `rotation.py` | the append-only ledger reader (`scripts/lab/rotation.py`) | `python3 vendor/lab/rotation.py --json` |
| `cost.py` | the spend reader over opencode.db (`scripts/lab/cost.py`) | `python3 vendor/lab/cost.py --since 7` |
| `usage.py` | the usage ledger (`scripts/lab/usage.py`) | `python3 vendor/lab/usage.py --pitch … > src/data/usage.json` |
| `prices.py` | the price ledger (`scripts/lab/prices.py`) | `python3 vendor/lab/prices.py list` |
| `penny.py` | the witness loop, broken into rotations (`scripts/lab/penny.py`) | `python3 scripts/lab/penny.py --run-file …` (vault only; not needed for the recalc) |
| `Qdrant` | the content index (`scripts/qdrant/index_kb.py`, `repo: legume`) | note it is an offline reader, not a runtime dependency |
| `ADHD` | the lab's own service (`scripts/adhd/adhd.yaml`, `dev.kb.adhd`) | note the plist |
| `OUTSTANDING.md` | the pending updates | re-derive anything it changes |
| `le.gume` | the seed template this site copied (`~/projects/personal/le.gume`) | copy the stack, change the question |
| `rotation-state.mjs` | each seed's own rotation ledger (`upstream/rotations.jsonl`) | read `{seed}/rotations.json` — the state it publishes |
| `update-cost.json` | the measured per-seed update bill (`src/data/update-cost.json`) | re-measure it; the page and the JSON must agree |
| `install-cost.json` | the measured install-loop before/after (`src/data/install-cost.json`) | re-run the probe; the page and the JSON must agree |

## Recalculate

1. Read each source above; write down the current values.
2. Update the baked constants in `src/pages/Isotope.tsx`: `LIVE` (the mirror
   `/status`), `LEDGER` (rotation ids and gaps), `LAST_PROMPT` / `RATES` /
   `SESSION` (opencode.db), `IN_MEMORY` (your own thought history).
3. Re-measure the update bill in `src/data/update-cost.json`: for each seed run
   `npm run build` (wall clock), then count the guard's `fail('` sites and
   distinct names, the contrast pairs in `src/lib/palette.json`, and the rule
   counts in `scripts/doomlint.mjs` / `scripts/a11y.mjs`. A rotation is one
   verified answer; the bill is rotations, not seconds. Update `measuredAt`.
4. Re-measure the install loop in `src/data/install-cost.json`: create a
   3-member and a 6-member probe stack in a temp copy of skillz, run one
   subagent through the ad-hoc path (read each member, verify, link) and one
   through `skillz stack install`, measure `cost.py --session` and the session's
   first/last message, and benchmark 20 shell runs of each. Use medians over
   3 runs at each size. Do not add these agent rotations to the cycle floor;
   the cycle table is the machine's bill, this is the agent's.
5. Re-bake the pitch data from the usage ledger (it reads opencode.db, brine's
   store and the mirror log; home paths are redacted):
   ```sh
   python3 vendor/lab/usage.py --pitch \
     --brine ~/projects/kb/projects/scripts/brine \
     --log ~/Library/Logs/kb-mirror.jsonl \
     --db ~/.local/share/opencode/opencode.db \
     > src/data/usage.json
   ```
   The rebuild pitch is baked from its own measured windows, the rebuild log and
   the price ledger:
   ```sh
   python3 vendor/lab/rebuild-pitch.py \
     --rebuild-log ~/Library/Logs/kb-rebuild-le-sites.jsonl \
     --prices ~/Library/Logs/kb-prices.jsonl \
     > src/data/rebuild.json
   ```
   That payload is one operation (all twelve `le.*` Pages sites), the first run's
   24.5p, the repeated agent run's 4.0p, and the one-penny scheduler path. The
   price line is `le.sites/rebuild`; do not replace the measured figures with a
   rounded target.
   The usage payload also carries `rotation.py`'s 60-day economics: rotations, the
   price of a penny in dollars, and each isotope in pennies. That is the marker
   between task cost (unit of account) and token cost (unit of payment) — keep
   the rate in its own column; do not post across it. It also carries the two
   learning-curve proxies (dollars per repeated tool signature versus pennies
   per verified answer); they disagree, and the page says so. It also carries
   the precision series — failed-edit rate at a frozen median price, the
   error→repair chains, and the `question` failure breakdown. It also carries
   the ADHD proxy unwrapping, so dynamically minted tool names count as their
   JSON-RPC targets. The `/pitch` page renders creation counts, tool
   adoption, the verbs, the three motives, the learning proxies, the precision
   series, the proxy note and the marker straight from this file — page and
   JSON must agree.
6. Rebuild and verify, then ship — the push is the deploy:
   ```sh
   npm ci
   npm run build
   git add -A && git commit -m "recalc: …" && git push
   ```

## Count rotations in memory

The mirror only counts what goes through it. Your own tool calls this session are
rotations too, and they live in your memory, not in a file. Count them and report
them beside the mirror's number. Unmeasured is not free.

## Voice and stack

Stewie prepends an "h" to every "w" word ("wheat" → "hwheat", "whip" → "hwhip",
"with" → "hwith") and spells "cool" as "kool"; Brian drops it. Both spellings
are rendered and CSS picks one via `html[data-voice]`; the preference is stored.
