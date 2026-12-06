# Mode: Plan Review

Load `~/.agents/skills/k-review/references/adversarial_stance.md` (reuse if still in context).
Use to judge an existing plan, design doc, RFC, issue body, or pasted text — not implemented diffs (`~/.agents/skills/k-review/references/local_changes.md` or PR modes) and not plan rewriting.

## Subject intake & base context (blocking)

- Read the complete plan artifact (every section, checkbox, code block) and referenced artifacts (issues, PRs, docs, prior plans).
  Stop and ask if truncated or missing linked docs.
- Apply Base-Branch Context Gate (`~/.agents/skills/k-review/references/shared_rules.md`) driven by the plan's claims/symbols;
  report `Base context: ..., base=<branch the plan targets>, diff=n/a (plan review)`.
- Verify every named file, symbol, system, and behavior against source (Truth Validation Framework).

## Judge in one pass (ordered by risk)

1. **Premise:** problem exists on base and is not superseded.
2. **Assumptions:** every claim about existing code verified; flag mismatches with evidence.
3. **Feasibility:** named APIs/symbols exist, boundaries respected, no forward dependency on a later step.
4. **Checklist classes:** security, data-loss, performance, verification steps for risky behavior, doc impact.
   Apply plan clause of Check-Coverage Exemption (`~/.agents/skills/k-review/references/judging_core.md`):
   exempt only format/lint/type classes existing checks catch mechanically.
5. **Content gates (`~/.agents/skills/k-review/references/judging_core.md`):** apply matching Deletion-Safety, Historical Archaeology, Parity, State-Machine, Systemic-Risk, Product-Flow, and Signal-Quality gates.
6. **Gaps:** missing steps, unowned risks, absent rollback/verification, unmentioned co-edits (docs, diagrams, configs).
7. **Compatibility:** posture explicit and matches request; flag unrequested shims/legacy paths.
8. **Simplicity:** flag unnecessary steps; name the simpler path and tradeoff.

## Output

Feedback only; never edit the plan or write code unless explicitly asked.
Prefer probing questions over prescribing implementations unless fixes are requested. Include:

- `Base context:` line (`~/.agents/skills/k-review/references/shared_rules.md`).
- Findings ordered by severity, anchored to plan section/step + code/probe evidence.
- Assumption ledger: confirmed, refuted, and `Unknown` (not locally verifiable).
- Missing steps and unowned risks.
- Recommendation: `proceed` / `revise` (blocking findings) / `needs clarification` (one question last under `Decision needed:`).
