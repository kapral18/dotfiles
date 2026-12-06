---
name: k-writing-great-skills
description: "Use when authoring/refactoring skills: invocation, triggers, references, leading words, pruning."
---

# Writing Great Skills

Match specificity to fragility: ordered steps where only one sequence is safe (destructive, auth, publication, interactive tooling);
outcomes, constraints, and completion criteria for judgment work.
Companion skills: CLI mechanics → `~/.agents/skills/k-cli-skills/SKILL.md`; hard boundaries & wording → `~/.agents/skills/k-instruction-boundaries/SKILL.md`.
Defer evidence, minimal edit scope, and publication gates to `~/AGENTS.md` instead of restating them.

## Invocation & description

- **Model-invoked** (default; omit `disable-model-invocation`): only when the agent or another skill must load it autonomously (reuse alone is not a reason).
- **User-invoked** (`disable-model-invocation: true`): human-facing one-line description;
  requires explicit invocation unless an authorized caller handoff applies (loading a file alone grants no side-effect authority).
  Do not infer context cost or loader behavior from this flag without checking the active loader.
- **`description` (prune hardest):** front-load leading trigger words (`Use when …`); one trigger per distinct branch (collapse synonyms);
  cut details already in the body; keep "when another skill needs …" only when real.

## Hierarchy & references

1. **In-skill step** (`SKILL.md` ordered action with a checkable, exhaustive completion criterion —
   e.g. "every modified file accounted for", not "produce a list").
2. **In-skill reference** (`references/*.md`, flat peer set loaded on explicit condition; never leave load triggers vague).
3. **External reference** (separate file via explicit pointer).

Co-locate each concept's definition, rules, and caveats under one heading.
Use established domain terms consistently; define unfamiliar shorthand.
**Always** use full deployed `~/.agents/skills/k-<name>/...` paths for bundled files (never bare filenames, or relative `references/...` paths — relative `references/...` paths are rejected by `make check`), and full chezmoi source paths for repo-only files.

## Pruning & splitting

- **Single source of truth:** one meaning, one place.
- **No-ops & relevance:** remove a line only after verifying it changes no required behavior on any reachable invocation (preserve unique requirements and independently reachable guards; never assume model defaults).
  Replace vague virtues ("be thorough") with concrete completion criteria.
- **Hard size bound:** keep reference files `< 20 KB` (`make check` enforces under `home/exact_dot_agents/`);
  `SKILL.md` is exempt but split/disclose before squeezing qualifiers.
- **No fossils:** write rules in present tense; drop incident stories, commit hashes, dates, "now/no longer" phrasing, and model names (keep version pins only as dated verification facts).
- **Avoid:** premature completion (sharpen criterion, or move later steps across a user-invoked/subagent boundary), duplication, sediment, sprawl.
- **Split** only by distinct invocation (new leading trigger or cross-skill reach) or sequence (seeing later steps causes rushing).
  Add a router skill when user-invoked skills exceed memory.
