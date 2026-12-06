# PR Publication Packet Reference

The gate cannot be satisfied from previews or sliced fields.
Complete every required field, or stop with `blocked` naming exact missing fields.

## Required fields

- `template`: selected template (read actual overlay template file if present), reason, required-section checklist, `status: satisfied | blocked`.
- `screenshots`: `captured | not_requested | not_applicable | blocked | explicitly_skipped`.
  Capture visual proof ONLY when the user requests UI proof/capture (`~/AGENTS.md` §3 step 4; a PR request alone is NOT that request) —
  otherwise record `not_requested` and include portable manual UI steps in the Test Plan for UI/runtime diffs.
  When requested, follow `~/.agents/skills/k-ui-capture/references/proof-mode.md` in full (Behavior inventory, coverage/comparison frames, Existing published proof gate, Claim map; reuse `/k-build` manifest if present; for non-visual UI bugs capture visible trigger/result states + record assertion in Test Plan).
  Include folder/filename map for `captured` and user approval quote for `explicitly_skipped`.
- `test_plan`: reviewer-runnable steps, linked-issue `## Reproduction`/`Expected`/`Actual` coverage, plus exact executed commands and observed results (never claim an unrun check).
- `metadata`: proposed labels/assignees/milestone/projects, source/rationale, `status: none | not_applicable | approved_to_apply | applied | deferred | pending_approval` (unapproved proposals stay `pending_approval` unless explicitly deferred).
  Leave PR reviewer fields unset.

## Body rules

- Keep short and bulleted.
  Do NOT collapse required template headings (`## Root Cause`, `## Fix`, `## Rationale`, `## User-Facing Behavior`) into `## Summary`;
  verify final headings against template checklist.
- **Test Plan:**
  - Verify every command/step before writing; keep unverified steps as composer-only placeholders outside the PR body.
  - NEVER enumerate changed test paths, spec filenames, fixtures, snapshots, or diff file lists as the plan (mention paths only inside runnable commands/repro steps).
  - Manual steps: one action or one expected observation per step with literal UI labels, commands, values, keystrokes, and API names.
  - False-positive check: confirm the plan would FAIL without the fix (keep prerequisite state like cache warming).
  - Adapt linked-issue `## Reproduction`/`Expected`/`Actual` into observable steps;
    if manual repro was not run, state that and keep portable reviewer steps.
    Keep executed automated commands separate from manual-only `## Test Plan` steps.
- For removed/replaced legacy infrastructure, `## Root Cause` must state why it existed and why it no longer applies (no "always wrong" without origin evidence).
- **Sanitize:** strip machine-specific hosts, ports, paths, temp files, workspace names, browser-session URLs, local usernames, and agentic-session artifacts (`~/.agents/skills/k-communication/SKILL.md`).
  Use portable wording (`local app`, `http://localhost:<port>`, `a user with only <privilege>`).
- **Media (`## Screenshots`):** include ONLY when `captured`; omit for `not_requested`/`not_applicable`/`explicitly_skipped` (`blocked` stops publication).
  Upload solely via `~/.agents/skills/k-github/references/attachments.md` (no `attach:` placeholders, fabricated URLs, or drag-and-drop asks; requires upload approval; follow its titled-block, baseline-vs-comment, and bare video URL rules).
- **Decision log:** for externally visible decisions (API shape, privilege model, error response, storage format, default), add `## Decisions` (`**<decision>** — risk: <what goes wrong>`).
  Omit for internal choices.
- **Issues:** `Closes #X` only when merge should close; `Addresses #X` otherwise; verified issue numbers only.

## General template

```markdown
Closes #X | Addresses #X

## Summary

-

## Test Plan

-

## Screenshots

**<caption — static visual change>:**

Before:

<img src="https://github.com/user-attachments/assets/<uuid>" alt="<caption> (before)" />

After:

<img src="https://github.com/user-attachments/assets/<uuid>" alt="<caption> (after)" />

**<caption — interactive behavior>:**

Before:

https://github.com/user-attachments/assets/<uuid>

After:

https://github.com/user-attachments/assets/<uuid>
```
