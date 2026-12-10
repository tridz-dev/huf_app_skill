#!/usr/bin/env python3
"""Self-test for validate_skill.py. Stdlib only.

Run from the repository root:
  python3 -m unittest scripts/test_validate_skill.py

Cases marked "pyyaml" need PyYAML (they are skipped without it); CI installs it.
Fallback-parser cases run everywhere.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_skill as vs  # noqa: E402

HAVE_YAML = vs.parser_available()
needs_yaml = unittest.skipUnless(HAVE_YAML, "PyYAML not installed")

DESC = "A valid description."


def doc(*front_lines: str) -> str:
    return "---\n" + "\n".join(front_lines) + "\n---\n\n# Body\n"


def run(text: str, use_pyyaml: bool):
    errors: list = []
    vs.check_frontmatter(text, errors, use_pyyaml=use_pyyaml)
    return errors


class Base:
    use_pyyaml = False

    def errors(self, *front_lines):
        return run(doc(*front_lines), self.use_pyyaml)

    def assertRejected(self, needle, *front_lines):
        errs = self.errors(*front_lines)
        self.assertTrue(any(needle in e for e in errs), f"expected {needle!r} in {errs}")

    def test_valid_passes(self):
        self.assertEqual(
            self.errors(
                "name: my-skill",
                f"description: {DESC}",
                "compatibility: Requires a Frappe bench",
                "metadata:",
                "  version: '1'",
                "  owner: huf",
            ),
            [],
        )

    def test_name_with_trailing_comment_is_accepted(self):
        self.assertEqual(self.errors("name: x-y # comment", f"description: {DESC}"), [])

    def test_bad_name_rejected(self):
        self.assertRejected("must match", "name: Bad_Name", f"description: {DESC}")

    def test_name_too_long_rejected(self):
        self.assertRejected("limit is 64", f"name: {'a' * 65}", f"description: {DESC}")

    def test_description_missing_rejected(self):
        self.assertRejected("'description' is missing", "name: x")

    def test_blank_description_rejected(self):
        self.assertRejected("blank", "name: x", 'description: "  "')

    def test_description_too_long_rejected(self):
        self.assertRejected("limit is 1024", "name: x", f"description: {'d' * 1025}")

    def test_unknown_top_level_key_rejected(self):
        self.assertRejected("not allowed", "name: x", f"description: {DESC}", "version: 1")

    def test_metadata_bool_rejected(self):
        self.assertRejected(
            "must be a string", "name: x", f"description: {DESC}", "metadata:", "  reviewed: yes"
        )

    def test_metadata_date_rejected(self):
        self.assertRejected(
            "must be a string", "name: x", f"description: {DESC}", "metadata:", "  date: 2026-12-10"
        )

    def test_metadata_number_rejected(self):
        self.assertRejected(
            "must be a string", "name: x", f"description: {DESC}", "metadata:", "  version: 1"
        )

    def test_metadata_flow_style_number_rejected(self):
        self.assertRejected(
            "must be a string", "name: x", f"description: {DESC}", "metadata: {version: 1}"
        )

    def test_compatibility_mapping_rejected(self):
        self.assertRejected(
            "compatibility must be a string",
            "name: x",
            f"description: {DESC}",
            "compatibility:",
            "  python: '3'",
        )

    def test_compatibility_too_long_rejected(self):
        self.assertRejected(
            "limit is 500", "name: x", f"description: {DESC}", f"compatibility: {'c' * 501}"
        )


class FallbackParserTests(Base, unittest.TestCase):
    use_pyyaml = False


@needs_yaml
class PyYamlParserTests(Base, unittest.TestCase):
    use_pyyaml = True

    def test_invalid_yaml_rejected(self):
        self.assertRejected("not valid YAML", "name: x", "description: [unclosed")

    def test_folded_description_parsed(self):
        self.assertEqual(self.errors("name: x", "description: >", "  folded", "  text"), [])

    def test_unclosed_frontmatter_rejected(self):
        errs = run("---\nname: x\n", True)
        self.assertTrue(any("not closed" in e for e in errs), errs)


class CitationTests(unittest.TestCase):
    def test_missing_citation_is_reported(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "references").mkdir()
            (root / "SKILL.md").write_text(
                doc("name: x", f"description: {DESC}") + "See `references/nope.md`.\n",
                encoding="utf-8",
            )
            errors: list = []
            vs.check_citations(root, errors)
            self.assertEqual(len(errors), 1)
            self.assertIn("references/nope.md", errors[0])


if __name__ == "__main__":
    unittest.main()
