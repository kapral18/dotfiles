"""Markdown-aware report extraction and review finding tracking in `,task`."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "home/exact_lib/exact_,task/evidence.py"
SPEC = importlib.util.spec_from_file_location("task_evidence", SOURCE)
evidence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evidence)


class TestReportEvidence(unittest.TestCase):
    def test_WHEN_examples_are_nested_SHOULD_ignore_quoted_and_fenced_sections(self):
        cases = (
            "- Example:\n\n    ```md\n    Open: sample blocker\n    ```",
            "- Outer\n  1. Example:\n\n      ~~~\n      Open: sample blocker\n      ~~~",
            "- ```md\n  Open: sample blocker\n  ```",
            "> Quoted paragraph.\nOpen: sample blocker",
            "- Quote:\n\n  > Quoted paragraph.\n  Open: sample blocker",
        )
        for answer in cases:
            with self.subTest(answer=answer):
                self.assertEqual(list(evidence.report_items(answer)), [])

    def test_WHEN_a_paragraph_follows_a_report_item_SHOULD_not_join_it(self):
        items = list(evidence.report_items("Open:\n- Nothing exercises the Windows path; no Windows host.\n\nDone."))
        self.assertEqual(items, [("Open", "Nothing exercises the Windows path; no Windows host.")])
        items = list(evidence.report_items("Open: none\n\nChecked the logs and nothing else changed."))
        self.assertEqual(items, [("Open", "none")])

    def test_WHEN_an_example_ends_SHOULD_extract_the_following_real_section(self):
        cases = (
            "- ```md\n  Open: sample\n  ```\n\nOpen: real blocker",
            "- ```md\n  Open: sample\nOpen: real blocker",
            "> Quoted paragraph.\nOpen: sample\n\nOpen: real blocker",
            "> ```md\n> Open: sample\nOpen: real blocker",
            "> <div>\nOpen: real blocker",
            "> <!--\nOpen: real blocker",
        )
        for answer in cases:
            with self.subTest(answer=answer):
                self.assertEqual(list(evidence.report_items(answer)), [("Open", "real blocker")])

    def test_WHEN_a_report_is_a_list_item_SHOULD_extract_its_bullets(self):
        answer = "- Decision needed:\n  - Keep CSV or add XLSX?"
        self.assertEqual(list(evidence.report_items(answer)), [("Decision needed", "Keep CSV or add XLSX?")])

    def test_WHEN_findings_are_resolved_SHOULD_require_note_suppress_repeats_and_allow_quoted_reopen(self):
        card: dict = {}
        first = evidence.remember_findings(card, [{"anchor": "a.py:1", "concern": "missing guard"}])
        self.assertEqual([f["id"] for f in first], ["F1"])
        with self.assertRaises(ValueError):
            evidence.resolve_finding(card, "F1", "   ", "fixed")
        resolved = evidence.resolve_finding(card, "F1", "added guard in a.py:1; tests pass", "fixed")
        self.assertEqual((resolved["status"], resolved["note"]), ("fixed", "added guard in a.py:1; tests pass"))
        self.assertEqual(evidence.remember_findings(card, [{"anchor": "a.py:1", "concern": "missing guard"}]), [])
        reopened = evidence.remember_findings(
            card, [{"anchor": "a.py:1", "concern": "missing guard", "quote": "AssertionError at a.py:1"}]
        )
        self.assertEqual([f["id"] for f in reopened], ["F2"])
        self.assertEqual(reopened[0]["quote"], "AssertionError at a.py:1")


if __name__ == "__main__":
    unittest.main()
