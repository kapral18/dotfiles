---
name: k-build
description: "Manual-only recipe to implement an approved k-spec plan inline."
disable-model-invocation: true
---

# Build

Implement the approved `k-spec` plan inline under `~/AGENTS.md` §1–§5.

- **Authority:** Read the plan and its approval; do not re-ask for working-tree edits, generation, or planned checks.
  Route missing material intent back through `k-spec`. Keep the plan's out-of-scope list binding.
- **Implement:** Follow dependency order; do not assume different files are independent.
  Update every co-edit-set member in the impact map (prove unchanged consumers unaffected).
  If a discovery invalidates the approved approach, stop and bring the decision to the user instead of silently shifting scope.
- **Verify:** Run planned checks once on the finished change, cheap prerequisites first, keeping full logs and real exit codes.
  For requested visual/runtime live checks, load `~/.agents/skills/k-ui-capture/SKILL.md` (and `~/.agents/skills/k-live-ui-windows/SKILL.md` only when Windows coverage is requested).
  Run required `k-review` Verify mode per `~/AGENTS.md` §3 step 5.
- **Output:** Change summary, each criterion as `passed`, `failed`, `blocked`, or `unverified` (live check required) with evidence, open decisions, and compatibility impact.
