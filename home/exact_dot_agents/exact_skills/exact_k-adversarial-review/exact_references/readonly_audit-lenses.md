# Whole-solution audit lenses

Evaluate every lens against the inventory in `~/.agents/skills/k-adversarial-review/SKILL.md` (mark inapplicable only with a source-based reason).
These are investigation prompts, not finding quotas.

## Goal, architecture, and complexity

- Trace advertised outcomes to complete implementations; flag flag-only, placeholder, mock, doc-only, or unused features.
- Identify the owner of each domain rule and durable fact; check conflicting rules and independently writable copies of derived state.
- Check dependency direction, change locality, and pass-through wrappers/factories/registries/plugins/compat paths lacking a current consumer.
- For every proposed simplification, name surviving behavior and removed dependency/branch/state (few callers alone never disproves an abstraction).
- Anchor architectural waste in concrete cost (divergent rules, impossible states, repeated work, hidden effects, hard recovery, misleading interfaces), never style preference.

## Implementation, state, and operations

- Trace create, update, delete, retry, and recovery on the same object across interacting orders (duplicates, resurrection, partial writes, stale results).
- Inspect parsing, normalization, defaults, units, encoding, paths/symlinks, and empty/absent/null boundaries;
  verify validation precedes every use.
- Trace errors to callers/users: success after failure, swallowed errors, unbounded retry, retry after irreversible effect, insecure/misleading fallback.
- Compare alternate entry points, roles, platforms, and deploy contexts for bypassed primary guards.
- Check lifecycle/ownership: cancellation, cleanup, partial init, interrupted writes, background tasks, transactions, rollback, destination/permission checks before destructive work.
- Tie scale issues to a supported workload and algorithm/resource bound (unbounded queues, scans, allocation, recursion, repeated I/O) —
  never hypothetical hyperscale.

## Security and privacy

- Trace `actor → untrusted input → trust boundary → sensitive sink → enforcing control` for exposed actors (anonymous, authenticated, cross-tenant, local files/config, remote content, CI contributors).
- Separate authentication from authorization (ownership, tenant scope, privilege, token/session revocation, alternate endpoints);
  client/UI hiding never enforces a server boundary.
- Verify exact escaping/parameterization into shell/process args, SQL, templates/HTML, deserialization, URLs, paths, and archives before claiming injection, traversal, SSRF, or XSS.
- Trace secret data flows through logs, analytics, telemetry, caches, errors, exports, and artifacts without emitting values.
- Inspect install/build/release and CI trust boundaries: untrusted PR code, inherited creds, workflow permissions, downloaded binaries, mutable deps/actions, provenance, lifecycle scripts.
- Verify TLS, crypto, cookie/session defaults, and dependency advisories against exact resolved versions/config/reachable use (no live advisory scan; database silence is not proof of safety).
- Distinguish confirmed credential/private-data exposure from unverified secret-shaped strings; never test a credential for validity.
  Confirmed exposure requires removal plus revocation/rotation (deleting the file does not scrub reachable history).

## Product, visual quality, and accessibility

- Trace primary job, navigation, destructive actions, completion feedback, recovery, and reachable UI states (loading, empty, partial, stale, error, permission-denied, disabled, success).
- Check semantics, keyboard/focus, accessible names, forms, responsive overflow, localization, and motion via matching shared quality references.
- Watch for placeholder metrics, fabricated proof, decorative controls, repetitive cards, and layout obscuring key actions/data.
  A gradient, font, card, icon, animation, or familiar layout alone proves no defect or AI origin.
- Separate defects visible in supplied local screenshots from code-supported risks;
  mark unrendered visual/interactive behavior unverified without launching a browser.
- For CLI/APIs/libraries, judge help, errors, examples, contracts, and caller recovery; mark the visual lens inapplicable.

## Tests, comments, and claimed assurance

- Check whether tests observe public outcomes with independent oracles or mirror implementation constants/self-authored mocks;
  compare fakes with real dependency contracts.
- Inspect tests (without running unsafe ones) for writes to user data, real config, credentials, or external services.
- Apply `~/AGENTS.md` §3's test-value rule: absent tests alone are not a finding;
  recommend only distinct behavioral protection worth its maintenance, and flag recurring test-only repair chains, redundant assertions, and prose/private-structure snapshots.
- Require comments only for legal/tooling directives or critical non-obvious constraints;
  flag misleading promises or comments substituting for finished code.
- Compare "tested/secure/accessible/production-ready" claims against what checks actually cover.

## Public-release readiness

- Identify everything publishing exposes: tracked tree, reachable history/tags, examples, fixtures, screenshots, generated bundles/maps, package contents, local build artifacts (report unavailable artifacts as gaps; `.gitignore` does not remove tracked files or history).
- Check with secret-safe methods for credentials, personal/internal data, proprietary content, machine-specific paths/IDs, and stray test artifacts.
- Compare license and third-party notices against distributed code/assets (separate packaging omissions from unresolved legal interpretation).
- Trace the documented new-user path (prerequisites → install/config → first result → removal):
  copyable commands, default permissions, destructive effects, undeclared tools, personal paths, platform assumptions.
- Verify shipped artifacts/exports/executable bits/source maps match documented use without exposing private content.
- Separate real blockers from preferences: badges, roadmaps, contribution guides, CI providers, containers, or enterprise ops are not mandatory unless supported use requires them.
