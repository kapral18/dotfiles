---
name: k-ai-kb
description: "Use to search past-session knowledge with ,ai-kb or store a verified reusable gotcha or recipe."
---

# Durable Knowledge (`,ai-kb`)

On-demand local knowledge base (nothing auto-injects). Task progress belongs in `,task handoff` (`k-handoff`).
Full contract: `~/.agents/skills/k-ai-kb/references/cli.md` (`,ai-kb <cmd> --help` wins on conflict).

- **Search** before starting on a familiar subsystem or unfamiliar error: `,ai-kb search "<literal identifiers or error text>" --limit 5 --json`.
  Paraphrase matches poorly; treat hits as leads and verify live.
- **Remember** (at most a few verified, specific, reusable capsules per session, at the end):
  1. Search first with literal identifiers. Stale/wrong hit → pass `--supersedes <id>` (amends in place); duplicate → stop.
  2. Set every metadata field deliberately (`--kind`, `--scope`, `--workspace` only for `workspace`/`project`, `--source`, `--confidence`, `--domain`).
     Fix degraded-metadata warnings; never ignore them.
  3. Front-load literal identifiers in title and body.
  4. Single-quote prose args (or use heredoc/stdin) so backticks do not trigger shell substitution.
  5. Read back via `,ai-kb get <id> --json`.
