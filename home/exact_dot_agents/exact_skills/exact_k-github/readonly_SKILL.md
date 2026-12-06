---
name: k-github
description: "Use for GitHub effects and issue context/targeting: PRs, issues, comments, reviews, labels, releases, merges, gists, attachments."
---

# GitHub + `gh`

- Set `GH_PAGER=cat` for non-interactive runs.
- NEVER merge into the base branch via CLI; merge via the GitHub UI.
- Gists: use `gh gist` or `gh api` (do not fetch gist URLs directly).
- Attachment uploads (`user-attachments` impossible via REST/GraphQL): `~/.agents/skills/k-github/references/attachments.md`.
- Sub-issue parent-child API: `~/.agents/skills/k-github/references/sub-issues.md`.
- Do not add/modify repo `.github/*` templates unless explicitly asked.
- Domain overlays: select from verified repo/org evidence, never guessed from wording.

Route away: draft-only text (`k-compose-pr` / `k-compose-issue`), PR review feedback/thread handling (`k-review`), local git (`k-git`), worktrees (`k-worktrees`).
Human-visible wording follows `~/.agents/skills/k-communication/SKILL.md`.

## Targeting

- Implicit "current PR/issue": resolve via `,gh-prw` or `,gh-issuew` (`--number` / `--url`).
  `,gh-prw` already checks current branch + commit SHA fallback, so "could not resolve" hints a wrong number, not a broken helper.
- Read-only fallback chain when a named number fails to resolve:
  1. `,gh-prw --number <n>`
  2. `gh pr view --repo <upstream-fork-owner>/<repo> <n>` (verify account via `gh auth status`, not `git config`)
  3. `gh pr view` (tracked remote)
  4. `gh pr view <branch> --repo <owner>/<repo>`
  5. `gh issue view <n> --repo <owner>/<repo>`
- NEVER infer issue identity solely from a branch number; verify from repo/object metadata.

## GitHub Context Intake & Reference Resolution (read-only)

Run before issue diagnosis, implementation, or context-dependent actions (PR/issue creation, body/title edits, replies/resolves, inferred labels, follow-ups; fully specified mechanical actions like adding a named label are exempt).
Intake-only use MUST NOT trigger PR resolution, pending-review handling, mutation, or unrelated workflows.

- Read **complete** paginated raw discussion (never summaries, previews, or sliced `body[0:N]`); reuse already-complete artifacts:
  issue body + comments, or PR pack via `~/.agents/skills/k-review/references/pr_snapshot.md`.
  Discussion proves intent/claims, not technical truth.
- Follow a link ONLY when it can settle a named material question (intent, changed behavior, claimed precedent, acceptance condition);
  record the question first. Do not crawl links recursively or invent questions from incidental URLs.
- Keep a visited set by canonical URL/object ID.
  For a selected issue/PR, read full discussion (diff/files only when code-dependent);
  for threads, read author, order, resolution, and outdated state; for media, use `~/.agents/skills/k-review/references/pr_snapshot.md` → Media and inspect the actual file (for video/GIF, inspect transitions + surrounding states + material audio/captions).
  If required visuals are missing/inaccessible/unclear, stop and ask.
- Stop expansion once the named question is answered or blocked; log `{question, source, complete_status, conclusion/blocker}` in the topic artifact.
  Report only decision-relevant conclusions and pointers.
- If context is contested, historical, or precedent-dependent, also run Ambient Topic Exploration in `~/.agents/skills/k-review/references/pr_context_audits.md`.

## First actions & approvals

1. Resolve exact target repo/object; sanitize session-specific hosts, ports, workspace/temp paths, browser sessions, and local usernames before public edits (use reproducible steps).
2. Every GitHub side effect requires explicit approval unless `~/AGENTS.md` §5 exempts it;
   reuse authorization only within its exact target, scope, and effect — NEVER broaden it.
   - A `k-pr-fix-loop` packet authorizes scoped PR body edits, needed media uploads, review-thread replies, and resolving addressed threads in that batch only.
   - "Create a PR" covers drafted title + body (`k-compose-pr` packet), NOT unnamed labels/metadata (list under `Proposed:`).
   - On a PR you opened in this task, comments/replies need no approval (`~/AGENTS.md` §5); resolving a human reviewer's thread still does.
   - Bot classification: use verified domain overlay allowlist if loaded, else strictly `user.type == "Bot"` or login ending `[bot]` (verify via `gh api repos/OWNER/REPO/pulls/comments/COMMENT_ID --jq '{login:.user.login, type:.user.type}'`).
     Only verified bot threads may be auto-replied/resolved inside an explicit flow; ambiguous/mixed threads fail safe to human.
3. Restate exact target and action before each side effect; verify via `gh`/API read-back afterward and report URL/ID/state.

## Operation references (load before executing)

- **PR reviews (pending draft / append / submit):** `~/.agents/skills/k-github/references/pr-reviews.md` —
  NEVER include `event` in `POST /reviews` create payloads; reconcile current-account pending reviews first.
- **PR comments & replies:** `~/.agents/skills/k-github/references/pr-comments.md` —
  use `$'...'` for real newlines (never literal `\n`), clickable full commit URLs, no local screenshot paths, and follow `~/.agents/skills/k-review/references/pr_review.md` or `~/.agents/skills/k-review/references/pr_fix.md` anchoring.
- **PR create / body or title edit:** invoke `k-compose-pr` + load `~/.agents/skills/k-github/references/pr-create.md`.
- **Issue create / body or title edit:** invoke `k-compose-issue` + load `~/.agents/skills/k-github/references/issue-create.md`.
- **UI-related feedback (reviews, comments, replies):** require `ui_evidence_attachments` handoff outside the body, a source-settled note (styles/props/component contract), or a valid blocker/non-applicability reason; NEVER embed local paths.
