# Fix a Diagnosed Bug

Requires fix authority under `~/AGENTS.md` §1 (diagnosis alone grants none).
Apply `~/AGENTS.md` §3 and `~/.agents/skills/k-code-quality-tests/SKILL.md`.

- Reuse the diagnostic reproduction when adding minimum sufficient test protection;
  do not expand into sibling cleanup or unrelated redesign.
- Remove all tagged temporary instrumentation; keep required observability and unrelated user changes.
- Run the smallest sufficient checks once on the finished fix (one check may cover multiple criteria).
  For slowness, rerun the diagnosis micro-benchmark once against the fix.
- List any unresolved runtime criterion under `Open:` with its missing evidence/check (`~/AGENTS.md` §3 step 8).
