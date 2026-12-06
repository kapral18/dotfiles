# Test Anatomy

- **Structure:** separate setup, action, and result with blank lines (no narration comments).
  One material behavior per test (keep a stateful sequence together when ordering causes the failure).
  Multiple assertions are fine for one behavior's defining fields.
  Name tests with condition + outcome in domain words (`returns 401 for an expired token`, not `fails`).
  Prefix both-sided variables `actual...` and `expected...`.
- **Cause & effect:** make inputs/expectations visible in the test body or named fixture;
  reserve `beforeEach`/`setUp` for infrastructure (not hidden scenario defaults). No shared mutable state between tests.
- **Expectations:** prefer literal expectations (or independent fixtures/models/properties);
  NEVER copy production logic to compute expectations or add helpers + tests solely to compute them.
  Prefer DAMP clarity over DRY scrolling; parametrize only when it clarifies necessary cases.
- **Test data:** small literal fixtures; reuse existing factories when they cut distracting setup (no one-off factories;
  no business logic in helpers). Use named overrides when positional args stop reading at a glance.
  Set every value the test depends on explicitly, even if equal to helper default.
- **Resilience:** assert parsed structures or named fields (not incidental serialization/whitespace);
  never depend on unguaranteed iteration order.
