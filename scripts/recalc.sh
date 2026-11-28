#!/bin/sh
# Re-derive the baked numbers inside the container.
# Mounts, all read-only except the site:
#   /lab/site      the hweat-penny checkout (writable)
#   /lab/kb        the kb vault (scripts/lab + projects/scripts/brine)
#   /lab/logs      kb-mirror.jsonl, kb-rebuild-le-sites.jsonl, kb-prices.jsonl
#   /lab/opencode  a snapshot of opencode.db
set -eu
SITE=/lab/site
# Vendored by default; set LAB_DIR to run against a live vault.
LAB="${LAB_DIR:-/lab/site/vendor/lab}"
mkdir -p "$SITE/src/data"

# Some lab readers default to Path.home(); point those defaults at the mounts
# so the container needs no host home directory.
mkdir -p /lab/.local/share/opencode /lab/Library/Logs
ln -sf /lab/opencode/opencode.db /lab/.local/share/opencode/opencode.db
for f in kb-mirror.jsonl kb-rebuild-le-sites.jsonl kb-prices.jsonl; do
  ln -sf "/lab/logs/$f" "/lab/Library/Logs/$f"
done

python3 "$LAB/usage.py" --pitch \
  --brine /lab/kb/projects/scripts/brine \
  --log /lab/logs/kb-mirror.jsonl \
  --db /lab/opencode/opencode.db \
  > "$SITE/src/data/usage.json"

python3 "$LAB/rebuild-pitch.py" \
  --rebuild-log /lab/logs/kb-rebuild-le-sites.jsonl \
  --prices /lab/logs/kb-prices.jsonl \
  > "$SITE/src/data/rebuild.json"

python3 "$LAB/rotation.py" --log /lab/logs/kb-mirror.jsonl --json \
  > "$SITE/src/data/ledger.json"

python3 "$LAB/cost.py" --db /lab/opencode/opencode.db --since 60 --json \
  > "$SITE/src/data/cost.json"

echo "recalc: wrote usage.json rebuild.json ledger.json cost.json"
