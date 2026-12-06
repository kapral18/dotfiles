# Live UI Runtime Contract (shared)

Shared runtime machinery for `k-ui-capture`, `k-live-ui-windows`, and user-requested UI review checks.
Runs **only** on the user's request, as its own invocation with a hard time limit (`~/AGENTS.md` §3 step 4).

- **Proof mode** (`~/.agents/skills/k-ui-capture/references/proof-mode.md`): verifies head against intended visual/behavior.
- **Review mode:** compares PR/head runtime against base runtime on the same flow, one claim per run, with screenshots.
- **Runtime under verification:** the checkout/runtime holding the code being verified (PR/head in review mode;
  built/changed worktree in proof mode).
- **Target packet:** concrete runtime/preflight/data-setup contract (caller-supplied, user/repo-documented, or from a verified repo/org **domain overlay** — never guessed).

## Safety & mode boundary

- **Verification only:** never edit repo files, use file-editing tools, run git write commands, post comments, resolve threads, commit, push, mutate production/shared cloud/external state, or decide what the caller should fix/comment on.
- **Allowed non-read-only actions:** Playwriter, the one-shot relay recovery below, packet-permitted local/dev data setup, packet-documented runtime start/owned teardown, and setup explicitly authorized by the selected environment adapter.
- **File writes:** only Playwriter artifacts under `/tmp` — each single screenshot, comparison pair, or logically grouped set in its own dedicated `/tmp/<folder-name>/` named for its finding/candidate/criterion (never loose in `/tmp`, never mixed).
  Exception: packet/adapter lifecycle commands may maintain their own runtime state/logs.
- **Prerequisites vs setup:** runtime environment prerequisites requiring unsafe reconfiguration or restart of an already-running instance are NOT data setup or runtime-start; return `Blocked` with setup instructions instead of falling back to mocks.
- **Read-only/Ask-mode harness** blocking Playwriter → return `Blocked`.

## Target packet

Use caller-supplied runtime targets when present; otherwise explicit user/repo-documented local/dev targets;
otherwise load the verified repo/org domain overlay.
Never probe arbitrary localhost ports or borrow another domain's defaults — return `Blocked` if no trustworthy packet exists.

- Session cwd is only execution context, never a target unless it matches the checkout and branch/SHA under verification.
- If a PR/branch target is requested with only a base/main checkout supplied, return `Blocked` (target-worktree blocker).
  Never treat a base/main runtime as PR/head.
- Base targets exist only when the mode selects base comparison and a distinct runtime under verification exists.
- If target identity is ambiguous or appears non-local/non-dev, return `Blocked` before mutating anything.

## Runtime-start rung (before preflight readiness)

An absent/unreachable target (no resolvable target or no `ready` entry) is a missing runtime, NOT missing data or a readiness failure.

- If the harness is shell-capable and the packet documents a start command, start the runtime in one shot with caller-supplied required runtime config applied via the packet's mechanism, wait for the packet's readiness signal, then proceed to preflight.
- Return `Blocked` for a missing runtime only when the harness is read-only/Ask-mode, the packet has no start command, or the start command fails — always naming affected target(s) and the exact start command from the packet.
- Follow the packet's teardown ownership rules before returning for any runtime you started.

## Preflight & readiness stability guard

Run after the runtime-start rung and before any UI observation:

1. Follow `~/.agents/skills/k-playwriter/SKILL.md` (complete its Documentation contract first).
2. Create a fresh owned Playwriter session.
   Store owned pages under distinct `state` keys (e.g. `state.headPage`, `state.basePage` only for base comparison) — never generic `page`.
   Sessions isolate `state`, not browser pages; never reuse other sessions' pages. Close only pages you created, or report their URLs.
3. Check every required browser/runtime target's reachability/readiness and branch identity via Playwriter —
   never use WebFetch, `curl`, or HTTP-only probes as local/private readiness evidence (supplemental diagnostics only;
   post-readiness local API calls for scoped data setup remain allowed). Wrong worktree/cwd → `Blocked`.
4. Limits: at most **2** navigations per target and **1** wait-and-observe retry for a missing readiness signal.
   Stop on repeated same-URL/same-snapshot, repeated reloads, or page instability → return `Blocked` without looping.
5. Pre-navigation failure with `browserType.connectOverCDP: Timeout`: replace relay once via `playwriter serve --host 127.0.0.1 --replace`, open a fresh session, smoke-test `context.pages()`.
   Any other pre-navigation failure → return `Blocked` with the exact error.
6. Report readiness silently during normal flow (surface only blockers).
   Except for an explicit pre-navigation blocker, a `Blocked` result is invalid unless it reports every required browser/runtime target in the packet.

## Data/setup ladder (once runtime is up)

When an applicable flow lacks data:

1. Inspect direct PR/issue artifacts already in scope (screenshots, GIFs, videos — enough frames to infer state/data shape).
2. Inspect changed tests, fixtures, mocks, and helpers to infer data shape (not as first verification substrate).
3. Least-invasive existing sources: seeded/demo data on target; read-only API responses for data shape.
4. Focused isolated local/dev data via packet-allowed paths: app's normal local APIs first;
   direct backing-store writes only when the packet confirms the UI reads them faithfully; use temporary test-only identifiers.
5. If direct setup fails (auth/headers/API/transport), try at most **1** packet-named interactive fallback (limit:
   1 direct + 1 fallback unless asked to debug deeper).
   If both fail, return `Blocked` with failing request/step, error, and resume setup (no broad source debugging unless needed for resume instructions).
6. If faithful setup requires an unsafe live runtime environment prerequisite (config/start/restart change), stop immediately —
   do NOT continue to mocks.
   Return `Blocked` with: affected target(s), exact prerequisite + evidence, user-action instructions (setting/env/config/command/flag), reload/restart requirement, and resume criteria.
7. Last resort only (when steps 3–6 are unsafe/unavailable/insufficient and no prerequisite unlocks faithful setup):
   browser route/network mocks or Playwriter in-memory/page mocks. Mark as lower fidelity and explain why steps 3–6 did not apply.
8. Clean up seeded data before returning when safe; report exact leftover objects and why if cleanup fails.
9. Return `Blocked` for missing data only after exhausting steps 1–7 (with exact setup attempted, remaining runtime change, and why unsafe/impossible).
10. Return `Not applicable` only when the path/candidate/criterion is not UI/runtime-relevant or absent from the target surface —
    missing data is setup work or `Blocked`, never `Not applicable`.

## Screenshot & evidence capture

- Prefer selector state, URL, title, and focused DOM/accessibility observations before snapshots/screenshots;
  capture the smallest useful screenshot set only when needed to decide/explain the finding or proof.
- UI review findings likely to become drafted feedback need screenshot proof (unless blocked/not applicable).
  Observable UI blockers/uncertainties should include screenshot proof when helpful; pre-navigation blockers state why none exists.
- Bound observation to the focused flow; after **5** UI actions for one finding/criterion, continue only if the next action is tied directly to it inside the local/dev safety boundary.
- Record a handoff entry per screenshot: folder & file path, description, target classification (runtime under verification / base / both), exact URL, linked candidate/finding/criterion, suggested placement, `md5`, pixel dimensions, and any mock/partial-setup fidelity note.
  Preserve handoff files (cleanup covers only seeded data and owned pages).
- **Self-verify while environment is still up:** each file exists and is non-empty;
  `md5`s are pairwise distinct (if two states are genuinely pixel-identical, keep one file, merge captions, and say so);
  finding captures show enough context to identify the screen (`~600px` wide floor; tiny elements need both context shot + crop);
  transitions/fades settled (e.g. computed `opacity` `1`); every saved image visually inspected to match its caption.
  Re-capture immediately on failure.
- Numeric claims (timings, counts) must come from measured evidence (file mtimes, logs, explicit waits), never impression.
- Never upload images or place local paths in GitHub bodies/comments during verification, and never add comments solely for paths;
  PR-body uploads use `~/.agents/skills/k-github/references/attachments.md` behind explicit user approval.
