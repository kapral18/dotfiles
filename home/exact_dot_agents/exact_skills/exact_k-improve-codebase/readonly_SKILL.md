---
name: k-improve-codebase
description: "Manual-only: propose one evidence-backed improvement to the current codebase."
disable-model-invocation: true
---

# Improve Codebase

Inspect repo shape, docs, validation commands, and git state.
Recommend **at most one** repo-wide improvement that clearly earns its cost now;
if none clears that bar, decline and name the strongest rejected candidate briefly.

Route elsewhere: uncommitted diff only (`~/.agents/skills/k-improve-local/SKILL.md`), branch/PR/issue (`~/.agents/skills/k-improve-branch/SKILL.md`), targeted module (`~/.agents/skills/k-improve-targeted/SKILL.md`), multi-idea brainstorming.

- Prefer compounding leverage: sharper automation, better verification, safer generated config, or clearer agent/tool workflows.
  Recommend package churn, stylistic cleanup, or speculative abstractions only when payoff is unusually clear.
- Present the recommendation first; edit files ONLY after explicit approval.
- **Recommending:** name the single change, why it matters, evidence, affected consumers/co-edit set, and expected validation.
- **After approval:** keep scoped, update changed docs, validate, and report `Compatibility impact: none | removed (requested) | kept existing (requested)`.
