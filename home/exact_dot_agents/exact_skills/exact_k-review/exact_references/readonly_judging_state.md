# Judging State Gates

Loaded via `~/.agents/skills/k-review/references/judging_core.md` (authoritative triggers). Apply only matching gates.

**Shared evidence rule:** settle intended and preserved behavior from source/contracts and existing checks first.
Use the smallest bounded local probe with an independent oracle (`~/AGENTS.md` §3 step 4) only when a concrete material risk remains unresolved — never generate a harness or case quota by default.
Report unresolved risks with the specific missing evidence instead of clearing them.

## State-Machine Verification Gate

Identify reachable material failures and preserved behavior across changed states, ordering, and input rules.
Separately apply `~/AGENTS.md` §3's test-value rule: a new durable test requires distinct behavioral protection worth its maintenance cost.

## Async-Derived State Gate (Run On Values Resolved Over Time)

Intermediate states (pending, undefined, partial) reach production even when tests check only settled values:

1. **Value timeline:** enumerate initial evaluation, every transition, and final settlement, plus every consumer (conditionals, dependency arrays, effect re-runs, callback/memo identity, persisted defaults).
   Verify tolerance of each transition — identity-sensitive consumers treat a value flip as a new input even when boolean meaning looks stable.
2. **Transition evidence:** a settled-value-only test does not prove a transition; apply the shared evidence rule.
3. **Failure vs empty:** discovery failure and confirmed-empty are distinct inputs;
   verify the failure path settles differently or that merging them is explicit.

## Context-Divergence Gate (Run On Shared Paths Serving Multiple Contexts)

1. **Enumerate sibling contexts** reaching the changed path (config, flags, tier/license, role guards).
2. **Classify each** against base as preserved, changed, or newly-reachable. A silently flipped sibling context is HIGH.
3. **Verify or surface** per the shared evidence rule.

## Scale-Behavior Gate (Run On Collection And Volume Operations)

1. **Establish bounds:** input limits and algorithmic cost from source/contracts (plus expected scale when decisive);
   unknown production volume alone does not block when source bounds settle the risk.
2. **Trace material risks:** repeated work/queries, unbounded accumulation, unbounded rendering/serialization.
   Pick boundary inputs only when distinguishing a concrete failure.
3. **Report honestly:** name the bound supporting a safety claim, or report the unsettled risk and missing evidence.
