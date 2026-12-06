---
name: k-improve-branch
description: "Manual-only: propose one evidence-backed improvement to the current branch, PR, or issue goal."
disable-model-invocation: true
---

# Improve Branch

Inspect git status, branch name, diff/history, and any discoverable PR/issue context.
Recommend **at most one** improvement for the branch/PR/issue goal that clearly earns its cost now;
if none clears that bar, decline and name the strongest rejected candidate briefly.

Route elsewhere: whole codebase (`~/.agents/skills/k-improve-codebase/SKILL.md`), uncommitted diff only (`~/.agents/skills/k-improve-local/SKILL.md`), targeted module (`~/.agents/skills/k-improve-targeted/SKILL.md`), multi-idea brainstorming.

- Prefer stronger acceptance coverage, cleaner integration, sharper UX/API, clearer migration path, or lower review risk.
  Recommend unrelated cleanup, package churn, or speculative abstractions only when payoff is unusually clear.
- Present the recommendation first; edit files ONLY after explicit approval.
- **Recommending:** name the single change, why it matters, branch/PR/issue evidence, affected consumers/co-edit set, and expected validation.
- **After approval:** keep scoped to the branch goal, update changed docs, validate, and report `Compatibility impact: none | removed (requested) | kept existing (requested)`.
