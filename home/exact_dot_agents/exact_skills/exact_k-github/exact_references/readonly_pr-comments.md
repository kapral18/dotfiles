# GitHub PR Comments — Posting Examples

For comments outside the draft-review batch flow.
Formatting rules: use `$'...'` for real newlines (never literal `\n`); expand short commit hashes to full clickable GitHub URLs (`https://github.com/OWNER/REPO/commit/FULL_SHA` or `/pull/NUM/commits/FULL_SHA`); add soft closes like `Wdyt` only when style fits; anchor per `~/.agents/skills/k-review/references/pr_review.md` or `~/.agents/skills/k-review/references/pr_fix.md`; never embed local screenshot paths.

## Inline review comment (supports `suggestion` blocks)

````bash
gh api repos/OWNER/REPO/pulls/NUM/comments \
  -f body=$'Text.\n\n```suggestion\ncode\n```' \
  -f commit_id=SHA -f path=FILE -f side=RIGHT -F line=LINE
# Multi-line: add -F start_line=START -f start_side=RIGHT
````

## File-level comment (immediately visible)

```bash
gh api repos/OWNER/REPO/pulls/NUM/comments -f body=$'Text.' -f commit_id=SHA -f path=FILE -f subject_type=file
```

## Threaded reply (NOT `/replies` — returns 404)

```bash
gh api repos/OWNER/REPO/pulls/NUM/comments -f body=$'Text.' -F in_reply_to=COMMENT_ID
```

- Request field is integer `in_reply_to` (response field is `in_reply_to_id` — passing `in_reply_to_id` may post a top-level comment).
- Always pass `-X GET` when adding `-f`/`-F` query params to GET calls (otherwise `gh` defaults to POST).
  Avoid unquoted `?ref=...` in zsh (`gh api -X GET repos/OWNER/REPO/contents/PATH -F ref=main`).
- If GitHub rejects `commit_id` as not part of the PR, use the target comment's `commit_id`.

## Reply to submitted review body (Quote reply)

`pullrequestreview-<id>` has no API reply endpoint.
Post a **new** PR timeline comment opening with a markdown blockquote of the exact sentence(s) answered, or when exact quote fidelity / "quote reply" is requested, drive `Show options` → `Quote reply` via `k-playwriter`.
NEVER repurpose/edit an unrelated comment.
Follow `~/.agents/skills/k-communication/SKILL.md` reviewer-reply register (acknowledge, link fix commit, name verification, ask for re-review).

## PR-level timeline comment (sparingly)

```bash
gh pr comment NUM -b "<text>"
# or: gh pr review NUM --comment -b "<text>"
```
