---
name: k-compose-issue
description: "Use when drafting GitHub issue title/body or publication packet; no gh side effects."
---

# Compose Issue

Produce an issue title/body draft and publication packet only — NO `gh` mutations (read-only `gh`/API allowed to read referenced context).
Route creation/edits to `~/.agents/skills/k-github/SKILL.md`.
Load a verified repo/org domain overlay (never guessed) for environment fields and repo-specific policy.

## Workflow

1. For any referenced PR, issue, comment, thread, URL, or media, complete GitHub Context Intake (`~/.agents/skills/k-review/references/pr_common.md`).
   For contested/historical/precedent context, run Ambient Topic Exploration (`~/.agents/skills/k-review/references/pr_context_audits.md`).
2. Load `~/.agents/skills/k-communication/SKILL.md` before drafting (draft-only requests are still publication text).
3. Extract verified problem statement, expected behavior, actual behavior, and numbered portable repro steps.
   Include only material logs/screenshots (redact secrets).
4. Sanitize public text: use portable terms (`local app`, `http://localhost:<port>`, `a user with only <privilege>`);
   strip private hostnames, local domains, `/tmp/...`, `$HOME` paths, browser session IDs, local usernames (unless explicitly part of setup instructions), and session artifacts (`k-communication`).
5. If creation is in scope, check `gh issue create --help` for `--type name` and fetch actual repo issue types before picking:
   - `Bug`: verified unexpected behavior, regression, crash, broken UI, wrong output, failing workflow.
   - `Enhancement`: feature request, improvement, new functionality.
   - `Task` / `Meta` / `Epic` / planning types: explicit user/domain evidence required.
   - A `bug` label does NOT satisfy the GitHub issue type gate.
6. Build the issue publication packet (**outside** the issue body; NEVER hand off to `k-github` if any required field is missing or `blocked`):
   - `issue_type`: exact type, source evidence, `status: approved_to_apply | pending_approval | not_applicable | blocked` (required when repo exposes issue types).
   - `metadata`: labels/assignees/milestone/projects, evidence, `status: none | not_applicable | approved_to_apply | applied | deferred | pending_approval`.
   - `relationships`: parent/sub-issue links, linked issues/PRs, status.
   - `duplicate_check`: queries run, hits read, verdict.
   - `intake`: full references read, skipped + reasons, contribution.

Flag missing crucial repro/environment detail explicitly instead of guessing.

```markdown
## Problem

## Expected

## Actual

## Reproduction

## Notes
```
