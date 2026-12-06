---
name: k-code-quality
description: "Use when editing, reviewing, refactoring, or de-slopping implementation code or any repository artifact."
---

# Code Quality

Owns de-slop, artifact style, maintainability, edit scope, semantic dedupe, and artifact necessity at point of use (SOP owns compatibility and verification).
Match local style, `.editorconfig`, terminology, formatting, and contract strength.

## De-slop

- When reviewing any artifact, first load `~/.agents/skills/k-review/references/adversarial_stance.md` (reuse if already loaded).
- Always load `~/.agents/skills/k-anti-slop/SKILL.md` (independent of Secondary Skill Escalation) and select its references for the surfaces in scope (reuse if loaded).
- Cut or report anything that does not earn its place across any file type — wider than named patterns (dead code, duplicated logic, needless abstraction, restating comments, unrequested scope, misleading names, tests that cannot fail, padded prose).
- In the change's impact (`~/AGENTS.md` §3 step 1), fix slop that is a defect there and mention the rest;
  mention unrelated slop elsewhere without deleting it.

## Secondary skill escalation

Load ONLY after read/diff evidence proves the surface is in scope:

- React / JSX / TSX / hooks / client state → `~/.agents/skills/k-code-quality-react/SKILL.md`
- Tests / fixtures / mocks / assertions / test plans → `~/.agents/skills/k-code-quality-tests/SKILL.md`
- Browser HTML / CSS / layout / visual states / a11y / focus → `~/.agents/skills/k-code-quality-web/SKILL.md`
- Module interfaces / seams / testability → `~/.agents/skills/k-codebase-design/SKILL.md`
- README files → `~/.agents/skills/k-readme/SKILL.md`

## Minimal edit scope & semantic dedupe

- Use targeted edits, not full-file rewrites (if a rewrite is unavoidable, diff against original to verify no unrelated behavior dropped).
  Outside the request and impact (`~/AGENTS.md` §3 step 1), preserve all existing behavior.
- For non-mechanical edits, track the semantic delta (old rule, new rule, intended/preserved differences, evidence).
  Treat a changed relationship as the unit of scope: update co-located sibling consumers (comparators, filters, predicates, serializers, renderers, generated outputs, persistence, imports/exports) to keep projection symmetry.
  Identify consumers of non-code artifacts (configs, templates, instructions, completions, docs) before editing.
- Remove dead imports/vars/functions introduced or left dead by your change or inside impact; mention pre-existing ones elsewhere.
- **Check purpose before removing duplication:** confirm it is NOT an independently reachable point-of-use guard;
  keep local guards unless every entry path passes through the shared helper/reference.
- Do not add unrequested features, configurability, abstractions (add only to clarify a domain concept, remove meaningful duplication, hide complexity, or enforce an invariant — never by call-site count alone), or error handling for contract-unreachable states.
  Simplicity never licenses dropping behavior.

## Artifact necessity

Before adding any new file, config, dependency, service, wrapper, generated artifact, or tool metadata (unless named by the user), identify its consumer and prove the required behavior is missing without it and present with it.
If the without-it probe passes, do not add it (or remove it).
For tests, apply `~/AGENTS.md` §3 step 3 (distinct protection must earn maintenance cost).

## General code rules

- Precise TypeScript types (avoid `as any` and unnecessary assertions); ESM named imports; `async`/`await` over `.then()`.
- `snake_case` for new files unless project convention differs; spaced literals `{ key: 'value' }`, `[ 1, 2, 3 ]`.
- Name a literal when it clarifies domain meaning or removes meaningful duplication (not one-off indirection).
- Prefer composition over inheritance, pure functions over side effects, shallow nesting with early returns, cohesive functions split by responsibility rather than line count.
- Verify behavioral claims in comments/docstrings/commits (`"safe because"`, `"always"`, `"never"`, `"cannot happen"`) against code before trusting, preserving, or writing them.
