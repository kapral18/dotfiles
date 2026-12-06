# Judging Change Gates

Loaded via `~/.agents/skills/k-review/references/judging_core.md` (authoritative triggers). Apply only matching gates.

## Deletion-Safety Audit (Run On Any Removal)

Signals: `git diff --diff-filter=D --stat`, removed `export`s, deleted functions/branches.
Verify each item and report a one-line deletion ledger:

- **No live references:** run `git -c core.quotePath=false grep -nF --recurse-submodules -e '<symbol>'` from repo root (plus `--untracked` for local changes); confirm zero live importers/callers.
- **Public surface:** deleted exports removed from barrels and not part of a consumed published entry point.
- **Behavior parity:** every deleted behavior is intentionally dropped (user-approved) or replaced; name each replacement.
- **Tests:** may remove redundant, obsolete, or implementation-pinning tests even when code remains;
  confirm unique material behavioral protection stays intact without preserving count/structure for its own sake.
- **Base comparison:** for branch-heavy/stateful deletions, compare base behavior buckets (State-Machine Verification Gate) as intended vs unexpected.
- **Disclosure:** meaningful deleted infrastructure is noted in the PR description.

## Replacement/Migration Parity Gate (Run On Replacements And Test Migrations)

Before a candidate becomes review feedback:

1. **Map old to replacement:** compare entry points, side effects, assertions/checkpoints, setup/cleanup, permissions, wiring, and runtime assumptions.
   - For every explicitly set behavior/style/spacing/layout property, name where the replacement re-establishes it (component, prop, default) or prove it is intentionally dropped.
     Absence of observed regression is not proof.
   - Handing a property to a target component/default stays unclassified until the target's static contract is cited.
   - For stateful replacements, compare material transitions against base contracts, source, and existing checks;
     use a bounded local probe only when unresolved (`~/AGENTS.md` §3 step 4), or report the unresolved parity claim instead of demanding a new harness.
2. **Classify (exactly one):**
   - `parity_gap`: replacement omits or weakens old behavior/coverage.
   - `new_regression`: replacement adds a failure mode the old implementation lacked.
   - `preserved_limitation`: old implementation had the same limitation; unchanged.
   - `scope_expansion`: PR body, linked issue, user, or reviewer explicitly requires stronger behavior/coverage than base.
   - `prose_drift`: only prose, counts, or docs disagree; behavior/coverage equivalent.
3. **Keep/drop:** keep supported `parity_gap`, `new_regression`, `scope_expansion`.
   Drop `preserved_limitation` from review feedback — except within write scope (`~/.agents/skills/k-review/references/authorship.md`), keep one that is an impact defect (`~/AGENTS.md` §3 step 1) as `pre-existing`.
   Drop `prose_drift` from code feedback (treat as PR-level prose feedback if material).
4. **Verify:** decide from source/contracts or a local run that ends on its own;
   otherwise report unverified and name the live check (waits for user's ask).
   Never start a separate findings-audit pass, rerun passing checks, or spend extra work on established `preserved_limitation`/`prose_drift`.
   Never drop a UI-visual candidate (spacing, alignment, layout, styling) without tracing the property to the replacement's contract or reporting it unverified.

## Historical Archaeology Gate (Code Provenance & Evolution)

Probe only high-uncertainty modified logic with bounded ranges — never run unbounded whole-file blame in large repos:

- **Line archaeology:** `git blame -L <start>,<end> <base> -- <path>` or `git log -n 5 -L <start>,<end>:<path>` (+ `gh pr view`/`gh issue view`).
  Across moves/renames, use `,sem log <entity> --file <path>` and `,sem blame <path>` (`~/.agents/skills/k-sem/SKILL.md`, index-free).
- **Invariants & regressions:** check whether a modified/removed guard fixed a past bug, race, CVE, compat constraint, or upstream quirk.
- **Classify:** _intentional obsolescence_ (document why), _accidental regression_ (HIGH), _historical drift_ (invariant preserved under cleaner design).

## Semantic-Projection & Sibling-Consumer Gate

Audit co-located consumers that project, compare, or transform the same concept:

- **Projection symmetry:** parallel projections share the updated semantic mapping.
- **Bi-directional consistency:** read/write, serialize/deserialize, encode/decode handle all variants and edges symmetrically.
- **Delta divergence:** unintended semantic split between sibling consumers is HIGH; intentional splits need a supported contract.
