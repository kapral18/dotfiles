---
name: k-code-quality-web
description: "Use for browser-rendered markup, CSS, layout, visual states, accessibility, or focus behavior edits/reviews."
---

# Web Markup & Styling Quality

Load `~/.agents/skills/k-anti-slop/SKILL.md` and the references matching the touched surface (visual, a11y, responsive, copy, dataviz, localization).
If React/JSX/TSX, also load `~/.agents/skills/k-code-quality-react/SKILL.md` (reuse if already loaded).

- **Markup & semantics:** prefer semantic HTML and existing design-system primitives;
  preserve accessible names, roles, focus order, and keyboard reachability; replace semantic elements with generic containers only when a local component API forces it; keep ARIA minimal and accurate (fix structure instead of papering over with ARIA).
- **CSS & layout:** match the local styling system; prefer existing spacing, color, typography, and breakpoint tokens over magic values;
  cover responsive, overflow, empty, loading, disabled, hover, focus, and error states; scope selectors to the intended component/page.
- **Verification:** settle rendered state statically from styles, props, and component contract (`~/AGENTS.md` §3 steps 4 & 8).
