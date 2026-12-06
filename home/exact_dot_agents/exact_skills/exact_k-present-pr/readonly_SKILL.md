---
name: k-present-pr
description: Build and open a self-contained HTML walkthrough that makes a PR review-ready.
disable-model-invocation: true
---

# PR Presentation (Scrollytelling HTML)

Turn a PR or local diff into one self-contained vanilla HTML/CSS/JS page (no build, no CDN) — a **review-readiness map**, not a code review.
Do not modify the repo under review, comment on the PR, or publish anything.

- **Bundled files (read before generating):**
  - `~/.agents/skills/k-present-pr/references/authoring.md` — design laws (single source of truth; MUST read in full before writing HTML).
  - `~/.agents/skills/k-present-pr/references/template.html` — fixed CSS/JS scaffold managed via `~/.agents/skills/k-present-pr/scripts/template.py`.
    NEVER rewrite its CSS/JS or alter its reserved markers.
- **Output:** `<slug>-presentation.html` + relative `nb-*.png` images in one dir (default `/tmp/present-pr/<repo>-<pr-or-branch>/`).
- **Overlays:** load a repo/org domain overlay skill only when verified from the target repo/org (safe CI/build metadata handling;
  do not dump full build logs unless CI is the thesis).

## Workflow

1. **Reuse cache (if present):** if the output dir already holds evidence for the exact PR head SHA, reuse it and refresh only changed metadata/comments.
   Save bulky raw output to files and extract only needed lines.
2. **Gather evidence:**
   - PR: `gh pr view <n> --json title,body,files,baseRefName,headRefName,closingIssuesReferences,comments,reviews`, `gh pr diff <n>`, full conversation (`--comments`), all reviews and inline comments (`gh api --paginate repos/OWNER/REPO/pulls/<n>/reviews` and `.../pulls/<n>/comments`), all linked/closing issues (`gh issue view <m> --comments`), and any transitively referenced PRs/issues until no new reference adds context.
     Do not fetch repo-specific CI links directly unless a verified overlay authorizes it.
   - Local branch: `git merge-base origin/<base> HEAD`, then `git diff <base>...HEAD`.
   - Read actual diff hunks for featured files (beats show real diff text, never paraphrased code).
     Use base-ref reads as supporting context only, validated against the diff.
3. **Preflight & classify:** write the complete authoring preflight from `~/.agents/skills/k-present-pr/references/authoring.md` before touching HTML (1-sentence thesis, review posture, readiness map, introduced concepts with explicit no-new-concepts card if mechanical, every changed file/hunk role, Act II causal chain + bridges that read as one argument with visuals hidden, one medium per beat, compression plan, image budget).
4. **Diagrams (default deterministic HTML/diff):** `cd` into the output dir.
   Load `~/.agents/skills/k-nano-banana/SKILL.md` ONLY if this turn named Nano Banana, Gemini image, or Google image gen/edit;
   follow the image budget and house-style rules in `~/.agents/skills/k-present-pr/references/authoring.md`.
5. **Prepare, edit & render:**
   - Run `python3 ~/.agents/skills/k-present-pr/scripts/template.py prepare ~/.agents/skills/k-present-pr/references/template.html <output>/<slug>.content.html` and read the entire `.content.html` before editing.
   - Prefer targeted token replacement / block edit over regenerating the full HTML body.
     Replace every `{{TOKEN}}`; HTML-escape `<`, `>`, `&` inside code beats. Never base64-inline images.
   - Run `python3 ~/.agents/skills/k-present-pr/scripts/template.py render ~/.agents/skills/k-present-pr/references/template.html <output>/<slug>.content.html <output>/<slug>-presentation.html` after every content edit.
     NEVER open or verify `.content.html` as the final page.
   - Static checks on the rendered HTML: no `\{\{[A-Z0-9_]+\}\}` tokens (do not grep generic braces — CSS/JS use them);
     every changed file/group appears once in Act IV ledger; every introduced concept appears once in primer and left sidebar;
     every readiness/Act I–IV section and sidebar note anchor resolves (notes include source/caveat anchor);
     every load-bearing line appears in Act II or is marked ledger-only; risk items avoid review verdicts;
     every referenced `nb-*` exists and no orphan `nb-*` remains; no beat triplicates prose + visual + card.
6. **Verify in a real browser (mandatory, 5-min hard limit):** manual invocation authorizes this one check (`~/AGENTS.md` §3 step 4);
   count 5 min from the `k-playwriter` doc read through stopping the server.
   - Serve over local HTTP (`file://` is blocked in Playwriter): `python3 -m http.server "$PORT" --bind 127.0.0.1 & echo $! > "$output/.server.pid"`.
   - With `~/.agents/skills/k-playwriter/SKILL.md`, run compact JSON assertions first (snapshots only on failure or tight `search`):
     zero `pageerror`/`console.error`, all `nb-*.png` load (no 404), wide-desktop sidebars do not overlap main column, act-rail fallback works when sidebars collapse, every concept link updates hash / activates its matching note / scrolls to a distinct vertical card position, reveal animations fire.
   - Stop the exact server PID/port afterward (no broad kills).
     On timeout, stop the server, report which assertions ran vs did not, and open only with that caveat.
     Do not loop fixes after final verification.
7. **Open & report:** `open "<output>/<slug>-presentation.html"` (macOS). Report the absolute path and the thesis presented.
