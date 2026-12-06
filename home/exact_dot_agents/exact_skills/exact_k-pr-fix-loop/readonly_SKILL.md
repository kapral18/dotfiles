---
name: k-pr-fix-loop
description: "Manual authorized PR-fix batch: scoped fixes, one verification run, commit, push, and scoped replies."
disable-model-invocation: true
---

# Authorized PR Fix Batch

Use only when explicitly invoked (or user requests this exact bounded no-extra-approval sequence).
Authorizes: scoped code edits, final verification, commits, plain (fast-forward) push to the current PR branch, required PR body/media updates, addressed-thread replies, and thread resolution.
Does **not** authorize merging, rebasing, pulling/merging base, force-push, unrelated metadata, or broad refactors.
Stop and report on a rejected push.

1. Resolve PR URL/number, head/branch, local changes, and unresolved thread batch.
2. Run `~/.agents/skills/k-review/references/pr_fix.md` for the batch (scope includes impact defects per `~/.agents/skills/k-review/references/review_fixes.md` Fix Scope, except ones reported by another open thread — list each in step 5).
3. Run combined checks once on the finished batch.
   Repair failures/drift in scope and rerun affected checks; stop after two attempts without progress, on unscoped changes, or on a user-owned decision.
4. After checks pass, commit scoped files and push (no force) via `k-git`; apply required body/media updates and scoped replies/resolves via `k-github`.
5. Read back every write.
   Report commit/PR/reply links, resolved thread IDs, impact-defect fixes, final checks, and remaining external conditions.

Never re-ask for effects inside this authorization; enforce exact target/payload, ownership, and secret checks.
Never run per-thread red/green, drain threads outside the batch, run a post-publication review, babysit CI, or auto-process later comments (they are new input).
