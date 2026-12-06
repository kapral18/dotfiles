# Authoring Rules — PR Presentation

Design laws for the review-readiness map (`~/.agents/skills/k-present-pr/SKILL.md`).
Make the reviewer understand the system, load-bearing lines, and GitHub inspection order before opening the diff —
never judge or issue review verdicts.

## Preflight (write before editing HTML)

- **Thesis:** one sentence naming the reviewer-visible outcome + review posture.
- **Audience:** reviewer level and system context.
- **Evidence cache:** whether `/tmp/present-pr` was reused, matching head SHA, refreshed sources.
- **Readiness map:** mental model, layers, topology, load-bearing lines, invariants/non-changes, risk-attention map, GitHub handoff order.
- **Introduced concepts:** each added/changed business/domain concept with source anchors, what/how/why, left-sidebar label, right-sidebar note, and primary medium.
- **Classification ledger:** every changed file/hunk once with role (`PRIMARY`, `SUPPORTING`, `GUARDRAIL`, `CLEANUP`), source anchor, and one-line purpose.
- **Act II chain:** 1–3 beats in causal order, each with a bridge clause, one primary medium, and exact diff line or image filename.
- **Compression plan:** Act IV ledger-only files, invariant cards, scorecard claims, summarized command outputs.
- **Image budget:** `0` by default (deterministic HTML/diff); `1` (Act I contrast) when the named image lane applies;
  `2` max only for a distinct flow/state idea.

## Review-readiness map

- **Mental model:** compact before/after and why-now.
- **Layered explanation:** business concept → domain/data shape → API/contract → state/flow → UI/runtime → tests/guardrails (omit absent layers; never hide behavior-carrying layers).
- **Change topology:** group by responsibility/dependency (not path order): group name, role, files, what it enables/constrains.
- **Load-bearing line index:** source anchor, mechanism, why it matters, and page location.
- **Invariants / non-changes:** what stayed true.
- **Risk-attention map:** areas to inspect without claiming defects ("check boundary around X", never "bug: Y").
- **GitHub handoff:** ordered inspection path (primary hunks → guardrails/tests → supporting/mechanical).

## Introduced concepts & fixed sidebars

- **Left fixed sidebar:** domain/concept layers (`domain -> layer -> concept`, not filenames) plus readiness-map and Act I–IV links (replaces Act rail on wide screens).
- **Concept primer (main column):** one card per non-trivial domain concept not already in project vocabulary, using **What** (product/system meaning), **How** (modeling/routing/validation + anchors), and **Why** (behavior/risk/attention).
  Skip mechanical plumbing, generated code, style, and obvious tests; for purely mechanical PRs keep one `"No new business concepts"` card stating the preserved invariant/workflow.
- **Vertical anchor stack:** strictly one concept card per row (never a multi-column grid, or two cards share Y and the second sidebar link appears dead).
- **Right fixed sidebar:** compact overflow notes (caveats, glossary, examples, tradeoffs, migration constraints, shortcuts) tied to active concept and readiness/story links.
  Never put essential info solely in a sidebar (sidebars collapse on narrow screens).
- **Act rail (fallback):** 4 acts, one `<a>` each; labels wrap naturally in the left gutter and hide below desktop widths —
  NEVER hand-tune label widths.

## One law: one idea, one primary medium per beat

**Semantic triplication** (prose + visual + card repeating X) is forbidden.

- Each beat teaches **one** insight in **one primary medium** (diagram **or** diff — never both repeating it).
  Pick by the idea, never to rotate layouts.
- Prose is connective tissue only (frames why it matters or transitions; never narrates adjacent visuals).
- Flow/contrast/state → diagram primary (1 caption + ≤1 "why it matters" line).
- Code is the point → diff primary (1 short note per changed line-group).
- Exact labels / symbol lists / options → deterministic HTML flow, cards, or diff.
- **Show the load-bearing line:** if the insight is a specific line/flag/header/arg, that exact diff line MUST appear in the beat;
  a diagram must never replace it. Split layouts are rare (context diagram + load-bearing diff).

## 5-act spine & continuity

1. **Hero** — one-sentence thesis, shape flow diagram, 3–4 invariant chips.
2. **Concept primer** (outside spine) — introduced domain vocabulary.
3. **Readiness map** — review route before Act I.
4. **Act I — Goal & bet** — why the PR exists + core mechanism change as one contrast diagram (no code yet).
5. **Act II — Load-bearing changes** — **1–3** causal-chain beats (each a consequence/obligation of the prior beat);
   room scales with importance.
6. **Act III — Invariants held** — compact card rail (claim + one-line proof; ≤1 thumbnail), not full sections.
7. **Act IV — Change map** — every changed file/group once with role class `primary`, `support`, `guardrail`, or `cleanup`.
8. **Footer — Handoff scorecard** — gained + kept + exact GitHub inspection order.

**Continuity (no teleports):** place one big connective sentence between acts, and open every beat with one connective clause linking to the prior beat or goal.
Test by reading beat openers in order with visuals hidden — if it does not read as one argument, reorder or rewrite first.

## Role classification

- **PRIMARY** (cap **3**; >3 means re-read the PR goal) — goal or main risk → full Act II beat.
- **SUPPORTING** — wiring/plumbing enabling a primary → short beat or ledger row.
- **GUARDRAIL** — tests/types/schema → ledger row (mention in Act III if proving an invariant).
- **CLEANUP** — deletions/renames/moves → ledger row only.

## Template, diffs & raster images

- **Scaffold, not a quota:** resize beats/cards/ledger/scorecard to the preflight and delete unused optional blocks rather than hiding placeholders.
  Fill primer, readiness map, and both sidebars before Act I.
- **Diffs:** real `git diff <base>...HEAD -- <file>` (trim long bodies with `…` and note in footer).
  CSS classes inside `<span class="s">`: `tok-k` (keyword), `tok-s` (string), `tok-c` (comment), `tok-f` (function), `tok-n` (number/bool);
  lines use `ln add` / `ln del` / `ln ctx`. Escape `<`, `>`, `&`.
- **Raster images (only when this turn named Nano Banana / Gemini / Google image):** house style every prompt with `dark background #0b1020, thin teal/blue/amber line style, developer documentation, labeled, no people, spell every label exactly once, no title banner`.
  Write `nb-<name>.png` in the HTML dir (JPEG bytes inside `.png` are harmless for browsers) and reference by relative filename.
  View each image; regenerate once if labels stutter/repeat, else delete and replace with deterministic HTML/diff.
  Do not draw one diagram per file.

## Voice

Write for the target reviewer's level using real symbol/API names (no dumbed-down analogies).
Use the what/how/why triad for pivotal hunks only; minor hunks need only a "why".
