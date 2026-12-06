# GitHub PR Reviews — Draft / Pending Mechanics

Load when creating, reconciling, appending, or submitting a PR review.

## Hard rules & pre-flight checklist (every POST or submit)

- A `PENDING` review is visible only to its author until a separate submit call (`COMMENT` / `APPROVE` / `REQUEST_CHANGES`).
- **NEVER include `event` in `POST /repos/{owner}/{repo}/pulls/{pull_number}/reviews`.**
  Including `event` immediately and irreversibly publishes the review.
  Read back the JSON payload before sending and strip `event` if present.
- GitHub allows **one** `PENDING` review per user per PR. Prefer `--input /path/to.json` for array payloads (`-f/-F` can stringify arrays).
- File-level review comments (`subject_type=file`) publish immediately and may fail while a `PENDING` review exists.
- Default to inline anchored `comments[]` (not body-only summary) unless the user asked for PR-level summary feedback.
- Make every code/file/symbol reference in `body` and inline comments a clickable source link (exact file + line/range on PR head SHA).
- Fetch the **fresh** PR diff/patch for the current head SHA right before creating or submitting, and confirm every `line`/`side`, range, or `position` anchor falls inside its intended hunk.
- Keep pending draft `body` empty unless explicitly requested.
  On submit (separate `/events` call after `~/AGENTS.md` §5 authorization), ALWAYS show and send the exact approved short acknowledgement `body` (switching event types in UI flows can drop body; for clean approval without custom wording, `Looks good.` is authorized — NEVER new substantive feedback).
  Do NOT repeat, summarize, or enumerate inline comments in `body`; for `COMMENT`/`REQUEST_CHANGES`, treat `body` as required.
- For UI-related feedback, verify `ui_evidence_attachments`, a source-settled note (styles/props/component contract), or a valid blocker/non-applicability reason; show local handoff outside `body`/comments.

## Existing pending-review reconciliation

Before any create, delete/recreate, or submit:

1. `gh api user --jq '.login'` and `gh api --paginate repos/OWNER/REPO/pulls/NUM/reviews`.
2. For each own `PENDING` review, fetch `gh api --paginate repos/OWNER/REPO/pulls/NUM/reviews/REVIEW_ID/comments`.
3. Reconcile against the approved `k-review` draft and `Pending review reconciliation:` ledger (run `k-review` reconciliation first if missing).
4. Choose the exact path:
   - **Purely additive (net-new inline comments):** append via GraphQL `addPullRequestReviewThread` (REST `POST /pulls/{n}/comments` returns `422 user_id can only have one pending review`; `/reviews/{id}/comments` is GET-only).
     Show review ID + net-new anchors/bodies; wait if not already approved under `~/AGENTS.md` §5.
   - **Modify or drop existing draft comments (or embed uploaded screenshots):** draft comments are NOT PATCH-editable —
     delete the pending review and recreate one consolidated `PENDING` payload (no `event`).
     Show old ID, kept/dropped comments, and new payload; wait if not already approved.
   - **Submit:** re-fetch right before submit and confirm comments match the approved reconciled payload + current head anchors;
     if stale/contradictory, stop and ask to replace first.

## Anchoring

- **Preferred (`line`/`side`):** absolute file line number (`side: "RIGHT"`, or `"LEFT"` for old-file-only);
  add `start_line` + `start_side` for ranges.
- **Fallback (`position`):** split file `patch` from `GET /repos/{o}/{r}/pulls/{n}/files` by `\n`;
  index `0` is `@@` (invalid), index `1` is first content line (0-based array index = `position`).
  Re-fetch after any new commit; verify occurrence in multi-hunk files.

## Create & verify (REST)

```bash
cat > /tmp/review-payload.json <<'JSON'
{
  "commit_id": "HEAD_SHA",
  "body": "",
  "comments": [
    { "path": "path/to/file.ts", "line": 42, "side": "RIGHT", "body": "Comment text." }
  ]
}
JSON
gh api repos/OWNER/REPO/pulls/NUM/reviews -X POST --input /tmp/review-payload.json
# Verify PENDING, draft count, and zero leaked public comments:
gh api repos/OWNER/REPO/pulls/NUM/reviews --jq '.[] | {id,state}'
gh api repos/OWNER/REPO/pulls/NUM/reviews/REVIEW_ID/comments --jq 'length'
gh api repos/OWNER/REPO/pulls/NUM/comments --jq 'length'
# Submit later (separate call):
# gh api repos/OWNER/REPO/pulls/NUM/reviews/REVIEW_ID/events -X POST -f event=APPROVE -f body=$'Looks good.'
```

After submission, count posted inline comments and reconcile any missing items (post leftover deep links as follow-up if needed).
For screenshot embedding, load `~/.agents/skills/k-github/references/attachments.md` first and verify draft image counts via `--jq`.

## Append net-new thread (GraphQL)

```bash
# 1. Resolve GraphQL node id (PRR_..., not REST databaseId)
gh api graphql -f query='query { repository(owner:"OWNER", name:"REPO") { pullRequest(number:NUM) { reviews(first:10, states:PENDING) { nodes { id databaseId } } } } }'
# 2. Append one thread (pass body via -f body="$VAR" so leading @mention stays text; side is unquoted enum RIGHT/LEFT)
BODY=$(cat /tmp/comment-body.md)
gh api graphql -f reviewId="PRR_xxx" -f body="$BODY" -f query='
mutation($reviewId: ID!, $body: String!) {
  addPullRequestReviewThread(input: { pullRequestReviewId: $reviewId, path: "path/to/file.ts", line: 42, side: RIGHT, body: $body }) {
    thread { id path line }
  }
}'
```

Gotcha: `updatedAt` does NOT advance on append; verify with `comments.totalCount` or per-comment `createdAt`.
