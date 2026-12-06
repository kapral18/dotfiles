---
name: k-compose-pr
description: "Use when drafting PR title/body or publication packet; no gh side effects."
---

# Compose PR Body

Produce a PR title/body draft and PR publication packet only — NO GitHub mutations (read-only `gh`/API allowed to fetch referenced context).
Route side effects to `~/.agents/skills/k-github/SKILL.md` and review feedback to `~/.agents/skills/k-review/SKILL.md`.
Load a verified repo/org domain overlay (never guessed from wording) for repo-specific sections, footer, release notes, labels, ownership, or environment fields.

1. Inspect diff/branch context and linked issue/PR refs.
2. For any referenced PR, issue, comment, thread, URL, or media, complete GitHub Context Intake in `~/.agents/skills/k-review/references/pr_common.md` first.
   For contested/historical/precedent context, run Ambient Topic Exploration in `~/.agents/skills/k-review/references/pr_context_audits.md`.
3. Load `~/.agents/skills/k-communication/SKILL.md` before drafting (draft-only requests are still publication text;
   strip session artifacts from the draft while keeping them in the in-session summary).
4. Extract verified evidence only (summary, Test Plan, migration notes).
   Verify every proposed Test Plan command/manual step from source, CLI help, linked issue steps, or safe probe;
   keep unverified items as composer-only placeholders **outside** the PR body (omit issue link when no issue exists —
   do not keep a placeholder for it).
5. Load and apply `~/.agents/skills/k-compose-pr/references/publication-packet.md` in full to build the packet and apply body rules.

Output the PR title/body draft plus the publication packet **outside** the body (naming any placeholders needing confirmation).
NEVER hand off to `k-github` while any required packet field is missing or `blocked`.
