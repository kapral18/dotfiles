---
name: k-walkthrough
description: "Explore a codebase interactively: trace flows, map component relationships, and render architectural diagrams."
disable-model-invocation: true
---

# Walkthrough

Read-only exploration of multi-component architecture, execution flows, and relationships (skip for single-file reads, quick symbol lookups, or code edits).

1. **Frame:** restate the question, boundary, likely entrypoints, and whether a diagram or written walkthrough fits best.
2. **Explore:** follow references, imports, and call sites.
   Prefer dedicated tools when available — `walkthrough(topic, context)` and `walkthrough_diagram(code, summary, nodes)` —
   otherwise local file reads and searches.
   For PR context from base, read `git show <base>:<path>` + local `rg` as background only; validate changes against the branch diff.
3. **Present:** anchor every node/step inside the boundary to a concrete `file` + symbol/callsite.
   Render an ASCII diagram only when it materially improves understanding — load `~/.agents/skills/k-walkthrough/references/diagram-nodes.md` first for node metadata (not needed for written walkthroughs).
   Otherwise emit a concise written walkthrough with the same evidence trail.
