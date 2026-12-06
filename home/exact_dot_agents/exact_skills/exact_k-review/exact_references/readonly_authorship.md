# Authorship Resolution

Resolve `authorship` (`self` | `other` | `unknown`) before selecting a mode. Plan review has no code target: record `authorship: n/a`, skip probes, and give feedback only.

Resolve `self` only from verified evidence (a local checkout alone is insufficient). Use `unknown` only after applicable probes fail.

- **PR:** compare `gh pr view <number> --json author --jq '.author.login'` with `gh api user --jq '.login'` (match → `self`, mismatch → `other`, unresolved → `unknown`).
  For `other`/`unknown`, set `author_relation`:
  - `immediate_team`: verified from a loaded domain overlay, repo/team evidence, or explicit user context.
  - `outside_or_unknown_team`: anyone else. Never infer from org membership, CODEOWNERS, username familiarity, or memory.
- **No PR (local, branch delta, commit range):**
  - Current user: `gh api user --jq '.login'` (fallback `git config user.email`).
  - Tracked remote: `GIT_OPTIONAL_LOCKS=0 git -c core.fsmonitor=false rev-parse --abbrev-ref --symbolic-full-name @{u}`.
    Resolve owner via `gh repo view`; never print credential-bearing remote URLs. Tracking another person's fork → `other`.
  - Commit authors: `GIT_OPTIONAL_LOCKS=0 git -c core.fsmonitor=false log --format='%an <%ae>' <base>..HEAD`.
    Any commit by someone else → `other`.
  - Only uncommitted changes or commits/branches owned by the current user are `self`; unverifiable → `unknown`.

## Write scope

Existing fix authority persists across follow-up reviews (`~/AGENTS.md` §1); only the user can narrow it.

- `self`: fix supported findings in the same pass when reviewing the user's own work on request, fixing on request, or running `~/AGENTS.md` §3 step 5 on your own change.
- `other` or `unknown` without explicit fix authorization for this scope: draft comments/suggestions only; keep code unchanged.
- Reviewer subagents are always read-only; they never edit.

Write scope never grants commit, push, reply, resolve, or publication authority (`~/AGENTS.md` §5).
