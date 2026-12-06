---
name: k-interview-me
description: Interview the user until you have 100% confidence about what they actually want.
disable-model-invocation: true
---

# Interview Me

Investigate read-only first, then ask **one fork-closing question at a time**, wait, update understanding, and repeat until every remaining interpretation yields the same output and testable success criteria.

- **Answer first:** resolve everything evidence can settle (code, probes, history); ask only what evidence cannot.
- **Dependency order:** ask the most branch-eliminating question first so answered forks prune later ones.
- **Lead with a pick:** give your recommended answer + rationale for each question (or note when genuinely open).
