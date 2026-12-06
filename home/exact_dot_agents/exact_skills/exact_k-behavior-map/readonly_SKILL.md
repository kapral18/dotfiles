---
name: k-behavior-map
description: "Use before and after changing code in a git repo to collect the impact list and read/maintain entries with ,behavior-map."
---

# Behavior map

`,behavior-map` keeps one shared base map per repo across worktrees; each branch writes its own overlay.
Run `,behavior-map --help` for CLI flags.

## Entry (`<= 1200` B body; `Trigger:` and `Expect:` required)

Capture one non-obvious behavior callers/users rely on — entry points only, no file lists or internals.
Continuation lines start with two spaces, or with a dash and a space.

```markdown
---
id: <area>/<name>
status: verified # or unverified (explain why in Gotchas)
anchors: # 1-3 repo-relative entry points; `dir/` claims directory for the area
  - path/to/file.py::symbol
  - path/to/
verify: <unit/static command, or `judgment: <what to inspect>`>
verified_date: YYYY-MM-DD
states: # optional, only for real state machines
  - idle --enter--> preview
---

Trigger: how a user or caller starts it.
Expect: observable result.
Must not: what must never happen.
Gotchas: trap that cost time.
```

`save` records an anchor `fingerprint`; entries turn `stale` when anchored content changes.
Entries are leads — verify flagged ones (`invalid`, `broken`, `stale`, `drift`, `conflict`, `unverified`) against source first.
To update, pipe edited `show <id>` output keeping its `<!-- behavior-map ... -->` header to `,behavior-map save <id>` (re-`show` and merge on conflict; new entries need no header; `--force` only to overwrite unread entries).

## Modes

- **before a change:** build a short impact list (`file/scope → why → action`) from source before the first edit:
  - **What it can break:** callers (`obj.name(`), importers, subclasses, string keys (config, events, routes, CLI flags, env vars), serialized/persisted forms, tests, docs, completions, and co-changed files (`git log --no-follow --full-diff --format= --name-only -- <file> | rg -v '^$' | sort | uniq -c | sort -rn`; `--no-follow` avoids `log.follow` rejection).
  - **What it must fit:** sibling implementations (other harnesses, platforms, languages, entry points), config/install paths, auth/permissions, persisted data/migrations, error/empty states, docs, completions, tests.
  - Read every listed file where it touches the change (nothing is "probably fine" unread), then run `,behavior-map affected <paths>` and `show <area>` on listed entries/areas.
    Preserve behaviors or change them intentionally.
- **area init (no need to ask):** map any `unmapped` directory before editing/creating code in it (skip `/tmp` clones, read/review-only sessions, and docs-only/test-only edits).
  Name after the subsystem (run `show --ids` first to avoid duplicates).
  Rank top `<= 10` behaviors from entry points, tests, docs, and `fix:` commits (or planned behaviors for a new dir), saved as `status: unverified` and verified in update mode.
  Claim owned dirs with `dir/`; **never** claim shared dirs (`bin/`, `.`). Anchor files in shared dirs to their subsystem's closest entry.
- **repo init (when asked):** area init per main subsystem, `<= 30` entries total; report omissions.
- **update (after change):** run `,behavior-map affected` (`--since <rev>` after commit).
  Re-verify listed entries statically (`~/AGENTS.md` §3 step 4) and `save` to refresh fingerprints.
  If `verify:` names a live check, replace it with a unit/static command or `judgment: <what to read>`, keeping `status: verified` only if static evidence settles it (else `status: unverified`).
- **add:** save one verified entry for a hard-won behavior.
- **refresh:** run `,behavior-map check --offline`; re-verify flagged entries statically (same live-check replacement rule);
  `remove <id>` gone behaviors.
- **promote:** when `check` reports a merged overlay, run `,behavior-map promote <branch>`.
  For conflicts, inspect `.merge.md` against the default branch and pipe the merged entry to `,behavior-map resolve <branch> <id>`.
- **drift:** reconcile with current base, then `save <id> --rebased`.
- Run `,behavior-map drop <branch>` only when the user abandons that branch.
