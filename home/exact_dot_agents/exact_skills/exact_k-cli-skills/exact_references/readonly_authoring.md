# Authoring

1. Read `<tool> --version` for the installed version.
2. Locate the canonical GitHub repo (`gh` or web search) and clone to `/tmp/<tool-name>`.
3. Inspect CLI surface from source: command/subcommand registration, flag/arg declarations, help templates, defaults, and output formats (skip tests, CI, unrelated docs).
4. Cross-verify every command, subcommand, and flag against `<tool> --help` and `<tool> <subcommand> --help` — `--help` is truth;
   omit anything unverifiable against the installed binary.
5. Create `home/exact_dot_agents/exact_skills/exact_k-<name>/readonly_SKILL.md` (and optional `exact_references/readonly_*.md`).
   Set `tool_version: "<binary> <version>"` in frontmatter; use the real binary name on `PATH`, not wrapper aliases.
6. Done when every documented command/flag appears in `--help`, `tool_version` matches `--version`, and `chezmoi diff` + `chezmoi apply` succeed.
