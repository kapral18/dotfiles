# Responsive layout

- **Reflow & scale:** place breakpoints where content breaks (prefer project tokens), covering narrow, intermediate, and wide widths —
  not just phone and desktop. Do not force extra layout modes when fluid sizing works.
  Design narrow deliberately while preserving reading and focus order.
  Use flexible tracks (`minmax`, wrapping, `min-width: 0`) so fixed/12-col grids never overflow or crush columns.
  Scale headings, gaps, padding, and heroes without shrinking body text or touch targets to illegibility.
  Prefer content-driven heights; for intentional full-height views use `dvh` (avoid accidental `100vh` clipping/slabs).
- **Overflow:** trace horizontal overflow to its offender (long strings, code, tables, images, fixed children, flex/grid minima) and fix there — never hide page overflow globally.
  Keep wide 2D data (e.g. data tables) in an accessible local scroll container.
  Crop images only intentionally; never clip text, focus rings, or controls.
- **Touch & navigation:** aim for `44×44 CSS px` touch targets with spacing (usability target;
  WCAG 2.2 AA minimum is `24×24 CSS px` with spacing/exceptions).
  Pair hover actions with touch and keyboard equivalents plus visible active feedback.
  Adapt overflowing nav while keeping primary destinations discoverable and labelling unclear menu icons visibly ("Menu").
  Reserve space for fixed headers/bottom bars (`safe-area-inset`, scroll padding) so the last item, focused field, and submit control stay reachable above bars and mobile keyboards; keep sticky nav compact and skip unnecessary scroll animations.

Check long content, intermediate widths, zoom, and keyboard assumptions against source; never claim unperformed touch/rendered checks. Ref: [WCAG 2.2 target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
