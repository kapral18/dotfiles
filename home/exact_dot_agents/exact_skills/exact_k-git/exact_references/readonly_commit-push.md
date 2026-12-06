# Commit and Push Procedure

## Approval scope (`~/AGENTS.md` §5)

- A commit or push request covers later local git work in that repo for the rest of the task (commits, merges into the working branch incl. base branch like `upstream/main`, rebases of unpushed commits).
  Without one, leave changes uncommitted. Commit only this task's changes unless named otherwise.
- A push request covers plain `git push <remote> <branch>` and later fast-forward pushes of that same branch in the task.
  Commit requests never cover push; opening a PR covers commit + push for its branch.
  History-rewriting pushes (incl. rebasing/amending pushed commits), PR merges, and publishing each need their own request.

## Push policy

- Use explicit remote + branch (`git push origin <branch>`); `-u` allowed when upstream is missing.
- Use `--force-with-lease` ONLY under a request covering history rewrite ("force push", "amend and push"). If rejected, stop and ask.
- `k-pr-fix-loop` packet: approves ONLY that batch's plain push (not standing, never force); if rejected, stop and report.
- Do NOT run `git pull`, `git rebase <remote>/<branch>`, or `git merge <remote>/<branch>` before the first push attempt.
- If a plain push under a push request (not `k-pr-fix-loop`) is rejected by new remote commits:
  fetch, rebase only unpushed commits (or `git merge <remote>/<branch>` if unpushed commits include a merge commit), rerun affected checks, push without force, and report the other commits.
  Stop and ask on conflict or if your pushed commits vanished from remote.

## Amend policy

- On explicit `"amend"`, run `git commit --amend`.
  Do NOT second-guess amend requests from `git`'s author field (reflects git config, not who authored the commit).
  Pushing an amended pushed commit requires its own history-rewrite request.

## Commit quality & attribution

- Load `~/.agents/skills/k-communication/SKILL.md` first (strip all session artifacts;
  only a verified repo/org domain overlay's required attribution trailer may identify the agent).
  Load that overlay before committing if one exists (selected from verified repo/org, never guessed).
- Use Conventional Commits if the repo uses them (best-effort `scope`), else match repo style.
  Commit style does NOT dictate PR titles (`k-github`).
- Minimal, atomic, independently reviewable commits; optional body bullets only when adding signal; verified issue numbers only.
- Keep `Closes #X` / `Addresses #X` in the PR body, NOT commit messages.
  Under semantic-release, leave version bumps to tooling unless repo requires manual bumps.
