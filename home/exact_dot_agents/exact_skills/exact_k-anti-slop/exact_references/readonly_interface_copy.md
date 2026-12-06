# Interface copy

For labels, hints, validation, notifications, confirmations, and progress text.
Read the operation and reachable states before editing; reuse `~/.agents/skills/k-anti-slop/references/prose.md` for voice.

- **Consistent action & consequence:** keep one term per object across label, dialog, result, and help;
  distinguish draft/submit/publish when the product does.
  Confirmations (only for consequential actions, not routine ones) name the affected object, real scope (loss/charge), and actual recoverability — never promise undo, cancellation, privacy, or retention the code lacks.
- **Clear choices:** avoid double-negative toggles, guilt-laden declines, disguised opt-ins, or misleading secondary labels.
  Do not redesign consent/payment flows in a wording-only task.
- **Labels & errors:** give persistent field labels with format constraints in hints (never placeholder-only).
  Validation errors explain what to fix and preserve entered values where recovery permits;
  never blame field input for a service failure or missing permission.
- **Recovery & state:** recommend only real recovery paths ("Try again" needs a safe retry; support links need real destinations).
  Surface diagnostic IDs without leaking secrets or raw stack traces as the sole message.
  Distinguish queued, saved locally, synchronized, and completed; never invent percentages, countdowns, or success claims, and do not hide required error/recovery instructions solely in a disappearing toast.

Check wording against the control, state, and alternative action. Load `~/.agents/skills/k-anti-slop/references/accessibility.md` when labels, error associations, or announcements change. Ref: [GOV.UK error messages](https://design-system.service.gov.uk/components/error-message/).
