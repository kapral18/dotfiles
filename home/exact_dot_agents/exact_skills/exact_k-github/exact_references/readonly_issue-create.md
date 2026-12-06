# GitHub Issue Creation & Edit Reference

Load before `gh issue create` or issue body/title edits.

## Packet & issue-type gate

1. Invoke `k-compose-issue` first; require its complete publication packet (stop if any required field is missing or `blocked`).
2. If the repo supports GitHub issue types, require an exact `issue_type` (labels do NOT satisfy this gate):
   - Check `GH_PAGER=cat gh issue create --help` for `--type name` (stop if absent unless packet allows creation without type).
   - Fetch allowed names: `GH_PAGER=cat gh api graphql -H "GraphQL-Features:issue_types" -f query='query { repository(owner:"OWNER", name:"REPO") { issueTypes(first: 50) { nodes { id name description } } } }'`
   - Create via `gh issue create --type <IssueType> --body-file <file>`.
     If setting `--type` fails, stop and ask — do NOT fall back to labels.

## Preflight ledger (show before create/edit)

`target` (repo, visibility, intent) · `title` (+ rationale) · `body` (path/text, sanitization) · `issue_type` (exact type, evidence, approval) · `metadata` (labels/assignees/milestone/projects + approval) · `relationships` (parent/sub-issue/linked + approval) · `duplicate_check` (queries, hits, verdict) · `intake` · `approval` (exact command/payload incl.
`--type` and relationship mutations).

## Readback

Verify title, body, labels, assignees, milestone, projects, and GraphQL `issueType { name }` (`-H "GraphQL-Features:issue_types"`) against the ledger; fix or get acceptance for mismatches.
Apply approved parent/sub-issue links via `~/.agents/skills/k-github/references/sub-issues.md`, then read back.
