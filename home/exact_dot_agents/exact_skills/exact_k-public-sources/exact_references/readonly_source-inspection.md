# Source inspection

Identify the canonical upstream and target ref before reading code; clone/refresh under `/tmp/agent-src/<session>/<owner>/<repo>`, then inspect locally.

1. **Resolve repo + ref first** (never start with raw content URLs or contents/tree APIs):
   extract `owner/repo`, ref, and path from supplied URLs, or locate via `gh search repos "<project>" --limit 5`.
2. **Clone session-owned checkout** at `/tmp/agent-src/<session>/<owner>/<repo>` — never mutate another session's active checkout.
3. **Pick and fetch the exact ref:**
   - Default branch (latest behavior) / exact tag or release (version question;
     default to locally installed version's ref for local-behavior questions, else default branch —
     state which and name the other ref that could change the answer) / exact branch or commit.
   - Discover default branch if unknown: `git remote show origin | rg -n "HEAD branch"`.
   - Fetch: `git fetch --prune --tags` (never `git pull` unless asked).
     Checkout `<default-branch>` + `git merge --ff-only origin/<default-branch>`, or `git checkout <target-ref>`.
4. **Search locally** inside the target subdir first (list top level via `git -c core.quotePath=false ls-files | cut -d/ -f1-2 | sort -u` if unknown), using harness search first or scoped `rg -n "<pattern>" <dir>` and `git log -S "<string>" --oneline --decorate -- .`.
5. **Web only after local inspection** for out-of-repo docs, issue/PR discussions, or unvendored release notes.
6. **Cleanup:** retain only while a remaining inspection or agreed handoff needs it;
   remove immediately afterward under `k-cleanup` (rerun `git fetch --prune --tags` before reusing a retained clone).

Report inspected repo/ref, how any user URL mapped to it, and why web sources were needed if used.
