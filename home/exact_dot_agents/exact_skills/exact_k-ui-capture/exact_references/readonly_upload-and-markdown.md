# Upload and markdown

## Step 5 — Gated upload and markdown

Follow `~/.agents/skills/k-github/references/attachments.md` end to end (pre-upload QA, browser-assisted upload, embedding).

- Upload only newly captured media; reuse Step 3 URLs for reused pairs.
- Build the Claim map (`~/.agents/skills/k-ui-capture/references/proof-mode.md`) first (zero unmapped behavior claims;
  drop unmapped claims).
- **Channels:** `baseline` pairs → PR/issue body's main Screenshots/Videos section;
  `intra-change` pairs → separate comment/thread for reviewer re-verification;
  `head-only` → only in an explicitly approved non-baseline location after showing the claim map.
- Uploading is a GitHub side effect: show QA summary, claim map, and destination, then wait for explicit approval or a workflow-defined approval packet.
- After upload, emit the ready-to-paste markdown block.

Done when new media is uploaded with markdown + complete claim map + verified channel, or local manifest paths are returned with `pending_approval`/`skipped`.
