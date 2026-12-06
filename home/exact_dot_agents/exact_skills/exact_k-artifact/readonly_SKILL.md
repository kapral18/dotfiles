---
name: k-artifact
description: "Use for cache-only HTML artifacts, visual reports/diagrams, or live-page overlays without worktree writes."
---

# Agent Artifact

Use `,artifact` (run `,artifact --help` for full CLI) to build local browser review surfaces stored only under `$XDG_CACHE_HOME/agent-artifacts` or `~/.cache/agent-artifacts`.
Cwd/git root and herdr workspace are identity metadata only — never write `.agent-artifacts/` in a repo or touch `.gitignore`.

## Mode routing

- **Generated artifacts:** when authoring content, load `~/.agents/skills/k-anti-slop/SKILL.md` and select only the references matching prose, UI, or data displays in scope (reuse existing loads; grants no publication authority).
  MUST load `~/.agents/skills/k-artifact/references/generated-artifacts.md` before writing/opening/updating.
- **Live overlays:** MUST load `~/.agents/skills/k-artifact/references/live-overlay.md` before injecting (do not load authoring quality references for a read-only overlay).

## Commands & poller lifecycle

Key commands: `,artifact theme`, `write <name> --open`, `open <name>`, `poll <name> [--timeout 30]`, `pollers`, `poll-stop <name>`, `stop`, `live start <name>`, `live script <name>`, `path <name>`, `list`, `clean`.

- `poll` delivers grouped feedback batches plus an `archive` JSONL path for crash recovery.
  Use finite `--timeout` when waiting opportunistically.
- Pollers are scoped per herdr workspace ID + resolved worktree root.
  Use `poll-stop <name>` when done with one artifact and `stop` only when the whole session is done —
  never kill pollers from other worktrees/workspaces, and leave none running after task completion.

## Rules

- Do not use for routine short answers, external publication, or durable project docs (ask where to export before writing into a repo).
- Use original standalone HTML tailored to the task (no copying Lavish or other third-party tool themes);
  place any local assets under `,artifact path <name>`.
- Prefer built-in ambient primitives for dense views: `.density-compact`, `.card`, `.panel`, `.callout`, `.checklist`, `.pill`, `.metric`, and standard tables.
  Prefer interactive controls (filters, toggles, revealable detail, checklists) over static walls of text.
  One decision/plan/report/review surface per artifact.
- In live overlay mode, use injection instead of iframing protected pages, and verify the page is local/dev —
  never inject into production, shared cloud, or non-user-approved sites.
