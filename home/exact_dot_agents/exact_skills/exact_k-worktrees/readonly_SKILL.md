---
name: k-worktrees
description: "Use for worktrees with ,w or ,gh-worktree: create, switch, open, list, prune, remove, PR checkout."
---

# Worktrees (`,w` and `,gh-worktree`)

Route elsewhere: PR reviews (`~/.agents/skills/k-review/SKILL.md`), GitHub side effects (`~/.agents/skills/k-github/SKILL.md`), non-worktree git (`~/.agents/skills/k-git/SKILL.md`).

## Non-negotiables

- NEVER create or switch worktrees unless explicitly requested.
- Use `,gh-worktree` (cross-repo GitHub routing/bootstrap) or `,w` (in-repo worktree ops) instead of raw `git worktree`.
- Do not pass `--focus` or focus herdr workspaces unless the user asks to focus them.

## Entrypoints (run `--help` for full flags)

- **Cross-repo / URL / PR / issue bootstrap:**
  - `,gh-worktree pr <owner/repo> <pr_number> [--focus] [--quiet] [--repo-path <path>]`
  - `,gh-worktree issue <owner/repo> <issue_number> --branch <base-name> [--focus] [--quiet] [--repo-path <path>]` (always pass `--branch` in non-interactive agent runs)
- **Already inside target repo:**
  - PR: `,w prs <pr_number|pr_url>`
  - Issue: `,w issue -b <base-name> <issue_number>`
  - Branch: `,w add <branch_name> [base_branch]`
  - Other: `,w ls`, `,w switch [query...]`, `,w open <branch|path>`, `,w prune`, `,w doctor`, `,w remove`
- **"Current PR / issue":** resolve via `,gh-prw --number` or `,gh-issuew --number` (plus `gh repo view --json nameWithOwner --jq '.nameWithOwner'` for cross-repo `,gh-worktree`).

## Output

Report the resulting worktree path/branch, whether workspace focus changed, and (for prune/remove) exactly what was removed.
