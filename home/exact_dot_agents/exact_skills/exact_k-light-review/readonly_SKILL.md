---
name: k-light-review
description: "Use for one quick inline review of a small, low-risk, self-authored local change."
---

# Light Review

Load `~/.agents/skills/k-review/references/adversarial_stance.md` before reviewing (same stance, smaller scope).

## Eligibility (all must hold)

Local-only diff, verified `self` authorship (`unknown` ineligible; local ≠ self-authored), reversible change, focused observable check, and semantically simple behavior.
Never treat a small diff or passing tests as low-risk proof.

**Excluded by:** PR context, explicit full/deep review, any `~/AGENTS.md` §3 step 5 trigger, deletion or replacement, stateful/workflow behavior, or needed base/runtime investigation.

## Review (inline, once)

1. Resolve diff and authorship via `~/.agents/skills/k-review/references/authorship.md`.
2. Read full diff, enclosing files, and callers of changed signatures/contracts.
3. Judge with Truth Validation Framework and Candidate Refutation Ladder (`~/.agents/skills/k-review/references/judging_core.md`).
4. De-slop via `~/.agents/skills/k-code-quality/SKILL.md` (De-slop section).
5. Report defects in the change's impact (`~/AGENTS.md` §3 step 1; collect impact list via `k-behavior-map` if absent).
6. Reuse existing check results — never rerun passing checks.
7. Fix supported findings in the same pass within write scope (else report).
   If an excluding trigger appears while reading, stop and switch to `k-review` Verify mode (§3 step 5 trigger) or `k-review` local changes mode (any other).

Commit, push, and publish follow `~/AGENTS.md` §5.
Return anchored findings with evidence, applied fixes, check results, and unverified items.
