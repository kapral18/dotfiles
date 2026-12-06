# GitHub PR Creation & Edit Reference

Load before `gh pr create` or PR body/title edits.

## Rules

- Create PRs as **draft** by default; leave reviewer fields unset (GitHub assigns automatically).
- Resolve linked issue and `Closes #X` vs `Addresses #X` from evidence (branch, commits, PR context); ask only on a genuine fork.
  Use verified issue numbers only; if none exists, omit linkage (create issues only when asked).
- Title is a human-readable change summary (not necessarily Conventional Commit).
- Use `$'...'` for multiline bodies (never literal `\n`).
- Test Plan covers `## Reproduction` / `Expected` / `Actual` from linked issues with portable reviewer-runnable steps + actual commands/results (sanitize session-specific hosts/browser state).
- NEVER apply labels/assignees/milestone/projects without approval; list them under `Proposed:`.

## Required `k-compose-pr` publication packet

Stop if the packet or any required field is missing or `blocked`. Must include:

- UI screenshot status (and proof folder/filename map if `captured`; if `explicitly_skipped`, name that in the report citing user's words).
- Selected PR template + required-section checklist.
- Metadata status: `approved_to_apply`, `applied`, `deferred`, or `pending_approval` (never treat `pending_approval` as no; surface it).

**Approval handling (`~/AGENTS.md` §5):**

- Requested `gh pr create` covers drafted title + body from the packet (show first only if asked).
- PR opened in this task: truthful body/title updates need no extra approval.
- Other existing PR: workflow approval covers the edit ONLY if the packet proves it is needed to keep the approved sequence truthful (e.g. authorized fix/test evidence).
  Unresolved placeholders, discretionary wording, or broader edits require showing the exact payload and waiting.
  Never authorizes unnamed metadata, replies/resolves, or another target.

## Preflight ledger

Build before the side effect (show when approval is needed or asked):
`target` (repo/base/head/draft) · `title` (+ rationale) · `body` (path/text, closing keyword, footer) · `body_title_delta` (existing PR only) · `composition_packet` · `intake` (full refs read / skipped + reasons) · `test_plan` (steps, expected, commands, observed) · `metadata` (proposed + rationale) · `approval`.

## Readback

After `gh pr create`/`edit`, read back title, body, labels, draft state, base/head, and closing keyword against the ledger; fix mismatches.
List `pending_approval` metadata under `Proposed:`; apply only after approval, then read back.
