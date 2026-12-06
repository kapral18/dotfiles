---
name: k-google-workspace
description: "Use for gws Google Workspace: Gmail, Drive, Calendar, Docs, Sheets, Slides, Forms, Contacts, Chat, Tasks, Apps Script."
tool_version: "gws 0.22.5"
---

# Google Workspace (`gws`)

Use `gws` as the primary Google Workspace interface (manual HTTP only for unsupported ops;
browser automation only for user-requested visual QA or UI-only gaps — ask before switching tools).
Check `command -v gws` / `gws --version` / `gws --help` as needed; inspect every method with `gws schema <service.resource.method>` before invoking `gws <service> <resource> [sub-resource] <method>` — never invent names, params, bodies, or scopes.

## Accounts & auth gotchas

- One credential set per config dir (`~/.config/gws`, no `--account`/`--profile` flag).
  For a second account, copy `client_secret.json` into a separate dir and prefix every call with `GOOGLE_WORKSPACE_CLI_CONFIG_DIR=<dir>` —
  never re-login in the default dir.
- Confirm active identity via `gws auth status` (`user` field) before any mutation.
- `gws auth login --full` adds `pubsub` and `cloud-platform`; Workspace-managed accounts (`hd=` in OAuth callback) can reject consent as invalid scope — use plain `gws auth login`.
- Non-owner accounts need two GCP project grants on the OAuth client: OAuth consent-screen test user (Google Auth Platform → Audience;
  missing → `access_denied`) and IAM role `Service Usage Consumer` (missing → 403 `serviceusage.services.use` after login;
  IAM propagation takes minutes).

## Specialized references

- **Google Slides** design/automation: `~/.agents/skills/k-google-workspace/references/slides-deck-design-and-automation.md`.
- **Google Docs anchored inline comments** (known API gap — requires UI fallback):
  `~/.agents/skills/k-google-workspace/references/docs-inline-comments.md`.

## Loop, targeting & safety

1. Identify exact account and target (`gws schema ...` → minimal `list`/`get` → mutate → re-read to verify).
   On failure, inspect `gws schema` and report exact auth/scope/param error.
2. Use explicit live IDs (Gmail default: `{"userId":"me"}`). Enumerate exact verified IDs before delete/remove/trash/send.
   Default to JSON output; pass `--page-all` only when full results are requested and manageable.
3. Human-visible sends (Gmail, Chat, Doc comments) follow `~/AGENTS.md` §5 approval rules and `~/.agents/skills/k-communication/SKILL.md` for wording.
4. Gmail helpers `+send`, `+reply`, `+reply-all`, `+forward` accept `--draft` (saves draft without sending — needs no send approval;
   **a subagent never runs these helpers**). `+forward` includes original attachments by default; pass `--no-original-attachments` to omit.
