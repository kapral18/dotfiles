# Mode: PR Fix

Load `~/.agents/skills/k-review/references/adversarial_stance.md` (reuse if still in context).
Use for explicit requests to address review feedback.
Resolve PR identity, head, authorship/write scope (`~/.agents/skills/k-review/references/authorship.md`), and the authorized thread batch before any edit.

## Understand the batch

Load `~/.agents/skills/k-review/references/pr_common.md` (intake + reconciliation) and `~/.agents/skills/k-review/references/pr_snapshot.md` (drift) once.
Read complete threads and referenced artifacts, never previews.

For each thread, identify the concern, source/base behavior, reachable consequence, and decision (`reply only`, `code change`, or `ask`).
Treat reviewer comments as hypotheses; never implement unsupported suggestions or widen into cleanup.
Ask once only for genuine user decisions.
For one-at-a-time work, the selected thread is the batch — never silently drain others (a defect reported by another open thread stays with that thread).

## Fix and verify

1. Apply authorized fixes inside `~/.agents/skills/k-review/references/review_fixes.md` Fix Scope;
   keep minimum sufficient tests (`~/AGENTS.md` §3) and update affected docs.
2. Run combined checks once on the finished batch (no per-thread test runs).
3. Re-read the fix diff once against each thread's concern.
   Start no extra review round except when `~/AGENTS.md` §3 step 5 requires steps 5–6.
4. Run Existing Pending Review Reconciliation (`~/.agents/skills/k-review/references/pr_common.md`) before drafting replies.
5. Follow `k-communication` for reply wording. Cite commit links only after an authorized commit exists; never claim unverified outcomes.
   Keep local UI screenshot paths outside GitHub bodies.

Return: per-thread decision, impact-defect fixes, check results, unresolved failures, draft replies, and resolve/keep-open recommendations.

## Publication

PR-fix work never authorizes commit, push, replies, or thread resolution on its own.
Show exact targets and payloads and wait unless covered by existing approval, the user-invoked `k-pr-fix-loop` (do not re-ask inside it), or `~/AGENTS.md` §5 (replies/comments on a PR you opened in this task).
Classify bot authors only from platform evidence (`user.type == "Bot"`, login ending `[bot]`, or verified domain allowlist), never display names; mixed/ambiguous authorship stays supervised (except on a PR you opened in this task).
Read back every authorized write to confirm it landed. Later comments are new input — never rerun the batch unrequested.
