# Proof-Mode Contract (shared)

Head-only live-UI verification that a built/changed UI matches its intended visual, state, or behavior, plus PR proof capture.
Runs **inline** in its caller (`k-ui-capture`, `k-build`, `k-compose-pr`).
Load `~/.agents/skills/k-review/references/live-ui-runtime.md` for all shared runtime, preflight, readiness, data/setup ladder, screenshot QA, and hard safety rules.

## Caller supplies

- Built/changed worktree path, branch/SHA, and changed UI paths.
- **Intended visual/UI state or behavior** (oracle): one of a `judgment:` spec visual criterion (`/k-build`), linked issue/mockup/screenshot/repro/PR UI goal (`k-compose-pr`), or user description / confirmed diff-derived delta (`k-ui-capture`).
- Selected target packet (noting verified overlay source when applicable) and required runtime config (flags/settings, or empty).
- Distinct `/tmp/<folder-name>/` output folder per criterion (e.g. `/tmp/<topic>-<criterion-slug>/`; never one shared dump).

## Applicability & head-only model

- No UI/runtime surface → `Not applicable` with changed-path evidence. UI changed with no oracle → `Blocked` (name missing oracle).
  Missing runtime data is setup work or `Blocked`, never `Not applicable`.
- **Head-only:** verify only the runtime under verification; never navigate or start a base runtime for the verdict.
  Exception: base runtime may capture `before` presentation artifacts for PR before/after pairs (publication only, never verdict).
- For partially visible bugs (clipboard, keyboard/focus, downloads, network effects), capture minimal visible proof around the action (before control + after success/error) and record the non-visual assertion in the verdict.
- Criterion verdicts: `met` (matches intent + proof media), `unmet` (mismatch + observed state + media), `blocked` (exact blocker from shared ladder).

## Behavior inventory and media requirements

Build before the published-proof gate and before any capture:

1. **Split test — one item per behavior:** every independently observable user difference is its own item (if one could ship without the other, or a caption needs "and"/"plus"/semicolon/parenthetical for a second difference, split).
2. **Classification test — screenshot vs video** (by what changed, not setup actions):
   - _static state_ (fully visible in one settled state, even if opening a menu/modal/popover off-camera): before/after screenshot pair.
   - _interactive sequence_ (the action sequence, transition/timing across time, or multi-state continuous behavior is the fix):
     short before/after video pair via Playwright `recordVideo` (load `~/.agents/skills/k-playwriter/references/video-recording.md` in full first; drive the same trigger on both sides).
     Multi-state proof without action semantics may use a small ordered screenshot set.
3. **Coverage plan:** dedicated pair per item by default.
   Consolidate into one shared pair only when the same trigger on the same target plainly shows every item's before/after contrast in the same frames (caption names all covered items).
   Capture each distinct interaction once — never duplicate visually identical pairs.
4. **Sufficiency test:** judged per item, per asset.
   An asset covers an item only when its delta is plainly visible (too small, cropped, or static proves nothing);
   covering one item never implies covering another.
5. **Baseline test — tag each item with one comparison frame:**
   - `baseline`: delta vs PR/integration base (before = base when reachable, after = head).
     Embeds in PR/issue body's main Screenshots/Videos section.
   - `intra-change`: delta between two tips on the same change branch (mid-change regression & fix;
     only when human re-verification needs it). Publishes in a separate comment/thread — never inside the body's main before/after section.
   - `head-only`: new capability whose old state base cannot reach (two change-branch tips use `intra-change`).
     Capture only before-states the chosen frame can actually produce.
6. **Claim map — prose ⊆ assets:** before drafting embed markdown or editing a PR/issue body/comment, map every behavior claim to its inventory item + adequate asset.
   Drop or demote any unmapped claim.

## Existing published proof gate

Run before capturing on an existing PR (skip when no PR exists yet):

1. Read PR body and comments (`gh pr view <n> --json body,comments`); list every published proof block (`## Screenshots`, `user-attachments` URLs, captions) with container `createdAt`/`updatedAt`.
2. Map each inventory item to a matching pair (consolidation rules apply; one-sided or unmapped items go to capture).
3. **Adequacy (per item):** media type matches classification (screenshot pair for a video item is inadequate regardless of freshness), delta is plainly visible, and comparison frame matches (`baseline` vs `intra-change` are not interchangeable).
4. **Freshness (per adequate item):** current only if no commit newer than container `createdAt` touches the item's changed UI paths (`git log --since=<createdAt> <base>..HEAD -- <paths>`) AND base has not advanced over commits touching those paths since `before` capture.
   Ambiguous timestamp/mapping → stale.
5. Reuse pairs passing both checks (carry existing `user-attachments` URLs forward);
   recapture and upload only stale, inadequate, partial, or unmapped items.

## Capture hygiene & proof capture

1. **Identity bind:** point cwd, topic-spec, and recorder scripts at the runtime under verification;
   use absolute paths for `/tmp` recorders and worktree roots when switching tips.
2. **Control resolution:** resolve click/type targets from live accessible name, role, and stable test id before recording (re-probe live a11y tree once on timeout).
3. **Evidence retention:** keep toasts, banners, dialogs, and warnings forming the delta visible through the clip; dismiss only afterward.
4. **Tip ordering:** complete all clips for tip A before swapping tree/runtime state to tip B.
5. **Clip focus:** start published clips at the proving interaction; trim login/welcome/idle lead-in (see `~/.agents/skills/k-playwriter/references/video-recording.md`).
6. **Isolation:** park unrelated merges, history rewrites, and CI churn while recording.

Capture the smallest set proving each criterion in its dedicated `/tmp/<folder-name>/` with descriptive filenames. Record per asset: folder, filename, media type, frame (`baseline` | `intra-change` | `head-only`), caption, exact URL, linked criterion/goal, fidelity note. Keep images and local paths out of PR bodies/comments during capture; upload/embed only in the explicitly approved publication step (`~/.agents/skills/k-github/references/attachments.md`) with a complete Claim map.

## Return exactly

`applicability`, `target_packet` (incl. overlay source), `urls_checked`, `browser_preflight`, `target_readiness`, `branch_evidence`, `data_setup` (checked/seeded/cleanup or missing), `criteria_verdicts` (`met` | `unmet` | `blocked` + proof media + observed state), `published_proof` (`reused` + URLs + container | `stale` | `inadequate_media` | `none_published` | `skipped`), `proof_manifest` (`none` or entries above), `claim_map` (`n/a` or claim → item → asset with zero unmapped claims), `pages` (created/closed or left open), `blockers_or_uncertainty`.
