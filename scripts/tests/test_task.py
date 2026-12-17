#!/usr/bin/env python3
"""Tests for the `,task` intent card command and its harness hooks."""

from __future__ import annotations

import fcntl
import hashlib
import io
import json
import multiprocessing
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from _test_support import load_module

REPO = Path(__file__).resolve().parents[2]
COMMAND = REPO / "home" / "exact_lib" / "exact_,task" / "main.py"

CARD = """Goal: Add the export button
Reading: The user wants CSV export on the report page.
Done when:
- the button downloads a CSV
- 1. tests cover the export
Scope: src/, tests/*.py
Not doing: PDF export
"""


class TestTask(unittest.TestCase):
    """WHEN agents keep an intent card and harness hooks check work against it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.store = base / "store"
        self.repo = base / "work"
        self.repo.mkdir()
        self.proof = base / "proof.txt"
        self.proof.write_text("readme\n")
        self.env = {k: v for k, v in os.environ.items() if k != "AGENT_TASK_SESSION" and not k.startswith("GIT_CONFIG")}
        self.env.update(
            AGENT_TASK_DIR=str(self.store),
            AGENT_HANDOFF_DIR=str(base / "handoffs"),
            CLAUDE_CONFIG_DIR=str(base / "claude"),
            GIT_CEILING_DIRECTORIES=self.tmp.name,
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
        )
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, env=self.env)
        (self.repo / "README.md").write_text("readme\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True, env=self.env)
        subprocess.run(
            ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"],
            check=True,
            env=self.env,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def run_task(self, *args: str, stdin: str = "", cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(COMMAND), *args],
            input=stdin,
            capture_output=True,
            text=True,
            cwd=cwd or self.repo,
            env=self.env,
        )

    def hook(self, event: str, **data) -> dict:
        data.setdefault("session", "s1")
        data.setdefault("cwd", str(self.repo))
        handle, name = tempfile.mkstemp(dir=self.tmp.name, suffix=".json")
        payload = Path(name)
        with os.fdopen(handle, "w") as stream:
            stream.write(json.dumps(data))
        result = self.run_task("hook", event, "--harness", "test", "--input-file", str(payload))
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def set_card(self, text: str = CARD) -> subprocess.CompletedProcess[str]:
        self.hook("prompt", text="add an export button")
        return self.run_task("card", "set", stdin=text)

    def test_WHEN_checkpoint_refreshes_SHOULD_keep_task_review_and_findings(self):
        self.set_card()
        self.hook("evidence", findings=[{"anchor": "src/export.py:2", "concern": "Empty exports crash"}])
        self.run_task("review")

        actual = self.hook("checkpoint")["context"]
        state = json.loads(actual.split("\n", 1)[1])

        self.assertEqual(state["task"]["goal"], "Add the export button")
        self.assertEqual(state["task"]["done"][0]["id"], "D1")
        self.assertEqual(state["latest_review"][0]["version"], 1)
        self.assertEqual(state["findings"][0]["status"], "open")

    def test_WHEN_checkpoint_has_no_selected_card_SHOULD_clear_it_without_using_another_session(self):
        self.set_card()

        actual = self.hook("checkpoint", session="different-session")

        self.assertEqual(actual, {"context": ""})
        self.assertEqual(
            json.loads(self.run_task("card", "show", "--json", "--session", "s1").stdout)["goal"],
            "Add the export button",
        )

    def test_WHEN_review_starts_SHOULD_keep_an_acceptance_snapshot(self):
        self.set_card()

        actual = self.run_task("review", "--session", "s1")

        self.assertEqual(actual.returncode, 0, actual.stderr)
        baseline = json.loads(actual.stdout)[0]
        self.assertEqual(baseline["version"], 1)
        self.assertEqual(baseline["acceptance"]["goal"], "Add the export button")
        self.assertEqual(
            baseline["acceptance"]["done"],
            [{"id": "D1", "text": "the button downloads a CSV"}, {"id": "D2", "text": "tests cover the export"}],
        )
        stored = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual(stored["reviews"], [baseline])

    def test_WHEN_only_completion_changes_SHOULD_reuse_the_review_version(self):
        self.set_card()
        baseline = self.run_task("review").stdout
        self.mark("D1")
        self.run_task("block", "D2", "--reason", "waiting for a dependency")

        actual = self.run_task("review")

        self.assertEqual(actual.returncode, 0, actual.stderr)
        self.assertEqual(json.loads(actual.stdout), json.loads(baseline))

    def test_WHEN_acceptance_changes_without_a_reason_SHOULD_preserve_the_baseline(self):
        self.set_card()
        baseline = json.loads(self.run_task("review").stdout)
        self.run_task("card", "set", stdin=CARD.replace("the button downloads a CSV", "the button downloads XLSX"))

        actual = self.run_task("review", "--reason", " ")

        self.assertEqual(actual.returncode, 1, actual.stderr)
        self.assertIn("review acceptance changed", actual.stderr)
        stored = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual(stored["reviews"], baseline)

    def test_WHEN_a_revision_has_a_reason_SHOULD_keep_both_meanings_of_D1(self):
        self.set_card()
        self.run_task("review")
        self.run_task("card", "set", stdin=CARD.replace("the button downloads a CSV", "the button downloads XLSX"))

        actual = self.run_task("review", "--reason", "User changed the requested export format to XLSX")

        self.assertEqual(actual.returncode, 0, actual.stderr)
        versions = json.loads(actual.stdout)
        self.assertEqual(len(versions), 2)
        self.assertEqual(versions[0]["acceptance"]["done"][0], {"id": "D1", "text": "the button downloads a CSV"})
        self.assertEqual(versions[1]["version"], 2)
        self.assertEqual(versions[1]["acceptance"]["done"][0], {"id": "D1", "text": "the button downloads XLSX"})
        self.assertEqual(versions[1]["reason"], "User changed the requested export format to XLSX")

    def test_WHEN_scope_changes_SHOULD_require_an_explicit_review_revision(self):
        self.set_card()
        self.run_task("review")
        self.run_task("scope", "add", "éxport/link", "--reason", "A preserved caller needs the fix")

        actual = self.run_task("review")

        self.assertEqual(actual.returncode, 1, actual.stderr)
        self.assertIn("--reason", actual.stderr)

    def test_WHEN_the_goal_changes_SHOULD_keep_the_previous_review_contract(self):
        self.set_card()
        baseline = json.loads(self.run_task("review").stdout)
        self.run_task("card", "set", stdin=CARD.replace("Add the export button", "Add the import button"))

        actual = self.run_task("review")

        self.assertEqual(actual.returncode, 1, actual.stderr)
        stored = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual(stored["reviews"], baseline)

    def test_WHEN_a_card_is_cleared_SHOULD_start_review_history_again(self):
        self.set_card()
        self.run_task("review")
        self.run_task("card", "clear", "--session", "s1")
        self.run_task("card", "set", "--session", "s1", stdin=CARD)

        actual = self.run_task("review", "--session", "s1")

        self.assertEqual(actual.returncode, 0, actual.stderr)
        self.assertEqual(len(json.loads(actual.stdout)), 1)
        self.assertEqual(json.loads(actual.stdout)[0]["version"], 1)

    def test_WHEN_sessions_share_a_worktree_SHOULD_keep_review_histories_separate(self):
        self.set_card()
        self.run_task("review", "--session", "s1")
        self.hook("prompt", session="s2", text="another task")
        self.run_task("card", "set", "--session", "s2", stdin=CARD.replace("export button", "import button"))

        actual = self.run_task("review", "--session", "s2")

        self.assertEqual(actual.returncode, 0, actual.stderr)
        self.assertEqual(len(json.loads(actual.stdout)), 1)
        self.assertEqual(json.loads(actual.stdout)[0]["acceptance"]["goal"], "Add the import button")
        first = json.loads(self.run_task("card", "show", "--json", "--session", "s1").stdout)
        self.assertEqual(first["reviews"][0]["acceptance"]["goal"], "Add the export button")

    def mark(self, item, text="ran it", session="s1"):
        return self.run_task("check", item, "--evidence", text, "--session", session)

    def test_SHOULD_refuse_empty_evidence_for_check_and_finding_resolution(self):
        self.set_card()
        self.assertNotEqual(self.run_task("check", "D1", "--evidence", "   ").returncode, 0)
        self.hook("evidence", findings=[{"anchor": "README.md:1", "concern": "missing heading"}])
        self.assertNotEqual(self.run_task("finding", "resolve", "F1", "--fixed", " ").returncode, 0)

    def test_SHOULD_remember_resolutions_without_hiding_a_different_finding_on_the_same_line(
        self,
    ):
        self.set_card()
        candidate = {"anchor": "README.md:1", "concern": "missing heading"}
        self.hook("evidence", findings=[candidate])
        self.assertEqual(
            self.run_task("finding", "resolve", "F1", "--rejected", "heading exists at README.md:1").returncode, 0
        )
        actual = self.hook(
            "evidence",
            findings=[candidate, {"anchor": "README.md:1", "concern": "wrong link"}],
        )
        self.assertEqual([f["concern"] for f in actual["findings"]], ["wrong link"])
        self.assertEqual(actual["card"]["findings"][0]["status"], "rejected")

    def test_SHOULD_reopen_a_resolved_finding_only_with_a_reopen_quote(self):
        self.set_card()
        candidate = {"anchor": "answer:tests passed", "concern": "test failed"}
        self.hook("evidence", findings=[candidate])
        self.assertEqual(self.run_task("finding", "resolve", "F1", "--fixed", "pytest passed").returncode, 0)
        self.assertEqual(self.hook("evidence", findings=[candidate])["findings"], [])
        actual = self.hook("evidence", findings=[{**candidate, "quote": "regression found"}])
        self.assertEqual([f["id"] for f in actual["findings"]], ["F2"])

    def test_SHOULD_number_done_items_and_refuse_a_card_without_scope(self):
        saved = self.set_card()
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertIn("- [ ] D1: the button downloads a CSV", saved.stdout)
        self.assertIn("- [ ] D2: tests cover the export", saved.stdout)

        refused = self.run_task("card", "set", stdin="Goal: x\nDone when: y\n")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("Scope:", refused.stderr)

    def test_SHOULD_refuse_the_first_uncarded_edit_once_and_allow_scratch(self):
        self.hook("prompt", text="fix it")
        self.assertEqual(self.hook("tool", tool="Write", paths=["/tmp/notes.txt"]), {})
        first = self.hook("tool", tool="Edit", paths=["src/app.py"])
        self.assertIn("no intent card", first["deny"])
        self.assertEqual(self.hook("tool", tool="Edit", paths=["src/app.py"]), {})

    def test_SHOULD_flag_edits_and_dirty_files_outside_scope_until_recorded(self):
        self.set_card()
        self.assertEqual(self.hook("tool", tool="Edit", paths=["src/app.py"]), {})
        note = self.hook("tool", tool="Edit", paths=["docs/x.md"])["note"]
        self.assertIn("docs/x.md is outside the card's `Scope:`", note)

        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "x.md").write_text("x\n")
        for item in ("D1", "D2"):
            self.mark(item)
        block = self.hook("stop", answer="done")["block"]
        self.assertIn("docs/x.md", block)

        self.run_task("scope", "add", "docs/x.md", "--reason", "the button needs a doc link")
        self.assertEqual(self.hook("stop", answer="done"), {})

    def test_SHOULD_ignore_files_already_dirty_when_the_card_was_set(self):
        (self.repo / "README.md").write_text("changed before the task\n")
        self.set_card()
        self.hook("tool", tool="Edit", paths=["src/app.py"])
        for item in ("D1", "D2"):
            self.mark(item)
        self.assertEqual(self.hook("stop", answer="done"), {})

    def test_SHOULD_hold_a_turn_to_its_card_when_a_shell_command_did_the_writing(self):
        (self.repo / "src").mkdir()
        (self.repo / "src" / "app.py").write_text("v1\n")
        (self.repo / "notes.txt").write_text("the user's scratch\n")
        self.set_card()
        self.hook("prompt", text="go on")
        # Before the command: the user's own untracked file changes; it is not the command's.
        (self.repo / "notes.txt").write_text("the user's scratch, edited\n")
        self.hook("tool", tool="Bash", phase="before", call_id="shell")
        (self.repo / "src" / "app.py").write_text("v2, written by a shell command\n")
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "x.md").write_text("x\n")
        note = self.hook("tool", tool="Bash", phase="after", call_id="shell")["note"]
        self.assertIn("docs/x.md is outside the card's `Scope:`", note)
        self.assertNotIn("notes.txt", note)
        block = self.hook("stop", answer="done")["block"]
        self.assertIn("D1: the button downloads a CSV", block)
        self.assertIn("docs/x.md", block)
        self.assertNotIn("notes.txt", block)

    def test_SHOULD_refuse_to_mark_another_sessions_card(self):
        self.set_card()
        self.assertEqual(self.mark("D1", session="s1").returncode, 0)
        other = self.run_task("check", "D2", "--evidence", "ok", "--session", "s2")
        self.assertIn("no card for session s2", other.stderr)
        self.assertIn("D2", self.run_task("status", "--session", "s1").stdout)

    def test_SHOULD_drop_item_ids_the_agent_wrote_into_the_card(self):
        saved = self.set_card(CARD.replace("- the button downloads a CSV", "- D1 the button downloads a CSV"))
        self.assertIn("- [ ] D1: the button downloads a CSV", saved.stdout)

    def test_SHOULD_send_the_stop_back_while_items_are_open_and_give_up_on_a_repeat(
        self,
    ):
        self.set_card()
        self.hook("tool", tool="Edit", paths=["src/app.py"])
        block = self.hook("stop", answer="all done")["block"]
        self.assertIn("D1: the button downloads a CSV", block)
        self.assertEqual(self.hook("stop", answer="all done"), {})

        self.hook("prompt", text="continue")
        self.hook("tool", tool="Edit", paths=["src/app.py"])
        self.mark("D1", "clicked it")
        self.assertIn("D2", self.hook("stop", answer="x")["block"])
        self.run_task("block", "D2", "--reason", "no test runner here")
        self.assertEqual(self.hook("stop", answer="x"), {})

    def test_SHOULD_stop_sending_back_after_three_continues(self):
        self.set_card()
        self.hook("prompt", text="go")
        results = []
        for i in range(5):
            self.hook("tool", tool="Write", paths=[f"stray{i}.txt"])
            (self.repo / f"stray{i}.txt").write_text("x\n")
            results.append("block" in self.hook("stop", answer="x"))
        self.assertEqual(results, [True, True, True, False, False])

    def test_SHOULD_keep_item_status_when_the_card_is_rewritten(self):
        self.set_card()
        self.mark("D1", "clicked it")
        rewritten = self.run_task("card", "set", stdin=CARD.replace("on the report page", "on the summary page"))
        self.assertIn("- [x] D1: the button downloads a CSV — clicked it", rewritten.stdout)

    def test_SHOULD_reopen_items_when_the_goal_changes(self):
        self.set_card()
        self.mark("D1", "clicked it")
        moved = self.run_task("card", "set", stdin=CARD.replace("Add the export button", "Add CSV and XLSX export"))
        self.assertIn("- [ ] D1: the button downloads a CSV", moved.stdout)
        self.assertIn("Earlier goal: Add the export button", moved.stdout)

    def add_scope_changes(self, count: int) -> None:
        for i in range(count):
            self.run_task(
                "scope", "add", f"docs/page{i}.md", "--reason", "the export needs a documented link on this page"
            )

    def test_SHOULD_show_the_latest_five_scope_changes_and_keep_all_for_show_and_scope_checks(self):
        self.set_card()
        self.add_scope_changes(30)
        rewritten = self.run_task("card", "set", stdin=CARD)
        self.assertIn("Scope changes: 25 older ones", rewritten.stdout)
        self.assertEqual(rewritten.stdout.count("Scope change: "), 5)
        self.assertEqual(self.hook("tool", tool="Edit", paths=["docs/page0.md"]), {})
        self.assertEqual(self.run_task("card", "show").stdout.count("Scope change: "), 30)

    def test_SHOULD_measure_the_size_limit_on_the_agent_text_and_say_the_card_saved(
        self,
    ):
        self.set_card()
        self.add_scope_changes(30)
        for item in ("D1", "D2"):
            self.mark(item, "ran the export and opened the file " * 40)
        rewritten = self.run_task("card", "set", stdin=CARD)
        self.assertEqual(rewritten.returncode, 0, rewritten.stderr)
        self.assertNotIn("bytes", rewritten.stderr)

        long = CARD.replace(
            "Reading: The user wants CSV export on the report page.", "Reading: " + "the report page needs it " * 100
        )
        warned = self.run_task("card", "set", stdin=long)
        self.assertEqual(warned.returncode, 0)
        self.assertIn("card saved", warned.stderr)
        self.assertIn("Goal: Add the export button", self.run_task("card", "show").stdout)

    def test_SHOULD_archive_scope_changes_and_keep_one_earlier_goal_when_the_goal_changes(self):
        self.set_card()
        self.run_task("scope", "add", "docs/x.md", "--reason", "the button needs a doc link")
        moved = self.run_task("card", "set", stdin=CARD.replace("Add the export button", "Add CSV export"))
        self.assertIn("archived these scope changes: docs/x.md", moved.stderr)
        shown = self.run_task("card", "set", stdin=CARD.replace("Add the export button", "Add XLSX export")).stdout
        self.assertNotIn("Scope change: docs/x.md", shown)
        self.assertNotIn("Earlier goal: Add the export button", shown)
        self.assertIn("Earlier goal: Add CSV export", shown)
        # An archived scope change is a record only: the new goal records its own.
        self.assertIn("docs/x.md is outside", self.hook("tool", tool="Edit", paths=["docs/x.md"])["note"])

    def test_SHOULD_record_a_correction_and_suggest_saving_a_lasting_preference(self):
        self.set_card()
        answer = self.hook("prompt", text="no, I didn't ask for PDF. In general we never add formats unasked")
        context = answer["context"]
        self.assertIn("This message corrects you", context)
        # Pi projects the card in its checkpoint, so its notes keep the correction without the card.
        self.assertIn("This message corrects you", answer["notes"])
        self.assertNotIn("Intent card", answer["notes"])
        self.assertIn(",task pref add", context)
        card = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual(card["corrections"], ["no, I didn't ask for PDF. In general we never add formats unasked"])
        log = (self.store / "steering.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(log[0])["harness"], "test")

        self.assertNotIn("corrects you", self.hook("prompt", text="add tests for the button")["context"])

    def test_SHOULD_load_preferences_on_the_first_prompt_of_a_session(self):
        self.run_task("pref", "add", "never open PRs in this repo")
        self.run_task("pref", "add", "answer briefly", "--global")
        first = self.hook("prompt", text="hi")["context"]
        self.assertIn("- never open PRs in this repo", first)
        self.assertIn("- answer briefly", first)
        self.assertEqual(self.hook("prompt", text="next"), {})

    def test_SHOULD_reinject_preferences_after_compaction_without_zoom_out(self):
        self.set_card()
        notes = [self.hook("tool", tool="Bash").get("note", "") for _ in range(30)]
        self.assertEqual([note for note in notes if note], [])

        instructions = self.hook("compact")["instructions"]
        self.assertIn("Goal: Add the export button", instructions)
        self.assertEqual(self.hook("tool", tool="Bash"), {})
        self.run_task("pref", "add", "Never mock the database")
        self.assertIn("Never mock the database", self.hook("prompt", text="go on")["context"])

    def test_SHOULD_speak_codex_hook_json(self):
        self.set_card()
        base = {"session_id": "s1", "cwd": str(self.repo)}
        prompt = self.hook("codex", **base, hook_event_name="UserPromptSubmit", prompt="go")
        self.assertIn("Goal:", prompt["hookSpecificOutput"]["additionalContext"])

        patch = "*** Begin Patch\n*** Update File: lib/other.py\n@@\n"
        post = self.hook(
            "codex", **base, hook_event_name="PostToolUse", tool_name="apply_patch", tool_input={"command": patch}
        )
        self.assertIn("lib/other.py is outside", post["hookSpecificOutput"]["additionalContext"])

        self.run_task("pref", "add", "Never mock the database")
        compacted = self.hook("codex", **base, hook_event_name="SessionStart", source="compact")
        context = compacted["hookSpecificOutput"]["additionalContext"]
        self.assertIn("The conversation was compacted. Intent card", context)
        self.assertIn("Never mock the database", context)

        stop = self.hook("codex", **base, hook_event_name="Stop", last_assistant_message="done")
        self.assertEqual(stop["decision"], "block")
        self.assertIn("D1", stop["reason"])

        fresh = self.hook(
            "codex",
            session_id="s2",
            cwd=str(self.repo),
            hook_event_name="PreToolUse",
            tool_name="apply_patch",
            tool_input={"command": patch},
        )
        self.assertEqual(fresh["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_SHOULD_exit_nonzero_from_status_while_items_are_open(self):
        self.set_card()
        self.assertEqual(self.run_task("status").returncode, 1)
        self.mark("d1", "ok")
        self.run_task("block", "D2", "--reason", "later")
        self.assertEqual(self.run_task("status").returncode, 0)
        self.assertEqual(self.run_task("check", "D9", "--evidence", "ok").returncode, 1)

    def test_SHOULD_leave_files_the_user_changed_before_the_turn_alone(self):
        self.set_card()
        (self.repo / "notes.txt").write_text("the user's own edit\n")
        self.hook("prompt", text="go on")
        self.hook("tool", tool="Edit", paths=["src/app.py"])
        self.hook("tool", tool="Bash", phase="before", call_id="stray")
        (self.repo / "stray.txt").write_text("written by a Bash command\n")
        self.hook("tool", tool="Bash", phase="after", call_id="stray")
        for item in ("D1", "D2"):
            self.mark(item)
        block = self.hook("stop", answer="done")["block"]
        self.assertIn("stray.txt", block)
        self.assertNotIn("notes.txt", block)

    def test_SHOULD_strip_bold_headings_and_never_widen_scope_from_them(self):
        self.hook("prompt", text="go")
        saved = self.run_task("card", "set", stdin="**Goal:** export\n**Done when:**\n- it works\n**Scope:** src/\n")
        self.assertIn("Goal: export\nDone when:\n- [ ] D1: it works\nScope: src/", saved.stdout)
        self.assertEqual(self.run_task("scope", "check", "README.md").returncode, 1)

    def test_SHOULD_match_scope_through_symlinks_and_root_level_globs(self):
        self.hook("prompt", text="go")
        self.run_task("card", "set", stdin="Goal: g\nDone when: d\nScope: src/; **/*.py\n")
        link = Path(self.tmp.name) / "link"
        link.symlink_to(self.repo)
        (self.repo / "src").mkdir()
        self.assertEqual(self.run_task("scope", "check", "src/x.ts", cwd=link).returncode, 0)
        self.assertEqual(self.run_task("scope", "check", "a.py", "lib/b.py").returncode, 0)
        self.assertEqual(self.run_task("scope", "check", "a.ts").returncode, 1)

    def test_SHOULD_refuse_to_guess_the_session_when_two_are_active(self):
        self.hook("prompt", session="a", text="task a")
        self.hook("prompt", session="b", text="question b")
        refused = self.run_task("card", "set", stdin=CARD)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("--session", refused.stderr)
        deny = self.hook("tool", session="a", tool="Edit", paths=["src/a.py"])["deny"]
        self.assertIn(",task card set --session a", deny)
        self.assertEqual(self.run_task("card", "set", "--session", "a", stdin=CARD).returncode, 0)
        self.assertNotIn("Intent card", self.hook("prompt", session="b", text="another question").get("context", ""))
        self.assertIn("deny", self.hook("tool", session="b", tool="Edit", paths=["src/b.py"]))
        self.assertEqual(self.hook("tool", session="a", tool="Edit", paths=["src/a.py"]), {})

    def test_SHOULD_let_the_next_session_claim_a_card_set_by_hand(self):
        self.run_task("card", "set", stdin=CARD)
        self.assertIn("Goal: Add the export button", self.hook("prompt", session="s7", text="go")["context"])
        self.assertNotIn("Intent card", self.hook("prompt", session="s8", text="go").get("context", ""))

    def test_SHOULD_not_take_an_aside_for_a_correction(self):
        self.set_card()
        for text in ("No rush, also add a docs page", "don't forget the tests", "use pandas instead of csv"):
            self.assertNotIn("corrects you", self.hook("prompt", text=text)["context"], text)

    def test_SHOULD_keep_plain_double_star_dunder_and_comma_prefixed_scope_entries(self):
        self.hook("prompt", text="go")
        self.run_task(
            "card",
            "set",
            stdin="Goal: g\nDone when: d\nScope: **/tests/**, __init__.py, home/exact_lib/exact_,task/\n",
        )
        card = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual(card["scope"], ["**/tests/**", "__init__.py", "home/exact_lib/exact_,task/"])
        self.assertEqual(
            self.run_task(
                "scope", "check", "tests/u.py", "src/tests/t.py", "__init__.py", "home/exact_lib/exact_,task/main.py"
            ).returncode,
            0,
        )

    def test_SHOULD_manage_verify_baselines_fix_diffs_blocked_reviews_timers_and_cleanup(self):
        def slot(directory: Path, rel: str) -> Path:
            return directory / hashlib.sha256(rel.encode("utf-8")).hexdigest()

        (self.repo / "src").mkdir()
        (self.repo / "src/a.py").write_text("line1\n")
        (self.repo / "src/gone.py").write_text("old\n")
        (self.repo / "src/restored.py").write_text("tracked\n")
        (self.repo / "tracked_dir").mkdir()
        (self.repo / "tracked_dir/f.py").write_text("tree\n")
        subprocess.run(
            ["git", "-C", str(self.repo), "add", "src/restored.py", "tracked_dir/f.py"], check=True, env=self.env
        )
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "track restored"], check=True, env=self.env)
        (self.repo / "src/restored.py").unlink()
        shutil.rmtree(self.repo / "tracked_dir")
        os.symlink("../outside-v1", self.repo / "src/link.py")
        self.set_card()

        # Invalid paths (existing/deleted/trailing-slash dirs, '.', outside worktree) fail closed before saving state.
        self.assertNotEqual(self.run_task("review", "--fix-start", "src/").returncode, 0)
        self.assertNotEqual(self.run_task("review", "--fix-start", "missing_dir/").returncode, 0)
        self.assertNotEqual(self.run_task("review", "--fix-start", "tracked_dir").returncode, 0)
        self.assertNotEqual(self.run_task("review", "--round-start", "tracked_dir").returncode, 0)
        self.assertNotEqual(self.run_task("review", "--round-start", ".").returncode, 0)

        started = json.loads(self.run_task("review", "--round-start", "src/a.py").stdout)
        self.assertIsNone(started["baseline_dir"])
        self.assertEqual(started["reviews"][0]["version"], 1)
        # Failing --fix-diff without an active --fix-start must not commit an orphaned acceptance revision.
        self.run_task("card", "set", stdin=CARD.replace("report page.", "report page with headers."))
        self.assertNotEqual(self.run_task("review", "--fix-diff", "--reason", "orphan").returncode, 0)
        self.assertEqual(len(json.loads(self.run_task("card", "show", "--json").stdout)["reviews"]), 1)

        snap = json.loads(self.run_task("review", "--fix-start", "src/a.py").stdout)
        self.assertTrue(Path(snap["fix_dir"]).is_dir())
        (self.repo / "src/a.py").write_text("line1\nline2\n")
        # Expanding --fix-start mid-round preserves src/a.py's pre-fix snapshot.
        self.run_task(
            "review", "--fix-start", "src/a.py", "src/new.py", "src/gone.py", "src/link.py", "src/restored.py"
        )
        (self.repo / "src/new.py").write_text("created\n")
        (self.repo / "src/gone.py").unlink()
        (self.repo / "src/restored.py").write_text("tracked\n")
        (self.repo / "src/link.py").unlink()
        os.symlink("../outside-v2", self.repo / "src/link.py")
        # Rewriting the card mid-Verify preserves verify_state across --fix-diff --reason and --round-end.
        self.run_task("card", "set", stdin=CARD.replace("report page.", "report page with tests."))

        fix_packet = json.loads(self.run_task("review", "--fix-diff", "--reason", "clarified reading").stdout)
        self.assertEqual(fix_packet["reviews"][-1]["version"], 2)
        self.assertIn("+line2", fix_packet["diff"])
        self.assertIn("+created", fix_packet["diff"])
        self.assertIn("-old", fix_packet["diff"])
        self.assertIn("+tracked", fix_packet["diff"])
        self.assertIn("+symlink -> ../outside-v2", fix_packet["diff"])

        # Lost snapshot copy or /tmp fix dir fails closed before committing another acceptance revision.
        self.run_task("card", "set", stdin=CARD.replace("report page.", "report page with missing-tmp."))
        slot(Path(snap["fix_dir"]), "src/a.py").unlink()
        self.assertNotEqual(self.run_task("review", "--fix-diff", "--reason", "missing-copy").returncode, 0)
        self.assertEqual(len(json.loads(self.run_task("card", "show", "--json").stdout)["reviews"]), 2)
        shutil.rmtree(Path(snap["fix_dir"]))
        self.assertNotEqual(self.run_task("review", "--fix-diff", "--reason", "missing-tmp").returncode, 0)
        self.assertEqual(len(json.loads(self.run_task("card", "show", "--json").stdout)["reviews"]), 2)
        self.run_task("card", "set", stdin=CARD.replace("report page.", "report page with tests."))

        ended = json.loads(self.run_task("review", "--round-end", "2").stdout)
        self.assertRegex(ended["trend"], r"^Rounds: 1 \(2; \d+m\)$")

        # Blocked review on src/a.py, src/new.py, and src/restored.py preserves pre-fix state in baseline; src/gone.py is recorded deleted.
        saved = json.loads(
            self.run_task(
                "review",
                "--save-baseline",
                "--blocked-review",
                "src/a.py",
                "--blocked-review",
                "src/new.py",
                "--blocked-review",
                "src/restored.py",
                "src/a.py",
                "src/new.py",
                "src/gone.py",
                "src/link.py",
                "src/restored.py",
            ).stdout
        )
        baseline_dir = Path(saved["baseline_dir"])
        self.assertEqual(saved["deleted"], ["src/gone.py", "src/new.py", "src/restored.py"])
        self.assertEqual(slot(baseline_dir, "src/a.py").read_text(), "line1\n")
        self.assertFalse(slot(baseline_dir, "src/new.py").exists())
        self.assertTrue(slot(baseline_dir, "src/link.py").is_symlink())

        # Even if src/new.py is committed before the next round, it still diffs against /dev/null.
        subprocess.run(["git", "-C", str(self.repo), "add", "src/new.py"], check=True, env=self.env)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "commit new"], check=True, env=self.env)

        # Invalid --round-start path fails closed before committing acceptance or starting round_started_at.
        self.run_task("card", "set", stdin=CARD.replace("report page.", "report page bad round path."))
        self.assertNotEqual(self.run_task("review", "--round-start", "--reason", "bad", "/etc/hosts").returncode, 0)
        bad_card = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual(len(bad_card["reviews"]), 2)
        self.assertNotIn("round_started_at", bad_card["verify_state"])
        self.run_task("card", "set", stdin=CARD.replace("report page.", "report page with tests."))

        # Next round-start diffs live tree against baseline and resets the round counter for the new Verify cycle.
        next_round = json.loads(
            self.run_task(
                "review", "--round-start", "src/a.py", "src/new.py", "src/gone.py", "src/link.py", "src/restored.py"
            ).stdout
        )
        self.assertIn("+line2", next_round["diff"])
        self.assertIn("+created", next_round["diff"])
        self.assertIn("+tracked", next_round["diff"])
        self.assertNotIn("gone.py", next_round["diff"])
        self.assertNotIn("link.py", next_round["diff"])
        next_end = json.loads(self.run_task("review", "--round-end", "0").stdout)
        self.assertEqual(next_end["round"], 1)
        self.assertRegex(next_end["trend"], r"^Rounds: 1 \(0; \d+m\)$")

        # Lost unreviewed snapshot copy fails --save-baseline --blocked-review closed instead of silently dropping coverage.
        slot(baseline_dir.parent / "unreviewed", "src/a.py").unlink()
        self.assertNotEqual(
            self.run_task("review", "--save-baseline", "--blocked-review", "src/a.py", "src/a.py").returncode, 0
        )

        # Deleted baselined directory (without trailing '/') fails closed on --round-start and --save-baseline.
        shutil.rmtree(self.repo / "src")
        self.assertNotEqual(self.run_task("review", "--round-start", "src").returncode, 0)
        self.assertNotEqual(self.run_task("review", "--save-baseline", "src").returncode, 0)

        # File replacing a tracked/baselined directory diffs cleanly against /dev/null, clears stale descendants even on
        # single-path save, and can later be deleted cleanly despite HEAD:src being a Git tree.
        (self.repo / "src").write_text("file-not-dir\n")
        file_replaces_dir = json.loads(self.run_task("review", "--round-start", "src").stdout)
        self.assertIn("+file-not-dir", file_replaces_dir["diff"])
        self.assertNotIn("-tracked", file_replaces_dir["diff"])
        self.assertEqual(self.run_task("review", "--save-baseline", "src").returncode, 0)
        self.assertFalse(slot(baseline_dir, "src/a.py").exists())
        self.assertEqual(json.loads(self.run_task("review", "--round-start", "src", "src/a.py").stdout)["diff"], "")
        (self.repo / "src").unlink()
        del_after_replace = json.loads(self.run_task("review", "--round-start", "src").stdout)
        self.assertIn("-file-not-dir", del_after_replace["diff"])
        self.assertEqual(self.run_task("review", "--save-baseline", "src").returncode, 0)
        (self.repo / "src").write_text("file-not-dir\n")
        self.assertEqual(self.run_task("review", "--save-baseline", "src").returncode, 0)

        # Directory replacing a baselined file diffs/clears the replaced file cleanly (both explicitly and via child save).
        (self.repo / "src").unlink()
        (self.repo / "src").mkdir()
        (self.repo / "src/a.py").write_text("back\n")
        dir_replaces_file = json.loads(self.run_task("review", "--round-start", "src", "src/a.py").stdout)
        self.assertIn("-file-not-dir", dir_replaces_file["diff"])
        self.assertIn("+back", dir_replaces_file["diff"])
        # Order-independent explicit save (child before dir) clears src without marking a HEAD tree in .k-review-deleted.txt.
        saved_dir_replace = json.loads(self.run_task("review", "--save-baseline", "src/a.py", "src").stdout)
        self.assertNotIn("src", saved_dir_replace["deleted"])
        self.assertEqual(slot(baseline_dir, "src/a.py").read_text(), "back\n")
        self.assertFalse(slot(baseline_dir, "src").exists())
        shutil.rmtree(self.repo / "src")
        self.assertNotEqual(self.run_task("review", "--round-start", "src").returncode, 0)
        (self.repo / "src").write_text("file-not-dir\n")
        recreated = json.loads(self.run_task("review", "--round-start", "src").stdout)
        self.assertIn("+file-not-dir", recreated["diff"])

        # Replacing an unbaselined glob-bearing HEAD blob with a directory + staged child diffs only the deleted blob,
        # and saving only the child does not mark the unbaselined HEAD blob as deleted.
        (self.repo / "app").mkdir()
        (self.repo / "app/[id]").write_text("old-blob\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "app/[id]"], check=True, env=self.env)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "track blob"], check=True, env=self.env)
        (self.repo / "app/[id]").unlink()
        (self.repo / "app/[id]").mkdir()
        (self.repo / "app/[id]/page.tsx").write_text("child\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "app/[id]/page.tsx"], check=True, env=self.env)
        saved_child = json.loads(self.run_task("review", "--save-baseline", "app/[id]/page.tsx").stdout)
        self.assertNotIn("app/[id]", saved_child["deleted"])
        blob_diff = json.loads(self.run_task("review", "--round-start", "app/[id]").stdout)
        self.assertIn("-old-blob", blob_diff["diff"])
        self.assertNotIn("+child", blob_diff["diff"])
        # Deleting the replacement dir still allows reviewing and baselining the deleted HEAD blob despite baselined child.
        shutil.rmtree(self.repo / "app/[id]")
        blob_del = json.loads(self.run_task("review", "--round-start", "app/[id]").stdout)
        self.assertIn("-old-blob", blob_del["diff"])
        self.assertNotIn("+child", blob_del["diff"])
        saved_blob_del = json.loads(self.run_task("review", "--save-baseline", "app/[id]").stdout)
        self.assertIn("app/[id]", saved_blob_del["deleted"])
        self.assertEqual(json.loads(self.run_task("review", "--round-start", "app/[id]").stdout)["diff"], "")

        # Blocked review on a non-blob live directory that replaced a baselined file does not enter .k-review-deleted.txt.
        self.assertEqual(self.run_task("review", "--save-baseline", "src").returncode, 0)
        (self.repo / "src").unlink()
        (self.repo / "src").mkdir()
        self.assertEqual(self.run_task("review", "--fix-start", "src").returncode, 0)
        blocked_dir = json.loads(self.run_task("review", "--save-baseline", "--blocked-review", "src", "src").stdout)
        self.assertNotIn("src", blocked_dir["deleted"])
        shutil.rmtree(self.repo / "src")
        self.assertNotEqual(self.run_task("review", "--round-start", "src").returncode, 0)

        # An absent path recorded by --fix-start that later becomes a directory still fails closed.
        self.assertEqual(self.run_task("review", "--fix-start", "later_dir").returncode, 0)
        (self.repo / "later_dir").mkdir()
        self.assertNotEqual(self.run_task("review", "--round-start", "later_dir").returncode, 0)
        self.assertNotEqual(self.run_task("review", "--save-baseline", "later_dir").returncode, 0)

        # Flat hash slots isolate baselined symlinks from descendant paths so unrelated snapshots stay intact.
        (self.repo / "real").mkdir()
        (self.repo / "real/a.py").write_text("keep\n")
        os.symlink("real", self.repo / "alias")
        self.assertEqual(self.run_task("review", "--save-baseline", "real/a.py", "alias").returncode, 0)
        (self.repo / "alias").unlink()
        self.assertEqual(self.run_task("review", "--save-baseline", "alias/a.py").returncode, 0)
        self.assertEqual(slot(baseline_dir, "real/a.py").read_text(), "keep\n")

        # External /tmp baseline eviction drops stale baselined_paths so a later dir at an evicted path fails closed.
        (self.repo / "ghost.txt").write_text("old\n")
        self.assertEqual(self.run_task("review", "--save-baseline", "ghost.txt").returncode, 0)
        shutil.rmtree(baseline_dir)
        self.assertEqual(self.run_task("review", "--save-baseline", "real/a.py").returncode, 0)
        (self.repo / "ghost.txt").unlink()
        (self.repo / "ghost.txt").mkdir()
        self.assertNotEqual(self.run_task("review", "--round-start", "ghost.txt").returncode, 0)

        cleaned = json.loads(self.run_task("review", "--clean").stdout)
        self.assertFalse(Path(cleaned["cleaned"]).exists())

        # Verify commands also work in a non-Git directory using cwd as the review root.
        nongit = Path(self.tmp.name) / "nongit"
        nongit.mkdir()
        (nongit / "note.txt").write_text("v1\n")
        self.assertEqual(self.run_task("card", "set", stdin=CARD, cwd=nongit).returncode, 0)
        self.assertEqual(self.run_task("review", "--fix-start", "note.txt", cwd=nongit).returncode, 0)
        (nongit / "note.txt").write_text("v1\nv2\n")
        ng_diff = json.loads(self.run_task("review", "--fix-diff", cwd=nongit).stdout)
        self.assertIn("+v2", ng_diff["diff"])
        self.assertEqual(self.run_task("review", "--save-baseline", "note.txt", cwd=nongit).returncode, 0)
        self.assertEqual(self.run_task("review", "--round-start", "note.txt", cwd=nongit).returncode, 0)
        self.assertEqual(self.run_task("review", "--clean", cwd=nongit).returncode, 0)

    def test_SHOULD_speak_antigravity_hook_json_and_ask_on_unsafe_pretool_calls(self):
        self.run_task("pref", "add", "Keep responses concise")
        transcript = Path(self.tmp.name) / "agy-transcript.jsonl"
        transcript.write_text(
            json.dumps(
                {
                    "step_index": 0,
                    "type": "USER_INPUT",
                    "source": "USER_EXPLICIT",
                    "content": "<USER_REQUEST>\nadd export\n</USER_REQUEST>",
                }
            )
            + "\n"
        )
        base = {
            "conversationId": "agy-1",
            "cwd": str(self.repo),
            "workspacePaths": [str(self.repo)],
            "transcriptPath": str(transcript),
        }
        first_pre = self.hook("antigravity", **base, hookEventName="PreInvocation", invocationNum=0)
        self.assertIn("Keep responses concise", first_pre["injectSteps"][0]["systemMessage"]["systemMessage"])
        # Subsequent PreInvocation in the same turn injects nothing until PostToolUse queues a note.
        self.assertEqual(self.hook("antigravity", **base, hookEventName="PreInvocation", invocationNum=1), {})

        # Promptless subagents do not register as sessions or trigger card-refusal, while sop-guard still enforces.
        sub_tx = Path(self.tmp.name) / "agy-sub-transcript.jsonl"
        sub_tx.write_text(
            json.dumps({"step_index": 0, "type": "SYSTEM_MESSAGE", "source": "SYSTEM", "content": "[Message] review"})
            + "\n"
        )
        sub_base = {
            "conversationId": "agy-sub",
            "cwd": str(self.repo),
            "workspacePaths": [str(self.repo)],
            "transcriptPath": str(sub_tx),
        }
        self.assertEqual(self.hook("antigravity", **sub_base, hookEventName="PreInvocation", invocationNum=0), {})
        self.assertEqual(self.hook("antigravity", **sub_base, hookEventName="PreInvocation", invocationNum=1), {})
        sub_secret = self.hook(
            "antigravity",
            **sub_base,
            hookEventName="PreToolUse",
            toolCall={"id": "s1", "name": "run_command", "args": {"CommandLine": "pass show work/token"}},
        )
        self.assertEqual(sub_secret["decision"], "deny")
        self.assertEqual(
            self.hook("antigravity", **sub_base, hookEventName="Stop", answer="Open: blocker"),
            {},
        )
        self.assertNotIn("agy-sub", self.run_task("board").stdout)

        denied = self.hook(
            "antigravity",
            **base,
            hookEventName="PreToolUse",
            toolCall={"id": "t1", "name": "edit_file", "args": {"Path": str(self.repo / "src/a.py")}},
        )
        self.assertEqual(denied["decision"], "deny")

        self.run_task("card", "set", "--session", "agy-1", stdin=CARD)
        allowed = self.hook(
            "antigravity",
            **base,
            hookEventName="PreToolUse",
            toolCall={"id": "t2", "name": "edit_file", "args": {"Path": str(self.repo / "docs/out.md")}},
        )
        self.assertEqual(allowed, {"decision": "allow"})
        bypass_ask = self.hook(
            "antigravity",
            **base,
            hookEventName="PreToolUse",
            toolCall={"id": "t3", "name": "run_command", "args": {"CommandLine": "ls", "BypassSandbox": True}},
        )
        self.assertEqual(bypass_ask, {"decision": "ask"})
        outside_ask = self.hook(
            "antigravity",
            **base,
            hookEventName="PreToolUse",
            toolCall={"id": "t4", "name": "edit_file", "args": {"Path": "/etc/hosts"}},
        )
        self.assertEqual(outside_ask, {"decision": "ask"})
        escape_link = self.repo / "escape_link"
        os.symlink("/etc/hosts", escape_link)
        self.assertEqual(
            self.hook(
                "antigravity",
                **base,
                hookEventName="PreToolUse",
                toolCall={"id": "t5", "name": "edit_file", "args": {"Path": str(escape_link)}},
            ),
            {"decision": "ask"},
        )

        (self.repo / "docs").mkdir(exist_ok=True)
        (self.repo / "docs/out.md").write_text("hi\n")
        post = self.hook(
            "antigravity",
            **base,
            hookEventName="PostToolUse",
            toolCall={"id": "t2", "name": "edit_file", "args": {"Path": str(self.repo / "docs/out.md")}},
        )
        self.assertEqual(post, {})
        queued = self.hook("antigravity", **base, hookEventName="PreInvocation", invocationNum=2)
        self.assertIn("outside the card's `Scope:`", queued["injectSteps"][0]["systemMessage"]["systemMessage"])

        # Backgrounded run_command settles writes at Stop.
        self.hook(
            "antigravity",
            **base,
            hookEventName="PreToolUse",
            toolCall={"id": "bg1", "name": "run_command", "args": {"CommandLine": "sleep 1 && echo bg > docs/bg.md"}},
        )
        self.hook(
            "antigravity",
            **base,
            hookEventName="PostToolUse",
            toolCall={"id": "bg1", "name": "run_command", "args": {"CommandLine": "sleep 1 && echo bg > docs/bg.md"}},
            result="Tool is running as a background task with task id: task-9",
        )
        (self.repo / "docs/bg.md").write_text("bg\n")
        stop_bg = self.hook("antigravity", **base, hookEventName="Stop", answer="done")
        self.assertEqual(stop_bg["decision"], "continue")
        self.assertIn("docs/bg.md", stop_bg["reason"])

    def test_SHOULD_name_the_session_id_when_another_session_shares_the_worktree(self):
        self.hook("prompt", session="old", text="earlier task")
        context = self.hook("prompt", session="new", text="add the button")["context"]
        self.assertIn(",task card set --session new", context)

    def test_SHOULD_leave_a_card_set_by_hand_long_after_the_last_session_unowned(self):
        self.hook("prompt", session="old", text="earlier task")
        state_path = next(self.store.glob("*/state.json"))
        state = json.loads(state_path.read_text())
        state["sessions"]["old"] -= 7 * 3600
        state_path.write_text(json.dumps(state))
        self.run_task("card", "set", stdin=CARD)
        self.assertIn("Goal: Add the export button", self.hook("prompt", session="fresh", text="go")["context"])

    def test_SHOULD_keep_two_sessions_cards_and_clear_only_the_selected_one(self):
        self.hook("prompt", session="a", text="task a")
        self.run_task("card", "set", "--session", "a", stdin=CARD)
        self.hook("prompt", session="b", text="task b")
        self.run_task("card", "set", "--session", "b", stdin=CARD.replace("export button", "PDF button"))
        self.assertIn("export button", self.run_task("card", "show", "--session", "a").stdout)
        self.run_task("card", "clear", "--session", "b")
        self.assertIn("export button", self.run_task("card", "show", "--session", "a").stdout)
        self.assertNotEqual(self.run_task("card", "show", "--session", "b").returncode, 0)
        self.run_task("card", "set", "--session", "b", stdin=CARD)
        self.assertIn("D1", self.run_task("status", "--session", "b").stdout)

    def test_SHOULD_resolve_environment_session_for_item_updates(self):
        self.set_card()
        self.env["AGENT_TASK_SESSION"] = "other"
        result = self.run_task("check", "D1", "--evidence", "ok")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("D1", self.run_task("status", "--session", "s1").stdout)

    def test_SHOULD_refuse_ambiguous_mutations_without_a_session(self):
        self.set_card()
        self.hook("prompt", session="s2", text="other task")
        result = self.run_task("check", "D1", "--evidence", "ok")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--session", result.stderr)

    def test_SHOULD_keep_all_parallel_hook_updates(self):
        self.set_card()
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(lambda i: self.hook("tool", tool="Edit", paths=[f"src/f{i}.py"]), range(12)))
        state = json.loads(next(self.store.glob("*/state.json")).read_text())
        self.assertEqual(len(state["turns"]["s1"]["touched"]), 12)

    def test_SHOULD_ignore_user_edits_between_prompt_and_read(self):
        self.set_card()
        self.hook("prompt", text="what does the README say?")
        (self.repo / "README.md").write_text("user changed it")
        self.assertEqual(self.hook("tool", tool="Read", paths=["README.md"]), {})
        self.assertEqual(self.hook("stop", answer="read it"), {})

    def test_SHOULD_track_shell_edits_to_an_existing_untracked_file(self):
        self.set_card()
        (self.repo / "new.py").write_text("previous turn")
        self.hook("prompt", text="continue")
        self.hook("tool", tool="Bash", phase="before", call_id="shell-1")
        (self.repo / "new.py").write_text("updated by this command")
        result = self.hook("tool", tool="Bash", phase="after", call_id="shell-1")
        self.assertIn("new.py", result.get("note", ""))
        self.assertIn("D1", self.hook("stop", answer="done").get("block", ""))

    def test_SHOULD_only_block_actual_changes_through_a_staging_and_restore_cycle(self):
        target = self.repo / "éxport.txt"
        target.write_text("original\n")
        self.set_card()
        self.mark("D1")
        self.mark("D2")

        self.hook("tool", tool="Bash", phase="before", call_id="stage")
        subprocess.run(["git", "add", "éxport.txt"], cwd=self.repo, env=self.env, check=True)
        self.assertEqual(self.hook("tool", tool="Bash", phase="after", call_id="stage"), {})
        self.assertEqual(self.hook("stop", answer="done"), {})

        self.hook("tool", tool="Bash", phase="before", call_id="unstage")
        subprocess.run(["git", "reset", "-q", "HEAD", "--", "éxport.txt"], cwd=self.repo, env=self.env, check=True)
        self.assertEqual(self.hook("tool", tool="Bash", phase="after", call_id="unstage"), {})

        self.hook("tool", tool="Bash", phase="before", call_id="touch")
        stamp = target.stat()
        os.utime(target, ns=(stamp.st_atime_ns, stamp.st_mtime_ns + 1_000_000_000))
        self.assertEqual(self.hook("tool", tool="Bash", phase="after", call_id="touch"), {})

        self.hook("tool", tool="Bash", phase="before", call_id="edit")
        stamp = target.stat()
        target.write_text("modified\n")
        os.utime(target, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        actual = self.hook("tool", tool="Bash", phase="after", call_id="edit")
        self.assertIn("éxport.txt", actual.get("note", ""))
        self.assertIn("éxport.txt", self.hook("stop", answer="done").get("block", ""))

        self.hook("tool", tool="Bash", phase="before", call_id="restore")
        target.write_text("original\n")
        self.hook("tool", tool="Bash", phase="after", call_id="restore")
        self.assertEqual(self.run_task("card", "set", stdin=CARD).returncode, 0)
        self.assertEqual(self.hook("stop", answer="done"), {})

    def test_SHOULD_clear_a_direct_edit_restored_to_preexisting_dirty_content_at_stop(self):
        target = self.repo / "README.md"
        target.write_text("the user's preexisting change\n")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Edit", paths=["README.md"], phase="before", call_id="edit")
        target.write_text("the agent's change\n")
        actual = self.hook("tool", tool="Edit", paths=["README.md"], phase="after", call_id="edit")
        self.assertIn("README.md", actual.get("note", ""))

        target.write_text("the user's preexisting change\n")

        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_block_deletion_until_an_untracked_file_is_restored(self):
        target = self.repo / "notes.txt"
        target.write_text("preexisting\n")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="delete")
        target.unlink()
        self.hook("tool", tool="Bash", phase="after", call_id="delete")
        self.assertIn("notes.txt", self.hook("stop", answer="done").get("block", ""))

        self.hook("tool", tool="Write", paths=["notes.txt"], phase="before", call_id="readd")
        target.write_text("preexisting\n")
        self.hook("tool", tool="Write", paths=["notes.txt"], phase="after", call_id="readd")

        self.assertEqual(self.run_task("card", "set", stdin=CARD).returncode, 0)
        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_block_a_clean_tracked_deletion_until_restored(self):
        target = self.repo / "README.md"
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="delete")

        target.unlink()

        actual = self.hook("tool", tool="Bash", phase="after", call_id="delete")
        self.assertIn("README.md", actual.get("note", ""))
        self.assertIn("README.md", self.hook("stop", answer="done").get("block", ""))

        self.hook("tool", tool="Write", paths=["README.md"], phase="before", call_id="restore")
        target.write_text("readme\n")
        self.hook("tool", tool="Write", paths=["README.md"], phase="after", call_id="restore")
        self.assertEqual(self.run_task("card", "set", stdin=CARD).returncode, 0)
        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_ignore_a_commit_that_leaves_existing_file_contents_unchanged(self):
        target = self.repo / "notes.txt"
        target.write_text("preexisting\n")
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="commit")
        subprocess.run(["git", "add", "notes.txt"], cwd=self.repo, env=self.env, check=True)
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture"],
            cwd=self.repo,
            env=self.env,
            check=True,
        )

        self.assertEqual(self.hook("tool", tool="Bash", phase="after", call_id="commit"), {})
        self.assertEqual(self.hook("stop", answer="no file edit"), {})

    def test_SHOULD_detect_permission_changes_without_a_timestamp_change(self):
        target = self.repo / "notes.txt"
        target.write_text("preexisting\n")
        target.chmod(0o644)
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="chmod")

        target.chmod(0o600)

        actual = self.hook("tool", tool="Bash", phase="after", call_id="chmod")
        self.assertIn("notes.txt", actual.get("note", ""))
        self.assertIn("notes.txt", self.hook("stop", answer="done").get("block", ""))

    def test_SHOULD_attribute_a_change_that_makes_a_dirty_file_unreadable(self):
        target = self.repo / "notes.txt"
        target.write_text("preexisting\n")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="chmod")

        target.chmod(0)

        actual = self.hook("tool", tool="Bash", phase="after", call_id="chmod")
        self.assertIn("notes.txt", actual.get("note", ""))
        self.assertIn("notes.txt", self.hook("stop", answer="done").get("block", ""))

    def test_SHOULD_keep_tracking_other_writes_with_an_unreadable_dirty_file(self):
        target = self.repo / "unreadable.txt"
        target.write_text("preexisting\n")
        target.chmod(0)
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="write")

        (self.repo / "notes.txt").write_text("new\n")

        actual = self.hook("tool", tool="Bash", phase="after", call_id="write")
        self.assertIn("notes.txt", actual.get("note", ""))
        self.assertNotIn("unreadable.txt", actual.get("note", ""))

    def test_SHOULD_track_symlink_retargeting_instead_of_following_its_target(self):
        other = Path(self.tmp.name) / "other.txt"
        other.write_bytes(self.proof.read_bytes())
        stamp = self.proof.stat()
        os.utime(other, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        link = self.repo / "alias"
        link.symlink_to(self.proof)
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="retarget")

        link.unlink()
        link.symlink_to(other)

        actual = self.hook("tool", tool="Bash", phase="after", call_id="retarget")
        self.assertIn("alias", actual.get("note", ""))
        self.assertIn("alias", self.hook("stop", answer="done").get("block", ""))

    def test_SHOULD_detect_replacing_a_symlink_with_a_file_of_the_same_contents(self):
        link = self.repo / "alias"
        link.symlink_to(self.proof)
        stamp = self.proof.stat()
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="replace")

        link.unlink()
        link.write_bytes(self.proof.read_bytes())
        os.utime(link, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))

        actual = self.hook("tool", tool="Bash", phase="after", call_id="replace")
        self.assertIn("alias", actual.get("note", ""))

    def test_SHOULD_attribute_a_direct_edit_through_a_symlink_to_its_target(self):
        (self.repo / "src").mkdir()
        (self.repo / "src/alias").symlink_to(self.repo / "README.md")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Edit", paths=["src/alias"], phase="before", call_id="edit")

        (self.repo / "README.md").write_text("edited through src/alias\n")

        actual = self.hook("tool", tool="Edit", paths=["src/alias"], phase="after", call_id="edit")
        self.assertIn("README.md", actual.get("note", ""))
        self.assertIn("README.md", self.hook("stop", answer="done").get("block", ""))

    def test_SHOULD_resolve_symlink_parents_before_dot_dot_in_direct_edits(self):
        (self.repo / "outside/nested").mkdir(parents=True)
        (self.repo / "src").mkdir()
        (self.repo / "src/link").symlink_to("../outside/nested", target_is_directory=True)
        target = self.repo / "outside/target.txt"
        target.write_text("preexisting\n")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Edit", paths=["src/link/../target.txt"], phase="before", call_id="edit")

        target.write_text("edited\n")

        actual = self.hook("tool", tool="Edit", paths=["src/link/../target.txt"], phase="after", call_id="edit")
        self.assertIn("outside/target.txt", actual.get("note", ""))
        self.assertIn("outside/target.txt", self.hook("stop", answer="done").get("block", ""))

    def test_SHOULD_parse_omp_hashline_targets_and_move_destinations(self):
        self.hook("prompt", text="edit")
        patch = "*** Begin Patch\n[src/a.py#abcd]\nPUT 1.=1:\n+new\nMV docs/new name.py\n*** End Patch"
        refused = self.hook("tool", tool="edit", paths=["src/a.py"], patch=patch, phase="before")
        self.assertIn("deny", refused)
        self.run_task("card", "set", stdin=CARD)
        result = self.hook("tool", tool="edit", paths=["src/a.py"], patch=patch, phase="after")
        self.assertIn("docs/new name.py", result.get("note", ""))

    def test_SHOULD_preserve_spaces_in_scope_entries(self):
        self.set_card(CARD.replace("src/, tests/*.py", "My Project/"))
        self.assertEqual(self.run_task("scope", "check", "My Project/file.py").returncode, 0)
        self.assertEqual(self.run_task("scope", "check", "My/file.py").returncode, 1)

    def test_SHOULD_separate_preferences_for_repositories_with_the_same_name(self):
        other = Path(self.tmp.name) / "other" / "work"
        other.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(other)], check=True, env=self.env)
        self.run_task("pref", "add", "only in the first repository")
        self.assertEqual(self.run_task("pref", "list", cwd=other).stdout, "")

    def test_SHOULD_pair_parallel_shell_snapshots_by_call_id(self):
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="one")
        self.hook("tool", tool="Bash", phase="before", call_id="two")
        (self.repo / "README.md").write_text("command one changed it")
        self.hook("tool", tool="Bash", phase="after", call_id="one")
        (self.repo / "later.py").write_text("command two changed it")
        self.assertIn("later.py", self.hook("tool", tool="Bash", phase="after", call_id="two")["note"])

    def test_SHOULD_restore_the_earliest_overlapping_shell_state_regardless_of_completion_order(self):
        for restored, should_block in (("A", False), ("B", True)):
            with self.subTest(restored=restored):
                target = self.repo / "notes.txt"
                target.write_text("A")
                self.set_card()
                self.mark("D1")
                self.mark("D2")
                self.hook("tool", tool="Bash", phase="before", call_id="long")
                target.write_text("B")
                self.hook("tool", tool="Bash", phase="before", call_id="short")
                target.write_text("C")
                self.hook("tool", tool="Bash", phase="after", call_id="short")
                self.hook("tool", tool="Bash", phase="after", call_id="long")

                target.write_text(restored)

                actual = self.hook("stop", answer="restored")
                self.assertEqual(bool(actual.get("block")), should_block, actual)

    def test_SHOULD_ignore_an_unfinished_failed_capture_when_later_edits_restore(self):
        target = self.repo / "notes.txt"
        target.write_text("A")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="before", call_id="failed")
        target.write_text("B")
        self.hook("tool", tool="Bash", phase="before", call_id="successful")
        target.write_text("C")
        self.hook("tool", tool="Bash", phase="after", call_id="successful")

        target.write_text("B")

        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_refine_a_baseline_when_an_earlier_completed_call_already_sees_restored_content(self):
        target = self.repo / "notes.txt"
        target.write_text("A")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="long")
        target.write_text("B")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="before", call_id="short")
        target.write_text("C")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="after", call_id="short")

        target.write_text("A")
        self.hook("tool", tool="Bash", phase="after", call_id="long")

        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_restore_the_earliest_background_state_when_a_direct_edit_completes_first(self):
        for restored, should_block in (("A", False), ("B", True)):
            with self.subTest(restored=restored):
                target = self.repo / "notes.txt"
                target.write_text("A")
                self.set_card()
                self.mark("D1")
                self.mark("D2")
                self.hook("tool", tool="Bash", phase="before", call_id="background")
                self.hook("tool", tool="Bash", phase="after", call_id="background", background=True)
                target.write_text("B")
                self.hook("tool", tool="Edit", paths=["notes.txt"], phase="before", call_id="direct")
                target.write_text("C")
                self.hook("tool", tool="Edit", paths=["notes.txt"], phase="after", call_id="direct")
                self.hook("tool", tool="Bash", phase="complete", call_id="background")

                target.write_text(restored)

                actual = self.hook("stop", answer="restored")
                self.assertEqual(bool(actual.get("block")), should_block, actual)

    def test_SHOULD_keep_a_clean_shell_baseline_unknown_when_a_later_capture_observes_edits(self):
        for restored, should_block in (("readme\n", False), ("B", True)):
            with self.subTest(restored=restored):
                target = self.repo / "README.md"
                target.write_text("readme\n")
                self.set_card()
                self.mark("D1")
                self.mark("D2")
                self.hook("tool", tool="Bash", phase="before", call_id="long")
                target.write_text("B")
                self.hook("tool", tool="Edit", paths=["README.md"], phase="before", call_id="short")
                target.write_text("C")
                self.hook("tool", tool="Edit", paths=["README.md"], phase="after", call_id="short")
                self.hook("tool", tool="Bash", phase="after", call_id="long")

                target.write_text(restored)

                actual = self.hook("stop", answer="restored")
                self.assertEqual(bool(actual.get("block")), should_block, actual)

    def test_SHOULD_keep_an_absent_shell_baseline_unknown_when_a_later_capture_observes_a_new_file(self):
        target = self.repo / "notes.txt"
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="long")
        target.write_text("B")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="before", call_id="short")
        target.write_text("C")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="after", call_id="short")
        self.hook("tool", tool="Bash", phase="after", call_id="long")

        target.unlink()

        self.assertEqual(self.hook("stop", answer="restored"), {})
        target.write_text("B")
        self.assertIn("notes.txt", self.hook("stop", answer="intermediate").get("block", ""))

    def test_SHOULD_preserve_direct_baselines_for_ignored_files_during_a_shell_call(self):
        (self.repo / ".gitignore").write_text("notes.txt\n")
        target = self.repo / "notes.txt"
        target.write_text("A")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="long")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="before", call_id="direct")

        target.write_text("B")

        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="after", call_id="direct")
        self.hook("tool", tool="Bash", phase="after", call_id="long")
        self.assertIn("notes.txt", self.hook("stop", answer="changed").get("block", ""))
        target.write_text("A")
        self.assertEqual(self.run_task("card", "set", stdin=CARD).returncode, 0)
        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_retain_direct_creation_of_an_initially_absent_ignored_file(self):
        (self.repo / ".gitignore").write_text("notes.txt\n")
        target = self.repo / "notes.txt"
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="long")
        self.hook("tool", tool="Write", paths=["notes.txt"], phase="before", call_id="direct")
        target.write_text("new content")
        self.hook("tool", tool="Write", paths=["notes.txt"], phase="after", call_id="direct")

        self.hook("tool", tool="Bash", phase="after", call_id="long")

        self.assertIn("notes.txt", self.hook("stop", answer="changed").get("block", ""))
        target.unlink()
        self.assertEqual(self.run_task("card", "set", stdin=CARD).returncode, 0)
        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_preserve_direct_baselines_for_git_metadata_during_a_shell_call(self):
        target = self.repo / ".git/config"
        original = target.read_text()
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="long")
        self.hook("tool", tool="Edit", paths=[".git/config"], phase="before", call_id="direct")

        target.write_text(original + "\n[probe]\n    flag = true\n")

        self.hook("tool", tool="Edit", paths=[".git/config"], phase="after", call_id="direct")
        self.hook("tool", tool="Bash", phase="after", call_id="long")
        self.assertIn(".git/config", self.hook("stop", answer="changed").get("block", ""))
        target.write_text(original)
        self.assertEqual(self.run_task("card", "set", stdin=CARD).returncode, 0)
        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_preserve_direct_baselines_for_index_flags_that_hide_worktree_changes(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                target = self.repo / "README.md"
                target.write_text("readme\n")
                subprocess.run(
                    ["git", "update-index", "--no-assume-unchanged", "README.md"],
                    cwd=self.repo,
                    env=self.env,
                    check=True,
                )
                subprocess.run(
                    ["git", "update-index", "--no-skip-worktree", "README.md"], cwd=self.repo, env=self.env, check=True
                )
                subprocess.run(["git", "update-index", flag, "README.md"], cwd=self.repo, env=self.env, check=True)
                self.set_card()
                self.mark("D1")
                self.mark("D2")
                self.hook("tool", tool="Bash", phase="before", call_id="long")
                self.hook("tool", tool="Edit", paths=["README.md"], phase="before", call_id="direct")

                target.write_text("unresolved direct edit\n")

                self.hook("tool", tool="Edit", paths=["README.md"], phase="after", call_id="direct")
                self.hook("tool", tool="Bash", phase="after", call_id="long")
                self.assertIn("README.md", self.hook("stop", answer="changed").get("block", ""))
                target.write_text("readme\n")
                self.assertEqual(self.run_task("card", "set", stdin=CARD).returncode, 0)
                self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_keep_capture_time_baselines_when_index_visibility_changes(self):
        for flag, clear in (("--assume-unchanged", "--no-assume-unchanged"), ("--skip-worktree", "--no-skip-worktree")):
            with self.subTest(flag=flag):
                subprocess.run(
                    ["git", "update-index", "--no-assume-unchanged", "README.md"],
                    cwd=self.repo,
                    env=self.env,
                    check=True,
                )
                subprocess.run(
                    ["git", "update-index", "--no-skip-worktree", "README.md"], cwd=self.repo, env=self.env, check=True
                )
                target = self.repo / "README.md"
                target.write_text("A")
                subprocess.run(["git", "update-index", flag, "README.md"], cwd=self.repo, env=self.env, check=True)
                self.set_card()
                self.mark("D1")
                self.mark("D2")
                self.hook("tool", tool="Bash", phase="before", call_id="long")
                self.hook("tool", tool="Edit", paths=["README.md"], phase="before", call_id="direct")
                target.write_text("B")
                self.hook("tool", tool="Edit", paths=["README.md"], phase="after", call_id="direct")

                subprocess.run(["git", "update-index", clear, "README.md"], cwd=self.repo, env=self.env, check=True)
                self.hook("tool", tool="Bash", phase="after", call_id="long")
                target.write_text("A")

                self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_keep_capture_time_baselines_when_ignored_content_becomes_visible(self):
        ignore = self.repo / ".gitignore"
        ignore.write_text("notes.txt\n")
        target = self.repo / "notes.txt"
        target.write_text("A")
        self.set_card(CARD.replace("src/, tests/*.py", "src/, tests/*.py, .gitignore"))
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="long")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="before", call_id="direct")
        target.write_text("B")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="after", call_id="direct")

        ignore.write_text("")
        self.hook("tool", tool="Bash", phase="after", call_id="long")
        target.write_text("A")

        self.assertEqual(self.hook("stop", answer="restored"), {})

    def test_SHOULD_discard_captures_without_frozen_discovery_exclusions(self):
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="old")
        state_path = next(self.store.glob("*/state.json"))
        state = json.loads(state_path.read_text())
        turn = state["turns"]["s1"]
        turn["snapshot_version"] = 3
        turn["pending"]["old"]["excluded"] = turn["pending"]["old"].pop("domain")["excluded"]
        turn["background"]["old-background"] = dict(turn["pending"]["old"])
        state_path.write_text(json.dumps(state))

        self.assertEqual(self.hook("tool", tool="Bash", phase="after", call_id="old"), {})
        self.assertEqual(self.hook("stop", answer="unchanged"), {})
        state = json.loads(state_path.read_text())
        self.assertNotIn("old-background", state["turns"]["s1"]["background"])
        card = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual([item["status"] for item in card["done"]], ["checked", "checked"])

    def test_SHOULD_include_a_staged_rename_source_in_scope_checks(self):
        target = self.repo / "outside.txt"
        target.write_text("A")
        subprocess.run(["git", "add", "outside.txt"], cwd=self.repo, env=self.env, check=True)
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture"],
            cwd=self.repo,
            env=self.env,
            check=True,
        )
        (self.repo / "src").mkdir()
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Bash", phase="before", call_id="move")

        subprocess.run(["git", "mv", "outside.txt", "src/moved.txt"], cwd=self.repo, env=self.env, check=True)

        actual = self.hook("tool", tool="Bash", phase="after", call_id="move")
        self.assertIn("outside.txt", actual.get("note", ""))
        self.assertIn("outside.txt", self.hook("stop", answer="done").get("block", ""))

    def test_SHOULD_ignore_staging_a_preexisting_rename_without_content_changes(self):
        (self.repo / "renamed.md").write_bytes((self.repo / "README.md").read_bytes())
        (self.repo / "README.md").unlink()
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="stage")

        subprocess.run(["git", "add", "--all"], cwd=self.repo, env=self.env, check=True)

        self.assertEqual(self.hook("tool", tool="Bash", phase="after", call_id="stage"), {})
        self.assertEqual(self.hook("stop", answer="no content changes"), {})

    def test_SHOULD_discard_old_snapshot_formats_without_losing_the_card(self):
        target = self.repo / "notes.txt"
        target.write_text("A")
        self.set_card()
        self.mark("D1")
        state_path = next(self.store.glob("*/state.json"))
        state = json.loads(state_path.read_text())
        turn = state["turns"]["s1"]
        turn.pop("snapshot_version", None)
        turn["pending"] = {"old-call": {"notes.txt": "U1:1"}}
        turn["background"] = {"old-job": {"notes.txt": "U1:1"}}
        state_path.write_text(json.dumps(state))
        self.hook("tool", tool="Bash", phase="before", call_id="new-call")

        target.write_text("B")

        actual = self.hook("tool", tool="Bash", phase="after", call_id="new-call")
        self.assertIn("notes.txt", actual.get("note", ""))
        card = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual(card["done"][0]["status"], "checked")

    def test_SHOULD_upgrade_versioned_scalar_baselines_without_losing_completed_checks(self):
        target = self.repo / "notes.txt"
        target.write_text("A")
        self.set_card()
        self.mark("D1")
        self.mark("D2")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="before", call_id="old")
        target.write_text("B")
        self.hook("tool", tool="Edit", paths=["notes.txt"], phase="after", call_id="old")
        state_path = next(self.store.glob("*/state.json"))
        state = json.loads(state_path.read_text())
        turn = state["turns"]["s1"]
        turn["snapshot_version"] = 1
        turn["originals"] = {path: saved["state"] for path, saved in turn["originals"].items()}
        state_path.write_text(json.dumps(state))

        actual = self.hook("stop", answer="still changed")

        self.assertIn("notes.txt", actual.get("block", ""))
        card = json.loads(self.run_task("card", "show", "--json").stdout)
        self.assertEqual([item["status"] for item in card["done"]], ["checked", "checked"])

    def test_SHOULD_detect_untracked_deletion_and_readdition(self):
        self.set_card()
        target = self.repo / "éxport.txt"
        target.write_text("old")
        self.hook("tool", tool="Bash", phase="before", call_id="delete")
        target.unlink()
        self.assertIn("éxport.txt", self.hook("tool", tool="Bash", phase="after", call_id="delete")["note"])
        self.hook("tool", tool="Bash", phase="before", call_id="add")
        target.write_text("new")
        self.assertIn("éxport.txt", self.hook("tool", tool="Bash", phase="after", call_id="add")["note"])
        self.assertIn("D1", self.hook("stop", answer="done")["block"])

    def test_SHOULD_resolve_a_symlink_named_in_scope(self):
        (self.repo / "src").mkdir()
        (self.repo / "alias").symlink_to(self.repo / "src", target_is_directory=True)
        self.set_card(CARD.replace("src/, tests/*.py", "alias/"))
        self.assertEqual(self.run_task("scope", "check", "alias/éxport.py").returncode, 0)

    def test_SHOULD_share_preferences_between_worktrees_of_one_repository(self):
        other = Path(self.tmp.name) / "branch"
        subprocess.run(
            ["git", "-C", str(self.repo), "worktree", "add", "-qb", "test", str(other)], check=True, env=self.env
        )
        self.run_task("pref", "add", "one repository rule")
        self.assertIn("one repository rule", self.run_task("pref", "list", cwd=other).stdout)

    def test_SHOULD_capture_codex_shell_changes_with_tool_use_id(self):
        self.set_card()
        base = {"session_id": "s1", "cwd": str(self.repo), "tool_name": "Bash", "tool_use_id": "c1"}
        self.hook("codex", **base, hook_event_name="PreToolUse", tool_input={"command": "write file"})
        (self.repo / "README.md").write_text("changed")
        result = self.hook("codex", **base, hook_event_name="PostToolUse", tool_input={"command": "write file"})
        self.assertIn("README.md", result["hookSpecificOutput"]["additionalContext"])

    def test_SHOULD_settle_claude_background_shells_through_get_task(self):
        self.set_card()
        base = {"session_id": "s1", "cwd": str(self.repo), "tool_use_id": "c1", "tool_name": "Bash"}
        subagent = self.hook("claude", **base, agent_id="a1", hook_event_name="PreToolUse", tool_input={})
        self.assertEqual(subagent, {})
        self.hook("claude", **base, hook_event_name="PreToolUse", tool_input={"command": "job"})
        started = {"stdout": "", "stderr": "", "interrupted": False, "backgroundTaskId": "job-1"}
        self.hook("claude", **base, hook_event_name="PostToolUse", tool_input={}, tool_response=started)
        (self.repo / "README.md").write_text("changed")
        done = self.hook(
            "claude",
            session_id="s1",
            cwd=str(self.repo),
            tool_use_id="c2",
            tool_name="GetTask",
            hook_event_name="PostToolUse",
            tool_input={"taskId": "job-1"},
            tool_response={"taskId": "job-1", "status": "completed"},
        )
        self.assertIn("README.md", done["hookSpecificOutput"]["additionalContext"])

    def test_SHOULD_preserve_concurrent_session_registrations(self):
        with ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(lambda i: self.hook("prompt", session=f"s{i}", text="hi"), range(10)))
        state = json.loads(next(self.store.glob("*/state.json")).read_text())
        self.assertEqual(len(state["sessions"]), 10)

    def test_SHOULD_manage_preferences_while_multiple_sessions_are_active(self):
        self.hook("prompt", session="a", text="one")
        self.hook("prompt", session="b", text="two")
        added = self.run_task("pref", "add", "shared repository rule")
        self.assertEqual(added.returncode, 0, added.stderr)
        self.assertIn("shared repository rule", self.run_task("pref", "list").stdout)

    def test_SHOULD_read_cards_without_write_access_or_creating_a_store(self):
        self.set_card()
        lock = next(self.store.glob("*/.lock"))
        lock.chmod(0o444)
        shown = self.run_task("card", "show", "--session", "s1")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("D1", self.run_task("status", "--session", "s1").stdout)
        self.assertEqual(self.run_task("scope", "check", "src/a.py", "--session", "s1").returncode, 0)
        self.assertEqual(self.run_task("pref", "list").returncode, 0)
        self.assertEqual(self.run_task("steering").returncode, 0)
        empty = Path(self.tmp.name) / "absent-store"
        self.env["AGENT_TASK_DIR"] = str(empty)
        self.assertEqual(self.run_task("pref", "list").returncode, 0)
        self.assertFalse(empty.exists())

    def test_SHOULD_track_background_shell_writes_at_completion_across_prompts(self):
        self.set_card()
        self.hook("tool", tool="bash", phase="before", call_id="async-1")
        self.hook("tool", tool="bash", phase="after", call_id="async-1", background=True)
        self.hook("prompt", text="keep going")
        (self.repo / "README.md").write_text("background command changed it")
        self.assertEqual(self.hook("tool", tool="Read", paths=["README.md"]), {})
        complete = self.hook("tool", tool="bash", phase="complete", call_id="async-1")
        self.assertIn("README.md", complete.get("note", ""))
        self.assertIn("D1", self.hook("stop", answer="done")["block"])
        self.hook("prompt", text="explain the result")
        (self.repo / "README.md").write_text("the user now changes it")
        self.assertEqual(self.hook("tool", tool="bash", phase="complete", call_id="async-1"), {})
        self.assertEqual(self.hook("stop", answer="explained"), {})

    def test_SHOULD_accept_background_completion_before_the_start_result(self):
        self.set_card()
        self.hook("tool", tool="eval", phase="before", call_id="fast-job")
        (self.repo / "README.md").write_text("finished quickly")
        self.assertIn("README.md", self.hook("tool", tool="eval", phase="complete", call_id="fast-job")["note"])
        self.hook("tool", tool="eval", phase="after", call_id="fast-job", background=True)
        state = json.loads(next(self.store.glob("*/state.json")).read_text())
        self.assertFalse(state["turns"]["s1"].get("background"))

    def test_SHOULD_complete_a_background_shell_by_its_task_id(self):
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="bash-call")
        self.hook("tool", tool="Bash", phase="after", call_id="bash-call", background=True, background_id="job-1")
        self.hook("prompt", text="keep going")
        (self.repo / "README.md").write_text("background write")
        complete = self.hook("tool", tool="Bash", phase="complete", call_id="get-task-call", background_id="job-1")
        self.assertIn("README.md", complete.get("note", ""))
        self.assertIn("D1", self.hook("stop", answer="done")["block"])
        self.hook("prompt", text="explain")
        (self.repo / "README.md").write_text("user write after completion")
        self.assertEqual(
            self.hook("tool", tool="Bash", phase="complete", call_id="bash-call", background_id="job-1"), {}
        )
        self.assertEqual(self.hook("stop", answer="explained"), {})

    def test_SHOULD_report_shell_writes_at_background_handoff(self):
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="bash-call")
        (self.repo / "README.md").write_text("wrote before handoff")
        handoff = self.hook("tool", tool="Bash", phase="after", call_id="bash-call", background=True)
        self.assertIn("README.md", handoff.get("note", ""))
        self.hook("prompt", text="keep going")
        self.assertEqual(self.hook("tool", tool="Bash", phase="complete", call_id="bash-call"), {})
        self.assertEqual(self.hook("stop", answer="explained"), {})

    def test_SHOULD_observe_final_response_bound_shell_writes_at_stop(self):
        self.set_card()
        self.hook("tool", tool="Bash", phase="before", call_id="bash-call")
        self.hook("tool", tool="Bash", phase="after", call_id="bash-call", background=True, until_stop=True)
        (self.repo / "README.md").write_text("wrote after handoff, before final response")
        stopped = self.hook("stop", answer="done")
        self.assertIn("README.md", stopped.get("block", ""))
        self.assertIn("D1", stopped.get("block", ""))
        # The Stop's own sample of that shell delivers no scope note, so the ledger counts none.
        self.assertNotIn("scope-note", self.guard_counts())
        self.hook("prompt", text="new turn after background process ended")
        (self.repo / "README.md").write_text("user changed it")
        self.assertEqual(self.hook("stop", answer="explained"), {})

    def guard_counts(self) -> dict[str, list[str]]:
        result = self.run_task("guards")
        self.assertEqual(result.returncode, 0, result.stderr)
        return {line.split()[0]: line.split()[1:] for line in result.stdout.splitlines()[2:] if line.strip()}

    def test_WHEN_guards_report_SHOULD_judge_each_fire_by_the_sessions_next_check(self):
        self.hook("prompt", text="add an export button")
        self.assertIn("deny", self.hook("tool", tool="Edit", paths=["src/app.py"], phase="before"))
        self.set_card()
        self.hook("tool", tool="Edit", paths=["docs/x.md"])
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "x.md").write_text("x\n")
        for item in ("D1", "D2"):
            self.mark(item)
        self.assertIn("block", self.hook("stop", answer="done"))
        # The unchanged rewrite goes through unsent: it judges the send-back as repeated without counting as a fire.
        self.assertEqual(self.hook("stop", answer="done"), {})
        self.run_task("scope", "add", "docs/x.md", "--reason", "the button needs a doc link")
        self.assertEqual(self.hook("stop", answer="done"), {})
        # Empty answer does not log format:*; rewrite repeats the first fire without counting as one.
        self.hook("evidence", answer="", prompt="check", active=True)
        for answer, rewrite in (("Should I push?", False), ("Should I push?", True), ("Want me to push?", False)):
            self.hook("evidence", answer=answer, prompt="check", active=True, rewrite=rewrite)

        counts = self.guard_counts()

        # fires, cleared, repeated, rejected, pending
        self.assertEqual(counts["card-refusal"], ["1", "-", "-", "-", "-"])
        self.assertEqual(counts["scope-note"], ["1", "0", "1", "0", "0"])
        self.assertEqual(counts["stop-sendback"], ["1", "0", "1", "0", "0"])
        self.assertEqual(counts["format:question"], ["2", "0", "1", "0", "1"])

    def test_WHEN_findings_repeat_or_cross_handoffs_SHOULD_count_only_matching_resolutions(self):
        self.set_card()
        self.hook(
            "evidence",
            findings=[
                {"anchor": "src/export.py:2", "concern": "Empty exports crash"},
                {"anchor": "src/export.py:2", "concern": "Empty exports crash"},
                {"anchor": "src/export.py:9", "concern": "The header row is missing"},
            ],
        )
        # Another card raises its own F1 in the same second; resolving s1's F1 must not clear it.
        self.hook("prompt", text="review the importer", session="s3")
        self.run_task("card", "set", "--session", "s3", stdin=CARD)
        self.hook(
            "evidence", session="s3", findings=[{"anchor": "src/import.py:1", "concern": "Imports drop blank rows"}]
        )
        self.run_task("finding", "resolve", "F1", "--fixed", "handled empty export", "--session", "s1")
        # The card moves to s2, which resolves F2: the finding belongs to the card, not the session.
        self.run_task("handoff", "save", "review", "--session", "s1", stdin="State: F2 open\n")
        self.run_task("card", "clear", "--session", "s1")
        self.hook("prompt", text="continue review", session="s2")
        self.run_task("handoff", "resume", "review", "--session", "s2")
        self.run_task("finding", "resolve", "F2", "--rejected", "header written at line 3", "--session", "s2")
        self.hook("evidence", session="s2", findings=[{"anchor": "src/export.py:2", "concern": "Empty exports crash"}])

        self.assertEqual(self.guard_counts()["review-finding"], ["3", "1", "0", "1", "1"])

        self.hook("prompt", text="continue in parallel", session="s4")
        self.run_task("handoff", "resume", "review", "--session", "s4")
        for session, anchor, concern in (
            ("s2", "src/export.py:12", "Exports truncate the last row"),
            ("s4", "src/import.py:12", "Imports repeat the first row"),
        ):
            self.hook("evidence", session=session, findings=[{"anchor": anchor, "concern": concern}])
        self.run_task("finding", "resolve", "F3", "--fixed", "fixed truncation", "--session", "s2")

        other = json.loads(self.run_task("card", "show", "--json", "--session", "s4").stdout)
        self.assertEqual(other["findings"][-1]["status"], "open")
        self.assertEqual(self.guard_counts()["review-finding"], ["5", "2", "0", "1", "2"])

        ledger = self.store / "guards.jsonl"
        entries = [json.loads(line) for line in ledger.read_text().splitlines()]
        for entry in entries:
            if entry["guard"] == "review-finding":
                entry.pop("finding", None)
        ledger.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
        self.assertEqual(self.guard_counts()["review-finding"], ["5", "0", "0", "0", "5"])

    @unittest.skipIf(os.geteuid() == 0, "root bypasses directory write permissions")
    def test_WHEN_finding_persistence_fails_SHOULD_not_log_fire_or_resolution(self):
        self.set_card()
        self.hook("evidence", findings=[{"anchor": "src/export.py:2", "concern": "Empty exports crash"}])
        stored = json.loads(self.run_task("card", "show", "--json", "--session", "s1").stdout)
        directory = next(self.store.glob("work-*"))
        permissions = directory.stat().st_mode & 0o777
        directory.chmod(0o555)
        try:
            resolved = self.run_task("finding", "resolve", "F1", "--fixed", "added guard", "--session", "s1")
            self.assertNotEqual(resolved.returncode, 0)
            self.assertEqual(json.loads(self.run_task("card", "show", "--json", "--session", "s1").stdout), stored)
            self.assertEqual(self.guard_counts()["review-finding"], ["1", "0", "0", "0", "1"])

            data = {
                "cwd": str(self.repo),
                "session": "s1",
                "findings": [{"anchor": "src/export.py:9", "concern": "The header is missing"}],
            }
            raised = self.run_task("hook", "evidence", "--harness", "test", "--input", json.dumps(data))
            self.assertNotEqual(raised.returncode, 0)
            self.assertEqual(json.loads(self.run_task("card", "show", "--json", "--session", "s1").stdout), stored)
            self.assertEqual(self.guard_counts()["review-finding"], ["1", "0", "0", "0", "1"])
        finally:
            directory.chmod(permissions)

        resolved = self.run_task("finding", "resolve", "F1", "--fixed", "added guard", "--session", "s1")
        self.assertEqual(resolved.returncode, 0, resolved.stderr)
        self.hook("evidence", findings=data["findings"])
        self.assertEqual(self.guard_counts()["review-finding"], ["2", "1", "0", "0", "1"])

    def test_WHEN_a_mod_logs_a_guard_fire_SHOULD_count_it_and_list_its_detail(self):
        logged = self.run_task(
            "guard", "log", "sop-guard:secret", "--detail", "pass show work/token\u2028", "--session", "s9"
        )
        self.assertEqual(logged.returncode, 0, logged.stderr)

        self.assertEqual(self.guard_counts()["sop-guard:secret"], ["1", "-", "-", "-", "-"])
        listed = self.run_task("guards", "sop-guard:secret").stdout
        self.assertIn('"pass show work/token\u2028"', listed)

    def board(self) -> str:
        result = self.run_task("board")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_WHEN_turns_end_SHOULD_show_what_each_session_waits_on_across_worktrees(self):
        self.set_card()
        self.hook("stop", answer="Checked: none\n\nOpen:\n- CI token missing")
        self.assertRegex(self.board(), r"blocked +.*work +test s1 .*CI token missing")

        self.hook("prompt", text="next")
        self.hook("stop", answer="Paused here.")
        self.assertRegex(self.board(), r"unfinished +.*work +test s1 .*open: D1, D2")

        self.hook("prompt", text="go")
        self.hook("tool", tool="Edit", paths=["src/app.py"])
        self.assertIn("block", self.hook("stop", answer="done"))
        working = self.board()
        self.assertIn("Nothing needs you.", working)
        self.assertRegex(working, r"Working · 1: .*work \(test")

        # A Stop hook above intent-guard sends the answer back after its status was recorded: the session works on.
        self.hook("stop", answer="Fixed.\n\nOpen: none\n\nRejected F2: the header exists at src/a.py:3.")
        self.assertNotRegex(self.board(), r"blocked")
        self.hook("stop", answer="Open: Nothing exercises the Windows path; no Windows host here.")
        self.assertRegex(self.board(), r"blocked +.*Nothing exercises the Windows path")
        self.hook("sentback")
        self.assertRegex(self.board(), r"Working · 1: .*work \(test")

        self.hook("stop", answer="Decision needed: keep CSV only, or add XLSX too? [S1]")
        self.assertRegex(self.board(), r"question +.*keep CSV only, or add XLSX too\?")

        self.hook("prompt", text="csv only")
        self.mark("D1")
        self.run_task("block", "D2", "--reason", "needs the staging bucket", "--session", "s1")
        self.hook("stop", answer="Done.")
        self.assertRegex(self.board(), r"blocked +.*D2: needs the staging bucket")

        self.mark("D2")
        self.hook("stop", answer="Done.")
        other = Path(self.tmp.name) / "other"
        other.mkdir()
        self.hook("prompt", text="what is this repo", session="s2", cwd=str(other))
        self.hook("stop", answer="It is empty.", session="s2", cwd=str(other))
        board = self.board()

        self.assertRegex(board, r"ready +.*work +test s1 .*Add the export button")
        self.assertRegex(board, r"Replied · 1: .*other \(test")
        # A session start sends no typed text, so it is not work in progress.
        self.hook("prompt", text="", session="s3", cwd=str(other))
        self.assertNotIn("Working", self.board())

        # A prompt that answered the last report but never ended a turn, older than six hours: the report is stale.
        state_path = next(self.store.glob("work-*/state.json"))
        state = json.loads(state_path.read_text())
        old = datetime.now(timezone.utc).timestamp() - 7 * 3600
        state["reports"]["s1"]["time"] = old - 60
        state["prompts"]["s1"] = old
        state_path.write_text(json.dumps(state))
        self.assertNotIn(" s1 ", self.board())

    def handoff(self, *args: str, stdin: str = "", cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return self.run_task("handoff", *args, stdin=stdin, cwd=cwd)

    def test_WHEN_a_task_moves_to_a_new_session_SHOULD_restore_its_card_and_item_statuses(self):
        self.set_card()
        self.mark("D1", "button verified")
        saved = self.handoff("save", "export", "--session", "s1", stdin="Approvals: commit\nState: button added\n")
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.hook("prompt", text="continue export", session="s2")

        resumed = self.handoff("resume", "export", "--session", "s2")

        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertIn("Approvals: commit", resumed.stdout)
        card = json.loads(self.run_task("card", "show", "--json", "--session", "s2").stdout)
        self.assertEqual((card["goal"], card["session"]), ("Add the export button", "s2"))
        self.assertEqual([item["status"] for item in card["done"]], ["checked", "open"])
        again = self.handoff("resume", "export", "--session", "s2")
        self.assertIn("already has a card", again.stderr)

    def test_WHEN_a_save_cannot_tell_which_session_SHOULD_refuse_before_touching_saved_versions(self):
        self.handoff("save", "plan", stdin="v1\n")
        self.handoff("save", "plan", stdin="v2\n")
        self.hook("prompt", text="one", session="a")
        self.hook("prompt", text="two", session="b")

        refused = self.handoff("save", "plan", stdin="v3\n")

        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual(self.handoff("show", "plan").stdout, "v2\n")
        self.assertEqual(self.handoff("show", "plan", "--prev").stdout, "v1\n")

    def test_WHEN_a_note_is_saved_again_SHOULD_keep_the_previous_version(self):
        outside = Path(self.tmp.name) / "outside-git"
        outside.mkdir()
        first = self.handoff("save", "auth-fix", stdin="goal: one", cwd=outside)
        self.assertEqual(first.stdout.strip(), self.env["AGENT_HANDOFF_DIR"] + "/global/auth-fix.md")
        self.handoff("save", "auth-fix", stdin="goal: two\n", cwd=outside)

        self.assertEqual(self.handoff("show", "auth-fix", cwd=outside).stdout, "goal: two\n")
        self.assertEqual(self.handoff("show", "auth-fix", "--prev", cwd=outside).stdout, "goal: one\n")

    def test_WHEN_worktrees_share_a_repo_SHOULD_share_one_handoff_namespace(self):
        tree = Path(self.tmp.name) / "wt"
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", str(tree)], check=True, env=self.env)

        saved = self.handoff("save", "plan", stdin="state\n", cwd=tree)

        self.assertEqual(saved.stdout.strip(), self.env["AGENT_HANDOFF_DIR"] + "/work/plan.md")
        self.assertEqual(self.handoff("show", "plan").stdout, "state\n")

    def test_WHEN_listing_notes_SHOULD_show_newest_first_without_previous_versions(self):
        self.handoff("save", "older", stdin="a\n")
        self.handoff("save", "newer", stdin="b\n")
        os.utime(Path(self.env["AGENT_HANDOFF_DIR"]) / "work/older.md", (1, 1))
        self.handoff("save", "elsewhere", "--repo", "other", stdin="c\n")
        self.handoff("save", "newer", stdin="b2\n")

        local = self.handoff("list").stdout.splitlines()
        self.assertEqual([line.split()[-1] for line in local], ["newer", "older"])
        every = self.handoff("list", "--all").stdout.splitlines()
        self.assertCountEqual([line.split()[-1] for line in every], ["work/newer", "work/older", "other/elsewhere"])

    def test_WHEN_a_note_is_empty_misnamed_missing_or_large_SHOULD_refuse_or_warn(self):
        for args, stdin, message in (
            (("save", "empty"), "  \n", "empty note"),
            (("save", "../escape"), "x", "invalid topic"),
            (("save", "Upper"), "x", "invalid topic"),
            (("save", "plan\n"), "x", "invalid topic"),
            (("save", "plan.prev"), "x", "reserved"),
            (("show", "absent"), "", "no note at"),
        ):
            with self.subTest(args=args):
                result = self.handoff(*args, stdin=stdin)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
        big = self.handoff("save", "big", stdin="x" * 5000)
        self.assertEqual(big.returncode, 0, big.stderr)
        self.assertIn("keep it under 4096", big.stderr)

    @unittest.skipUnless(shutil.which("fish"), "fish is not installed")
    def test_WHEN_completing_task_arguments_SHOULD_follow_the_selected_namespace_and_session(self):
        self.handoff("save", "default-topic", stdin="default\n")
        self.handoff("save", "other-topic", "--repo", "check", stdin="other\n")
        self.run_task("card", "set", "--session", "unknown", stdin=CARD)
        self.run_task("card", "set", "--session", "chosen", stdin=CARD.replace("Scope:", "- selected outcome\nScope:"))
        bin_dir = Path(self.tmp.name) / "bin"
        bin_dir.mkdir()
        launcher = bin_dir / ",task"
        launcher.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(COMMAND))} "$@"\n')
        launcher.chmod(0o755)
        completion = REPO / "home/dot_config/fish/completions/readonly_,task.fish"
        for command, expected in (
            (",task handoff show ", ["default-topic"]),
            (",task handoff show --repo check ", ["other-topic"]),
            (",task handoff show --repo $selected ", ["other-topic"]),
            (",task check D2", ["D2\ttests cover the export"]),
            (",task check --session $selected_session D3", ["D3\tselected outcome"]),
        ):
            with self.subTest(command=command):
                script = (
                    f"source {shlex.quote(str(completion))}\n"
                    f"set -g selected check\nset -g selected_session chosen\ncomplete -C {shlex.quote(command)}"
                )
                actual = subprocess.run(
                    ["fish", "--no-config", "-c", script],
                    cwd=self.repo,
                    env={**self.env, "PATH": str(bin_dir) + os.pathsep + self.env["PATH"]},
                    capture_output=True,
                    text=True,
                    timeout=10,
                )

                self.assertEqual(actual.returncode, 0, actual.stderr)
                self.assertEqual(actual.stdout.splitlines(), expected)


class TestTaskHookLimits(unittest.TestCase):
    """WHEN a hook meets a busy worktree lock, a huge file, odd input, or an agent store path."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        patcher = mock.patch.dict(os.environ, {"AGENT_TASK_DIR": str(self.base / "store")})
        patcher.start()
        self.addCleanup(patcher.stop)
        with mock.patch.object(sys, "path", [str(COMMAND.parent), *sys.path]):
            self.task = load_module("task_limits_under_test", COMMAND)

    def run_main(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch.object(sys, "stdout", out):
            code = self.task.main(list(argv))
        return code, out.getvalue()

    def test_concurrent_handoffs_keep_notes_cards_and_previous_versions_consistent(self):
        context = multiprocessing.get_context("fork")
        signals, release = context.Queue(), context.Event()
        root = self.base / "handoffs"

        def save(label, directory):
            os.chdir(directory)
            replace, flock = os.replace, fcntl.flock
            announced = False

            def observed_replace(source, target):
                replace(source, target)
                if label == "A" and Path(target).name == "plan.md":
                    signals.put("published")
                    if not release.wait(10):
                        raise TimeoutError("second save never reached the overlapping write")

            def observed_flock(descriptor, operation):
                nonlocal announced
                try:
                    flock(descriptor, operation | fcntl.LOCK_NB)
                except BlockingIOError:
                    if not announced:
                        signals.put(label)
                        announced = True
                    flock(descriptor, operation)

            out = io.StringIO()
            with (
                mock.patch.dict(os.environ, {"AGENT_HANDOFF_DIR": str(root)}),
                mock.patch.object(os, "replace", observed_replace),
                mock.patch.object(fcntl, "flock", observed_flock),
                mock.patch.object(sys, "stdin", io.StringIO(f"note {label}\n")),
                mock.patch.object(sys, "stdout", out),
            ):
                action = label if label in ("show", "resume") else "save"
                argv = ["handoff", action, "plan", "--repo", "shared"]
                if action != "show":
                    argv.extend(["--session", label])
                code = self.task.main(argv)
            (directory / "output").write_text(out.getvalue())
            if label != "A" and not announced:
                signals.put(label)
            raise SystemExit(code)

        processes = []
        try:
            for label in ("A", "B", "show", "resume"):
                directory = self.base / label
                directory.mkdir()
                if label in ("A", "B"):
                    task = self.task.Task(directory, label)
                    task.card = {"session": label, "goal": label, "done": [], "scope": []}
                    task.save_card()
                process = context.Process(target=save, args=(label, directory))
                processes.append(process)
                process.start()
                if label == "A":
                    self.assertEqual(signals.get(timeout=10), "published")
            self.assertCountEqual([signals.get(timeout=10) for _ in range(3)], ["B", "show", "resume"])
        finally:
            release.set()
            for process in processes:
                process.join(10)
                if process.is_alive():
                    process.kill()
                    process.join()
            signals.close()
            signals.join_thread()

        self.assertEqual([process.exitcode for process in processes], [0, 0, 0, 0])
        for stem, label in (("plan", "B"), ("plan.prev", "A")):
            self.assertEqual((root / "shared" / f"{stem}.md").read_text(), f"note {label}\n")
            self.assertEqual(json.loads((root / "shared" / f"{stem}.card.json").read_text())["goal"], label)
        for reader in ("show", "resume"):
            output = (self.base / reader / "output").read_text()
            self.assertRegex(output, r"(?s)^note ([AB])\n.*Goal: \1\n")
        restored = self.task.Task(self.base / "resume", "resume").card
        self.assertIn(f"note {restored['goal']}\n", (self.base / "resume" / "output").read_text())

    def test_stalled_handoff_output_does_not_block_another_repository_save(self):
        context = multiprocessing.get_context("fork")
        signals, release = context.Queue(), context.Event()

        class StalledOutput(io.StringIO):
            def write(self, text):
                signals.put("printing")
                if not release.wait(10):
                    raise TimeoutError("writer never completed while output was stalled")
                return super().write(text)

        def show():
            with mock.patch.object(sys, "stdout", StalledOutput()):
                raise SystemExit(self.task.main(["handoff", "show", "plan", "--repo", "first"]))

        def save():
            flock = fcntl.flock

            def observed_flock(descriptor, operation):
                try:
                    flock(descriptor, operation | fcntl.LOCK_NB)
                except BlockingIOError:
                    signals.put("blocked")
                    flock(descriptor, operation)

            with (
                mock.patch.object(fcntl, "flock", observed_flock),
                mock.patch.object(sys, "stdin", io.StringIO("another note\n")),
                mock.patch.object(sys, "stderr", io.StringIO()),
            ):
                code, _ = self.run_main("handoff", "save", "plan", "--repo", "second", "--session", "writer")
            signals.put("saved")
            raise SystemExit(code)

        with mock.patch.dict(os.environ, {"AGENT_HANDOFF_DIR": str(self.base / "handoffs")}):
            with (
                mock.patch.object(sys, "stdin", io.StringIO("first note\n")),
                mock.patch.object(sys, "stderr", io.StringIO()),
            ):
                self.assertEqual(self.run_main("handoff", "save", "plan", "--repo", "first", "--session", "seed")[0], 0)
            processes = [context.Process(target=show), context.Process(target=save)]
            try:
                processes[0].start()
                self.assertEqual(signals.get(timeout=10), "printing")
                processes[1].start()
                actual = signals.get(timeout=10)
            finally:
                release.set()
                for process in processes:
                    if process.pid is not None:
                        process.join(10)
                        if process.is_alive():
                            process.kill()
                            process.join()
                signals.close()
                signals.join_thread()

        self.assertEqual([process.exitcode for process in processes], [0, 0])
        self.assertEqual(actual, "saved")

    def test_guard_ledger_over_its_limit_keeps_the_newest_half(self):
        with mock.patch.object(self.task, "GUARD_LOG_LIMIT", 4000):
            for i in range(60):
                self.task.log_guard("/w", "s1", "test", "format:question", True, i)
        path = self.base / "store" / "guards.jsonl"
        details = [json.loads(line)["detail"] for line in path.read_text().splitlines()]

        self.assertLessEqual(path.stat().st_size, 4000)
        self.assertEqual(details[-1], 59)
        self.assertEqual(details, list(range(details[0], 60)))

    def test_guard_ledger_with_torn_bytes_over_its_limit_still_logs_and_reports(self):
        path = self.base / "store" / "guards.jsonl"
        path.parent.mkdir(parents=True)
        path.write_bytes(b'{"time": 1, "caf\xc3\n' * 300)
        with mock.patch.object(self.task, "GUARD_LOG_LIMIT", 4000):
            self.task.log_guard("/w", "s1", "test", "format:question", True)

        self.assertLessEqual(path.stat().st_size, 2000)
        code, out = self.run_main("guards")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"format:question +1 ")
        # The trim kept only the newest entry, so the report says it covers from that entry, not the last 30 days.
        kept = json.loads(path.read_bytes().splitlines()[-1])["time"]
        self.assertIn(time.strftime("since %Y-%m-%d %H:%M", time.localtime(kept)), out.splitlines()[0])

    def test_hook_answers_nothing_when_the_lock_stays_busy(self):
        directory = self.task.task_dir(self.base)
        directory.mkdir(parents=True)
        with (directory / ".lock").open("a") as held, mock.patch.object(self.task, "LOCK_WAIT", 0.1):
            fcntl.flock(held, fcntl.LOCK_EX)
            code, out = self.run_main(
                "hook", "prompt", "--harness", "test", "--input", json.dumps({"cwd": str(self.base)})
            )
        self.assertEqual((code, out.strip()), (0, "{}"))

    def test_hook_treats_non_object_input_as_empty(self):
        os.chdir(self.base)
        self.addCleanup(os.chdir, REPO)
        code, _ = self.run_main("hook", "prompt", "--harness", "test", "--input", "[1, 2]")
        self.assertEqual(code, 0)

    def test_large_file_is_fingerprinted_without_reading_it(self):
        big = self.base / "weights.bin"
        big.write_bytes(b"x" * 64)
        big.chmod(0)
        self.addCleanup(big.chmod, 0o600)
        with mock.patch.object(self.task, "HASH_LIMIT", 16):
            self.assertNotIn("unreadable", self.task.file_state(big))

    def test_agent_store_and_transcripts_are_not_scratch(self):
        home = Path("/home/task-test-user")
        store = home / ".local/share/agent-tasks"
        with mock.patch.dict(os.environ, {"HOME": str(home), "AGENT_TASK_DIR": str(store)}):
            self.assertFalse(self.task.scratch(str(store / "card.json")))
            self.assertFalse(self.task.scratch(str(home / ".claude/projects/x.jsonl")))

    def test_sop_edit_catches_managed_symlinks_to_external_or_broken_targets(self):
        fake_home = self.base / "home"
        fake_home.mkdir()
        source_repo = fake_home / ".local/share/chezmoi"
        source_repo.mkdir(parents=True)
        subprocess.run(["git", "-C", str(source_repo), "init", "-q"], check=True)
        managed_file = fake_home / "AGENTS.md"
        managed_file.write_text("rules\n")
        nested_dir = fake_home / "cfg/nested"
        nested_dir.mkdir(parents=True)
        dir_sym = nested_dir / "sym"
        os.symlink(fake_home / "target_dir", dir_sym)
        (fake_home / "target_dir").mkdir()
        ext_link = fake_home / "ext-link"
        os.symlink("/etc/hosts", ext_link)
        broken_link = fake_home / "broken-link"
        os.symlink("/nonexistent/target", broken_link)
        unmanaged_link = fake_home / "alias-link"
        os.symlink(managed_file, unmanaged_link)
        src_file = source_repo / "home/AGENTS.md"
        src_file.parent.mkdir(parents=True)
        src_file.write_text("rules\n")

        fake_bin = self.base / "bin"
        fake_bin.mkdir()
        chezmoi_bin = fake_bin / "chezmoi"
        chezmoi_bin.write_text(
            "#!/bin/sh\n"
            f'if [ "$1" = "managed" ]; then printf "%s\\n%s\\n%s\\n" "{managed_file}" "{ext_link}" "{broken_link}"; exit 0; fi\n'
            f'if [ "$1" = "source-path" ] && [ $# -eq 1 ]; then printf "%s\\n" "{source_repo}"; exit 0; fi\n'
            f'if [ "$1" = "source-path" ]; then printf "%s\\n" "{src_file}"; exit 0; fi\n'
            "exit 1\n"
        )
        chezmoi_bin.chmod(0o755)
        logged: list[tuple[str, str]] = []
        env = {"HOME": str(fake_home), "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}
        with mock.patch.dict(os.environ, env):
            self.assertIn(
                "managed by chezmoi",
                self.task.tool_guards._check_sop_edit(str(ext_link), lambda *a: logged.append(a)) or "",
            )
            self.assertIn(
                "managed by chezmoi",
                self.task.tool_guards._check_sop_edit(str(broken_link), lambda *a: logged.append(a)) or "",
            )
            self.assertIn(
                "managed by chezmoi",
                self.task.tool_guards._check_sop_edit(str(unmanaged_link), lambda *a: logged.append(a)) or "",
            )
            self.assertIn(
                "managed by chezmoi",
                self.task.tool_guards._check_sop_edit(f"{dir_sym}/../AGENTS.md", lambda *a: logged.append(a)) or "",
            )
            self.assertIsNone(self.task.tool_guards._check_sop_edit(str(src_file), lambda *a: logged.append(a)))

    def test_agy_pretool_pass_decision_asks_when_outside_symlink_points_into_workspace(self):
        repo = self.base / "repo"
        repo.mkdir()
        target = repo / "a.py"
        target.write_text("ok\n")
        outside = self.base / "outside"
        (outside / "sub").mkdir(parents=True)
        (outside / "secret.txt").write_text("secret\n")
        dir_sym = repo / "dir_sym"
        os.symlink(outside / "sub", dir_sym)
        outside_link = self.base / "outside_link"
        os.symlink(target, outside_link)
        with mock.patch.object(self.task, "scratch", return_value=False):
            for raw in (str(outside_link), f"{dir_sym}/../secret.txt"):
                payload = {
                    "workspacePaths": [str(repo)],
                    "toolCall": {"name": "edit_file", "args": {"Path": raw}},
                }
                self.assertEqual(self.task._agy_pretool_pass_decision(payload, repo), {"decision": "ask"}, raw)

    def test_antigravity_pretool_lock_timeout_returns_ask_never_allow(self):
        directory = self.task.task_dir(self.base)
        directory.mkdir(parents=True)
        payload = {
            "hookEventName": "PreToolUse",
            "conversationId": "agy-lock",
            "cwd": str(self.base),
            "workspacePaths": [str(self.base)],
            "toolCall": {"id": "c1", "name": "run_command", "args": {"CommandLine": "pass show work/token"}},
        }
        with (directory / ".lock").open("a") as held, mock.patch.object(self.task, "LOCK_WAIT", 0.05):
            fcntl.flock(held, fcntl.LOCK_EX)
            code, out = self.run_main("hook", "antigravity", "--input", json.dumps(payload))
        self.assertEqual((code, json.loads(out)), (0, {"decision": "ask"}))

    def test_extract_agy_request_falls_back_on_truncated_wrapper(self):
        for content, truncated in (
            ("<USER_REQUEST>\nNo, stop that...", True),
            ("<ADDITIONAL_METADATA>\nhuge metadata...", True),
            ("Please fix X and never touch...", True),
            ("<USER_REQUEST>\nUnclosed request", False),
        ):
            self.assertEqual(
                self.task._extract_agy_request(content, "No, stop that full prompt", truncated=truncated),
                "No, stop that full prompt",
            )

    def test_agy_hook_offloads_tasks_dir_heals_preserves_and_gates_events(self):
        ramdisk = self.base / "ramdisk"
        ramdisk.mkdir()
        brain = self.base / ".gemini" / "antigravity-cli" / "brain"
        conv_a = brain / "conv-a"
        tx_a = conv_a / ".system_generated" / "logs" / "transcript.jsonl"
        tx_a.parent.mkdir(parents=True)
        tx_a.write_text("{}\n")
        tasks_a = conv_a / ".system_generated" / "tasks"

        def run_agy(payload: dict) -> dict:
            full = {"conversationId": "conv-a", "cwd": str(self.base), "workspacePaths": [str(self.base)], **payload}
            code, out = self.run_main("hook", "antigravity", "--input", json.dumps(full))
            self.assertEqual(code, 0)
            return json.loads(out)

        with (
            mock.patch.object(self.task, "_agy_ramdisk_root", return_value=ramdisk),
            mock.patch.object(self.task, "_ensure_agy_ramdisk", return_value=ramdisk),
        ):
            # Non-triggering events do not touch `.system_generated/tasks`.
            for payload in (
                {"hookEventName": "PreToolUse", "transcriptPath": str(tx_a), "toolCall": {"name": "edit_file"}},
                {"hookEventName": "PreInvocation", "transcriptPath": str(tx_a), "invocationNum": 2},
                {"hookEventName": "PostToolUse", "transcriptPath": str(tx_a), "toolCall": {"name": "run_command"}},
                {"hookEventName": "Stop", "transcriptPath": str(tx_a)},
            ):
                run_agy(payload)
            self.assertFalse(os.path.lexists(tasks_a))

            # PreToolUse(run_command) links `.system_generated/tasks` onto RAM disk while still returning allow.
            res = run_agy(
                {
                    "hookEventName": "PreToolUse",
                    "transcriptPath": str(tx_a),
                    "toolCall": {"id": "c1", "name": "run_command", "args": {"CommandLine": "echo hi"}},
                }
            )
            self.assertEqual(res, {"decision": "allow"})
            self.assertTrue(tasks_a.is_symlink())
            target_a = Path(os.readlink(tasks_a))
            self.assertEqual(target_a.parent, ramdisk)
            self.assertTrue(target_a.is_dir())

            # Resuming an old empty target dir refreshes its mtime (preventing peer >24h rmdir) and heals missing targets.
            stale_ts = time.time() - 90_000
            os.utime(target_a, (stale_ts, stale_ts))
            run_agy({"hookEventName": "PreInvocation", "transcriptPath": str(tx_a), "invocationNum": 0})
            self.assertGreater(target_a.stat().st_mtime, stale_ts + 1000)

            target_a.rmdir()
            self.assertFalse(tasks_a.exists())
            run_agy({"hookEventName": "SessionStart", "transcriptPath": str(tx_a)})
            self.assertTrue(target_a.is_dir())

        # Mount failure unlinks a dangling managed symlink and still returns allow on PreToolUse.
        target_a.rmdir()
        with (
            mock.patch.object(self.task, "_agy_ramdisk_root", return_value=ramdisk),
            mock.patch.object(self.task, "_ensure_agy_ramdisk", return_value=None),
        ):
            res = run_agy(
                {
                    "hookEventName": "PreToolUse",
                    "transcriptPath": str(tx_a),
                    "toolCall": {"id": "c2", "name": "run_command", "args": {"CommandLine": "echo hi"}},
                }
            )
            self.assertEqual(res, {"decision": "allow"})
            self.assertFalse(os.path.lexists(tasks_a))

        # Replaces empty real dir via artifactDirectoryPath; preserves non-empty real dir, foreign symlink, and unrelated paths.
        conv_empty = brain / "conv-empty"
        tasks_empty = conv_empty / ".system_generated" / "tasks"
        tasks_empty.mkdir(parents=True)
        conv_busy = brain / "conv-busy"
        tasks_busy = conv_busy / ".system_generated" / "tasks"
        tasks_busy.mkdir(parents=True)
        (tasks_busy / "task-1.log").write_text("keep\n")
        conv_foreign = brain / "conv-foreign"
        (conv_foreign / ".system_generated").mkdir(parents=True)
        foreign_target = self.base / "custom-tasks"
        foreign_target.mkdir()
        tasks_foreign = conv_foreign / ".system_generated" / "tasks"
        os.symlink(foreign_target, tasks_foreign)
        unrelated = self.base / "unrelated" / "logs" / "transcript.jsonl"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_text("{}\n")

        with (
            mock.patch.object(self.task, "_agy_ramdisk_root", return_value=ramdisk),
            mock.patch.object(self.task, "_ensure_agy_ramdisk", return_value=ramdisk),
        ):
            run_agy({"hookEventName": "SessionStart", "artifactDirectoryPath": str(conv_empty)})
            self.assertTrue(tasks_empty.is_symlink())
            run_agy({"hookEventName": "SessionStart", "artifactDirectoryPath": str(conv_busy)})
            self.assertFalse(tasks_busy.is_symlink())
            self.assertEqual((tasks_busy / "task-1.log").read_text(), "keep\n")
            run_agy({"hookEventName": "SessionStart", "artifactDirectoryPath": str(conv_foreign)})
            self.assertEqual(Path(os.readlink(tasks_foreign)), foreign_target)
            before_entries = set(ramdisk.iterdir())
            run_agy({"hookEventName": "SessionStart", "transcriptPath": str(unrelated)})
            self.assertFalse(os.path.lexists(self.base / "unrelated" / "tasks"))
            self.assertEqual(set(ramdisk.iterdir()), before_entries)

    def test_agy_ramdisk_pruning_stops_at_target_and_reclaims_active_session_on_pressure(self):
        ramdisk = self.base / "ramdisk-prune"
        ramdisk.mkdir()
        now = time.time()
        keep = ramdisk / "keep-sess"
        keep.mkdir()
        keep_stale = keep / "task-old.log"
        keep_stale.write_text("25h\n")
        os.utime(keep_stale, (now - 90_000, now - 90_000))
        keep_idle_1 = keep / "task-idle-1.log"
        keep_idle_1.write_text("idle-1\n")
        os.utime(keep_idle_1, (now - 300, now - 300))
        keep_idle_2 = keep / "task-idle-2.log"
        keep_idle_2.write_text("idle-2\n")
        os.utime(keep_idle_2, (now - 120, now - 120))
        keep_live = keep / "task-live.log"
        keep_live.write_text("live\n")
        os.utime(keep_live, (now - 5, now - 5))

        old_dir = ramdisk / "old-sess"
        old_dir.mkdir()
        old_log = old_dir / "task-1.log"
        old_log.write_text("stale\n")
        os.utime(old_log, (now - 90_000, now - 90_000))
        os.utime(old_dir, (now - 90_000, now - 90_000))

        mid_dir = ramdisk / "mid-sess"
        mid_dir.mkdir()
        mid_older = mid_dir / "task-2.log"
        mid_older.write_text("older\n")
        os.utime(mid_older, (now - 300, now - 300))
        mid_newer = mid_dir / "task-3.log"
        mid_newer.write_text("newer\n")
        os.utime(mid_newer, (now - 120, now - 120))
        mid_live = mid_dir / "task-4.log"
        mid_live.write_text("live\n")
        os.utime(mid_live, (now - 5, now - 5))

        # 1. Evicting mid_older hits TARGET_FREE_BYTES, leaving mid_newer, mid_live, and keep's idle logs untouched.
        free_values = iter([10 * 1024 * 1024, 100 * 1024 * 1024, 100 * 1024 * 1024])
        with mock.patch.object(self.task, "_free_bytes", side_effect=lambda _p: next(free_values)):
            self.task._prune_agy_ramdisk(ramdisk, "keep-sess", force=True)
        self.assertFalse(old_dir.exists())
        self.assertFalse(keep_stale.exists())
        self.assertFalse(mid_older.exists())
        self.assertTrue(mid_newer.exists())
        self.assertTrue(mid_live.exists())
        self.assertTrue(keep_idle_1.exists())
        self.assertTrue(keep_idle_2.exists())

        # 2. When pressure remains after other sessions, evicts keep's oldest >60s log until TARGET_FREE_BYTES without rmdir-ing keep.
        shutil.rmtree(mid_dir)
        free_values_2 = iter([10 * 1024 * 1024, 100 * 1024 * 1024])
        with mock.patch.object(self.task, "_free_bytes", side_effect=lambda _p: next(free_values_2)):
            self.task._prune_agy_ramdisk(ramdisk, "keep-sess", force=True)
        self.assertFalse(keep_idle_1.exists())
        self.assertTrue(keep_idle_2.exists())
        self.assertTrue(keep_live.exists())
        self.assertTrue(keep.is_dir())

    def test_agy_ensure_ramdisk_darwin_fallback_eject_timeout_and_linux_shm(self):
        fake_root = self.base / "darwin-ram"
        fake_lock = self.base / "darwin.lock"

        def completed(rc: int, out: str = "") -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess([], rc, out, "")

        # 1. macOS: diskutil non-zero falls back to hdiutil, and mount failure ejects the attached device.
        seen_argv: list[list[str]] = []

        def fake_run(argv, **kwargs):
            seen_argv.append(argv)
            if argv[0] == "diskutil" and argv[1] == "image":
                return completed(1)
            if argv[0] == "hdiutil" and argv[1] == "attach":
                return completed(0, "/dev/disk9\n")
            if argv[0] == "newfs_hfs":
                return completed(0)
            if argv[0] == "mount":
                raise subprocess.CalledProcessError(1, argv)
            if argv[0] == "diskutil" and argv[1] == "eject":
                return completed(0)
            raise AssertionError(f"unexpected argv: {argv}")

        with (
            mock.patch.object(self.task.sys, "platform", "darwin"),
            mock.patch.object(self.task, "_agy_ramdisk_root", return_value=fake_root),
            mock.patch.object(self.task.os.path, "ismount", return_value=False),
            mock.patch.object(self.task.subprocess, "run", side_effect=fake_run),
            mock.patch.object(
                self.task,
                "Path",
                side_effect=lambda p: fake_lock if str(p).endswith(".lock") else Path(p),
            ),
        ):
            self.assertIsNone(self.task._ensure_agy_ramdisk())
        self.assertEqual(
            [a[:2] for a in seen_argv],
            [["diskutil", "image"], ["hdiutil", "attach"], ["newfs_hfs", "-v"], ["mount", "-t"], ["diskutil", "eject"]],
        )
        self.assertEqual(seen_argv[-1], ["diskutil", "eject", "/dev/disk9"])

        # 2. macOS: diskutil timeout aborts immediately without falling back to hdiutil; symlink at mount_root is rejected.
        timeout_calls: list[list[str]] = []

        def fake_timeout(argv, **kwargs):
            timeout_calls.append(argv)
            raise subprocess.TimeoutExpired(argv, kwargs.get("timeout", 1))

        with (
            mock.patch.object(self.task.sys, "platform", "darwin"),
            mock.patch.object(self.task, "_agy_ramdisk_root", return_value=fake_root),
            mock.patch.object(self.task.os.path, "ismount", return_value=False),
            mock.patch.object(self.task.subprocess, "run", side_effect=fake_timeout),
            mock.patch.object(
                self.task,
                "Path",
                side_effect=lambda p: fake_lock if str(p).endswith(".lock") else Path(p),
            ),
        ):
            self.assertIsNone(self.task._ensure_agy_ramdisk())
        self.assertEqual(len(timeout_calls), 1)

        sym_root = self.base / "sym-ram"
        os.symlink(self.base, sym_root)
        with (
            mock.patch.object(self.task.sys, "platform", "darwin"),
            mock.patch.object(self.task, "_agy_ramdisk_root", return_value=sym_root),
            mock.patch.object(self.task.os.path, "ismount", return_value=False),
            mock.patch.object(self.task.subprocess, "run", side_effect=AssertionError("unexpected subprocess")),
            mock.patch.object(
                self.task,
                "Path",
                side_effect=lambda p: fake_lock if str(p).endswith(".lock") else Path(p),
            ),
        ):
            self.assertIsNone(self.task._ensure_agy_ramdisk())

        with fake_lock.open("a+") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with (
                mock.patch.object(self.task.sys, "platform", "darwin"),
                mock.patch.object(self.task, "_agy_ramdisk_root", return_value=fake_root),
                mock.patch.object(self.task.os.path, "ismount", return_value=False),
                mock.patch.object(self.task, "AGY_RAMDISK_LOCK_WAIT_S", 0.05),
                mock.patch.object(self.task.subprocess, "run", side_effect=AssertionError("unexpected subprocess")),
                mock.patch.object(
                    self.task,
                    "Path",
                    side_effect=lambda p: fake_lock if str(p).endswith(".lock") else Path(p),
                ),
            ):
                self.assertIsNone(self.task._ensure_agy_ramdisk())

        # 3. Linux: resolves symlinked /dev/shm and survives concurrent FileExistsError on mkdir.
        real_shm = self.base / "run-shm"
        real_shm.mkdir()
        linux_root = real_shm / "agy-tasks-me"
        linux_root.mkdir()
        with (
            mock.patch.object(self.task.sys, "platform", "linux"),
            mock.patch.object(self.task, "_agy_ramdisk_root", return_value=linux_root),
            mock.patch.object(self.task.os.path, "realpath", return_value=str(real_shm)),
            mock.patch.object(self.task.os.path, "ismount", side_effect=lambda p: Path(p) == real_shm),
            mock.patch.object(self.task.os, "mkdir", side_effect=FileExistsError),
        ):
            self.assertEqual(self.task._ensure_agy_ramdisk(), linux_root)


if __name__ == "__main__":
    unittest.main()
