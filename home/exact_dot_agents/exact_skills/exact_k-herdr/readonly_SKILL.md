---
name: k-herdr
description: "Use when inspecting or driving herdr workspaces, tabs, panes, agents, config, plugins, or sessions."
---

# Herdr

The `default` session is the user's live terminal (every open workspace, pane, and agent).
Treat it as user-owned unless you created the target.

## Entry & discovery

1. `test "${HERDR_ENV:-}" = 1` indicates running inside a herdr pane (`HERDR_PANE_ID`, `HERDR_WORKSPACE_ID`).
2. Run `herdr --skill` once for the command reference and `herdr <group>` for group syntax. NEVER run bare `herdr` (it attaches the TUI).

## Default-session safety (`sop-guard` enforces)

- NEVER run `herdr server stop` without `--session` or `session stop|delete default` (`--session default` is NOT isolation).
- Close, stop, or reload (`workspace close`, `tab close`, `pane close`, `worktree remove`, `session stop|delete`, `server reload-config`, `config reset-keys`, plugin unlink/uninstall/disable) ONLY for a target you created or the user named, after verifying its ID via `list`.
- Read-only `list`/`get`/`read`/`process-info`/`status` commands are safe.

## Isolated probes

Run config/plugin/lifecycle probes under a named `--session` on every command:

```bash
herdr config check
herdr --session agent-probe server &
for _ in $(seq 50); do herdr --session agent-probe workspace list >/dev/null 2>&1 && break; sleep 0.1; done
herdr --session agent-probe workspace create --label probe --no-focus
herdr --session agent-probe server stop
```

## Driving CLIs & agents

1. Create your own tab/pane (`--no-focus`) unless told to use the user's.
2. Observe via `herdr pane read`, `pane wait-output`, or `agent wait`; send input (`pane run` / `pane send-keys`) only when output confirms the pane is waiting.
3. Close only IDs you created.

Report `HERDR_ENV`, session/workspace/pane IDs touched, changes made, and cleanup done.
