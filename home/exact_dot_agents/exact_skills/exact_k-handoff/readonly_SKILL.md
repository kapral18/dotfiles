---
name: k-handoff
description: "Use for handoff/continue/resume/pick up <topic> or mid-task harness switches via ,task handoff."
---

# Handoff

`,task handoff` stores one note per topic in `~/.local/share/agent-handoffs/<repo>/<topic>.md` beside the session's intent card, shared across harnesses and worktrees.
Run `,task --help` and `,task handoff --help` for full CLI flags. Pass `--session <id>` only when a hook named it.

## Save ("handoff X")

Use a lowercase slug (`auth-fix`), keep the note under 4 KB, and pipe it into `,task handoff save <topic>`.
Omit goal, `Done when`, scope, and the last five corrections (already on the card;
include **Goal** and verbatim corrections only when no card exists).

Required sections:

- **Approvals**: each active commit, push, or PR request (repo, branch, user's verbatim words) and opened PR (`owner/repo#number`), or `none`.
- **Decisions**: settled decisions with reasons.
- **State**: done items, unverified changes, last check command + result, starting commit, pre-existing changed paths (or backup location), and any `k-review` Verify baseline path.
- **Remaining**: ordered work left, blockers, and user questions.
- **Files**: key paths, one per line.
- **Verify**: commands proving completion.

Point to paths instead of pasting diffs, logs, or transcripts. Defer secrets/verification to `~/AGENTS.md` §2 and §5.

## Continue ("continue X")

1. Run `,task handoff resume <topic>` (if unknown, run `,task handoff list [--all]` and ask;
   if this session already holds another card, ask before `,task card clear`).
2. Verify git state and named files before trusting the note or card.
3. Active **Approvals** carry over per `~/AGENTS.md` §5; verify repo and branch match first.
4. Resume the first remaining item; do not redo checked items unless evidence contradicts them.
5. Save an updated note on another handoff request or direction change.
