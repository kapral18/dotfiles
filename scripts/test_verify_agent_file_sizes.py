#!/usr/bin/env python3
"""Tests for verify_agent_file_sizes.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import _test_support  # noqa: F401  (puts scripts/ on sys.path)


class VerifyAgentFileSizesTest(unittest.TestCase):
    """WHEN gating agent reference markdown against the harness view limit."""

    def _module(self):
        import verify_agent_file_sizes

        return verify_agent_file_sizes

    def test_oversized_reference_is_reported(self):
        """SHOULD flag a reference markdown file or global SOP at or over 20480 bytes."""
        m = self._module()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            ref_dir = repo / m.AGENT_TREE / "exact_skills" / "exact_k-x" / "exact_references"
            ref_dir.mkdir(parents=True)
            (repo / "home").mkdir(exist_ok=True)
            (repo / m.GLOBAL_SOP).write_text("x" * m.MAX_BYTES, encoding="utf-8")
            (ref_dir / "readonly_big.md").write_text("x" * m.MAX_BYTES, encoding="utf-8")
            (ref_dir / "readonly_small.md").write_text("x" * (m.MAX_BYTES - 1), encoding="utf-8")
            offenders = m.oversized_files(repo)
        assert [(str(path), size) for path, size in offenders] == [
            (str(m.GLOBAL_SOP), m.MAX_BYTES),
            (
                str(Path(m.AGENT_TREE) / "exact_skills" / "exact_k-x" / "exact_references" / "readonly_big.md"),
                m.MAX_BYTES,
            ),
        ]

    def test_skill_md_is_exempt(self):
        """SHOULD ignore SKILL.md files: harness skill loaders deliver them, not the view tool."""
        m = self._module()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            skill_dir = repo / m.AGENT_TREE / "exact_skills" / "exact_k-x"
            skill_dir.mkdir(parents=True)
            (skill_dir / "readonly_SKILL.md").write_text("x" * (m.MAX_BYTES * 2), encoding="utf-8")
            (skill_dir / "SKILL.md").write_text("x" * (m.MAX_BYTES * 2), encoding="utf-8")
            assert m.oversized_files(repo) == []

    def test_main_reports_offenders_and_exit_code(self):
        """SHOULD exit non-zero and name the file when the bound is crossed."""
        import contextlib
        import io

        m = self._module()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            ref_dir = repo / m.AGENT_TREE
            ref_dir.mkdir(parents=True)
            (ref_dir / "readonly_big.md").write_text("x" * m.MAX_BYTES, encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = m.main(["verify_agent_file_sizes.py", str(repo)])
        assert code == 1
        assert "readonly_big.md" in err.getvalue()

    def test_skill_contract_reports_layout_frontmatter_and_broken_refs(self):
        """SHOULD accept valid exact_k- skills and flag writable entrypoints, bad frontmatter, and broken refs."""
        m = self._module()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            skills = repo / m.AGENT_TREE / "exact_skills"
            good = skills / "exact_k-good"
            (good / "exact_references").mkdir(parents=True)
            (good / "exact_references" / "readonly_guide.md").write_text("# guide\n", encoding="utf-8")
            (good / "exact_references" / "readonly_lit.md.literal.tmpl").write_text("# lit\n", encoding="utf-8")
            (good / "exact_references" / "executable_readonly_helper.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            (good / "readonly_SKILL.md").write_text(
                '---\nname: "k-good"\ndescription: "Multi-line\n  valid skill."\ntool_version: "demo 1.2.3"\n---\n'
                "See ~/.agents/skills/k-good/references/guide.md and ~/.agents/skills/k-good/references/lit.md. "
                "Ignore references/foo.mdx.\n",
                encoding="utf-8",
            )
            bad_rw = skills / "exact_k-rw"
            bad_rw.mkdir()
            (bad_rw / "SKILL.md").write_text("---\nname: k-rw\ndescription: Writable.\n---\n", encoding="utf-8")
            bad_meta = skills / "exact_k-meta"
            (bad_meta / "exact_references").mkdir(parents=True)
            (bad_meta / "exact_references" / "readonly_inc.md.tmpl").write_text(
                '{{ includeTemplate "shared.md" . }}\n{{- /* {{ includeTemplate "ignored.md" . }} */ -}}\n',
                encoding="utf-8",
            )
            templates = repo / "home" / ".chezmoitemplates"
            templates.mkdir(parents=True)
            (templates / "shared.md").write_text("See ~/.agents/skills/k-good/references/via-tmpl.md\n")
            (repo / m.GLOBAL_SOP).write_text("See ~/.agents/skills/k-good/references/via-sop.md\n")
            (bad_meta / "readonly_SKILL.md").write_text(
                "---\nname: wrong\ndescription: null # empty\ntool_version: badversion\n---\n"
                "Load ./references/sub/missing.md, references/inc.md, ~/.agents/skills/k-meta/references/inc.md.tmpl, "
                "~/.agents/skills/k-good/readonly_SKILL.md, "
                "~/.agents/skills/k-good/references/helper.sh, and "
                "~/.agents/skills/k-good/exact_references/readonly_guide.md\n",
                encoding="utf-8",
            )
            bad_dup = skills / "exact_k-dup"
            bad_dup.mkdir()
            (bad_dup / "readonly_SKILL.md").write_text("---\nname: k-dup\ndescription: Valid.\n---\n", encoding="utf-8")
            (bad_dup / "SKILL.md").write_text("---\nname: k-dup\ndescription: Dup.\n---\n", encoding="utf-8")
            (bad_dup / "readonly_SKILL.md.literal.tmpl").write_text("dup\n", encoding="utf-8")
            bad_dir = skills / "plain"
            bad_dir.mkdir()

            errors = m.skill_contract_errors(repo)

        joined = "\n".join(errors)
        assert not any(err.startswith("home/exact_dot_agents/exact_skills/exact_k-good/") for err in errors)
        assert "foo.mdx" not in joined
        assert "ignored.md" not in joined
        assert "exact_k-rw" in joined and "readonly_SKILL.md" in joined
        assert "exact_k-dup/SKILL.md" in joined and "duplicate deployed path SKILL.md" in joined
        assert "readonly_SKILL.md.literal.tmpl" in joined
        assert "exact_k-meta" in joined and "wrong" in joined and "description" in joined and "tool_version" in joined
        assert "relative reference references/sub/missing.md" in joined
        assert "relative reference references/inc.md" in joined and "inc.md.tmpl" in joined
        assert "exact_references/readonly_guide.md" in joined
        assert "~/.agents/skills/k-good/readonly_SKILL.md" in joined
        assert "~/.agents/skills/k-good/references/helper.sh" in joined
        assert "via-tmpl.md" in joined and "via-sop.md" in joined
        assert "plain" in joined
        parsed = m._parse_frontmatter_batch(
            [
                f"name: k-x\ndescription: {raw}\n"
                for raw in (
                    "# todo",
                    "~",
                    "False",
                    "TRUE",
                    "0",
                    "[]",
                    "{}",
                    "\n  key: val",
                    "\n  - item",
                    '"" # empty',
                    ">- # note",
                    "|2",
                    "|0",
                )
            ]
        )
        assert all(row.get("error") or not row.get("hasDescription") for row in parsed)
        with tempfile.TemporaryDirectory() as tmp2:
            repo2 = Path(tmp2)
            sk = repo2 / m.AGENT_TREE / "exact_skills" / "exact_k-ext"
            (sk / "external_references").mkdir(parents=True)
            (sk / "external_references" / "readonly_raw.md").write_text("# raw\n", encoding="utf-8")
            (sk / "external_references" / "remove_keep.md").write_text("# keep\n", encoding="utf-8")
            (sk / "external_references" / "sample.md.tmpl").write_text(
                '{{ includeTemplate "nope.md" . }}\n', encoding="utf-8"
            )
            (sk / ".hidden_dir").mkdir()
            (sk / ".hidden_dir" / "sub.md").write_text("See references/wip.md\n", encoding="utf-8")
            (sk / "remove_old.md").write_text("See references/gone.md\n", encoding="utf-8")
            (sk / ".dot.md").write_text("# ignored\n", encoding="utf-8")
            (sk / "dot_dot.md").write_text("# deployed\n", encoding="utf-8")
            (sk / "readonly_SKILL.md").write_text(
                "---\nname: k-ext\ndescription: Valid.\n---\n"
                "See ~/.agents/skills/k-ext/references/readonly_raw.md, "
                "~/.agents/skills/k-ext/references/remove_keep.md, "
                "and ~/.agents/skills/k-ext/.hidden_dir/sub.md\n",
                encoding="utf-8",
            )
            ext_errors = m.skill_contract_errors(repo2)
            assert len(ext_errors) == 1 and ".hidden_dir/sub.md" in ext_errors[0]
            from unittest.mock import patch

            real_which = m.shutil.which
            with patch.object(m.shutil, "which", side_effect=lambda cmd: None if cmd == "chezmoi" else real_which(cmd)):
                missing_errors = m.skill_contract_errors(repo2)
            assert len(missing_errors) == 1 and "chezmoi is required" in missing_errors[0]
