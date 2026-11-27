# `,task` CLI Reference

Pass `--session <id>` whenever a hook names this session's ID or multiple sessions share the worktree.

## Intent card (`~/AGENTS.md` §3 step 0)

```sh
,task card set [--session <id>] <<'CARD'
Goal: <outcome the user wants, in their words>
Reading: <interpretation, unsaid context, and any ask-vs-goal conflict>
Done when:
- <checkable item>
Scope: <paths or globs>
Not doing: <explicit exclusions>
CARD
```

- Show or clear: `,task card show [--json] [--session <id>]`, `,task card clear [--session <id>]`.
- Complete or block items: `,task check D<n> --evidence "<command and result>"`, `,task block D<n> --reason "<blocker>"`, `,task reopen D<n>`.
- Scope extensions: `,task scope add <path> --reason "<why Goal or §3 step 1 impact needs it>"`, `,task scope check <path>...`.
- Review findings: `,task finding resolve F<n> --fixed "<evidence>"` or `--rejected "<reason>"`.
- Preferences and status: `,task pref add [--global] "<user's words>"`, `,task status`, `,task board`, `,task guards`.

## Verify baselines, fix diffs, and timers (`k-review` Verify mode)

- Start a timed round (and diff saved baseline when one exists): `,task review --round-start [--reason "<why acceptance changed>"] [--session <id>] [path...]`
- Record round completion and print `Rounds:` trend: `,task review --round-end <finding-count> [--session <id>]`
- Snapshot files before a fix round: `,task review --fix-start [--session <id>] <path>...`
- Checkpoint acceptance and emit `diff -uN` for the fix reviewer: `,task review --fix-diff [--reason "<why>"] [--session <id>]`
- Save post-Verify baseline (preserving pre-fix state for blocked reviews): `,task review --save-baseline [--blocked-review <path>]... [--session <id>] <path>...`
- Remove this card's `/tmp` Verify directories once no review or handoff needs them: `,task review --clean [--session <id>]`
