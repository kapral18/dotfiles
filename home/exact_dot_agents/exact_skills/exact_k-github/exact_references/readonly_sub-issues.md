# GitHub Sub-Issues API

Creates real parent-child issue hierarchies (not markdown tasklists). Mutations: `addSubIssue`, `removeSubIssue`, `reprioritizeSubIssue`.

1. Create child issues first with full descriptions.
2. Fetch GraphQL IDs: `gh api graphql -f query='{ repository(owner:"org",name:"repo") { issue(number:N) { id } } }'`
3. Link: `gh api graphql -f query='mutation { addSubIssue(input:{issueId:"PARENT_ID",subIssueId:"CHILD_ID"}) { issue { number } } }'`
4. Verify: `gh api repos/:owner/:repo/issues/NUM/sub_issues`
