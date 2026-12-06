---
name: k-live-ui-windows
description: "Manual-only Windows/VirtualBox live-UI verification: connects Playwriter to a guest browser over CDP via NAT port-forward."
disable-model-invocation: true
---

# Live UI Windows

Manual-only companion to `~/.agents/skills/k-review/references/live-ui-runtime.md` (load it first;
all shared runtime, readiness, screenshot, data/setup ladder, and safety rules apply unchanged).

## Trigger & scope

- **NEVER automatic:** load **only** when the user explicitly asks this turn for Windows/VirtualBox verification (a PR/issue/spec hint or an unrelated mention of "Windows" is insufficient).
  Keep out of default `k-review`, `k-build`, and `k-ui-capture` flows.
- Resolve target packet/config like `k-ui-capture` direct-verify when caller supplies none; oracle comes from the requested check.
- **Default:** verify both local and Windows once per invocation (state the choice).
  Use Windows-only only when the user says the path is Windows-exclusive; ask only if scope is constrained.
  Never re-decide per finding/criterion.

## VirtualBox/CDP connection rung (once before URL translation)

0. Check `VBoxManage --version`; if missing, return `Blocked` (user installs VirtualBox).
1. Resolve VM name strictly in order: explicit name this turn → `~/.cache/live-ui-windows/registry.json` (keyed by VM name) → ask user once and save to registry.
2. Read `VMState` via `VBoxManage showvminfo <vm> --machinereadable`.
   If not `running` and shell-capable, start with `VBoxManage startvm <vm> --type headless` (`--type gui` only if user asked to watch/interact; **never** change the type of an already-running VM) and wait for `running`.
   Read-only harness or start failure → `Blocked` with the exact start command.
3. Verify NIC1 is `nat` (`VBoxManage showvminfo <vm> --machinereadable | rg '^nic1='`; VirtualBox NAT gateway `10.0.2.2` requires NAT).
   Bridged/hostonly/other → `Blocked`.
4. Check NAT port-forward to guest CDP debug port (default `9222`, or packet-specified): `VBoxManage showvminfo <vm> | rg -i rule` —
   match exact `guest port`, not the first rule (ignore RDP etc.).
   - Found → reuse its host port.
   - Missing → ask user approval once for `VBoxManage controlvm <vm> natpf1 cdp,tcp,127.0.0.1,<hostport>,,9222`;
     on approval apply live and save host port to registry; on refusal or read-only harness return `Blocked` with that exact command.
5. Connect: `playwriter session new --direct localhost:<hostport>`, smoke-test `context.pages()`, and store page under a distinct `state` key (e.g. `state.windowsPage`, never `page`).
   - Refused/timeout → do NOT retry-loop; return `Blocked` instructing the user to launch Edge/Chrome inside Windows with `--remote-debugging-port=9222 --user-data-dir=<dedicated profile path>`.

## URL translation & hard constraints

- Host-facing browser URLs (`localhost`/`127.0.0.1`) use **only** the target packet's supplied guest-reachable translation (and runtime config for non-loopback).
  No supplied translation → return `Blocked` (never guess). Backing/data endpoints called from the host stay untranslated.
- **Never** modify guest OS config or install Guest Additions; control the guest only via VirtualBox host-side VM/network commands.
  Keep an already-running VM's start type unchanged.

## Return additions

Add to the underlying check's return shape:

- `environment`: `windows-vbox` (plus `local` if local-also), VM name, state transition, NAT/CDP host port, connection result.
- Applied URL translation (`host URL -> guest URL`) or why none was available.
