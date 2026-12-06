# PR Snapshot, Drift, and File Truth

Loaded by `~/.agents/skills/k-review/references/pr_common.md` for every PR mode.

## Snapshot (one fetch per object)

Fetch each PR object once into `/tmp/k-review/<owner>-<repo>-pr<number>/` (read-only cache; keep scratch notes outside):
`manifest.json` (`head_sha`, `base_sha`, `base_ref`, `snapshot_at`, `discussion_at`, changed `files[]`), `pr.json`, `body.md`, `threads.json`, `checks.json`, `diff.patch`, `files/<path>`, `base/<path>`, `media/`, `refs/`.

- **Metadata & body:** `gh pr view <n> --repo <owner/repo> --json number,url,title,body,author,state,isDraft,baseRefName,baseRefOid,headRefName,headRefOid,mergeable,mergeStateStatus,files,labels,closingIssuesReferences` → `pr.json` + `body.md`.
- **Discussion:** one paginated GraphQL query → `threads.json` holding `reviews` (`state`, `body`, `submittedAt`, `updatedAt`, author `login` + `__typename`), `reviewThreads` (`isResolved`, `isOutdated`, `path`, `line`, comments: `databaseId`, `body`, `createdAt`, `updatedAt`, `isMinimized`, `minimizedReason`, author `login` + `__typename`), and issue `comments` (same fields).
  Do not also call REST `pulls/<n>/reviews`, `pulls/<n>/comments`, or `issues/<n>/comments`.
  Fetch timeline only when an event (label, force-push, review request, close/reopen) is itself the question.
- **Checks:** `gh pr checks <n> --json name,state,bucket,workflow,link` → `checks.json`.
- Record `head_sha`, `base_sha`, `snapshot_at`, and `discussion_at` in Review Queue (`~/.agents/skills/k-review/references/shared_rules.md`).
  Read complete body and discussion before relying on them; do not re-fetch with `gh` or `git show <head>:<path>` what the snapshot already holds.

### Media & references

- Download every referenced image/GIF/video/file into `media/<sha256-prefix>.<ext>` with a row in `media/manifest.json` (`url`, `path`, `source` = comment `databaseId`/`body`/`refs/<file>`, `sha256`, `bytes`, `content_type`, `fetched_at`).
- Public-repo `user-attachments` URLs: plain unauthenticated GET (no `Authorization` header).
  Private-repo assets (404 unauthenticated): fetch in an authenticated browser via `~/.agents/skills/k-playwriter/SKILL.md` or ask the user to attach (this is intake, not verification under `~/AGENTS.md` §3 step 4).
- Validate every download before trusting it: `file <path>` matches expected type and `content_type` is not `text/html` (HTTP 200 HTML / sign-in page → record `download_failed`, never treat as media).
- Attachment URLs are immutable: never re-download a URL in `media/manifest.json` (comment edits with a new URL add a new row).
  View each file once from the snapshot path, note it in the queue, and cite the manifest row.
- Fetch each linked/closing issue or PR read during intake once into `refs/<pr|issue>-<owner>-<repo>-<number>.json` (full body, comments, state, `updatedAt`).
  Refetch only if the user asks or a final check marks its current state material.

### Diff scope & file truth

- Review scope is strictly `git diff <base_sha>...<head_sha>` — never `main...HEAD` or `<base-branch>...HEAD`.
- Verify both commits exist locally (`git cat-file -e <sha>^{commit}`):
  - missing `head_sha` → read via `gh api repos/<o>/<r>/pulls/<n>/files`, `gh pr diff <n>`, or `git fetch origin pull/<n>/head` (state which).
  - missing `base_sha` → `gh api repos/<o>/<r>/compare/<base_sha>...<head_sha>` or fetch base.
- Check local checkout once (`git rev-parse HEAD`, `git status --porcelain`):
  - `HEAD == head_sha` and clean → working-tree reads are head reads.
  - Otherwise (wrong branch, unpushed commits, dirty tree) → cite/quote only from `git show <head_sha>:<path>` or `files/<path>`, never working tree; note once in `Base context:` (note unpushed local commits are outside review).
- Exclude generated paths from unified diffs (`-- . ':(exclude)<glob>'` per File-Type Awareness + any verified overlay);
  list them from `git diff --stat` and open only if a finding depends on one.

### Drift (one final freshness check) & lifetime

Before final verdict or draft, check once against the snapshot:

1. **Head:** compare `gh pr view <n> --json headRefOid` with `manifest.head_sha`.
2. **Discussion:** fetch complete paginated discussion into a separate final artifact;
   diff comment IDs, `updatedAt`, content, review state, resolution/outdated state, and new/edited/deleted/minimized items against `threads.json`.

Emit `Drift: head=<same|old..new> discussion=<none|changed ids>`. Revalidate any findings invalidated by drift before relying on them.

Immediately before authorized anchored publication, verify target head and anchor preconditions per `k-github` (transaction safety check;
if stale, withhold write).

The snapshot is a disposable `/tmp` cache; resume multi-turn state from the queue without repeating a completed freshness check unless the target changed.
Rebuild if missing.
