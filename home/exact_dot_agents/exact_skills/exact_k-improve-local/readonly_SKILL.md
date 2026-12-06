---
name: k-improve-local
description: "Manual-only: propose one evidence-backed improvement to the local changes."
disable-model-invocation: true
---

# Improve Local

Inspect git status and full staged/unstaged diff.
Recommend **at most one** improvement for the current local changes that clearly earns its cost now;
if none clears that bar, decline and name the strongest rejected candidate briefly.

Route elsewhere: whole codebase (`~/.agents/skills/k-improve-codebase/SKILL.md`), branch/PR/issue (`~/.agents/skills/k-improve-branch/SKILL.md`), targeted module (`~/.agents/skills/k-improve-targeted/SKILL.md`), multi-idea brainstorming.

- Prefer strengthening the diff's purpose, including fewer comments/tests and less scaffolding with material protection preserved;
  additions must earn their cost.
  Recommend unrelated cleanup, package churn, or speculative abstractions only when payoff is unusually clear.
- Present the recommendation first; edit files ONLY after explicit approval.
- **Recommending:** name the single change, why it matters, local evidence, affected consumers/co-edit set, and expected validation.
- **After approval:** keep scoped to the local changes, update changed docs, validate, and report `Compatibility impact: none | removed (requested) | kept existing (requested)`.
