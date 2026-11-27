"""CommonMark-aware report extraction, deterministic report checks, and finding tracking in `,task`."""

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

    def test_WHEN_checking_checked_headers_SHOULD_distinguish_headers_from_sentences_and_fences(self):
        for header in ("**Checked**", "**Checked** (3 items):", "+ Checked:", "Checked:"):
            msgs, checks = evidence.deterministic_findings(
                f"Done.\n\n{header}\n- tests pass", is_active=True, is_changed=True
            )
            self.assertEqual((msgs, checks["unreported"]), ([], False), header)
        for bad in (
            "Done.\n\nChecked it by hand.",
            "> Checked:\n> - tests passed",
            "```\nChecked:\n- tests passed\n```",
            "- Example:\n\n    ```md\n    Checked:\n    - tests passed\n    ```",
        ):
            msgs, checks = evidence.deterministic_findings(bad, is_active=True, is_changed=True)
            self.assertTrue(checks["unreported"], bad)
            self.assertIn("no `Checked:` list", msgs[0])

    def test_WHEN_prompt_mentions_asking_SHOULD_distinguish_invitations_from_refusals(self):
        invited = (
            "Don't hesitate to ask me.",
            "If it is not clear, ask me.",
            "If not sure ask me.",
            "If you get stuck, stop and ask me.",
            "Please stop guessing and ask me.",
            "Avoid guessing but ask me when unsure.",
        )
        refused = (
            "You don’t need to ask me, just fix it.",
            "Don't keep asking me.",
            "No need for you to ask me.",
            "Stop asking me and just fix it.",
            "Avoid asking me anything.",
            "Stop constantly asking me questions.",
        )
        for prompt in invited:
            self.assertTrue(evidence.asks_to_ask(prompt), prompt)
            msgs, _ = evidence.deterministic_findings("Should I apply it?", prompt, is_active=True)
            self.assertEqual(msgs, [], prompt)
        for prompt in refused:
            self.assertFalse(evidence.asks_to_ask(prompt), prompt)
            msgs, checks = evidence.deterministic_findings("Should I apply it?", prompt, is_active=True)
            self.assertTrue(checks["question"], prompt)
            self.assertIn("ends with a question", msgs[0])

    def test_WHEN_questions_appear_in_decisions_open_items_or_commonmark_blocks_SHOULD_handle_boundaries(self):
        allowed = (
            "Draft:\n\n> text\n\nDecision needed: post it to PR 12?",
            "Done.\n\n**Decision needed:**\n\n- Post it to PR 12?",
            "Decision needed:\n\nWhich target?\n\n- a\n- b?",
            "+ Decision needed:\n  - [S1] Post the comment?",
            "+ Open:\n  - Does it work on Linux?",
            "Done.\n\n  + Open:\n    - Does it work on Linux?",
            "- Example:\n\n    ```ts\n    Should I push?\n    ```",
            "> Quoted.\nShould I push?",
            "> Quoted.\n===\nShould I push?",
            "- Quote:\n\n  > Quoted.\n  Should I push?",
            "> <div>\n> html\n>\n> Paragraph.\nShould I push?",
            "> <script>\n> code\n> </script>\n> Paragraph.\nShould I push?",
            "10.   \n    ```\n    Should I push?\n    ```",
            "> <div/foo>\nShould I push?",
            "> <a\u00a0b>\nShould I push?",
            "> Paragraph.\n\u00a0\nShould I push?",
            "- \n\n  ```\nShould I push?\n```",
        )
        for answer in allowed:
            msgs, _ = evidence.deterministic_findings(answer, "explain", is_active=True)
            self.assertEqual(msgs, [], answer)

        blocked = (
            "Done.\n\nDecision needed: none.\n\nWant me to also push it?",
            "+ Decision needed: none.\n\n- Want me to push?",
            "> Decision needed: add a regression test?\n\nShould I apply the fix?",
            "> <script>\n> </script >\n> Paragraph.\nShould I push?",
            "> <div/>\nShould I push?",
            "> <div>\n> \u00a0\n> Paragraph.\nShould I push?",
            "> <a x=\u00a0>\nShould I push?",
            "-   \n  ```\nShould I push?",
            "> - Item\n> -\nShould I push?",
            "> Quoted.\n2. Should I push?",
            "> Quoted.\n01. Should I push?",
            "- ```\n  code\nShould I push?",
            "> Quoted.\nlazy continuation\n\nShould I push?",
        )
        for answer in blocked:
            msgs, checks = evidence.deterministic_findings(answer, "explain", is_active=True)
            self.assertTrue(checks["question"], answer)
            self.assertIn("ends with a question", msgs[0])

    def test_WHEN_deferred_headings_appear_SHOULD_reject_unless_empty_or_requested(self):
        for header in ("Known gaps:", "**Known gaps:**", "## Next steps", "Next:", "TODOs:", "Unverified:"):
            msgs, checks = evidence.deterministic_findings(
                f"Done.\n\n{header}\n- rerun make check", "fix it", is_active=True
            )
            self.assertTrue(checks["deferred"], header)
            self.assertIn("lists work under", msgs[0])
        for allowed in (
            "Known gaps: none.",
            "Known gaps:\n- none",
            "Known gaps:\n\n- _none_",
            "Remaining: 0 failures",
            "Next: I ran make check and it passed.",
            "Done.\n\n```md\nNext steps:\n```",
        ):
            msgs, _ = evidence.deterministic_findings(allowed, "fix it", is_active=True)
            self.assertEqual(msgs, [], allowed)
        for prompt in ("what's left? list the next steps", "hand off to codex", 'End with a "Known gaps:" list'):
            msgs, _ = evidence.deterministic_findings("Next steps:\n- rebase", prompt, is_active=True)
            self.assertEqual(msgs, [], prompt)


if __name__ == "__main__":
    unittest.main()
