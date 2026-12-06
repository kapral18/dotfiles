---
name: k-readme
description: "Use when creating, editing, or reviewing README files; applies local ReadmeRoast checks to actual audience and scope."
tool_version: readmeroast 1.0.0
---

# README Writing

Use [ReadmeRoast](https://github.com/princejain756/readmeroast) as an advisory first-use check (score measures conventions, not accuracy or writing quality). Load `~/.agents/skills/k-anti-slop/SKILL.md` + prose reference for wording (reuse if loaded).

## Workflow

1. Read target README plus manifests, entry points, docs, and license to verify claims;
   identify audience and requested scope before drafting.
2. Edit only within scope (a narrow fix never authorizes a whole-file rewrite).
   Never invent install commands, features, screenshots, results, or a license to raise a score.
3. Run the local check once per changed README (review-only: check without editing).
   Resolve findings against source — fix supported in-scope issues; explain false positives, inapplicable checks, and out-of-scope gaps.
   Rerun only after affected edits.
4. Report the score only when the CLI produced it, noting limitations/exceptions. Never chase `100/100` with filler.

## Local check

Requires installed `readmeroast` (managed via global pnpm list; if missing, use the manual rubric and report unavailable —
**never** fetch a package).
The `test -f` guard is **mandatory** (a missing local path is treated as `owner/repo` and fetches GitHub;
never pass a URL/slug for local work):

```sh
readme_path='/absolute/path/to/README.md'
test -f "$readme_path" && timeout 15 readmeroast "$readme_path" --json
```

Read `checks` and `findings[].fix` (ignore `roast` text). On error/timeout, fall back to the manual rubric and report failure.

## Rubric (mark inapplicable rows rather than adding filler)

| Check           | Pts | Writing decision                                                                         |
| --------------- | --- | ---------------------------------------------------------------------------------------- |
| Pitch           | 15  | State what it does and who it serves near the title, before badges/detail.               |
| Install         | 15  | Real install command + prerequisites under a findable heading (if installable).          |
| Usage           | 15  | Common first task with concrete example and expected output.                             |
| Language tags   | 8   | Tag fenced blocks (`text` for plain output).                                             |
| Screenshot/demo | 10  | Real visual/output when helpful (libraries/internal docs may omit).                      |
| License         | 8   | Link/name actual license if established; flag missing, **never** pick one for the user.  |
| Length          | 6   | Keep entry concise, deep reference in docs (150–6000-word scorer band is not mandatory). |
| Relative links  | 9   | Verify local links, images, and heading fragments against real targets.                  |
| Prose           | 10  | Concrete facts over promo words; vocab/punctuation do not prove AI origin.               |
| Stale promises  | 4   | Remove obsolete placeholders; preserve real limitations and relevant roadmap info.       |

## Tool limits

Regex heuristics: badges can satisfy the image check and unrelated code blocks satisfy usage. Local link checks skip external URLs, heading anchors, and reference-style links; can misread encoded paths/HTML/examples; and resolve root-relative paths from the README's directory (differs from repo root in nested READMEs). Never executes examples or verifies installs. Inspected at [upstream `528a840`](https://github.com/princejain756/readmeroast/tree/528a8407c748601411dca0f3e8ad33df4d4e0b80/src); release lacks `--version` (version from package metadata).
