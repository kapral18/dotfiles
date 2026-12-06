# Review Drafting And Delivery

Loaded from `~/.agents/skills/k-review/references/shared_rules.md` before drafting public-ready content, recommending a verdict, or posting.
Grants no extra permission.

## Draft Style (Public-Ready)

Tone, concision, and triage live in `~/.agents/skills/k-communication/SKILL.md`. Review-specific additions:

- No headline summaries or category prefixes (`nit:` allowed only for true nits). Prefer tiny examples, pseudocode, or ASCII sketches.
- Skip redundant `Ref:` links when already attached to that exact line; omit tooling/anchoring notes ("can't anchor inline", "not in diff hunks").
- Keep UI screenshots outside GitHub comment/reply/review/PR bodies as evidence attachments (never local paths).
  Source-settled UI findings need no screenshot; uncaptured screenshot-dependent criteria stay unverified.
- Every code reference (file path, function, symbol, line/range, snippet) must be a clickable link to the exact PR head SHA location —
  no plain unlinked references.
- **Commit references must be clickable full-SHA links** (`https://github.com/OWNER/REPO/commit/FULL_SHA` or `/pull/NUM/commits/FULL_SHA`), never bare hashes or inline code.
- Use `suggestion` blocks only when confident the replacement matches exact anchored line(s);
  otherwise give small snippets or precise actionable steps.

## Pending Review Content Boundary

A GitHub `PENDING` review is draft-only until submitted, but assume everything in it will become public:

- Include only objective, public-ready review content directly tied to the code under review.
- Never include internal agent reasoning, internal conversation excerpts, tool outputs, or meta-justifications.

## Review Verdict (PR Review Mode Only)

Recommend one verdict from `authorship`, severity, and `author_relation`, with a one-line reason (e.g. `Verdict: request changes — the unchecked error on line 42 can cause silent data loss`):

| Author                                                                                                  | Clean   | LOW / nit                           | MEDIUM                  | HIGH                    | CRITICAL                |
| ------------------------------------------------------------------------------------------------------- | ------- | ----------------------------------- | ----------------------- | ----------------------- | ----------------------- |
| `self` (see `~/.agents/skills/k-review/references/authorship.md` for fixes; never request changes here) | Approve | Comment only (if user asks to post) | Comment only (if asked) | Comment only (if asked) | Comment only (if asked) |
| `immediate_team`                                                                                        | Approve | Comment only                        | Comment only            | Comment only            | Request changes         |
| `outside_or_unknown_team`                                                                               | Approve | Approve with comments               | Comment only            | Request changes         | Request changes         |

Submitting requires approval under `~/AGENTS.md` §5; a recommendation is not authority.

## Posting Boundary

Draft unapproved authored content in chat first.
When asked to post/submit, keep the drafted content, invoke `k-github`, and confirm explicit approval for the exact target, payload, and effect (`~/AGENTS.md` §5).
Standing exceptions are only those in `~/AGENTS.md` §5 (PR title/body asked for;
replies/comments on a PR opened in this task) plus the scoped approval of a user-invoked flow (`k-pr-fix-loop`, `~/.agents/skills/k-review/references/pr_fix.md`, incl. auto-reply/resolve on verified bot threads).
Infer no new carve-outs.
