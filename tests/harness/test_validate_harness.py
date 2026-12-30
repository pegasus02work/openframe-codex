import tempfile
import unittest
from pathlib import Path

from validate_harness import validate


class HarnessValidationTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name)
        self.skill = self.root / ".agents/skills/example"
        self.skill.mkdir(parents=True)
        self.entry = self.skill / "SKILL.md"
        self.entry.write_text("---\nname: example\ndescription: Inspect examples.\n---\n\n# Example\n",
                              encoding="utf-8")
        self.rules = self.root / "AGENTS.md"
        self.rules.write_text("| Example | `.agents/skills/example` |\n", encoding="utf-8")

    def errors(self):
        return validate(self.root)[2]

    def test_valid_harness(self):
        self.assertEqual([], self.errors())

    def test_instruction_budget_counts_utf8_and_nested_files(self):
        nested = self.root / "module/nested/AGENTS.md"
        nested.parent.mkdir(parents=True)
        sibling = self.root / "module/AGENTS.md"
        sibling.write_bytes(("가" * 1000).encode("utf-8"))
        remaining = 32 * 1024 - self.rules.stat().st_size - sibling.stat().st_size
        text = "가" * (remaining // 3) + "x" * (remaining % 3)
        nested.write_bytes(text.encode("utf-8"))
        self.assertEqual([], self.errors())

        nested.write_bytes((text + "x").encode("utf-8"))
        self.assertEqual(["AGENTS.md: combined instructions use 32769 bytes, "
                          "exceeding the 32768-byte budget"], self.errors())

    def test_instruction_character_limit_checks_nested_files(self):
        nested = self.root / "module/AGENTS.md"
        nested.parent.mkdir()
        at_limit = ("가" * 9999 + "\r\n").encode("utf-8")
        nested.write_bytes(at_limit)
        self.assertEqual([], self.errors())

        nested.write_bytes(at_limit + b"x")
        self.assertEqual(["module/AGENTS.md: uses 10001 characters, "
                          "exceeding the 10000-character limit"], self.errors())

    def test_skill_character_limit_includes_frontmatter(self):
        header = self.entry.read_text(encoding="utf-8")
        at_limit = header + "가" * (7000 - len(header))
        self.entry.write_text(at_limit, encoding="utf-8")
        self.assertEqual([], self.errors())

        self.entry.write_text(at_limit + "x", encoding="utf-8")
        self.assertEqual([".agents/skills/example: SKILL.md uses 7001 characters, "
                          "exceeding the 7000-character limit"], self.errors())

    def test_missing_and_duplicate_routes(self):
        self.rules.write_text("| Other | `.agents/skills/other` |\n" * 2, encoding="utf-8")
        errors = self.errors()
        self.assertTrue(any("missing skill route" in error for error in errors))
        self.assertTrue(any("unknown skill route" in error for error in errors))
        self.assertTrue(any("duplicate skill route" in error for error in errors))

    def test_mismatched_name_and_empty_description(self):
        self.entry.write_text("---\nname: other\ndescription: Inspect.\n---\n", encoding="utf-8")
        self.assertTrue(any("name must match" in error for error in self.errors()))
        self.entry.write_text("---\nname: example\ndescription: \"\"\n---\n", encoding="utf-8")
        self.assertTrue(any("empty description" in error for error in self.errors()))

    def test_missing_link_and_missing_heading(self):
        with self.entry.open("a", encoding="utf-8") as file:
            file.write("\n[Missing](references/missing.md)\n[Heading](#absent)\n")
            file.write("```md\n[Example](not-a-real-file.md)\n```\n")
        errors = self.errors()
        self.assertEqual(2, len(errors))
        self.assertTrue(any("missing local link" in error for error in errors))
        self.assertTrue(any("missing heading" in error for error in errors))

    def test_metadata_prompt_mismatch(self):
        metadata = self.skill / "agents/openai.yaml"
        metadata.parent.mkdir()
        metadata.write_text('interface:\n  default_prompt: "Use $other."\n', encoding="utf-8")
        self.assertTrue(any("default_prompt" in error for error in self.errors()))

    def test_duplicate_and_blank_frontmatter_field(self):
        self.entry.write_text("---\nname: example\nname:\ndescription: Inspect.\n---\n",
                              encoding="utf-8")
        self.assertTrue(any("exactly one" in error for error in self.errors()))
        self.entry.write_text("---\nname:   \ndescription: Inspect.\n---\n", encoding="utf-8")
        self.assertTrue(any("empty name" in error for error in self.errors()))

    def test_link_leaving_repository(self):
        with self.entry.open("a", encoding="utf-8") as file:
            file.write("\n[Outside](../../../../outside.md)\n")
        self.assertTrue(any("escapes repository" in error for error in self.errors()))


if __name__ == "__main__":
    unittest.main()
