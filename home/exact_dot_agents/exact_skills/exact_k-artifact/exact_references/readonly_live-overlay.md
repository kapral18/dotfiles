# Live Artifact Overlay

Injects a namespaced Shadow DOM feedback dock directly into an already-open local/dev page via Playwriter (no iframe, no app source edits).
Captures URL, title, selector, role/label, compact text/selection, bounding rect, ancestor hints, and Cmd/Ctrl-click multi-target arrays.

## Workflow

1. Load `~/.agents/skills/k-playwriter/SKILL.md` first.
2. Attach/navigate to the page and verify it is the intended local/dev target.
3. Run `,artifact live script <name>` and inject via `page.evaluate`.
4. Tell the user the overlay is armed (capture intercepts clicks; Pause resumes normal app interaction).
5. Run `,artifact poll <name>` and apply returned feedback batches using the live context fields.
6. Strict page CSP blocking posts to the local server → drain retained batches with `window.__agentArtifactLiveOverlay.drain()` via Playwriter and report the fallback.
7. Remove via the overlay's Remove button or `window.__agentArtifactLiveOverlay.destroy()`.
