---
name: k-codebase-design
description: "Use for module interfaces, seams, deepening, testability, AI navigation, or deep-module vocabulary."
---

# Codebase Design

Design **deep modules**: rich behavior behind a small interface at a clean seam, testable through that interface.
Does not override `~/AGENTS.md` minimal edit scope or `k-code-quality` style;
when writing tests, load `~/.agents/skills/k-code-quality-tests/SKILL.md`.

## Vocabulary (retain more precise domain terms)

- **Module:** unit with an interface and implementation (function, class, package, or slice).
- **Interface:** everything a caller must know — types, invariants, ordering, error modes, required config, performance.
  (Not just type signatures.)
- **Depth:** leverage at the interface — behavior per unit of interface learned (NOT `impl_lines / interface_lines`, which rewards padding).
  **Deep** = large behavior / small interface; **shallow** = interface nearly as complex as implementation.
- **Seam** _(Feathers)_: location of an interface where behavior can vary without editing callers.
- **Adapter:** concrete implementation filling a seam slot (role, not substance).
- **Leverage / Locality:** callers gain capability across N call sites/tests;
  maintainers get changes, bugs, and verification concentrated in one place.

## Principles

- **Shrink interfaces:** ask whether methods can drop, params simplify, or complexity move inside.
- **Make invalid states unrepresentable** via types, data structures, single mutation owner, or validated internal values —
  not UI visibility, display formatting, or error suppression alone. Trace every construction, deserialization, and mutation path.
- **Depth belongs to the interface:** internals may contain private internal seams (used by its own tests) separate from the external seam.
- **Deletion test:** if deleting a module erases complexity, it was a pass-through;
  if complexity reappears across N callers, it earns its place.
- **Interface is the test surface:** wanting to test _past_ the interface signals wrong module shape.
- **Justify every seam:** require caller contract, ownership isolation, or actual dependency substitution — not adapter count.

## Designing for testability

1. Accept dependencies instead of constructing them (`processOrder(order, gateway)`).
2. Prefer returned results over mutating inputs (`calculateDiscount(cart)`).
3. Keep surface area small; test behavior, not param counts.

For dependency-classified cluster deepening or parallel design-it-twice comparisons, load `~/.agents/skills/k-codebase-design/references/going-deeper.md`.
