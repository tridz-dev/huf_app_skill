#!/usr/bin/env bash
# Symlinks this skill directory into every AI coding agent's native skills
# root it can find, so Claude Code, Codex CLI, OpenCode, Cursor, and Kimi
# Code all discover it as a real skill (SKILL.md), not a copy-pasted prompt.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# The install name is the frontmatter `name` (huf-app-builder), not the
# checkout directory name, so agents discover the skill under the same name
# the skill itself declares. Only the frontmatter block is read.
NAME="$(awk '
  NR == 1 && $0 == "---" { infm = 1; next }
  infm && $0 == "---" { exit }
  infm && /^name:/ { sub(/^name:[ \t]*/, ""); gsub(/^["'\'']|["'\'']$/, ""); print; exit }
' "$SRC/SKILL.md")"
if [ -z "$NAME" ]; then
  echo "error: no 'name' in the frontmatter of $SRC/SKILL.md" >&2
  exit 1
fi

# NAME becomes a path component (ln -s and rm below), so check it before any
# filesystem change. Same rule as scripts/validate_skill.py: lowercase letters
# and digits in single-hyphen-separated runs, at most 64 characters. This
# rejects slashes, dots, whitespace, and leading, trailing or doubled hyphens.
NAME_RE='^[a-z0-9]+(-[a-z0-9]+)*$'
if [ "${#NAME}" -gt 64 ] || ! [[ "$NAME" =~ $NAME_RE ]]; then
  echo "error: frontmatter name '$NAME' in $SRC/SKILL.md is not a valid skill name" >&2
  echo "       it must be at most 64 characters, lowercase letters, digits and single hyphens" >&2
  echo "       (no slashes, dots, spaces, or leading/trailing/double hyphens). Nothing was linked." >&2
  exit 1
fi

TARGETS=(
  "$HOME/.claude/skills"                 # Claude Code
  "$HOME/.codex/skills"                  # Codex CLI (default CODEX_HOME)
  "$HOME/.agents/skills"                 # Codex CLI external root; also scanned by OpenCode
  "$HOME/.cursor/skills"                 # Cursor
  "$HOME/.kimi-code/skills"              # Kimi Code
)

# Earlier versions linked this repo as <root>/huf_app_skill. Replace that
# link with the current name, but only when it is a symlink to this repo.
# A real directory or file under the old name is never touched.
LEGACY_NAME="huf_app_skill"
SRC_REAL="$(cd "$SRC" && pwd -P)"

for root in "${TARGETS[@]}"; do
  legacy="$root/$LEGACY_NAME"
  if [ -L "$legacy" ]; then
    legacy_real="$(cd "$legacy" 2>/dev/null && pwd -P || true)"
    if [ "$(readlink "$legacy")" = "$SRC" ] || [ "$legacy_real" = "$SRC_REAL" ]; then
      rm "$legacy"
      echo "migrated: removed old link $legacy (was $LEGACY_NAME; now $NAME)"
    fi
  fi
done

for root in "${TARGETS[@]}"; do
  target="$root/$NAME"
  parent="$(dirname "$target")"
  if [ ! -d "$parent" ]; then
    echo "skip: $parent doesn't exist (agent not installed?)"
    continue
  fi
  if [ -e "$target" ] || [ -L "$target" ]; then
    if [ -L "$target" ] && [ "$(readlink "$target")" = "$SRC" ]; then
      echo "ok:   $target already linked"
      continue
    fi
    echo "skip: $target already exists and isn't linked to this repo (remove it manually if you want to relink)"
    continue
  fi
  ln -s "$SRC" "$target"
  echo "linked: $target -> $SRC"
done

echo
echo "OpenCode also auto-scans ~/.claude/skills and ~/.agents/skills by default"
echo "(disable with OPENCODE_DISABLE_EXTERNAL_SKILLS=1), so no separate OpenCode"
echo "target is created here."
