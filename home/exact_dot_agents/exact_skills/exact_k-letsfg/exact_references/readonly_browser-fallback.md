# Browser fallback

Use Playwriter only when rendered UI is required (visual checks or website regressions).
Default browser lookup can miss `/Applications/Google Chrome.app`; pass it explicitly:

```bash
profile="$(mktemp -d -t playwriter-letsfg.XXXXXX)"
playwriter browser start "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --user-data-dir "$profile"
playwriter browser list
playwriter session new --browser <extension-key>
playwriter -s <session-id> --timeout 360000 -e 'state.page = await context.newPage(); await state.page.goto("https://letsfg.co", { waitUntil: "domcontentloaded" }); console.log(await state.page.title())'
```

- Single-quote `-e` snippets (or use a quoted heredoc) to prevent shell expansion.
- Record the PID from `playwriter browser start` and kill it after the task when no longer needed.
