# Upgrading

1. Compare frontmatter `tool_version` (**anchor**) with `<tool> --version` (**installed**). Stop if equal.
2. Clone to `/tmp/<tool-name>` (or reuse via `git -C /tmp/<tool-name> fetch --prune --tags` — never `git pull`).
3. List tags (`git tag -l`; common styles: `v3.32.2`, `3.32.2`, `cli/v3.32.2`, `bk/v3.32.2`).
   If the anchor tag is missing, treat the whole skill as unverified and re-audit every command against `--help`.
4. Diff `git diff <anchor-tag>...<installed-tag> -- <cli-paths>` focusing on commands, flags, subcommands, help text, and entrypoints (skip tests/CI/unrelated docs).
5. Verify each change against `<tool> --help` / `<tool> <subcommand> --help`; update only affected sections (never propagate unverified changes).
6. Bump frontmatter `tool_version` to the installed version and verify with `chezmoi diff`.
