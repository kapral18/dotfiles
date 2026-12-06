---
name: k-jscpd
description: "Use for duplicated-code checks during refactors, cleanup, DRY work, clone investigation, or jscpd reporting."
tool_version: jscpd 4.0.8
---

# jscpd

Unused deps/exports belong in `~/.agents/skills/k-knip/SKILL.md`.

1. Verify `command -v jscpd` (abort with install instructions if missing); run `jscpd --help` for flags (`--min-lines`, `--min-tokens`, `--mode strict|mild`, `--format`, `--ignore`, `--threshold`, `--max-size 1mb`).
2. Scan the requested directories/globs and review reported clone pairs.
3. Refactor ONLY within the task's dedup/refactor authorization (`~/AGENTS.md` §1);
   without it, stop at the findings report and edit nothing.
4. After an authorized refactor, re-run and verify duplication % or clone count is strictly lower than baseline (or `--threshold` now passes).
