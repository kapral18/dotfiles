# Technical documentation

For human-facing procedures, API/CLI reference, and code examples (READMEs: `~/.agents/skills/k-readme/SKILL.md`; AI instructions:
`~/.agents/skills/k-writing-great-skills/SKILL.md`).
Do not force tutorial structure onto a reference page or add sections merely for checklist coverage.

- **Prerequisites & order:** state version, platform, cwd, dependencies, and permissions before commands that need them;
  put destructive warnings ahead of the command.
  Order steps by dependency, make optional branches explicit, and link shared setup instead of copying it.
- **Outcomes & recovery:** give an observable completion signal and separate illustrative responses from captured output (do not make variable IDs/timestamps look guaranteed).
  Document failure recovery and whether work was saved; never prescribe blind retries when a repeat could duplicate an already-applied effect.
- **Examples & contracts:** keep snippets consistent with the documented version/platform, include or link required imports/setup, and mark excerpts/pseudocode.
  Separate copyable commands from prompts/output, explain placeholders, quote shell args, and never use plausible prod IDs or real credentials.
  Verify flags, fields, paths, defaults, units, `null`/empty/absent distinctions, and errors against source without turning internals into public guarantees.
  Edit the authoritative source for generated docs.

Trace examples end-to-end against source; distinguish source-checked examples from executed ones (doc tasks never authorize running destructive/external commands). Refs: [Google procedures](https://developers.google.com/style/procedures), [code samples](https://developers.google.com/style/code-samples).
