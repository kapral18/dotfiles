# Thread Replies

Extends `~/.agents/skills/k-communication/SKILL.md` for existing messages/threads.

- Reply directly; quote at most **one short blockquote** (no email-style interleaved or whole-message quotes).
- Match register (Slack/casual threads stay conversational — e.g. `"I had a quick look"`, or no reply).
- **Review findings:** verify premise against current code/requirements first:
  - _Confirmed & fixed:_ acknowledge, link fix commit, name verification, ask for re-review (do not explain the reviewer's domain back to them unless asked).
  - _Confirmed & unresolved:_ state status without claiming a fix.
  - _Refuted:_ give the evidence and why the code stands.
  - _Unsettled:_ state uncertainty and what settles it.
  - _Preference:_ do not present as a confirmed defect.
- **Outcome triage:** verify actual current state (code/head, doc, message), not claims:
  - _Addressed:_ brief thanks + resolve (e.g. `Thanks, looks good — <what landed>. Resolving.`).
  - _Not addressed / partial:_ keep open / reopen non-accusatorily with smallest concrete ask + offer help.
  - Offer `"drop it"` ONLY when the user explicitly allows dropping that behavior/coverage (off the table by default for user's own work).
  - Direction is independent of who last set state: close addressed-open items; reopen unaddressed-resolved items.
