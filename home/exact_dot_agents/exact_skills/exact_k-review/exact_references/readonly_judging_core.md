# Judging Core (Surface-Agnostic)

Load `~/.agents/skills/k-review/references/adversarial_stance.md` before judging (reuse if still in context).
Delivery-agnostic; PR/GitHub rules layer via `~/.agents/skills/k-review/references/shared_rules.md`.
Do not duplicate these sections elsewhere.

## Conditional Gate Loading

Evaluate every gate trigger below against changed paths, plan claims, or assigned checks.
Load each matching reference once while full text remains in context; apply only matching gates.
If applicability is uncertain, inspect source/plan first — unresolved applicability requires loading the gate, not skipping it.
Direct role entry with an assigned check still requires loading its gate reference.
Reopen after compaction; a completed-gate ledger never substitutes for instructions on a new or reopened finding.

| Gate                                        | Trigger                                                                                                                                                                                                                                                                                             | Reference                                                 |
| ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| State-Machine Verification Gate             | Stateful, parser-like, branch-heavy, or ordered-condition logic (parsers, tokenizers, formatters, routing, retries, permission matrices, multi-flag flow). Apply `~/AGENTS.md` §3 test-value rule separately; missing-test findings need distinct behavioral protection worth its maintenance cost. | `~/.agents/skills/k-review/references/judging_state.md`   |
| Async-Derived State Gate                    | Conditional, default injection, reset, or visibility gate derived from async sources (promises, callbacks, fetches, subscriptions, lazy init).                                                                                                                                                      | `~/.agents/skills/k-review/references/judging_state.md`   |
| Context-Divergence Gate                     | Shared path exercised by multiple execution contexts (tier, env, license, tenant, feature flag, role, platform).                                                                                                                                                                                    | `~/.agents/skills/k-review/references/judging_state.md`   |
| Scale-Behavior Gate                         | Structural: any loop, batch, recursion, query construction, or collection transform on a changed path (regardless of apparent sensitivity).                                                                                                                                                         | `~/.agents/skills/k-review/references/judging_state.md`   |
| Deletion-Safety Audit                       | Deletes files, exports, symbols, or behavior.                                                                                                                                                                                                                                                       | `~/.agents/skills/k-review/references/judging_change.md`  |
| Replacement/Migration Parity Gate           | Deletes or stops calling an implementation/test/helper and adds a replacement.                                                                                                                                                                                                                      | `~/.agents/skills/k-review/references/judging_change.md`  |
| Historical Archaeology Gate                 | Modifies, replaces, or deletes non-trivial logic, guards, conditionals, fallbacks, or legacy code.                                                                                                                                                                                                  | `~/.agents/skills/k-review/references/judging_change.md`  |
| Semantic-Projection & Sibling-Consumer Gate | Changes how a domain relationship is interpreted, projected, stored, rendered, compared, filtered, or serialized.                                                                                                                                                                                   | `~/.agents/skills/k-review/references/judging_change.md`  |
| Product-Flow Lens                           | Changes UI components, routes, user-state management, or UI-serving API handlers.                                                                                                                                                                                                                   | `~/.agents/skills/k-review/references/judging_product.md` |
| Signal-Quality Gate                         | Changes alerting rules, monitoring queries, thresholds, aggregations, telemetry pipelines, or query-generating prompts.                                                                                                                                                                             | `~/.agents/skills/k-review/references/judging_product.md` |
| Systemic-Risk Checks                        | Changes public API contracts, persisted data, cross-module/package imports, or rolling-deploy behavior.                                                                                                                                                                                             | `~/.agents/skills/k-review/references/judging_product.md` |

## Truth Validation Framework

Use in every non-trivial review:

- Treat every claim and rationale as a hypothesis until verified against actual code/runtime behavior.
- For material irrelevance claims, use existing evidence or one risk-selected perturbation; do not mutate every rationale.
- When keep/drop depends on runtime behavior, settle it from source of all involved systems, contracts, and a local run that ends on its own (`~/AGENTS.md` §3 step 4), or report unverified.
- **No diff-boundary tunnel vision** at any tier (light, standard, deep): the diff gives delta and commentability;
  full files, caller trees (`rg`/symbol lookup), and sibling consumers give ground truth.
- Establish base invariants (`git show <base>:<path>` + `rg`) before validating branch/PR reality.
- For diffs not proven mechanical-only, reconstruct the semantic delta (old/new rule, intended/preserved differences, evidence);
  missing/extra/unproven rows stay candidates until refuted.
  Prove mechanical-only only via `,sem diff --format json` (`~/.agents/skills/k-sem/SKILL.md`:
  every entry `renamed`/`moved` or `structuralChange: false`).
- Trace concrete risks across changed contracts: caller/callee disagreement, wrong test/mock assumptions, partial batch failures, async ordering, inconsistent mappings, errors treated as success.
  Pick risk-focused boundary counterexamples, not exhaustive mutations.
- Use minimal disposable reproductions under `/tmp`.
  Reuse passing check results on this snapshot; keep a per-comment evidence log (base behavior, semantic delta, checks, observations).

## Candidate Refutation Ladder (Run Before Reporting Or Acting)

Apply inside the review (not as a second pass over another reviewer's work).
A candidate survives only when refutation fails with evidence; default to `undecidable` (not `keep`) when deciding evidence is unreachable.
Stop at the first decisive step:

1. **Claim truth:** trace initial state and input through the cited diff/callers to the unhandled state; drop abstract speculation.
2. **Reachability:** verify inputs, flags, and permissions reach the path; state reachability for every kept finding.
3. **Severity:** verify assigned severity matches definitions below (correct both directions).
4. **Proposed fix:** verify the fix works without new issues; flag broader-than-requested deltas.
5. **Already covered:** cite if handled elsewhere in diff or base.

## Check-Coverage Exemption (Run Before Drafting Findings On A Final Verdict Surface)

- **Triggered:** final verdicts or finding sets gated by checks (PR review, plan review, independent reviewer findings).
- **Not triggered:** local iterate-and-fix reviews (`~/.agents/skills/k-review/references/local_changes.md`, `k-light-review`) where every class is fixed in the same pass.
- **Evidence:** this snapshot's present checks (`checks.json` via `~/.agents/skills/k-review/references/pr_common.md` CI Coverage Gate, or complete local check output).
- Map each present check to the classes it actually runs (never credit by name alone).
  Exempt a class only when genuinely covered: do not report, draft, or block on it.
  Keep absent, loosened, failed, or unverifiable classes in scope.
- NEVER exempt from an assumed check, another snapshot, or missing evidence (report `covered=[]`).
- Plans: exempt only classes existing repo checks catch mechanically (format, lint, types);
  premise, design, feasibility, and gap findings stay in scope.
- Emit one line before findings: `CI coverage: covered=[...] -> exempt; in-scope=[...]`.

## Severity Definitions (Internal Only; Do Not Prefix Comments With These)

- `CRITICAL`: security vulnerability, data loss/corruption, authz/authn bypass, crash, or unsafe migration.
- `HIGH`: user-visible bug, broken invariant, serious performance regression, or high operational risk.
- `MEDIUM`: maintainability risk, unclear behavior, unprotected concrete material failure, or non-trivial tech debt.
- `LOW`: small improvements, clarity, naming/style consistency (true nits).
