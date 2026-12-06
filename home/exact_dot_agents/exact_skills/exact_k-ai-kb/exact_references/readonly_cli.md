# `,ai-kb` CLI notes

Run `,ai-kb <cmd> --help` for authoritative flags, enums, and JSON schema (`--kind`, `--scope`, `--workspace`, `--domain`, `--mode`, `--tags`, `--verified-by`, `--refs`, `--supersedes`, `--force`).

## Read (`search`, `get`)

- Keep default `--mode hybrid`. Results are already RRF-ranked and MMR-diversified — do not re-sort.
- Cite folded hits by `title` (and `id` when acting on one). Verify low-`confidence` or stale hits live.
- `--supersedes` amends in place (no hidden superseded rows), but a `--force`-written twin can still rank.

## Write (`remember`)

Avoid flat defaults (`--scope universal --confidence 0.5`, `--source manual`, empty `--domain`):
they leak/strand recall and emit degraded-metadata warnings.

- **`--scope`** is the strongest retrieval gate (`workspace`, `project`, `domain`, `universal`);
  pass `--workspace "$(pwd)"` ONLY for `workspace`/`project`.
- **`--confidence`:** `~0.9` directly verified, `~0.6` strong inference, `~0.4` unconfirmed (avoid storing).
- **`--supersedes <id>`:** amends that capsule in place (same `id` and `created_at`); omitted metadata flags keep prior values;
  unknown IDs error.
- **Collisions:** exact title or same-kind near-duplicate embeddings are refused with the existing capsule ID.
  Prefer `--supersedes <id>`; use `--force` ONLY for genuine false positives.
- **Body:** embedded (`title` + `body`) and BM25-indexed — front-load exact symbol names, paths, flags, errors, and versions.
