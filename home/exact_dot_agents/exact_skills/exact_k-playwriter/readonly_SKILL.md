---
name: k-playwriter
description: "Use for real-browser browsing/automation and user-requested UI checks, screenshots, and visual QA."
tool_version: playwriter 0.5.0
---

# Playwriter

Use whenever a task needs a real browser (without waiting for the user to name `playwriter`);
NEVER as the default way to verify a change (`~/AGENTS.md` §3 step 4).
Fallback if missing: `npx playwriter@latest` / `bunx playwriter@latest`.

## Viewport sizing

Use the existing browser window's available viewport for ordinary browsing/checks.
Do NOT call `setViewportSize`, set device-metrics overrides, or resize the window merely to standardize or cut screenshot tokens.
Fixed dimensions require a concrete task reason (responsive breakpoint, size-dependent repro, matched before/after captures, or required video frame size) stated beforehand.
Keep size-specific work in an owned page or isolated browser; NEVER resize a shared browser window.
Afterward close the owned page or restore its prior sizing mode (remove any override).
To shrink image inputs, use `resizeImageForAgent`, not the live viewport.

## Documentation contract

Before browser work, run the version/hash-gated reader and read its **complete** output (never truncate with `head`/`tail` —
profiles hold safety/ownership rules; reload after compaction):

```bash
python3 ~/.agents/skills/k-playwriter/scripts/read_docs.py core [profile...]
python3 ~/.agents/skills/k-playwriter/scripts/read_docs.py --list
```

- Operation profiles omit `core` (except `recorder`, which emits the full doc incl. `core`).
- `styles`, `debugger`, and `editor` require following their upstream API-document loads;
  `video` also requires reading `~/.agents/skills/k-playwriter/references/video-recording.md` in full.
- If the installed version/hash is unknown, the reader emits the full doc — read all of it.
  If the reader is missing/fails or an operation is unmapped, run `playwriter skill` and read the entire output.

## Conflicting upstream recipes & syntax

- Upstream recipes never override explicit rules or caller scope limits.
- Keep references to registered network handlers and remove only owned ones via `page.off(event, handler)` —
  NEVER blanket `removeAllListeners`.
- Use snapshots and grounded locators for DOM inspection (read media attributes via locators or `evaluateAll`).
  Late DOM-investigation still requires 2–3 failed proper interaction attempts first.
  Domain overlays grant only their explicit scoped exceptions.
- **ALWAYS single-quote `-e`** so bash/zsh does not expand `$`, backticks, or backslashes inside JS (use double quotes or backticks inside JS).

```bash
playwriter session new
playwriter -s '<session-id>' -e 'state.page = await context.newPage(); await state.page.goto("https://example.com", { waitUntil: "domcontentloaded" }); console.log(state.page.url()); console.log(await snapshot({ page: state.page }))'
```

## Video recording

Only after the capture plan classifies an item as video (a static state needing setup stays screenshot-classified when the setup is not the fixed behavior): read and follow `~/.agents/skills/k-playwriter/references/video-recording.md` in full, including file-size and frame verification.
