# Google Docs inline comments (UI fallback)

Anchored (highlighted) Docs comments cannot be created via API: Docs API has no comment methods, and Drive API `comments.create` leaves comments unanchored in the panel with no highlight.
Drive the Docs UI via `~/.agents/skills/k-playwriter/SKILL.md`. Posts as the logged-in Chrome user — apply `~/AGENTS.md` §5 before posting.

## Procedure (per comment)

1. Extract text via `gws docs documents get --params '{"documentId":"<id>","includeTabsContent":true}'`;
   pick a verbatim quote unique in the doc (Find jumps to first match) and note `tabProperties.tabId`.
2. Open `https://docs.google.com/document/d/<id>/edit?tab=<tabId>`; wait for load and verify snapshot shows doc title + expected logged-in account.
3. Select passage via keyboard Find (Docs renders on canvas, so DOM selectors fail):
   click `.kix-appview-editor` → `Cmd+F` → fill `"Find in document"` textbox (locator from snapshot;
   dynamic ID) with the quote → `Enter` → `Escape` (closes Find bar leaving match selected).
4. Press `Cmd+Alt+M`; confirm snapshot shows `textbox "Comment draft"` (if not, selection was lost — redo step 3).
5. Enter plain text (no markdown/backticks render) and click `role=button[name="Post Comment"]`.
6. Verify: `gws drive comments list` shows a `kix.*` `anchor` and expected `quotedFileContent.value`, and a screenshot shows the highlight (missing either → delete and redo).
