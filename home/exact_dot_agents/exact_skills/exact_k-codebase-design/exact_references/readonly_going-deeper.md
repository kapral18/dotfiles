# Going Deeper

Extends `~/.agents/skills/k-codebase-design/SKILL.md`.

## Branch A — Deepening a cluster by dependency category

1. **In-process** (pure / in-memory, no I/O): test directly through the interface; no adapter needed.
   Merge only when it improves design in scope.
2. **Local-substitutable** (e.g. PGLite, in-memory FS): reuse faithful stand-in; keep seam internal unless callers supply the dependency.
3. **Remote but owned:** define a **port** at the seam; inject transport **adapter** (in-memory in tests, HTTP/gRPC/queue in prod).
4. **True external:** inject as a port; mock adapter in tests.

Keep internal seams private; expose only external caller seams.
**Replace, don't layer tests:** consolidate/remove shallow-module tests per `~/AGENTS.md` §3 step 3 and assert observable outcomes through the deepened interface.

## Branch B — Design it twice (alternative interfaces)

1. **Frame the problem:** emit a short user-visible summary (constraints, dependency categories, rough illustrative sketch —
   in the next user-visible message, without waiting for a reply before drafting).
2. **Collect radically different interfaces** (not variations of one idea), each specifying:
   full interface (types, methods, params, invariants, ordering, error modes), caller usage example, hidden implementation complexity, dependency/adapter strategy, and trade-offs.
   Drive diversity with constraints:
   - _Minimize interface_ (1–3 entry points, max leverage).
   - _Maximize flexibility_ (broad use cases/extension).
   - _Optimize common caller_ (default trivial).
   - _Ports & adapters_ (when cross-seam deps exist).
3. **Compare sequentially** by **depth**, **locality**, and **seam placement**, then give an opinionated recommendation (or hybrid) and why.
