# Generated Artifacts

Built-in chrome hides feedback capture behind a top-right Feedback button until opened (click/text-select pins anchor;
Cmd-click adds multi-selection returning `targets[]` in `poll`; repeated Alt-click expands to ancestors up to `html`;
closing keeps queued items).
`write` and `open` inject an inferred low-specificity ambient theme by default (inspect with `,artifact theme [--json]`).

## Semantic feedback metadata

Whenever an artifact has distinct addressable items, tag meaningful regions with `data-artifact-id` (stable readable IDs like `entity.section.auth-options.option.jwt` or `chart.latency.series.p95`) plus optional `data-artifact-kind`, `data-artifact-label`, `data-artifact-title`, `data-artifact-summary`, and `data-artifact-parent`.

Embed `<script type="application/json" id="agent-artifact-manifest">` containing `artifactId`, `entities`, and `relations` (or `edges`).
Tagged clicks return `entity_id`, `entity_kind`, `entity_label`, `entity`, `entity_ancestors`, and `relations` alongside fallback CSS selectors/text in `poll`.

## Workflow

1. Run `,artifact theme` to check the detected ambient vocabulary.
2. Generate standalone HTML in `/tmp` or stream to `,artifact write <name> --open` with semantic metadata on selectable sections/cards/rows/nodes/series/options.
3. Tell the user the artifact is open (Feedback button enables annotation) and run `,artifact poll <name>` while awaiting feedback.
4. Apply each returned `batches`/`prompts` group as one batch, update via `,artifact write <name> --open`, and repoll if needed.
5. Run `,artifact poll-stop <name>` when done with the artifact; `,artifact stop` when the session ends.
