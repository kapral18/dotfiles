---
name: k-spec
description: "Use when a request needs a written implementation plan with acceptance criteria before coding."
---

# Spec

Turn the request into the smallest actionable plan:

1. Verify the problem from source (reuse prior research). If already done or superseded, report evidence instead of planning redundant work.
2. Resolve forks from evidence; ask one direct question only for genuine user decisions.
   Apply any verified domain overlay's planning checklist.
3. Record the semantic delta (old rule, new rule, intended differences, preserved differences, evidence) and impact map (callers/consumers, invariants, co-edit set: tests, docs, generated outputs, completions, diagrams).
4. Define acceptance criteria tagged `check:` or `judgment:` per `~/.agents/skills/k-spec/references/check-strength.md` covering both intended and preserved behavior (a test command alone is not proof of coverage).
   Leave unrun checks `planned`, not passed.
5. Render using `~/.agents/skills/k-spec/references/packet-template.md` and show in chat (if keeping across sessions, save via `,task handoff save <topic>` per `~/.agents/skills/k-handoff/SKILL.md`).

Keep target, constraints, in/out of scope, side effects, compatibility intent, and external decisions explicit.
A plan grants no authority to commit, publish, or start unapproved work; if implementation is already approved, proceed without re-asking.
Return the plan, planned checks, and open user decisions.
