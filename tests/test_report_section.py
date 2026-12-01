"""Tests for the report headings delegate_start.py adds to a brief."""
from __future__ import annotations

import unittest

from tests.helpers import Sandbox, add_script_paths

add_script_paths()
import watch_agents  # noqa: E402


class TestReportSection(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()

    def tearDown(self):
        self.sb.cleanup()

    def add_to(self, brief):
        res = self.sb.run_python(f"import delegate_start; print(delegate_start.add_report_section({str(brief)!r}, 't1'))")
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.strip()

    def test_report_headings_quoted_only_in_a_code_block_are_appended(self):
        brief = self.sb.root / "BRIEF.md"
        quoted = "# Brief\n\n````markdown\n## Questions for the user\n```\n- `## Issues filed`: x\n## Findings\n````\n"
        brief.write_text(quoted)
        self.assertEqual(self.add_to(brief), "True")
        appended = brief.read_text()[len(quoted):]
        for heading in ("## Questions for the user", "## Issues filed", "## Findings"):
            self.assertIn(f"- `{heading}`", appended)

    def test_a_briefs_own_report_section_gets_only_the_missing_headings(self):
        brief = self.sb.root / "BRIEF.md"
        own = ("# Brief\n\n```\n## Report\n```\n\n## report:\n\nReply with a summary.\n\n"
               "### Findings\n\nList them.\n")
        rest = "## Notes\n\nKeep it short.\n"
        brief.write_text(f"{own}\n{rest}")
        self.assertEqual(self.add_to(brief), "True")
        written = brief.read_text()
        self.assertTrue(written.startswith(own), written)
        self.assertTrue(written.endswith(f"\n\n{rest}"), written)
        added = written[len(own):-len(rest)]
        self.assertIn("`REPORT.md`", added)
        self.assertIn("- `## Questions for the user`: each question", added)
        self.assertIn("- `## Issues filed`: each issue", added)
        self.assertNotIn("- `## Findings`", added)
        self.assertNotIn("## Report", added)
        self.assertNotIn("made outside the worktree", added)
        self.assertEqual(self.add_to(brief), "False")
        self.assertEqual(brief.read_text(), written)

        brief.write_text("# Brief\n\n## Report\n\n~~~text\n## Notes")
        self.add_to(brief)
        self.assertIn("## Notes\n~~~\n\nIn `REPORT.md`", brief.read_text())

        brief.write_bytes(b"## Report\r\n\r\nx\x0cy\r\n## Notes\r\n")
        self.add_to(brief)
        crlf = brief.read_bytes()
        self.assertTrue(crlf.startswith(b"## Report\r\n\r\nx\x0cy\r\n\r\nIn `REPORT.md`"), crlf)
        self.assertTrue(crlf.endswith(b"\r\n\r\n## Notes\r\n"), crlf)
        self.assertEqual(crlf.count(b"\n"), crlf.count(b"\r\n"), crlf)

    def test_a_heading_indented_up_to_three_spaces_counts_unless_a_list_entry_holds_it(self):
        brief = self.sb.root / "BRIEF.md"
        own = "# Brief\n\n   ## Report\n\n- Item.\n\n  ## Held by the item\n"
        rest = " ## Notes\n\nKeep it short.\n"
        brief.write_text(f"{own}\n{rest}")
        self.assertEqual(self.add_to(brief), "True")
        written = brief.read_text()
        self.assertTrue(written.startswith(f"{own}\nIn `REPORT.md`"), written)
        self.assertTrue(written.endswith(f"\n\n{rest}"), written)

        report = self.sb.root / "REPORT.md"
        report.write_text("  ## Findings\n\n- one\n\n  ## Detail\n\n- two\n ## Other\n- not a finding\n")
        self.assertEqual(watch_agents.report_entries(str(report))["findings"], ["one", "two"])

    def test_lines_in_an_html_comment_block_are_skipped(self):
        brief = self.sb.root / "BRIEF.md"
        commented = "<!--\n## Report\n## Findings\n-->\n<!-- `## Issues filed` -->\n"
        brief.write_text(f"# Brief\n\n{commented}")
        self.assertEqual(self.add_to(brief), "True")
        appended = brief.read_text()
        self.assertIn("\n## Report\n", appended.split(commented)[1])
        for heading in ("## Questions for the user", "## Issues filed", "## Findings"):
            self.assertIn(f"- `{heading}`", appended)

        brief.write_text("## Report\n\n<!--\n## Notes")
        self.assertEqual(self.add_to(brief), "True")
        self.assertIn("## Notes\n-->\n\nIn `REPORT.md`", brief.read_text())
        self.assertEqual(self.add_to(brief), "False")


if __name__ == "__main__":
    unittest.main()
