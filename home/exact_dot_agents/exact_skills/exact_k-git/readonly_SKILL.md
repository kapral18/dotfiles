---
name: k-git
description: "Use for local git operations: status, diff, log, staging, branches, commits, pushes, rebases, conflicts."
---

# Git Workflow

Verify version-dependent flags via `git --version` / `git help <cmd>`.

Route elsewhere:

- GitHub/`gh` operations: `~/.agents/skills/k-github/SKILL.md`
- PR/issue text composition: `~/.agents/skills/k-compose-pr/SKILL.md`, `~/.agents/skills/k-compose-issue/SKILL.md`
- Worktrees: `~/.agents/skills/k-worktrees/SKILL.md`

## Read-only probes

Start narrow (status, branch, upstream, changed paths, smallest commit range).
In large repos — or if plain `git status`/`diff` stalls — stop it and use:

- `GIT_OPTIONAL_LOCKS=0 git -c core.fsmonitor=false status --short --branch`
- `GIT_OPTIONAL_LOCKS=0 git -c core.fsmonitor=false diff --name-only`

## Remote credential safety

NEVER print configured remote URLs verbatim (`git remote -v`, `git remote show <name>`, `git remote get-url`, `git config --get remote.*.url`, broad `git config --list`/`--show-origin` can expose URL userinfo; `sop-guard` blocks unpiped `git remote -v`, `git remote [-v] show <name>`, `git remote -v show`, and `get-url`).
Identify repos/PRs via `gh repo view`/`gh pr view` and list names via `git remote`.
If URL semantics are strictly required, redact userinfo inside the command pipeline before output reaches the model and emit only the redacted form.

## Safety and approvals

- Change git config, run destructive commands (hard resets, plain `--force` pushes), or bypass hooks (`--no-verify`) ONLY when explicitly requested.
  (`sop-guard` blocks `git stash drop`/`clear` and stops `git reset --hard` once per session.)
- Follow Approval scope in `~/.agents/skills/k-git/references/commit-push.md`.
  Content approval ("make it generic", "fix it") authorizes edits only — stop at the working tree without a commit/push request.
  A `k-pr-fix-loop` approval packet covers only that batch.
- Before composing a commit message or running commit, amend, merge, rebase, or push, MUST load and follow `~/.agents/skills/k-git/references/commit-push.md`, and restate the exact command first.
- NEVER merge a PR into the base branch via CLI; merge via the GitHub UI.
- Branch naming: match repo/team convention; otherwise `<type>/<scope>/<kebab-description>` (e.g. `chore/pi/update-sop-wording`).

## Output

Report repo state, commands run, and verification result. Stop and route if a requested action crosses into another skill's scope.
