# PR Common Setup

Shared by all PR review modes; do not duplicate in mode files.

## Resolve PR target & snapshot

- Set `GH_PAGER=cat` for all `gh` calls.
  If the user gave no URL/number, run `,gh-prw --number` (fallback: PR detection in `~/.agents/skills/k-review/SKILL.md` before asking).
- **PR Snapshot (blocking before diff analysis):** load `~/.agents/skills/k-review/references/pr_snapshot.md` (one-fetch snapshot, media/refs, diff scope/file truth, drift check, lifetime).
- **Merge-conflict check:** read `mergeable` and `mergeStateStatus` from `pr.json`.
  If `CONFLICTING` or `DIRTY`, flag at top: "This PR has merge conflicts with base.
  Findings may be invalidated once conflicts are resolved." Continue reviewing, marking conflict-affected findings as potentially stale.
  For conflict resolution requests, use `~/.agents/skills/k-git/SKILL.md`.

## Large-PR triage & file types

If `git diff --stat` touches `>20` files or `~1000` changed lines, state triage order prioritizing business logic, security-sensitive code, and API changes; deprioritize skipped types.
Smaller PRs: review everything.

- **Skip/skim unless asked:** lockfiles, generated code, snapshots, `.min.js`, vendored dependencies (still report real findings if noticed, with file-type context).
- **Full depth:** business logic, API routes, auth/authz, data models, migrations, runtime-affecting config.
- **Medium depth:** tests, docs, CI config.

## CI Coverage Gate (before drafting findings)

PR instance of Check-Coverage Exemption (`~/.agents/skills/k-review/references/judging_core.md`; all exemption rules there apply unchanged).

1. Read complete `checks.json` from snapshot (fetch only if missing). Never assume usual CI exists on backports/branches.
2. Map each present check only to classes it actually runs (uninspectable job → keep in scope):
   lint → style/format nits, typecheck → type errors, test job → exercised behavior, SAST → scanned vuln classes.
3. Exempt verified covered classes from comments/blocking; keep every absent or loosened class in scope.
4. Emit one line before drafting: `CI coverage: covered=[...] -> exempt; in-scope=[...]`.

An observed CI failure in an exempt class does not create a finding or block approval —
approval is a review verdict, NEVER CI certification. This never exempts all bugs or all CI failures.

## Verdict Gate (PR Mode Only)

Recommend a verdict only after reading complete primary discussion, enumerated CI coverage, and platform-backed author classifications from the snapshot (GraphQL `__typename` or API `user.type` — no redundant per-comment requests).
Unresolved material claims are blocked or retracted, not assumed true.

## Pending Review Intake (blocking before diff analysis)

Seed the current-account review ledger from GitHub API truth: resolve login, list reviews, select `PENDING` reviews by that login, read their draft comments, and mark submitted reviews/comments/replies from PR intake authored by the same login.

## GitHub Context Intake + Reference Resolution (blocking before diff analysis)

Load `~/.agents/skills/k-github/SKILL.md` (owns pagination, references, media, visual-claim, visited-set, and intake-ledger rules).
The `~/.agents/skills/k-review/references/pr_snapshot.md` snapshot supplies primary body, discussion/review threads, pending drafts, and diff metadata; do not refetch complete snapshot artifacts.
This pointer runs no ambient search, reconciliation, or mutations.

## Ambient Topic Exploration (conditional)

Run only when direct PR/issue context does not settle shared understanding (discussion disagreement/conflicting claims/unclear ownership;
user asks for deep history/"why"/precedent; finding depends on unproven intent/convention/incident; sparse or contradictory direct refs).
Skip routine reviews, correctness-only constraints, and self-authored PRs with no review threads and no contested claim.

Before running, append `ambient: trigger=<condition> evidence=<thread id, claim, or user request>` to the review queue (no recordable trigger → do not run).
When triggered, follow `~/.agents/skills/k-review/references/pr_context_audits.md`.

## PR Necessity + Correctly-Open Audit (conditional)

Mandatory for `authorship: other` or `unknown` (not opt-in); skip for local changes and routine self-review.
Does not approve, reject, close, or post. When triggered, follow `~/.agents/skills/k-review/references/pr_context_audits.md`.

## Deduplication + Truth Filter (before drafting)

Classify each candidate against intake artifacts and current diff:

- **`covered`:** already addressed by accurate PR description, existing thread/reply (any author), or valid current-account pending draft → verify against current diff; do not draft a duplicate.
- **`new`:** uncovered and verified against current diff → eligible to draft.
  For replacements/test migrations, run Replacement/Migration Parity Gate (`~/.agents/skills/k-review/references/judging_change.md`):
  only `parity_gap`, `new_regression`, `scope_expansion` can be `new` (within write scope, a `preserved_limitation` that is an impact defect is fixed, not drafted).
- **`incorrect`:** prior comment/clarification conflicts with current diff → add one correction with evidence without echoing the false claim.

## Existing Pending Review Reconciliation (blocking before final draft/post)

Run after candidate verification and before any final draft, pending-review API payload, or submission:

1. Build current-account ledger (login; pending review IDs, bodies, commit IDs, draft comments;
   submitted reviews/inline comments/replies/PR comments; current head SHA).
2. Compare every candidate against ledger + current diff: merge same root cause/fix/anchor region; re-anchor moved valid pending drafts;
   drop stale/fixed/duplicated/wrong pending drafts with reason; keep independent valid pending drafts once;
   suppress duplicates of existing valid pending drafts; resolve contradictions against current head or stop as `blocked`.
3. If a pending review exists, never create a second one: build one consolidated payload.
   Purely additive → append via GraphQL `addPullRequestReviewThread` (no delete/recreate).
   Modifying or dropping any existing draft → delete/recreate only after explicit approval.
4. Emit exact status line:
   - `Pending review reconciliation: none found`
   - `Pending review reconciliation: reused existing <review_id> with no changes`
   - `Pending review reconciliation: merged replacement needed for <review_id> (kept=<n>, added=<n>, dropped=<n>)`
   - `Pending review reconciliation: additive append to <review_id> (added=<n>)`
   - `Pending review reconciliation: stale pending dropped for <review_id> (<reason>)`
   - `Pending review reconciliation: blocked (<reason>)`

Never post or submit feedback while reconciliation is unknown and locally/API-verifiable.

## Comment placement, anchoring & deep links

- **Placement:** default inline on a relevant diff line/range; file-scoped → `subject_type=file`; existing thread → PR fix reply mode.
  Never replace inline feedback with a PR-level summary unless no reliable inline anchor exists or the user asked.
- **API anchoring (if posting is requested — invoke `k-github`):** fetch current PR diff/patch for head SHA and verify every anchor against it (full-file line numbers, stale patches, and memory are invalid).
  Prefer `position` (diff-relative: `@@` header is position `0`, first line after is `1`, sequential across hunks) or `line`+`side`/`start_line`+`start_side` (GitHub returns `422` if unresolved).
  If target line is outside diff context, anchor on nearest relevant diff line in the same file + deep link (never an unrelated line), else `subject_type=file` or PR-level comment with deep link.
- **Deep links:** `https://github.com/OWNER/REPO/blob/<head_sha>/<path>#L<start>-L<end>` (compute lines from `git show <head_sha>:<path>` if needed).

## Local verification

Reuse existing checks; run only missing unit/static/local self-contained checks a material finding depends on (`~/AGENTS.md` §3 step 4), using minimal `/tmp` reproductions when needed.
Live UI repros run only on user request (`~/.agents/skills/k-review/references/live-ui-runtime.md`):
one claim per run, reset state between runs, clear inputs deterministically before typing, and verify rendered output for rich editors (not just accessible textarea).
