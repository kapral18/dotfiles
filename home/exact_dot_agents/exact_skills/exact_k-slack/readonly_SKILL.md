---
name: k-slack
description: "Use for Slack MCP effects: send/schedule messages, thread replies, reactions, canvas create/update, Slack drafts."
---

# Slack (MCP Mechanics)

Slack MCP side effects only (wording: `~/.agents/skills/k-communication/SKILL.md`; publication gate: `~/AGENTS.md` §5).
Call read-only Slack tools directly with no gate (`slack_search_*`, `slack_read_*`, `slack_get_reactions`, `slack_list_channel_members`).

- **Human-visible mutations (`~/AGENTS.md` §5 gated):** `slack_send_message`, `slack_schedule_message`, `slack_add_reaction`, `slack_create_canvas`, `slack_update_canvas`.
- **User-only mutation:** `slack_send_message_draft` (writes to user's Slack Drafts only when asked;
  never replaces showing exact payload in session; strips link targets from markdown links).
- **Subagents MUST NOT** call any Slack mutation tool — return drafts and resolved IDs instead.

## Before any mutation

1. **Resolve live IDs** (never from memory): `channel_id` via `slack_search_channels` (user ID = DM channel ID), `thread_ts` from `slack_read_thread` or a search hit's `ts`.
2. **Draft** via `~/.agents/skills/k-communication/SKILL.md` in standard markdown (`<=5000` chars per text element).
   Never emit Slack's `<URL|label>` form.
3. **Preflight:** show target (channel/DM, `thread_ts` or top-level, `reply_broadcast`, `post_at`, canvas + section IDs), exact text, and effect; wait unless existing `~/AGENTS.md` §5 approval covers that exact target, payload, and effect.
   A harness tool-approval prompt does not replace this step.
4. **Send once & read back:** on an ambiguous result, read back before any retry — NEVER re-send to recover.
   Report the returned message/canvas link (or verify via `slack_read_thread` if missing).

## Tool-contract constraints

- Externally shared (Slack Connect) channels reject send and schedule.
- `slack_schedule_message`: `post_at` is a Unix timestamp 2 min to 120 days ahead; uneditable via API.
- Duplicate reactions succeed silently — call `slack_get_reactions` before `slack_add_reaction`.
- Canvas section IDs change on every update — call `slack_read_canvas` immediately before each `slack_update_canvas`; NEVER reuse stale IDs.
- Private channels/DMs: read only with explicit consent for that source; NEVER republish DM permalinks or private-channel content on another surface.
