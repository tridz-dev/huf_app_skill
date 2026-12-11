#!/usr/bin/env bash
# Self-test for install.sh name validation. Each case runs install.sh in a
# throwaway HOME, so nothing under the real home directory is touched.
#
# Run from the repository root:
#   bash scripts/test_install.sh
# Set INSTALL_SH to test another copy of install.sh (used to prove the check
# fails when the validation is removed).
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_SH="${INSTALL_SH:-$REPO/install.sh}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

fails=0
pass() { echo "ok:   $1"; }
fail() { echo "FAIL: $1" >&2; fails=$((fails + 1)); }

# run_case <label> <skill-name> <expect: good|bad>
run_case() {
  local label="$1" name="$2" expect="$3"
  local src="$WORK/src-$RANDOM" home="$WORK/home-$RANDOM"
  mkdir -p "$src" "$home/.claude/skills" "$home/.codex/skills" "$home/.agents/skills" \
    "$home/.cursor/skills" "$home/.kimi-code/skills"
  cp "$INSTALL_SH" "$src/install.sh"
  printf -- '---\nname: %s\ndescription: test\n---\n\n# Test\n' "$name" > "$src/SKILL.md"
  local out rc
  out="$(HOME="$home" bash "$src/install.sh" 2>&1)"; rc=$?
  local links
  links="$(find "$home" -mindepth 1 -type l | wc -l | tr -d ' ')"
  local outside
  outside="$(find "$home" -mindepth 1 ! -path "$home/.claude*" ! -path "$home/.codex*" \
    ! -path "$home/.agents*" ! -path "$home/.cursor*" ! -path "$home/.kimi-code*" | wc -l | tr -d ' ')"

  if [ "$expect" = good ]; then
    if [ "$rc" -eq 0 ] && [ -L "$home/.claude/skills/$name" ] && \
       [ "$(readlink "$home/.claude/skills/$name")" = "$src" ]; then
      pass "$label: '$name' linked under every present agent root"
    else
      fail "$label: expected link for '$name' (rc=$rc): $out"
    fi
  else
    if [ "$rc" -ne 0 ] && [ "$links" -eq 0 ] && [ "$outside" -eq 0 ] && \
       echo "$out" | grep -q "not a valid skill name"; then
      pass "$label: rejected '$name' with no filesystem change"
    else
      fail "$label: '$name' should be rejected (rc=$rc, links=$links, other=$outside): $out"
    fi
  fi
}

run_case "good name" "huf-app-builder" good
run_case "good single word" "builder" good
run_case "good digits" "app2-skill" good
run_case "hostile traversal" "../x" bad
run_case "hostile nested" "a/../../b" bad
run_case "hostile dot" "." bad
run_case "hostile uppercase" "Huf-App" bad
run_case "hostile space" "my skill" bad
run_case "hostile double hyphen" "a--b" bad
run_case "hostile leading hyphen" "-a" bad
run_case "hostile trailing hyphen" "a-" bad
run_case "hostile too long" "$(printf 'a%.0s' $(seq 1 65))" bad

if [ "$fails" -gt 0 ]; then
  echo "$fails install name check(s) failed" >&2
  exit 1
fi
echo "all install name checks passed"
