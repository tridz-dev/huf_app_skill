#!/usr/bin/env bash
# Mirror the huf-app-builder skill bundle from a Huf checkout into this repo.
#
# Usage (from the repository root or anywhere):
#   bash scripts/sync_from_huf.sh <huf-checkout>
#
# <huf-checkout> is a Huf git checkout; the bundle is read from
# <huf-checkout>/skills/huf-app-builder/. Only these paths are copied:
#   SKILL.md, references/, templates/,
#   scripts/validate_agent_seed.py, scripts/validate_flow_examples.py, scripts/check_icons.py
# Everything else in this repo (install.sh, tests, validators, CI) is left alone.
# The Huf HEAD SHA is written to .huf-source. The script is idempotent: running
# it twice on the same Huf commit leaves `git status` unchanged.
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "usage: bash scripts/sync_from_huf.sh <huf-checkout>" >&2
  exit 2
fi

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HUF="$(cd "$1" && pwd)"
SRC="$HUF/skills/huf-app-builder"

if ! git -C "$HUF" rev-parse --verify -q HEAD >/dev/null; then
  echo "error: $HUF is not a git checkout" >&2
  exit 1
fi
if [ ! -f "$SRC/SKILL.md" ]; then
  echo "error: no skill bundle at $SRC/SKILL.md" >&2
  exit 1
fi

# The bundle must be plain files: no symlinks and no hidden entries, because
# Frappe skips hidden files and refuses symlinks when it serves a skill.
bad="$(find "$SRC" \( -type l -o -name '.*' \) -print)"
if [ -n "$bad" ]; then
  echo "error: bundle has symlinks or hidden entries:" >&2
  echo "$bad" >&2
  exit 1
fi

HUF_SHA="$(git -C "$HUF" rev-parse HEAD)"

# Directories: rsync --delete, scoped to the directory itself.
for dir in references templates; do
  mkdir -p "$REPO/$dir"
  rsync -rt --delete "$SRC/$dir/" "$REPO/$dir/"
done

# Single files: plain copies, scoped to the bundle paths only.
mkdir -p "$REPO/scripts"
cp "$SRC/SKILL.md" "$REPO/SKILL.md"
cp "$SRC/scripts/validate_agent_seed.py" "$REPO/scripts/validate_agent_seed.py"
cp "$SRC/scripts/validate_flow_examples.py" "$REPO/scripts/validate_flow_examples.py"
cp "$SRC/scripts/check_icons.py" "$REPO/scripts/check_icons.py"

printf '%s\n' "$HUF_SHA" > "$REPO/.huf-source"

(cd "$REPO" && python3 -B scripts/validate_skill.py .)
echo "synced huf-app-builder from $HUF_SHA"
