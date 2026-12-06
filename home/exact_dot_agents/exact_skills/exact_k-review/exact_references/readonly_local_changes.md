# Mode: Local Changes Review

Load `~/.agents/skills/k-review/references/adversarial_stance.md` (reuse if still in context).
Use for local work, a diff, a commit range, or a branch with no PR.

Resolve authorship and write scope per `~/.agents/skills/k-review/references/authorship.md` (local checkout alone does not establish `self`).

## Scope

Run read-only probes: `git status --porcelain=v1 -b`, `git diff --stat`, `git diff --staged --stat`, `git diff --diff-filter=D --stat`, `git log --oneline --decorate -n 15`.

- Staged or unstaged changes exist → review those first.
- Named commit range → `git diff <ref>...HEAD` and `git log --oneline <ref>..HEAD` (pick likeliest ref if ambiguous and list under `Assumptions:`).
- Clean tree, no range → resolve base via `git symbolic-ref --short refs/remotes/origin/HEAD` (fallback merge-base with upstream or `main`/`master`, note under `Assumptions:`; ask only if none exists) and review `git diff <base>...HEAD`.
- No diff → say so and stop.

## Review, fixes, output

- Read full diff, enclosing files, callers, and consumers.
  Apply Base-Branch Context Gate (`~/.agents/skills/k-review/references/shared_rules.md`) including line-bounded history probes on modified guards/error branches, and judge per `~/.agents/skills/k-review/SKILL.md`.
- Within write scope, fix supported findings in the same pass inside `~/.agents/skills/k-review/references/review_fixes.md` Fix Scope, then run affected checks once.
  Local ownership never authorizes commit or push.
- Output: scope and base identity, anchored findings, applied fixes with check results, and unresolved evidence gaps.
- One-at-a-time requests: present one finding per turn from the queue (`~/.agents/skills/k-review/references/shared_rules.md` Review Queue), reusing evidence only while the snapshot is unchanged.
