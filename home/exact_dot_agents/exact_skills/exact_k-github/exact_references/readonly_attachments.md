# GitHub Attachments — Browser-Assisted Upload

REST/GraphQL cannot upload local files to `user-attachments`.
GitHub web comment boxes upload **immediately on file selection without submitting**.
Load `~/.agents/skills/k-playwriter/SKILL.md` before any browser action.

**Side-effect gate:** selecting a file creates the asset immediately (public-repo uploads are accessible without auth;
private/internal require repo access). Treat uploads as GitHub side effects requiring approval for the exact target and visibility.
Embedding URLs follows `~/AGENTS.md` §5.

## Upload flow

1. **Resolve destination:** confirm exact target repo/object, logged-in browser identity, and repo visibility.
   Use an editor in that repo (preferably the target object's); NEVER borrow an unrelated comment box (ask if a direct upload lacks a destination).
   On PR/issue Conversation tabs, the known pair is `textarea#new_comment_field` + hidden `input[type="file"]#fc-new_comment_field`;
   inspect DOM for other editors. Supports images, video (`.mov`/`.mp4`/`.webm`), docs/archives (`.pdf`/`.zip`/`.gz`/`.log`/`.txt`).
2. **Save textarea value** before selecting a file.
3. **Upload one file at a time:** call `setInputFiles()` on the paired input, poll until `Uploading` clears, diff textarea vs saved value to extract `<img ... src="https://github.com/user-attachments/assets/UUID" />`, `![NAME](URL)`, or bare link.
4. **Restore exact saved textarea value** after each upload and verify it matches (prevents accidental submission or clobbered drafts).
5. **Preserve visibility scope:** use each URL only in its resolved repo/visibility context; never claim URLs are account-scoped.

## Pre-upload QA

- File exists, non-empty, sane dimensions; pairwise distinct MD5s (no duplicate captures labeled as different states).
- **View every file in this session** and confirm it matches its caption/placement before uploading.
- **Videos:** trim login, welcome, idle load, and setup-only lead-in; verify first and last proving frames match caption.
- **Claim map:** when prose names behaviors, build `~/.agents/skills/k-ui-capture/references/proof-mode.md`'s Claim map first and drop unmapped claims.

## Body presentation

- **One image per line** (adjacent `<img>` tags render squeezed). Format: bold title line, blank line, `<img>`, blank line.
  Before/after pairs = two stacked titled blocks, never `before | after` rows.
- **Videos:** bare `user-attachments` URL on its own line (GitHub degrades video URLs inside markdown tables or link/`<img>` syntax to plain text links).
  For before/after video pairs: bold caption, `Before:` + blank line + URL, `After:` + blank line + URL.
- Shared pairs list every covered behavior in the caption.
- Put `baseline` (base↔head) pairs in the main body Screenshots/Videos section;
  put `intra-change` (tip↔tip) pairs in a separate comment/thread so they are not misread as deltas vs base.
- Verify post-publish counts via `--jq` (and rendered `naturalWidth > 0` when material).
