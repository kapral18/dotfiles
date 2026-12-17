---
name: k-long-jobs
description: "Use when a command can take minutes or outlast the tool timeout: time limits, background jobs, waiting in the same turn."
---

# Long Jobs

- Wrap multi-minute commands in `timeout <limit>` (e.g. `timeout 300`) and set the tool's timeout at or above `<limit>`.
- If `<limit>` exceeds the tool's max foreground timeout, run in the background under `timeout <limit>` with the background timeout above `<limit>`.
- Redirect noisy or daemon background output to `/tmp/<name>.log` (`> /tmp/... 2>&1`) and read or tail that file instead of streaming large output to stdout.
- When your answer needs the result, wait in the same turn (OMP `wait`; Claude Code:
  blocking foreground check under max tool timeout, repeated while running).
- Past `<limit>`, diagnose and report the cause; optional probes follow `~/AGENTS.md` §3 step 4 (pick cheaper evidence).
