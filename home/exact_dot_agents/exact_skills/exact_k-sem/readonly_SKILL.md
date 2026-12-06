---
name: k-sem
description: "Use when entity history across file moves, per-entity blame, or entity-level diff needs ,sem; indexed queries only on explicit request."
tool_version: "sem 0.30.1"
---

# ,sem

Entity-level Git CLI (`sem-cli`, invoked strictly via `SEM_BIN="$HOME/bin/,sem"` — NEVER bare `sem`, which GNU parallel can provide).

## Scope & restrictions

- **Index-free (use freely):** `diff`, `log`, `blame` (`history` in 0.30+).
  Parse only git-supplied files; write nothing (Kibana 8.19: 0.1–2.5 s cold).
- **Indexed (NEVER run unless explicitly requested):** `impact`, `context`, `find`, `callers`, `refs`, `grep`, `entities`, `graph`.
  They build multi-GB per-worktree indexes (Kibana 8.19: ~5 min), drop bare package specifiers like `@kbn/*` (missed/false cross-package hits), and default `impact` to `--depth 2`.
  When requested: scope to one package, pass `--depth 0` across barrel chains, disambiguate with `--file`, and confirm every hit with `rg`.
- Do not use for merges (`k-git`) or plain line diffs.
- `~/bin/,sem` exports `DO_NOT_TRACK=1 SEM_NO_TELEMETRY=1 SEM_NO_UPDATE_CHECK=1 SEM_NO_NETWORK=1` and exits `2` on disabled subcommands (`setup`, `unsetup`, `mcp`, `hook`, `login`, `update`, `telemetry on|local`, `cloud enable|share|login`, `config setup|unsetup|update`, `config telemetry on|local`).

## Setup check

Verify `[ -x "$HOME/bin/,sem" ]` (else `chezmoi apply --no-tty ~/bin/,sem`), `"$SEM_BIN" --version` (else `brew install sem-cli`), `"$SEM_BIN" <cmd> --help` for flags, and `git rev-parse --is-inside-work-tree`.

## Mechanical-only proof

Run `"$SEM_BIN" diff --format json` on the exact change set (working tree, `--staged`, or `--from`/`--to`).
A change is mechanical-only iff every `changes` entry is `renamed`/`moved` or has `structuralChange: false`, and `summary.total` equals accounted entries.
Untracked files are excluded; check them separately.
Any `modified` entity with `structuralChange: true` is semantic — reconstruct the delta.

## Entity history (review archaeology)

`"$SEM_BIN" log <entity> --file <path> --json` tracks an entity across moves/renames where `git log -L` stops;
`"$SEM_BIN" blame <path> --json` attributes each entity's last change. Keep raw JSON in `/tmp` and cite commit + file in findings.
Falls back to chunk diffs for unsupported file types.
