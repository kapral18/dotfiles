# Review Fixes

Load `~/.agents/skills/k-review/references/adversarial_stance.md` before reviewing a fix (reuse if still in context).
Fix findings only within write scope (`~/.agents/skills/k-review/references/authorship.md`).

## Fix Scope (Mandatory Boundary)

Stay within the authorized request and reviewed behavior — including omitted requirements, required callers/tests/docs, §1 follow-ups that complete the goal, and defects in the change's impact (`~/AGENTS.md` §3 step 1, even predating ones).
An incomplete diff never narrows Fix Scope.
New behavior, redesigns, or unrelated cleanup outside both request and impact stay unapplied under `Proposed:`.

## Step back first

Before each fix round (adds no stop; Fix procedure owns stopping):

- Restate the user's goal verbatim; check each finding and planned fix against it.
- Fix findings the task caused, request scope covers, or change's impact holds;
  pre-existing findings outside all three go under `Proposed:`.
- Collect the planned fixes' impact list (`k-behavior-map` before a change): every consumer/copy of each touched rule or function and every earlier trigger raised on it.
  Read them before editing and verify each fix against all of them.
- Apply `~/AGENTS.md` §3 step 2 before adding another special case: replace an incapable mechanism within scope or revert task drift;
  remove superseded logic and unused scaffolding; keep/drop tests per §3's test-value rule.

## Fix procedure

1. **Snapshot (Verify mode):** run `,task review --fix-start [--session <id>] <path...>` before editing (rerun with expanded path list before touching any additional existing file).
   `--save-baseline` and `--clean` drop superseded copies under `k-cleanup`.
2. **Fix together** (lows included) within write scope and Fix Scope.
   Fix the class, not just the instance: deduplicate copies when one source can serve; copies outside Fix Scope go under `Proposed:`.
3. **Check:** rerun only failed and affected checks, exercise changed behavior locally (`~/AGENTS.md` §3 step 4), and update touched behavior-map entries.
4. **Outside Verify mode:** read the fix diff once, fix any issue within Fix Scope, rerun affected checks, and stop.
5. **Fix-diff review (Verify mode):** run `,task review --fix-diff [--reason "<why>"] [--session <id>]` (checkpoints acceptance and outputs `diff -uN` incl. new/deleted files).
   Launch one fresh reviewer (`~/.agents/skills/k-review/SKILL.md` Reviewer launch) on only this fix diff, passing request, acceptance snapshot, original failure cases, rerun checks, `Open:` items, and separate history file (assess source first, then reconcile).
   Require evidence per original trigger; reconcile new supported defects too.
   Skip only for wording-only fixes (typos, reflow, meaning-preserving rename).
6. **Repeat, return stop & churn stop:** in steps 6–8, only findings this task fixes count (`Proposed:` never extends the loop).
   Repeat the reviewed fix round while the last fix-diff review found any supported finding this task fixes (lows included).
   - **Returned cause:** repeats the same invariant violation or failed enforcement assumption in the same mechanism as an earlier fix (different inputs, symptoms, locations, or IDs are NOT a new cause).
     Investigate read-only, then replace the approach or revert task drift instead of adding input-specific exceptions;
     check every prior trigger and consumer. A **second** return parks it, unless a later review supplies new evidence.
   - **Churn stop:** a regression is any supported finding traced to an edit made by this fix loop (not a missed original trigger or earlier finding).
     A mechanism churns when two reviews each find a regression in it with no clean two-reviewer round between them.
     First churn → replace the approach within Fix Scope (clears prior regressions; one replacement per mechanism). Next churn → park it.
   - **Parking:** a parked cause or mechanism stops continuing/blocking the loop (loop continues for other findings).
     Report each under `Decision needed:` with its cause/mechanism, `Rounds:` trend, and your pick of:
     replace again, revert task change there, or leave open.
   - A repeated rejected finding is not a returned cause: reject again unless new evidence appears.
7. **Further two-reviewer rounds:** if a two-reviewer round found a supported `medium` or higher finding, run another without asking (two fresh reviewers, complementary focuses, source-first/history-reconciliation, reporting only new findings or resolved ones contradicted by new evidence):
   - Next round is **narrowed** (files touched since previous two-reviewer round + consumers).
     Once a narrowed round finds no new supported `medium`+, run a **whole-scope** closing round (fix findings via steps 1–6).
     Neither a clean fix-diff review nor a clean narrowed round closes the loop without a whole-scope round.
   - No round count stops the loop and never pause to ask whether to continue (parked items surface only in the final report).
   - A whole-scope round with no new supported `medium`+ and passing evidence for applicable criteria/fixes closes the rounds;
     fix its lows via steps 1–6.
   - The loop ends only when every non-wording-only edit is reviewed and every supported finding this task fixes is fixed or parked —
     or every remaining step has an un-clearable blocker (step 8).
     Missing reviewer coverage is returned to that reviewer, never treated as clean;
     checklist/focus never excludes a supported defect in scope/impact.
   - Target ~3 min/reviewer and ~5 min/round.
     Call `,task review --round-start` immediately before launch and `,task review --round-end <supported-finding-count>` on return (note reviewer durations when reported).
     If a round runs over or two consecutive rounds hit the same issue class, write one line on what cost time and what the next round changes.
8. **Final report:** never end your turn before the loop ends (`~/AGENTS.md` §3 step 8).
   `Open:` holds only items blocked by something you cannot clear (e.g. unverified material result or `Review of <fix>: <blocker>`).
   Report fixed count, rejected findings with one-line reasons, `Proposed:`, `Open:`, `Decision needed:` for parked items (step 6), and the exact `trend` line printed by `--round-end` (`Rounds: <n> (<findings per round>; <total minutes>m)` — recorded timings only, never estimated, no per-round table).

After two attempts at the same failure (`~/AGENTS.md` §3), in Verify mode continue via step 6 (replace, revert, or park);
report a blocker only when un-clearable. Commit, push, reply, resolve, and publish follow `~/AGENTS.md` §5.
