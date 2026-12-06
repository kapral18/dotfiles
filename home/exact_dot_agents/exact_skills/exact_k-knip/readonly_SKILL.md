---
name: k-knip
description: "Use when finding unused JS/TS files, deps, exports, package entries, or missing/unlisted deps with knip."
tool_version: knip 5.88.0
---

# Knip

Copy/paste detection belongs in `~/.agents/skills/k-jscpd/SKILL.md`.
Knip detects project-wide unused files, deps, and exports — not intra-file unused locals (use a linter).

1. Verify `knip` / `npx knip --version`; run `npx knip --help` for flags (`--production`, `--fix`, `--allow-remove-files`, `--reporter json`).
2. Run `npx knip` and read **configuration hints first** (top of output); check `knip.json`/`knip.jsonc` if present.
3. Without cleanup/removal authorization (`~/AGENTS.md` §1), report findings and required config fixes without editing config or code.
4. For authorized cleanup: fold source-verified config fixes into the production batch (do not iterate the scanner to green), then fix in order: unused files → unused dependencies/devDependencies → unused exports.
5. Re-run once on the finished change; report remaining or newly exposed issues without opening another batch.

## Confidence rules (within cleanup authorization)

- **Safe to remove:** orphaned files, unused deps, internal unused exports, unused type exports.
- **Ask first:** `src/index` / `lib/` / public API paths, potentially CLI-only or peer deps, dynamically imported files.
