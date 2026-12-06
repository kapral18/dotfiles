---
name: k-ui-capture
description: "Use when asked to prove UI visual/behavior, audit a diff for capturable changes, or capture/upload PR screenshots or videos."
---

# UI Capture

Creation-side live-UI proof: verify a **built or changed** UI against its **intended visual, state, or behavior**, capture proof screenshots/videos, and (when asked) upload them to GitHub.
Runs **only** when the user asks for UI proof or capture.

Shared contracts (loaded when their step applies):

- Core proof mechanics: `~/.agents/skills/k-ui-capture/references/proof-mode.md` (also loaded directly by `k-build` and `k-compose-pr`)
- Runtime targets, Playwriter preflight, readiness, data/setup ladder: `~/.agents/skills/k-review/references/live-ui-runtime.md`
- Video recording: `~/.agents/skills/k-playwriter/references/video-recording.md` (load in full before recording)
- Pre-upload QA, browser-assisted upload, markdown embeds: `~/.agents/skills/k-github/references/attachments.md`

Out of scope: reviewing PRs/regressions (`~/.agents/skills/k-review/SKILL.md`), changes with no UI/runtime surface (skip), generic browser automation (`~/.agents/skills/k-playwriter/SKILL.md`).

## Non-Skippable Publication Gate

Before any upload or PR/issue body/comment edit:

1. Load `~/.agents/skills/k-ui-capture/references/proof-mode.md`.
2. Produce its full return shape through `claim_map`.
3. Proceed only with zero unmapped behavior claims in the target publication text.

Without the proof-mode return shape, return `upload_status: skipped` or `pending_approval` and leave PR/issue media unchanged.
Accept only proof-mode captured or reused assets — synthetic clips, test-result clips, and prose caveats are inadequate publication assets.

## Entry selection

- **Direct verify** (user names target and intended visual/behavior): skip Steps 1–2;
  run Steps 3–5 with the user's description as oracle (upload only when asked).
- **Diff audit** (discover and prove UI changes in a diff/PR): run Steps 1–5 in order.

## Workflow

- **Steps 1–2 (Diff audit only):** read and follow `~/.agents/skills/k-ui-capture/references/diff-audit.md` in full before Step 3.
- **Step 3 — Reuse check (existing PR only):** run the Existing published proof gate in `~/.agents/skills/k-ui-capture/references/proof-mode.md` before capturing.
  Classify every item `reused` (existing URLs) or route to Step 4 with adequacy/staleness evidence.
- **Step 4 — Capture:** run `~/.agents/skills/k-ui-capture/references/proof-mode.md` inline per routed item (its base-runtime exception covers `before` presentation artifacts).
  Done when every routed item has `met`/`unmet`/`blocked` + manifest entries.
- **Step 5 — Gated upload & markdown:** read and follow `~/.agents/skills/k-ui-capture/references/upload-and-markdown.md` in full.
  Upload only when explicitly approved or covered by a workflow approval packet;
  otherwise return local paths with `pending_approval`/`skipped`.

## Deliverable

`audit_summary` (diff-audit only: items, classification, frame `baseline` | `intra-change` | `head-only`, excluded files), `proof_reuse`, `capture_manifest`, `claim_map` (every embed claim → item → asset, or `n/a`), `upload_status` (`uploaded` with URLs | `pending_approval` with local paths | `skipped`), `markdown_snippet` (when uploaded).
