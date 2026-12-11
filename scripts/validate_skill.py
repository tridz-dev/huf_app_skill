#!/usr/bin/env python3
"""Read-only check of this skill's SKILL.md frontmatter and file citations.

Frontmatter is parsed with PyYAML (`yaml.safe_load`, YAML 1.1, the same parser Huf's
skill importer uses) when it is importable, so values such as `yes`, dates and numbers
are typed exactly as Huf will see them. Without PyYAML a stdlib line parser is used
instead (less exact; CI installs PyYAML). The parser used is printed. Checks:
  - frontmatter name: lowercase-hyphen, at most 64 characters
  - frontmatter description: a string, non-blank after strip, at most 1024 characters
  - compatibility (when present): a string of at most 500 characters
  - only allowed top-level frontmatter keys
  - metadata is a mapping whose keys and values are strings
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


def strip_comment(value: str) -> str:
    """Drop a trailing ' # comment' from an unquoted scalar (YAML comment rule)."""
    value = value.strip()
    if value[:1] in ("\"", "'"):
        return value
    return re.split(r"\s+#", value, maxsplit=1)[0].strip()


_NON_STRING_RE = re.compile(
    r"[-+]?(\d[\d_]*)(\.\d*)?([eE][-+]?\d+)?"  # int / float
    r"|0x[0-9a-fA-F_]+|0o?[0-7_]+"  # hex / octal
    r"|\d{4}-\d\d?-\d\d?([Tt ].*)?"  # date / timestamp
    r"|[-+]?\.(inf|nan)"  # YAML 1.1 floats
    r"|yes|no|on|off|true|false|null|~",  # YAML 1.1 bool / null
    re.IGNORECASE,
)


def looks_non_string(raw: str) -> bool:
    """True for an unquoted value that YAML 1.1 would read as a non-string."""
    value = strip_comment(raw)
    if value == "" or value[0] in "[{&*!|>":
        return True
    if value[0] in "\"'":
        return False
    return bool(_NON_STRING_RE.fullmatch(value))


def split_frontmatter(text: str, errors: list):
    """Return the frontmatter lines (between the two '---' lines), or None."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        errors.append("SKILL.md must start with a '---' frontmatter line")
        return None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return lines[1:idx]
    errors.append("SKILL.md frontmatter is not closed with '---'")
    return None


def load_with_pyyaml(front: list, errors: list):
    import yaml

    try:
        data = yaml.safe_load("\n".join(front))
    except yaml.YAMLError as exc:
        errors.append(f"frontmatter is not valid YAML: {str(exc).splitlines()[0]}")
        return None
    if not isinstance(data, dict):
        errors.append("frontmatter must be a YAML mapping")
        return None
    return data


def flow_mapping(raw: str) -> dict:
    """Crude parse of a one-line '{a: b, c: d}' mapping for the fallback parser."""
    result = {}
    for item in raw.strip().strip("{}").split(","):
        if ":" in item:
            key, _, value = item.partition(":")
            result[key.strip()] = None if looks_non_string(value) else unquote(value)
    return result


def load_with_fallback(front: list, errors: list):
    """Stdlib line parser. Values that YAML would not read as strings load as None."""
    data = {}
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
            raw = match.group(2)
            if current == "metadata" and raw.strip().startswith("{"):
                data[current] = flow_mapping(raw)
            elif current == "metadata" and not strip_comment(raw):
                data[current] = {}
            else:
                data[current] = unquote(strip_comment(raw))
            continue
        if current == "metadata":
            child = META_KEY_RE.match(line)
            if not child:
                errors.append(f"unparseable metadata line: {line!r}")
                continue
            raw = child.group(2)
            data["metadata"][child.group(1)] = (
                None if looks_non_string(raw) else unquote(strip_comment(raw))
            )
        elif isinstance(data.get(current), dict):
            continue
        elif current is not None and data.get(current) == "" and META_KEY_RE.match(line):
            data[current] = {}  # indented 'key: value' under a scalar key: a mapping
        elif current is not None:
            data[current] = (str(data.get(current, "")) + " " + line.strip()).strip()
    return data


def parser_available() -> bool:
    try:
        import yaml  # noqa: F401
    except ImportError:
        return False
    return True


def check_frontmatter(text: str, errors: list, use_pyyaml=None) -> str:
    """Parse and check SKILL.md frontmatter. Return the parser name used."""
    if use_pyyaml is None:
        use_pyyaml = parser_available()
    parser = "pyyaml" if use_pyyaml else "fallback (stdlib line parser)"
    front = split_frontmatter(text, errors)
    if front is None:
        return parser
    data = load_with_pyyaml(front, errors) if use_pyyaml else load_with_fallback(front, errors)
    if data is not None:
        check_fields(data, errors)
    return parser


def check_fields(data: dict, errors: list) -> None:
    for key in data:
        if key not in ALLOWED_KEYS:
            errors.append(f"frontmatter key '{key}' is not allowed")

    name = data.get("name")
    if "name" not in data:
        errors.append("frontmatter 'name' is missing")
    elif not isinstance(name, str):
        errors.append(f"name must be a string, not {type(name).__name__}")
    else:
        if len(name) > 64:
            errors.append(f"name '{name}' is {len(name)} characters; the limit is 64")
        if not NAME_RE.fullmatch(name):
            errors.append(f"name '{name}' must match ^[a-z0-9]+(-[a-z0-9]+)*$")

    description = data.get("description")
    if "description" not in data:
        errors.append("frontmatter 'description' is missing")
    elif not isinstance(description, str):
        errors.append(f"description must be a string, not {type(description).__name__}")
    elif not description.strip():
        errors.append("description is blank; it must be non-empty after strip")
    elif len(description) > 1024:
        errors.append(f"description is {len(description)} characters; the limit is 1024")

    if "compatibility" in data:
        compat = data["compatibility"]
        if not isinstance(compat, str):
            errors.append(f"compatibility must be a string, not {type(compat).__name__}")
        elif len(compat) > 500:
            errors.append(f"compatibility is {len(compat)} characters; the limit is 500")

    if "metadata" in data:
        metadata = data["metadata"]
        if not isinstance(metadata, dict):
            errors.append(f"metadata must be a mapping, not {type(metadata).__name__}")
        else:
            for key, value in metadata.items():
                if not isinstance(key, str):
                    errors.append(f"metadata key {key!r} must be a string")
                if not isinstance(value, str):
                    errors.append(f"metadata value for '{key}' must be a string")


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
    parser = check_frontmatter(text, errors)
    print(f"validate_skill: frontmatter parser: {parser}")

    line_count = len(text.splitlines())
    if line_count >= 500:
        errors.append(f"SKILL.md is {line_count} lines; it must be under 500")

    check_citations(root, errors)

    for error in errors:
        print(f"error: {error}")
    if errors:
        print(f"validate_skill: {len(errors)} problem(s) in {root}")
        return 1
    print(f"validate_skill: ok ({root}, {line_count} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
