---
name: k-review
description: "Use to review local changes, a PR, review threads (PR fixes), or a plan, and for Verify rounds (two fresh reviewers + fix loop until a whole-scope round is clean)."
---

# Review

Load `~/.agents/skills/k-review/references/adversarial_stance.md` and `~/.agents/skills/k-review/references/authorship.md` (write authority) once before any mode.

## Modes

Pick one target mode; Verify adds the independent review and fix loop to it.
If still ambiguous after Disambiguation, pick the likeliest target and state it. When already in a mode, "continue" or "next" stays in it.

| Mode          | Use when                                                        | Open                                                    |
| ------------- | --------------------------------------------------------------- | ------------------------------------------------------- |
| Local changes | working tree, branch delta, or commit range with no PR in scope | `~/.agents/skills/k-review/references/local_changes.md` |
| PR review     | initial or continued PR review, or "does this PR fix it"        | `~/.agents/skills/k-review/references/pr_review.md`     |
| PR fix        | address reviewer comments, reply to or resolve threads          | `~/.agents/skills/k-review/references/pr_fix.md`        |
| Plan review   | a plan, design doc, RFC, issue body, or pasted text             | `~/.agents/skills/k-review/references/plan_review.md`   |

A `~/AGENTS.md` §3 step 5 review always uses Verify mode.
Otherwise, route a small, self-authored, local-only change with no risk trigger (PR context, §3 step 5 list, deletion/replacement, stateful/workflow behavior, or needed base/runtime investigation) to `k-light-review` unless full review was requested.

## PR detection

1. Run `gh auth status` once.
2. Run `,gh-prw --number` (or `,gh-prw --number <n|url|branch|sha>`).
3. Fallback (`k-github` Targeting): `gh pr view [--repo OWNER/REPO] <n>`, `gh pr view`, `gh pr view <branch> --repo <owner>/<repo>`, `gh issue view <n>`.
4. Ask for the URL or number only after these fail.

Never review someone else's draft PR unless explicitly asked; say: "This PR is a draft — skipping review unless you explicitly ask."
An explicitly requested draft review uses full depth.

## Disambiguation

- Document, issue body, pasted text, or outside a git repo with no PR: plan review.
- Inside a git repo, run `git status --porcelain=v1 -b` and `,gh-prw --number`:
  - local changes exist (with or without a PR): local changes mode; mention the PR.
  - only a PR: PR review.
  - neither: local changes mode on the branch delta.

## How to review (every mode)

- Read full changed files, callers, and consumers, never hunks alone.
  Apply Base-Branch Context Gate in `~/.agents/skills/k-review/references/shared_rules.md`.
- Judge with `~/.agents/skills/k-review/references/judging_core.md`; load extra lens files only when its trigger matches.
- De-slop via `~/.agents/skills/k-code-quality/SKILL.md` (name both locations for duplication).
  Check inconsistent copies of one contract and missing consumers, docs, generated outputs, or tests.
- Reuse checks already run on this snapshot; run a check only when a finding depends on it.
- Drop unsupported hypotheses; keep a material unverified finding under `Open:` with the missing observation.
- Merge findings sharing one cause.
  Never invent cleanup outside the change; within write scope, also report defects in the change's impact (`~/AGENTS.md` §3 step 1), collecting the impact list via `k-behavior-map` if absent.

Format: `[critical|high|medium|low] file:line — trigger → consequence — evidence — smallest fix`.

## Reviewer launch

Applies to both full and fix-diff reviews:

- Claude Code: `k-agent-reviewer` with `run_in_background: false`; place a round's calls in one message so they run in parallel and the turn waits.
- Pi, OMP: `k-agent-reviewer`.
- Codex: read `~/.agents/skills/k-review/references/reviewer_prompt.md`, call native `spawn_agent` with `fork_turns: "none"` (default copies author conversation), put the shared prompt and packet in `message`, and keep the parent's model and reasoning effort.
- Without a reviewer profile or fresh native agent support, review inline once and report the lack of independent review.

## Verify mode (independent review rounds, fix loop until clean)

Use when `~/AGENTS.md` §3 step 5 requires it, or when the user asks for an independent/fresh/second-opinion review, verification, or de-slop.
Run two-reviewer rounds without asking until `~/.agents/skills/k-review/references/review_fixes.md` says to stop.

1. **Fix scope.**
   For §3 step 5, start from task-start working-tree state (after `continue <topic>`, from the handoff note's State, else this session's start and note it).
   Exclude pre-existing hunks/untracked files using saved originals or edit records, never guesses.
   Include the task's behavior-map IDs (`,behavior-map show <id>`) and memory writes.
   Within write scope, include authorized impact (`~/AGENTS.md` §3 step 1).
   Include the user's verbatim request, one-line intent, completed check results, and `Assumptions:`.
   Use the task's intent card (create one if missing).
   Run `,task review --round-start [--session <id>] <scoped-paths...>` and save its JSON with the packet (handles versioned acceptance, round timer, and unified diff vs saved Verify baseline / `.k-review-deleted.txt`; if `baseline_missing` is true, review the whole task change from starting commit and say so).
   If acceptance changed, rerun with `--reason "<user change or source evidence>"`; cite criteria as `version/ID`.
2. **Launch two fresh reviewers in parallel** (Reviewer launch above) with identical scope, impact (none on a narrowed round), request, acceptance snapshot, intent, check results, assumptions, and `Open:` items.
   Assign one **completion claims** and one **regressions and scope**.
   Either MUST report any supported defect in scope or authorized impact; focuses never partition reportable defects.
   Put prior findings and dispositions (stable IDs, original triggers, reasons, evidence) in a separate history file;
   reviewers assess source first, then reconcile every fixed/rejected/proposed finding before returning.
   Mark narrowed rounds (`~/.agents/skills/k-review/references/review_fixes.md` step 7) and their covered files explicitly.
3. **Merge results.**
   Run `,task review --round-end <supported-finding-count> [--session <id>]` once both return (including `0` on a clean Round 1).
   Require evidence per criterion and claimed fix; grouped results must name every covered ID and verify every original trigger (omitted/unverified cannot clear).
   Verify every finding against source yourself; reject unsupported ones with a one-line reason.
   Criteria constrain scope expansion, not defect discovery: accept new supported defects in scope/impact every round (including fix regressions); new behavior outside stays `Proposed:`.
4. **Fix** supported findings within write scope via `~/.agents/skills/k-review/references/review_fixes.md` (owns scratch copies, checks, fix-diff reviews, later rounds, and stopping rules).
5. **Save baseline** with `,task review --save-baseline [--session <id>] [--blocked-review <path>]... <scoped-paths...>`, even when nothing was fixed (`--blocked-review` restores pre-fix copy from the earliest unreviewed fix round).
   Run `,task review --clean [--session <id>]` under `k-cleanup` as soon as no remaining review or agreed handoff needs it;
   agreed handoffs record the printed `baseline_dir`.
6. **Report** review scope, fixed count, rejected findings with one-line reasons, `Open:` with blockers, `Proposed:` (`~/AGENTS.md` §3 step 8), `Decision needed:` for each parked cause/mechanism (`~/.agents/skills/k-review/references/review_fixes.md` step 6), and the `Rounds:` trend (`~/.agents/skills/k-review/references/review_fixes.md` step 8).

## Posting

Review is read-only toward GitHub.
Load `~/.agents/skills/k-review/references/review_delivery.md` before drafting public-ready comments or a verdict.
Post only when asked, via `k-github`, under `~/AGENTS.md` §5.
Load `k-github` earlier only for read-only targeting/intake; classify labels, release notes, or versions only when asked.
