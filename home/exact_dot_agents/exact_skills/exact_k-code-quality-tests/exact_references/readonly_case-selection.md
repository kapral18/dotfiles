# Case Selection

Extends `~/.agents/skills/k-code-quality-tests/SKILL.md`. Do NOT derive cases from implementation branches, fields, or error variants.

- **Include (only when distinct protection earns maintenance):**
  - Material new/changed public behavior and concrete failure paths with independent expected results.
  - Nearest contrasting input or preserved behavior only when the same defect could break it and existing tests miss it.
  - A boundary, malformed input, or state sequence only when it distinguishes that concrete failure (combine related cases when clearer).
- **Exclude:**
  - Duplicate equivalence-partition inputs (e.g. expired by 5 vs 10 days) or collection-size variants (`1, 2, 3`) unless the contract/code distinguishes them.
  - Unusual inputs (exotic Unicode, huge payloads) without a contract requirement or evidenced risk.
  - `null`/`undefined`/`None` outside both the accepted-input contract and a concrete validation failure path.
  - Duplicate oracles, private helpers lacking unique protection, or config/prose/spelling assertions.
- **Isolate cause:** keep unrelated constraints satisfied; combine invalid constraints only when interaction or validation precedence is under test.

Done when every retained case protects a distinct outcome worth its cost (empty set allowed).
