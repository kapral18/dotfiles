---
name: k-omp
description: "Use in OMP to select native structured-read, code-intelligence, and agent tools."
---

# OMP Runtime Adapter

Apply ONLY in OMP; generic workflow, evidence, and publication gates stay unchanged.
Use native `scout` and `k-agent-reviewer` per `~/AGENTS.md` §3–§4.

- **Browser:** use `~/.agents/skills/k-playwriter/SKILL.md` for all real-browser work (incl. existing tabs and live overlays), NOT OMP's native `browser` tool.
- **Structured `read`:** prefer over shell readers for source ranges, archives (`.tar`/`.tgz`/`.zip`), read-only SQLite (`.sqlite`/`.db`), documents (PDF/office/EPUB/RTF), notebooks, images, and URLs (pass `:raw` when verbatim bytes matter).
  Does NOT replace requested browser UI/frame evidence or live GitHub/API reads before mutations.
- **Code intelligence:** use `lsp` (definitions/references/renames/diagnostics/code actions), anchored `edit` for narrow edits, and `ast_edit` only for repeated structural rewrites (explicitly apply/reject each proposal).
- **GitHub cache:** `issue://` and `pr://` are cached reads only; fetch live `gh`/API evidence before mutations, reconciliation, or readbacks.
