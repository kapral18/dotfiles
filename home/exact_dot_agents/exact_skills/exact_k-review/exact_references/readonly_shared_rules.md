# Shared Review Rules

Applies to every review mode. Judging criteria live in `~/.agents/skills/k-review/references/judging_core.md`.
Load `~/.agents/skills/k-review/references/review_delivery.md` before drafting public-ready comments, replies, descriptions, or a PR verdict, or before posting (not needed for local/plan reports without public-ready drafts).

## Read-Only Probes

- Start read-only `git`/`gh` probes immediately without asking.
- In large repos, bound first-pass git probes with `GIT_OPTIONAL_LOCKS=0 git -c core.fsmonitor=false` (if a plain probe hangs, stop and rerun bounded).
- Read the complete artifact whenever truncated output matters for a decision over every item.

## Hard Constraints

- Fix authority follows `~/.agents/skills/k-review/references/authorship.md`, not the review mode.
- Never create or switch worktrees proactively.
- Never infer commit, push, reply, resolve, or label authority from review ownership.
- Publication follows `~/AGENTS.md` §5: reuse approval only for its exact target, payload, and effect.
- Verified bot threads may use the authority of a flow the user invoked; human, mixed, or ambiguous threads stay supervised, except replies and comments on a PR you opened in this task (`~/AGENTS.md` §5).

## Base-Branch Context Gate (Mandatory)

Compare the change against base (usually `main`) using targeted base source/history questions (no unconditional query net).
Current branch/PR files establish changed behavior; base reads are background evidence.

- For modified guards, conditionals, fallback branches, or legacy helpers, load Historical Archaeology Gate in `~/.agents/skills/k-review/references/judging_change.md`.
- Emit a `Base context:` line with base/head scope and evidence source (assistant metadata only — never GitHub comment text).

## PR Pending Reviews

In PR modes, run Pending Review Intake and Existing Pending Review Reconciliation from `~/.agents/skills/k-review/references/pr_common.md`.
If reconciliation is unknown and checkable, do not draft, post, or submit feedback.
Include `Pending review reconciliation:` in every PR output that may become GitHub feedback.

## Review Queue

Keep multi-turn review state in `/tmp/k-review/<owner>-<repo>-pr<n>.md` (take `<n>` from this session's `,gh-prw --number`, never memory) or `/tmp/k-review/local-<repo>-<branch>.md`:

- **identity:** `pr: <owner/repo>#<n>` or `local: <base>..<head>`, `base_sha`, `head_sha`, `snapshot_at`, `discussion_at`
- **entries:** id, author type (`human`|`bot`), severity, `file:line`, one-line summary, status (`open`|`fixed`|`dismissed`|`resolved`|`awaiting-approval`), evidence + source fingerprints
- **checks run:** command, result, head SHA
- **open PR-body obligations** and current queue position

On later turns, read the queue first.
Treat assertions as leads; reuse verified evidence/checks only while relevant source and local uncommitted/untracked files still match the snapshot (unchanged HEAD alone is insufficient).
Re-read changed anchors and rerun only affected checks.
Save cross-session summaries with `,task handoff save <topic>` (`~/.agents/skills/k-handoff/SKILL.md`).
