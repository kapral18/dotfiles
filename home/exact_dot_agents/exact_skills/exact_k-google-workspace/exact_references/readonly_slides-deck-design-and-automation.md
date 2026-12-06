# Google Slides: Deck Design And Automation

Portable Slides mechanics (keep product palette/ownership/content sourcing in the caller's domain skill).

## Identifiers & units

- URL: `https://docs.google.com/presentation/d/<presentationId>/edit#slide=id.<slideId>`. Read live IDs via `gws slides presentations get`.
- API-created object IDs: unique, `>= 5` chars, role-prefixed (e.g. `slide_overview_01`, `card_01_title`, `badge_status_01`).
- EMUs: `1 in = 914400 EMU`, `1 pt = 12700 EMU`; 16:9 canvas = `10.00" × 5.625"` (`9144000 × 5143500 EMU`).
  `inches(v) = int(round(v * 914400))`.

## Layout templates (inches; adjust to deck theme)

- **3-Card Grid:** Title `(0.52, 0.46, 9.19×0.50)`; Cards `y=1.45, w=2.76, h=3.68` at `x=0.68, 3.62, 6.56`; inset `0.14"` per side.
- **2-Column Showcase:** Title `(0.52, 0.46, 9.19×0.50)`; Badge row `y=1.01–1.05, h=0.24`; Left narrative `(0.57, 1.45, 3.15×3.65)`;
  Gutter `0.28–0.33"`; Right media `(4.00, 1.45, 5.43×3.70)`.

## Typography, badges & aspect-ratio scaling

- Title `22–26pt` bold; Card header `13–14pt` bold; Subheader `9.5–10pt` italic (metadata);
  Body/bullets `9.0–9.5pt`, `115–125%` line spacing, `3–4pt` space above (use paragraph spacing, not `\n\n`); Badge `8.5pt` bold centered.
- A `3.65"` card holds ~1 header, 1 short subheader, and 5 short bullets at `9pt`/`115%`;
  keep `>= 0.20"` bottom clearance inside rounded cards.
- Badges: `width_in = max(1.40, len(text) * 0.085 + 0.35)`, height `0.24"`, horizontal gap `0.12"`.
  Shorten label or move to body if row overflows.
- Aspect-fit image into `(BOX_X, BOX_Y, BOX_W, BOX_H)` EMUs using `iw = image["size"]["width"]["magnitude"]`, `ih = image["size"]["height"]["magnitude"]`, `scale = min(BOX_W / iw, BOX_H / ih)`, centered `translateX = BOX_X + (BOX_W - iw * scale) / 2.0`, `translateY = BOX_Y + (BOX_H - ih * scale) / 2.0`:

```python
transform_request = {
    "updatePageElementTransform": {
        "objectId": image["objectId"],
        "transform": {
            "scaleX": scale,
            "scaleY": scale,
            "translateX": translateX,
            "translateY": translateY,
            "unit": "EMU",
        },
        "applyMode": "ABSOLUTE",
    }
}
```

## `gws` lifecycle & visual QA

1. Inspect `gws schema slides.presentations.{get,batchUpdate}` → `gws slides presentations get --params '{"presentationId":"<id>"}'`.
2. Text replacement order: `deleteText`, `insertText`, `updateTextStyle`, `updateParagraphStyle`.
3. Speaker notes: find element with `BODY` placeholder in `slideProperties.notesPage.pageElements` and `insertText` against its `objectId`.
4. Submit `gws slides presentations batchUpdate`, then re-read to verify objects, text, links, and transforms.
5. Browser visual QA (only when user asks): verify aspect ratios, text containment, text/media gutter, unwrapped badges, link targets, and theme consistency.
