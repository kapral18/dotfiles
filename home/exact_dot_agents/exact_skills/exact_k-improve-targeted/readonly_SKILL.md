---
name: k-improve-targeted
description: "Manual-only: propose one evidence-backed improvement to a targeted part of the codebase."
disable-model-invocation: true
---

# Improve Targeted

Resolve the requested scope (`@path`, directory, module, or component) and inspect its files, tests, docs, and integration.
Recommend **at most one** improvement for that target that clearly earns its cost now;
if none clears that bar, decline and name the strongest rejected candidate briefly.

Route elsewhere: whole codebase (`~/.agents/skills/k-improve-codebase/SKILL.md`), branch/PR/issue (`~/.agents/skills/k-improve-branch/SKILL.md`), uncommitted diff only (`~/.agents/skills/k-improve-local/SKILL.md`), multi-idea brainstorming.

- Prefer strengthening the targeted part, including simpler interfaces and fewer comments/tests with material protection preserved;
  additions must earn their cost.
  Recommend unrelated cleanup, package churn, or speculative abstractions only when payoff is unusually clear.
- Present the recommendation first; edit files ONLY after explicit approval.
- **Recommending:** name the single change, why it matters, targeted evidence, affected consumers/co-edit set, and expected validation.
- **After approval:** keep scoped to the target, update changed docs, validate, and report `Compatibility impact: none | removed (requested) | kept existing (requested)`.
