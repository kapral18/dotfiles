# Accessibility

## Contrast

Measure resolved foreground/background pairs across every supported theme and reachable state (tokens, opacity, overlays;
weakest background beneath text over images/gradients, else add a stable backing surface). Never rely on visual guess.

- **WCAG AA:** `>= 4.5:1` normal text; `>= 3:1` large text (`>= 18pt` / `24 CSS px` regular or `>= 14pt` / `~18.67 CSS px` bold —
  NOT `18px` regular) and necessary non-text component boundaries/state indicators/graphics (pure decoration and inactive controls are exempt).
- **Unrounded comparison:** compare the unrounded ratio to the threshold (a displayed `4.50` can still be `< 4.5`).
- Opaque RGB hex pairs (3 or 6 digits, quote `#` in shell):

```sh
timeout 5 python3 ~/.agents/skills/k-anti-slop/scripts/contrast.py '#777777' '#ffffff' [--minimum 3|4.5|7]
```

Default `--minimum` is `4.5` (use `3` only for large text or non-text checks). Exits `0` pass, `1` fail, `2` invalid input.
Outputs JSON with unrounded ratio and AA/AAA/non-text flags.
Does **not** resolve CSS, composite transparency, inspect screenshots, or substitute for a rendered accessibility audit.

## Keyboard, focus, and state

- Prefer native links, buttons, inputs, and accessible components; preserve names, roles, labels, DOM reading order, activation/dismissal keys (link vs button), and widget focus entry/return.
- Never remove a focus outline without an effective visible replacement across themes, unobscured by sticky chrome.
- Avoid positive `tabindex` to patch DOM order; preserve intentional negative `tabindex` on managed-focus / roving-tabindex widgets.
- Provide bypass navigation where needed; never trap focus outside an intentional modal, and return focus on modal close.
- Never encode error, success, selection, or status by color alone; pair with text, shape, meaningful icon, or announcement.
- Give reachable empty, loading, error, disabled, and success states clear meaning and next actions;
  associate form errors with inputs and preserve entered values where recovery permits.

## Zoom and viewport

Support 200% text resize without losing content/controls; never disable browser zoom.
Avoid fixed heights/clipping that hide enlarged content, and keep focused inputs, errors, and submit controls reachable above mobile keyboards.
See `~/.agents/skills/k-anti-slop/references/responsive.md` for reflow, touch, and fixed nav.

Separate source-based coverage from rendered checks actually performed; never present a pair calculation as a complete audit. Refs: [WCAG contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), [non-text contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).
