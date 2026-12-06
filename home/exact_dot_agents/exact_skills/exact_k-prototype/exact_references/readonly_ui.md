# UI Prototype

Generate radically different UI variations on one route, switchable via `?variant=` and a floating bottom bar.
For logic/state questions, use `~/.agents/skills/k-prototype/references/logic.md`.

## Sub-shape (prefer A)

- **Sub-shape A (preferred) — inside an existing page:** render variants on the existing route gated by `?variant=`, keeping real header, sidebar, data fetching, params, and auth above the switcher.
  Also covers new sections/cards/steps that belong in an existing page.
- **Sub-shape B (last resort) — throwaway route:** only when no host page exists.
  Follow existing routing conventions and mark clearly as a prototype.

## Process

1. **Pick N & record:** default **3** variants (cap **5**). Record variants and host route in the task card (no planning comment in code).
2. **Structurally distinct variants:** name `VariantA`, `VariantB`, `VariantC` using the repo's styling/component system and real page data.
   Vary layout, hierarchy, and primary affordance — not just colors, copy, or slightly tweaked card grids (redo if two look similar;
   share `<Header>`, not `<Layout>`). Stub mutations.
3. **Wire switcher:** read `?variant=` and mount matching variant plus one shared floating switcher component (data fetching stays above switcher in sub-shape A).
4. **Floating switcher (bottom-centre fixed pill, high contrast, subtle shadow):**
   - previous arrow (wraps), current key + exported name (e.g. `B — Sidebar layout`), next arrow (wraps)
   - updates `?variant=` via framework router (shareable, reload-stable)
   - `←`/`→` cycle when focus is NOT in `<input>`, `<textarea>`, or `[contenteditable]`
   - gated on `NODE_ENV !== 'production'` so it cannot ship
5. **Hand over & clean up:** share the URL and `?variant=` keys.
   Once a winner is chosen, record which and why in the task record, fold/promote the winner meeting maintained-code quality and `~/AGENTS.md` §3 test rules, and delete losing variants, throwaway route, and switcher.
