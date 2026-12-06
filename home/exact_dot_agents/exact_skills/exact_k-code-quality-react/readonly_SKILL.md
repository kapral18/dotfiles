---
name: k-code-quality-react
description: "Use when editing, reviewing, or refactoring React/JSX/TSX components, hooks, or client-side UI behavior."
---

# React Code Quality

Extends `~/.agents/skills/k-code-quality/SKILL.md` unless local rules are stricter.
When markup, styling, or accessibility semantics change, also load `~/.agents/skills/k-code-quality-web/SKILL.md` (reuse if already loaded in this invocation).

- **Components:** prefer hooks and composition over classes; keep props explicit and typed;
  split only when it cuts real complexity or matches local convention; do not add speculative configurability, callbacks, context, memoization, or state.
- **Hooks & state:** keep hooks unconditional/ordered; prefer derived values over duplicated state;
  use effects strictly for synchronizing with external systems (not derivable render state);
  keep effect deps honest unless a verified local reason justifies disabling the rule.
- **UI behavior:** treat loading, empty, error, and disabled states as user-visible behavior; preserve keyboard/focus behavior;
  derive table/list presentation, sort keys, and filters from the same canonical attribute value with explicit formatting/comparison rules.
- **Verification:** check interaction/layout via component contract or durable unit render test (`~/AGENTS.md` §3 steps 3–4;
  source verification alone does not require adding a test).
