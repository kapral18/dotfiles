# Visual UI

Load companion references when in scope (reuse if loaded): colors/controls/states → `~/.agents/skills/k-anti-slop/references/accessibility.md`; layout → `~/.agents/skills/k-anti-slop/references/responsive.md`; charts/metrics → `~/.agents/skills/k-anti-slop/references/data_visualization.md`; labels/messages → `~/.agents/skills/k-anti-slop/references/interface_copy.md`; multilingual/bidi → `~/.agents/skills/k-anti-slop/references/localization.md`.

- **Direction:** read existing UI, tokens, brand brief, and any `DESIGN.md` first (missing `DESIGN.md` is not a blocker;
  never create one unrequested).
  State a small reversible assumption for new compositions; never copy another product's identity unrequested.
  Balance energy (quiet–bold), rhythm (regular–varied), and motion (static–choreographed) with clear focal point, hierarchy, and whitespace — do not strip expressiveness into sterility.
- **Content-led composition:** pick layout (hero, bento, 3-card, pricing, footer) only when content benefits;
  regular repeated components are fine (no forced asymmetry).
  Back every tier, "most popular" tag, logo, testimonial, counter, or certification with real data; label illustrative data visibly.
  Show the real product (actual CLI for a CLI tool, not fake terminals).
  Distinguish demo, prototype, and available product — never present mock screenshots or unavailable features as working software.
  Keep nav/footers to real destinations; omit template FAQs with no real questions.
- **Meaningful decoration:** justify gradients, fashionable fonts, wide-tracked caps, and monospace headings by readability/character (existing tokens/fonts are valid).
  Use accents for priority/state without rainbow equal emphasis (no arbitrary palette cap when data requires more).
  Apply glass/glow/shadows/grids/textures/pills to signal depth or grouping without uniform overuse.
  Keep working icon libraries; drop arbitrary emoji, arrows, left-edge stripes, decorative glowing "live" dots, or heading-repeating eyebrows.
  Keep intended light/dark mode (no checklist theme toggle); ensure contrast/focus/states across every supported theme.
  Motion explains transitions/actions — avoid stacked entrances and perpetual loops, respect `prefers-reduced-motion`, and keep progress readable without animation.
- **Apps & dashboards:** lead with the field/event driving the next decision (not automatic sidebar + 4 stat cards + chart + table).
  Name comparison periods/sources on deltas; prefer a sentence over a chart when clearer.
  Leave missing table cells empty or explained — never invent plausible customer names.
  Distinguish first-use, empty-filter, permission-denied, loading, and failure states with next actions (not bare spinners/illustrations).
  Trace every link/button/menu/form to real behavior; remove dead controls or show an honest unavailable state (`TODO` is not acceptable).

Source inspection alone never proves rendered states were exercised.
