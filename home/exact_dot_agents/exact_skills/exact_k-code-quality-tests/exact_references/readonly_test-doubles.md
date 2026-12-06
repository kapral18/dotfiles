# Test Doubles & Test Surface

Seam placement belongs in `~/.agents/skills/k-codebase-design/SKILL.md`.

- **Public surface first:** test callers' public API; cover internal helpers through it.
  Test an internal unit directly only when it supplies unique protection the public surface cannot clearly express.
  A test breaking when a helper is renamed/inlined with unchanged behavior tests implementation.
- **Double order** (pick first sufficient option under `~/AGENTS.md` §3 step 4):
  (1) real implementation, (2) owner-provided fake (in-memory store, local server), (3) faithful stub/mock of the dependency interface.
- **NEVER mock the unit under test** or plain data records.
  Check every self-authored fake/mock against the real dependency's actual contract (never its own oracle).
  Add an owned adapter only for a useful contract or required isolation, not mock-ownership dogma.
- **State before interactions:** verify an interaction only when the call, order, or count IS required behavior (e.g. avoiding repeated remote calls) or the outcome cannot be observed safely/deterministically.
  Match irrelevant call args with wildcards (`expect.anything()`, `ANY`); assert only defining fields of captured argument objects.
