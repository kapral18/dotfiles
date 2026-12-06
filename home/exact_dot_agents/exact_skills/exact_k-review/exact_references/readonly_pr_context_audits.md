# PR Context Audits

Conditional audits triggered from `~/.agents/skills/k-review/references/pr_common.md` (which owns their trigger and skip rules).

## Ambient Topic Exploration

Keep searches bounded and record a ledger before using results: `topic`, `queries`, `sources searched`, `hits read`, `stop reason`.

1. **Topic map:** extract feature names, symbols, error text, labels, team names, user-visible phrases, and disputed terms from the PR/diff.
2. **GitHub search (beyond direct refs):** omit `--state` to cover open and closed:
   - Issues: `gh search issues --repo OWNER/REPO "<terms>" --match title,body,comments --json number,title,state,commentsCount,updatedAt,url --limit 20`
   - PRs: `gh search prs --repo OWNER/REPO "<terms>" --match title,body,comments --json number,title,state,commentsCount,updatedAt,url --limit 20`
   - Discussions (when repo uses them; `gh search` lacks discussions): GraphQL `search(query: "repo:OWNER/REPO <terms>", type: DISCUSSION, first: N)` reading `Discussion.comments` and `DiscussionComment.replies`.
3. **Slack MCP (if available):** search relevant public/team channels (e.g. `slack_search_public`, `slack_search_channels`, `slack_read_user_profile`; `slack_search_public_and_private` only with explicit user consent).
   Never search private channels or DMs without explicit consent.
4. **Read full promising hits:** GitHub items via intake rules in `~/.agents/skills/k-review/references/pr_common.md`;
   Slack complete threads in timestamp order, distinguishing decisions from speculation.
5. **Stop** when searches yield no new decision-relevant facts, a small representative high-signal set is read, or tools/access are exhausted.
   Record skipped sources with reasons (`Slack MCP unavailable`, `private channel requires consent`, `GitHub Discussions disabled/unavailable`).
6. Use ambient evidence only as context/precedent; the PR diff and direct artifacts remain source of truth.

## PR Necessity + Correctly-Open Audit

For `authorship: other` or `unknown`. Does not approve, reject, close, or post.

1. **Author intent:** combine PR body, discussion, threads, linked refs, and changed files;
   separate stated goal from inferred goals, reviewer suggestions, and ambient precedent.
2. **Correctly open (procedural, not a merge verdict):** verify state, draft/readiness, base/head refs, staleness, merge conflicts, linked issue state, labels/milestone, and whether the described problem exists on base.
   Record evidence if mis-targeted, stale, premature, missing linked issue, or scope-mismatched.
3. **Still needed:** search for duplicate, overlapping, superseding, or recently merged work using steps 1–5 of Ambient Topic Exploration above (GitHub + Slack MCP rules unchanged); add `is:pr is:merged merged:>=YYYY-MM-DD` for recent merges instead of assuming closed PRs are relevant.
   Compare high-signal hits against the actual diff before calling them overlapping/superseding.
4. **Bounded git history:** `git log --all --since=<range> -- <paths>` and `git log --all --grep=<terms>` (line history/blame only when proving why existing behavior exists or a prior fix).
   Record inspected range and refs.
5. **Classify:**
   - `intent`: `clear` | `unclear` | `conflicting`
   - `correctly_open`: `yes` | `no` | `unclear`
   - `needed`: `yes` | `no` | `unclear`
   - `similar_or_recent_work`: `none found` | `open overlap` | `recently merged overlap` | `superseded` | `unknown`
   - `recommended_review_action`: `continue normal review` | `ask author a clarifying question` | `suggest narrowing` | `suggest closing as duplicate or superseded` | `block on missing evidence`
6. **Conservative use:** never call a PR unnecessary on ambient evidence alone;
   never claim overlap from terminology alone without diff comparison.
