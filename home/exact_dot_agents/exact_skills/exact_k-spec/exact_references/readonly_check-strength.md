# Check Design

Each check names an observable condition, independent oracle, target/input, and expected exit/result:

- Keep intended differences and preserved behavior distinguishable; never compare generated data only with itself.
- Distinguish the requested outcome from a plausible wrong implementation (incl. a no-op printing expected text).
- Target actual callers for invocation/coverage criteria; compare full ordered output, not convenient substrings.
- Plan time-limited static/unit checks and focused fixtures (`~/AGENTS.md` §3 step 4).
  Plan a live check as its own time-limited `check:` only when the user asked for it. Keep full logs and real exit codes when run.
- Run once on the finished change; unrun checks stay `planned`, never red/green proof.
- Prefer source/contracts and existing checks; add a bounded disposable probe only for unresolved concrete material risks.
  Plan durable tests per `~/AGENTS.md` §3's test-value rule (including no new test when maintenance outweighs protection).
  Mutation testing is optional, for high-risk criteria only.
