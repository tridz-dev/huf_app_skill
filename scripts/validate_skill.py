#!/usr/bin/env python3
"""Read-only check of this skill's SKILL.md frontmatter and file citations.

Stdlib only (no PyYAML). Checks:
  - frontmatter name: lowercase-hyphen, at most 64 characters
  - frontmatter description: 1 to 1024 characters
  - only allowed top-level frontmatter keys
  - metadata values are strings
  - SKILL.md is under 500 lines
  - every cited references/ or templates/ path exists

Usage:
  python3 scripts/validate_skill.py [SKILL_ROOT]

SKILL_ROOT defaults to the repository root (the parent of scripts/).
Exit status: 0 when every check passes, 1 when any check fails, 2 on usage error.
"""

import re
import sys
from pathlib import Path

ALLOWED_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
    "disable-model-invocation",
}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TOP_KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):(.*)$")
META_KEY_RE = re.compile(r"^  ([A-Za-z0-9_-]+):(.*)$")
# Cited paths: references/... or templates/..., not preceded by a path character.
CITE_RE = re.compile(r"(?<![A-Za-z0-9_./-])((?:references|templates)/[A-Za-z0-9_./-]+)")
# Files whose citations are checked, relative to the skill root.
CITING_FILES = ["SKILL.md", "README.md", "AGENTS.md"]


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def looks_non_string(raw: str) -> bool:
    """True for an unquoted value that YAML would read as a non-string."""
    value = raw.strip()
    if value == "" or value[0] in "[{&*!|>":
        return True
    if value[0] in "\"'":
        return False
    return bool(re.fullmatch(r"-?\d+(\.\d+)?|true|false|null|~", value, re.IGNORECASE))


def parse_frontmatter(text: str, errors: list) -> dict:
    """Return {'keys': {top_key: value}, 'metadata': {k: raw}, 'description_text': str}."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        errors.append("SKILL.md must start with a '---' frontmatter line")
        return {}
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        errors.append("SKILL.md frontmatter is not closed with '---'")
        return {}

    front = lines[1:end]
    keys = {}
    metadata = {}
    current = None
    for line in front:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            match = TOP_KEY_RE.match(line)
            if not match:
                errors.append(f"unparseable frontmatter line: {line!r}")
                current = None
                continue
            current = match.group(1)
            value = match.group(2)
            keys[current] = value
            if current not in ALLOWED_KEYS:
                errors.append(f"frontmatter key '{current}' is not allowed")
            continue
        # Indented line: a continuation of the current top-level key.
        if current == "metadata":
            child = META_KEY_RE.match(line)
            if not child:
                errors.append(f"unparseable metadata line: {line!r}")
                continue
            if looks_non_string(child.group(2)):
                errors.append(f"metadata value for '{child.group(1)}' must be a string")
            else:
                metadata[child.group(1)] = unquote(child.group(2))
        elif current is not None:
            keys[current] = (keys.get(current, "") + " " + line.strip()).strip()

    return {"keys": keys, "metadata": metadata}


def check_name(keys: dict, errors: list) -> None:
    if "name" not in keys:
        errors.append("frontmatter 'name' is missing")
        return
    name = unquote(keys["name"])
    if len(name) > 64:
        errors.append(f"name '{name}' is {len(name)} characters; the limit is 64")
    if not NAME_RE.match(name):
        errors.append(f"name '{name}' must match ^[a-z0-9]+(-[a-z0-9]+)*$")


def check_description(keys: dict, errors: list) -> None:
    if "description" not in keys:
        errors.append("frontmatter 'description' is missing")
        return
    description = unquote(keys["description"])
    if not 1 <= len(description) <= 1024:
        errors.append(f"description is {len(description)} characters; it must be 1 to 1024")


def is_citation(text: str, match: re.Match) -> bool:
    """A file citation is a code span, a link target, a directory, or a file with an extension.

    Bare prose words such as "templates/management" are not treated as paths.
    """
    cited = match.group(1).rstrip(".")
    before = text[match.start() - 1] if match.start() > 0 else ""
    return before in "`(" or cited.endswith("/") or bool(re.search(r"\.[A-Za-z0-9]+$", cited))


def check_citations(root: Path, errors: list) -> None:
    files = [root / name for name in CITING_FILES]
    files += sorted((root / "references").glob("*.md"))
    for path in files:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        cited_paths = set()
        for match in CITE_RE.finditer(text):
            if is_citation(text, match):
                cited_paths.add(match.group(1).rstrip("."))
        for cited in sorted(cited_paths):
            if not (root / cited.rstrip("/")).exists():
                errors.append(f"{path.relative_to(root)} cites '{cited}', which does not exist")


def main(argv: list) -> int:
    if len(argv) > 2:
        print("usage: validate_skill.py [SKILL_ROOT]", file=sys.stderr)
        return 2
    root = Path(argv[1]) if len(argv) == 2 else Path(__file__).resolve().parent.parent
    skill_md = root / "SKILL.md"
    if not skill_md.is_file():
        print(f"error: {skill_md} not found", file=sys.stderr)
        return 2

    text = skill_md.read_text(encoding="utf-8")
    errors: list = []
    parsed = parse_frontmatter(text, errors)
    keys = parsed.get("keys", {})
    check_name(keys, errors)
    check_description(keys, errors)

    line_count = len(text.splitlines())
    if line_count >= 500:
        errors.append(f"SKILL.md is {line_count} lines; it must be under 500")

    check_citations(root, errors)

    for error in errors:
        print(f"error: {error}")
    if errors:
        print(f"validate_skill: {len(errors)} problem(s) in {root}")
        return 1
    print(f"validate_skill: ok ({root}, name={unquote(keys['name'])}, {line_count} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
