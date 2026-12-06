# Mode: PR Review

Load `~/.agents/skills/k-review/references/adversarial_stance.md` (reuse if still in context).
Use for initial/continued PR review or "does this PR fix it" checks.
For applying reviewer feedback, use `~/.agents/skills/k-review/references/pr_fix.md`.

Resolve authorship and write scope per `~/.agents/skills/k-review/references/authorship.md`.
Load `~/.agents/skills/k-review/references/pr_common.md` for all shared gates below.

## First pass (complete before drafting)

1. GitHub Context Intake + Reference Resolution (`~/.agents/skills/k-review/references/pr_common.md`) — blocks drafting.
2. Ambient Topic Exploration (`~/.agents/skills/k-review/references/pr_context_audits.md`) when triggered.
3. PR Necessity + Correctly-Open Audit (`~/.agents/skills/k-review/references/pr_context_audits.md`) for `authorship: other` or `unknown`.
4. Full diff per `~/.agents/skills/k-review/references/pr_snapshot.md`, plus enclosing files, callers, and sibling consumers.
5. Base-Branch Context Gate (`~/.agents/skills/k-review/references/shared_rules.md`), with line-bounded history probes on modified logic.
6. Targeted local verification (`~/.agents/skills/k-review/references/pr_common.md`) for risky claims.
7. Existing Pending Review Reconciliation (`~/.agents/skills/k-review/references/pr_common.md`) before final draft.

On later turns, resume from Review Queue (`~/.agents/skills/k-review/references/shared_rules.md`);
run the Drift check (`~/.agents/skills/k-review/references/pr_snapshot.md`) first and re-intake only changed artifacts.

## Output

- **Batch (default) — `Pending review draft`:**
  - `Base context:` and `Pending review reconciliation:` lines
  - `review_submission`: recommended `event` + short PR-level `body` (`Looks good.` for clean approval;
    `Left inline feedback.` when comments exist; never repeat inline content)
  - `inline_comments`: per finding — file + line/range, comment body, why it matters (1–2 lines), how to verify, smallest fix
  - `ui_evidence_attachments`: screenshot paths, descriptions, placement for upload (or why absent); never put local paths in comment bodies
  - `pr_necessity_audit` (for `other`/`unknown` authorship)
  - `summary_comment` only when explicitly needed
- **Iterative ("one at a time", "next comment", "continue the review"):** draft one highest-priority open finding per turn and stop (`Base context:`, reconciliation line when relevant, where, what is wrong, why, verify, smallest fix, UI evidence).
  Replying to an existing thread switches to PR fix mode.
- **Draft persistence ("consult before sending"):** keep full draft in one scratch file under `/tmp/k-review/`; post nothing until asked.
