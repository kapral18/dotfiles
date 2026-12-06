---
name: k-instruction-boundaries
description: "Use when writing or refactoring AI-facing instructions: define forbidden behavior with hard boundaries and add affirmatives only to sharpen execution."
disable-model-invocation: true
---

# Instruction Boundaries For LLM Guidance

Apply to all AI-facing text (SOPs, skills, prompts, agent profiles, hook docs, references).
Deleting negation deletes the boundary — keep hard prohibitions for forbidden behavior, and add affirmatives only when they sharpen the next step.

## Rules

1. **Hard boundaries for forbidden behavior:** use `MUST NOT`, `NEVER`, `do not`, `only when`, and `stop` for banned or gated behavior.
   Never soften a ban into a preference or positive-only sentence (e.g. `NEVER delete a branch unless the user explicitly asks to delete that branch`, not `Delete branches after user approval`).
2. **Keep standalone prohibitions** when the forbidden set is clearer than any affirmative rewrite (e.g. `Never publish human-visible content without explicit approval`).
3. **Add affirmatives only to reduce ambiguity** — when naming the exact substitute, next step, or check (e.g. `Mark unsupported claims as Unknown; do not guess`).
4. **High-risk gates:** prefer `Required: <positive>. Forbidden: <hard ban>. Verify: <observable check>.` —
   retain the ban alongside the required action.
5. **Emphasis = contract strength, not decoration:** reserve `MUST`, `MUST NOT`, and `NEVER` for safety, auth, destructive, publication, ownership, git, secret, compat, and verification gates.
   Name actor, object, condition, and consequence.
6. **Content vs enforcement:** source reads prove a written boundary, not model adherence.
   Never add wording tests, checklists, or runtime machinery solely to assert an instruction;
   new enforcement requires a concrete material failure (`~/AGENTS.md` §3 test-value rule).
7. **Resolve material ambiguity (`~/AGENTS.md` §8):** make actor, action, scope, conditions, and observable outcome explicit.
   If a literal reading satisfies the words yet misses the goal, rewrite or explicitly exclude that reading.

## Fidelity when rewriting

Preserve factual distinctions, negation, qualifications, modal strength, scope, conditions, exceptions, identifiers, paths, flags, quotations, and machine-consumed text.
Deduplicate a prohibition only when every independently reachable entry keeps its guard.
Format (examples, tables, dense clauses) may change without keeping the original sentence.
