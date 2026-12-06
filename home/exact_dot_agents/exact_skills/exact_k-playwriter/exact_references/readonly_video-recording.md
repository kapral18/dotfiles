# Video Recording

Load only after the capture plan classifies an item as video (a static state needing a setup action stays a screenshot unless the setup action is the fixed behavior).

## Extension path caveat (`chrome.tabCapture`)

`recording.start/stop` can silently return ~749 B (mp4 header only) or 0 B despite plausible `duration` (verified on Dia and Chrome with playwriter 0.4.0 / extension 0.0.97).
`activeTab` grants also reset on navigation or reload, forcing manual re-clicks.

- Always check `result.size` first after `recording.stop` (<50 KB for a multi-second clip = empty).
- On an empty clip, do NOT loop on icon clicks, grants, reloads, or another browser —
  switch immediately to Playwright's `recordVideo` below.
- If using extension recording without a required frame ratio, pass `aspectRatio: null` to `recording.start` to avoid automatic viewport resize.

## Reliable path: Playwright `recordVideo`

Headless, reproducible, no extension clicks (`playwriter` CLI has no `--record` flag).
Fixed viewport here matches the isolated video frame only; follow `~/.agents/skills/k-playwriter/SKILL.md` for attached browsers.

Run with `NODE_PATH` set on the invocation so `playwright-core` resolves:

```bash
NODE_PATH="$PWD/node_modules" node /tmp/record.js
```

```js
const { chromium } = require("playwright-core");
async function record() {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 720 },
      recordVideo: { dir: "/tmp/raw", size: { width: 1280, height: 720 } },
    });
    const page = await context.newPage();
    // Resolve controls from the live a11y/DOM before the scenario; leave proof-visible
    // toasts/banners/dialogs up through the clip when they are the delta being proven.
    // ...login + scenario...
    const video = page.video();
    await context.close(); // finalizes the file
    console.log(await video.path()); // .webm
  } finally {
    await browser.close();
  }
}
record().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
```

## Post-process & verify

1. Record `const t0 = Date.now()` right after `newPage()` and log `(Date.now() - t0) / 1000` when the proving interaction starts;
   subtract ~0.5 s for `-ss` so login/load lead-in is trimmed out.
2. Encode: `ffmpeg -ss <sec> -i in.webm -c:v libx264 -pix_fmt yuv420p -movflags +faststart out.mp4`.
3. Extract frames (`ffmpeg -vf fps=1 f-%02d.png`) and inspect them visually — status probes do not prove rendered content.
