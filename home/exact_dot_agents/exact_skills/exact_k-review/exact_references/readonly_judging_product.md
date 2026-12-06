# Judging Product Gates

Loaded via `~/.agents/skills/k-review/references/judging_core.md` (authoritative triggers). Apply only matching gates.

## Product-Flow Lens (Run When The Diff Touches User-Facing Flows)

Walk each affected path (trigger → loading → success/error) to generate candidates (verify via Truth Validation Framework;
broken user paths are HIGH):

- **Flow completeness:** end-to-end completion with no dead-ends lacking feedback or next action.
- **Action acknowledgment:** loading, success, empty, and error states handled.
- **State consistency:** no stale data, unreconciled optimistic updates, or lost state on refresh.
- **Error experience:** meaningful message, recovery without data loss, transient vs permanent errors distinct.
- **Behavior expectations:** labels, buttons, and placeholders match actual behavior; new behavior is discoverable.
- **Data visibility:** expected data shown; pagination, sorting, and filtering stay consistent;
  sort keys and filter predicates match rendered labels/groupings.

## Signal-Quality Gate (Run On Alerting/Monitoring/Analytics Logic)

Check queries against schema, mappings, and a small local fixture run (`~/AGENTS.md` §3 step 4), else mark as hypothesis (domain specifics come from verified overlays):

- **False positives:** noise, baseline shifts, seasonality.
- **False negatives:** slow-burn, partial/single-node failures.
- **Statistical soundness:** valid comparisons, denominators, sparse percentiles, aligned time buckets.
- **Actionability:** triage context present; correlated signals do not storm from one root cause.

## Systemic-Risk Checks (Run On Deploy/Coupling Boundaries)

(Deletions/replacements belong to Deletion-Safety and Parity gates.)

- **Rolling-deploy coexistence:** old and new code survive version boundaries against the same data/API in both directions.
- **Rollout gating:** incremental rollout matches repo conventions without adding unrequested flags.
- **Circular dependencies:** no new package/module cycles.
- **Blast radius:** state what breaks if wrong paired with concrete mitigation.
