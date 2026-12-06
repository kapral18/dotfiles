---
name: k-code-quality-tests
description: "Use when adding, editing, reviewing, or debugging tests or test plans."
---

# Test Code Quality

Apply `~/AGENTS.md` §3 step 3 (minimum sufficient test protection; writing tests does not expand implementation scope).

- Name the protected outcome or reachable failure, consequence, and independent oracle before adding a test;
  a change or absent coverage alone does not require one (zero added tests is valid when justified).
- Reuse/simplify existing tests before adding cases; consolidate or remove redundant, superseded, or implementation-pinning tests and unused scaffolding in scope (incl. absorbed prototype behavior).
- When fixtures, mocks, or assertions repeatedly need repairs while product behavior is unchanged, simplify or remove them instead of extending repairs.
  NEVER delete a failing test to conceal a confirmed product defect.
- NEVER add tests to justify a test-only helper or pin prose/wording, trivial wiring, incidental structure, or self-authored mock behavior.

## References (load before the matching step)

- Choosing cases / judging coverage: `~/.agents/skills/k-code-quality-tests/references/case-selection.md`
- Writing / reviewing test bodies: `~/.agents/skills/k-code-quality-tests/references/test-anatomy.md`
- Mocks, stubs, fakes, interaction assertions, internal seams: `~/.agents/skills/k-code-quality-tests/references/test-doubles.md`

## Core rules

- Read the full existing test file first (else 2–3 neighbors) and extend it instead of creating a parallel file;
  reuse local assertions, factories, real types/constructors, and setup style.
- **Determinism:** use sleeps, real network, wall-clock dependencies, or order-sensitive assertions only when required by the behavior under test; await real completion signals instead of arbitrary ticks.
  Keep assertions actionable.
- **Independent oracles:** derive expectations from the consuming system, upstream spec, or fixed contract —
  never from the generated/spec data against itself (no self-referential golden files).
  For artifact-producing changes (codegen, definitions, configs), verify acceptance against the real consumer's source/contract (`~/AGENTS.md` §3 step 4).
- **Validation:** run each planned check once on the finished change.
  Do not claim mutation coverage from a green run alone; optional high-risk mutation checks must establish control, mutation, and restoration without touching unrelated work.
  Name the snapshot under test.
