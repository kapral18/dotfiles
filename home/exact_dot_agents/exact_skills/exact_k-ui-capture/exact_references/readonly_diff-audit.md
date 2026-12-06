# Diff audit

## Step 1 — Audit the diff

1. Resolve diff: `git diff origin/<base>...HEAD` + staged/unstaged working-tree changes, or `gh pr diff <n>`.
2. Load `~/.agents/skills/k-ui-capture/references/proof-mode.md` and apply its Behavior inventory and media requirements to every user-visible change (exclude mechanical, test-only, and non-rendered changes).
3. No user-visible surface → report `Not applicable` with changed-file evidence and stop.

Done when every changed file is mapped to an inventory item (with media classification) or explicitly excluded, or `Not applicable` ends the run.

## Step 2 — Assemble capture inputs

Per item, supply the inputs required by Caller supplies in `~/.agents/skills/k-ui-capture/references/proof-mode.md`:

- built/changed worktree path, branch/SHA, and changed UI paths
- testable oracle (intended visual/UI state or behavior from diff, linked issue/PR, or user description; ask once if still ambiguous)
- selected target packet and required runtime config
- distinct `/tmp/ui-capture-<item-slug>/` output folder (or per shared pair when consolidated)

Done when every item has a testable oracle and complete inputs, or is reported blocked with what is missing.
