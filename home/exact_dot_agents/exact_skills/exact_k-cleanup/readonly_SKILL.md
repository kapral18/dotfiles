---
name: k-cleanup
description: "Use during work and before reporting done: remove unused task support files, restore your stashes, keep branches and worktrees."
---

# Cleanup

Clean up what the task left behind throughout work and in the final sweep (`~/AGENTS.md` §3 step 7).
Files the request asked for are deliverables, not leftovers.
Run every allowed cleanup yourself; place needed deletions these rules forbid under `Decision needed:`, never as user commands.

- **Temporary support files (`/tmp`):** drafts, probes, logs, review packets, disposable copies, source clones, superseded fix copies, and Verify baselines (`,task review --clean`).
  Delete owned files and stop owned unneeded processes as soon as no remaining step, review, or agreed handoff needs them —
  never keep for hypothetical reuse or linking claims.
  NEVER infer ownership from location/age or delete another session's active files or unrelated user data.
- **Exposed/stale files:** delete only tool-regenerated artifacts (build output, caches, virtualenvs) whose owning path the change removed or moved.
- **Dropped features added by this task:** remove everything they left behind (no separate question under `~/AGENTS.md` §1):
  deployed copies outside `exact_` folders, installed binaries, service files (unload loaded ones first), generated state (indexes, caches, logs —
  including other sessions' writes while the feature existed), `,behavior-map remove <id>`, `,ai-kb remember --supersedes <id>` noting removal, and `git rm --cached` index entries.
  User-authored content (notes, preferences) goes under `Decision needed:`. Never touch pre-existing files.
- **Keep** all other files, branches, and worktrees (including scratch ones).
- **Stashes:** NEVER run `git stash drop`, `git stash clear`, or `git reset --hard` (`sop-guard` blocks `stash drop`/`clear` and stops `reset --hard` once per session).
  Restore task-created stashes with `git stash pop 'stash@{N}'`.
  On failure/conflict, keep the stash and conflicted files untouched and list both under `Open:`.
- **Report** removed and kept non-`/tmp` items under `Assumptions:`, marking each kept path that `git status --porcelain` would commit.
