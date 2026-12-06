---
name: k-diagnosing-bugs
description: "Use for hard bugs, regressions, flaky failures, crashes, thrown errors, or slowness."
---

# Diagnosing Bugs

Find the root cause with evidence before changing code.
Do not use for obvious local errors or setup questions (`"is X configured?"` → trace config source → rendered config → consumer source).

## 1. Capture the failure

Resolve affected version, caller/callee, config, and exact expected-vs-observed behavior.
Read source and existing complete logs/traces/test output first (do not block local investigation on an unavailable runtime).
A plausible explanation, nearby symptom, or unrelated green suite is NOT causal evidence.

If existing evidence cannot distinguish the failure, pick the smallest discriminating reproduction (alternatives, not a checklist):

- Focused unit test, CLI/API fixture, or trace replay (live check only if requested per `~/AGENTS.md` §3 step 4).
- UI: read component/event flow (`k-playwriter` only when a browser repro is requested).
- Disposable harness when no seam exists; shortest state-transition sequence for stateful bugs;
  bisection, differential run, or seeded stress/fuzz for intermittent bugs.

Retain exact command, inputs, environment, complete output, and exit status; ensure the assertion discriminates the user's symptom.
Record sampling conditions for intermittent bugs. Reuse unchanged baselines; minimize only to separate causes.

## 2. Discriminate causes

- Keep competing hypotheses until evidence rules them out; tie each to a distinguishing prediction.
  Use a negative control when attribution is ambiguous.
- Classify as `product`, `test`, `infrastructure`, `mixed`, or `unresolved`.
  A flaky test, green retry, longer timeout, weakened assertion, or quarantine does NOT prove a test-only cause.
  **NEVER hide a product defect with a test patch.**
- Do not repeat a probe without a changed input, env, hypothesis, or sampling plan;
  define inputs and stopping condition before stress/bisection runs.
- Prefer debugger/REPL or narrowly tagged instrumentation (unique prefix so fixes can remove it) over broad log dumps;
  vary one hypothesis variable at a time.
- **Slowness:** locate per-item loop work, repeated subprocesses, or unbounded reads in source;
  run only a seconds-long micro-benchmark of the suspect unit.

## 3. Report & handoff

Report classification, cause with anchors, original expected-vs-observed behavior, ruled-out alternatives, and uncertainty (distinguish source-established defects from unreproduced runtime behavior).
Standalone diagnosis grants NO edit authority; diagnostic follow-ups inside an authorized fix task preserve that authority (`~/AGENTS.md` §1).

For an authorized fix, load `~/.agents/skills/k-diagnosing-bugs/references/fix-and-cleanup.md` first.
Load `k-codebase-design` only if an in-scope seam blocks the fix.
