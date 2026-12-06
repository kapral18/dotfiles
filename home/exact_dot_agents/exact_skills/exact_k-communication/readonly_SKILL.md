---
name: k-communication
description: "Use when drafting human-visible communication; apply canonical tone/style before external text."
---

# Communication (External Tone & Style)

Governs **wording of external human-visible content** on any surface (proactive:
PR/issue bodies, commits, release notes, announcements, new comments; responsive: replies).
Publication approval stays with `~/AGENTS.md` §5; surface skills own mechanics;
in-session chat uses `~/AGENTS.md` §8 (whose terseness does NOT override this skill's friendly external register).

Required load point before drafting (even draft-only with no side effect yet):
`k-compose-pr`, `k-compose-issue`, `k-git` (commits), `k-github`, `k-slack`, `k-google-workspace`, `k-review`.
Also load `~/.agents/skills/k-anti-slop/SKILL.md` and `~/.agents/skills/k-anti-slop/references/prose.md` (reuse if already loaded).

## Core tone

- Direct, friendly, polite, plain language; no corporate filler.
  Match surface register (conversational for social/Slack replies, not lab reports).
- Collegial and neutral; NEVER confrontational or accusatory. State missing/wrong items neutrally without blame.
- Separate observed (evidence) from inferred (hypothesis) from recommended (action).
  Per `~/AGENTS.md` §2, politeness MUST NOT imply an unverified claim is right;
  distinguish confirmed, refuted, and unsettled findings instead of placating.
- **Session invisibility:** NEVER narrate the assistant, workflow, tool calls, or drafting errors.
  Strip session-only artifacts (`~/AGENTS.md` citations, skill/agent/packet names, task/worker IDs, `Unknown because` markers, `Compatibility impact:` lines, handoff/scratch paths, hook notes).
  Keep legitimate domain facts (tool/model/API names when they are the subject).
  Exception: a verified domain overlay mandating AI-attribution trailers.

## Concision & budgets

Narrative words only (code blocks and links excluded); never cut a fact, real hedge, or safety qualifier for brevity:

- Thread reply, chat message, ack: **≤40**
- PR/issue comment, review reply: **≤80**
- PR description, issue body, release note: **≤200** + optional short bullets

Cut anything inferred from thread/diff/PR title; prefer no message over low-signal noise.
No headline summaries, status prefixes, or `RE:` headers.
PR review summary bodies are short acknowledgements (`Looks good.` or `Left inline feedback.`) — never repeat inline findings.
Argue from technical reason or open questions, NEVER time/effort ("didn't have time", "for now", "quick fix").

## Shape & structure

1. **The point** (first sentence): what changed, ask, or finding.
2. **The doubt** (if any): assumption or unverified item in one plain clause.
3. **The request** (if recipient must decide/act).

For longer artifacts, use the shortest complete primitive: verdict line → bulleted anchor list (one clause + link each) → short table (**≤5 columns**) → `## Summary`/`## Why` only when needed.
One topic per paragraph/bullet; references beside the claims they support; copyable commands on their own lines.
Never restate earlier bullets in a later section.

Link canonical commits/threads/issues rather than re-explaining.
On GitHub, code/file/symbol and commit references MUST be clickable links (head SHA source; full commit URL, never bare hash).

## Existing threads

Before drafting a reply to any existing message/thread, MUST load `~/.agents/skills/k-communication/references/thread-replies.md` and verify current state first.
