import type { EngineInterface } from 'claude-code'

// Working-tree markers and message constants for Claude stop-review; deterministic report checks run through `,task hook evidence` (`evidence.py`).

export const IGNORED = /^(\/private)?\/(tmp|var\/folders)\/|\/\.claude\/(plans|projects)\//

const MARK = 'cd "$1" 2>/dev/null && root=$(git rev-parse --show-toplevel 2>/dev/null) || exit 3\nm=$(mktemp "${TMPDIR:-/tmp}/stop-review.XXXXXX") || exit 3\nprintf \'%s\\0%s\' "$m" "$root"'
const STATE = 'cd "$1" || exit 3\ngit rev-parse -q --verify HEAD || echo\ngit --no-optional-locks status --porcelain=v1 -z --untracked-files=all'
const NEWER = 'cd "$1" || exit 3\nm=$2\nshift 2\nfind "$@" -maxdepth 0 -cnewer "$m" -print -quit 2>/dev/null\nexit 0'
const CHUNK = 500

export const STEP =
  'a step ~/AGENTS.md §1 makes part of the task (named by the request, or reversible and changing nothing outside this machine the request did not name, ' +
  'when it is in the request\'s scope (fixes from a review the request ran on the user\'s own work count) or fixes a defect in the change\'s impact (§3 step 1); ' +
  'or a §3 step 7 cleanup k-cleanup allows; never a §5 action §5 does not allow, ' +
  'a live check §3 step 4 keeps for the user\'s ask, or a step the user asked you to ask about first)'

export const PROPOSED =
  'an item outside the request\'s scope that fixes no defect in the change\'s impact (§3 steps 1 and 8) under `Proposed:`'

// A function declaration: the engine follows $ past an import only into one.
export async function mark($: EngineInterface, dir = '.') {
  const run = await $.process.run(['sh', '-c', MARK, 'sh', dir], { timeoutMs: 5000 })
  const [marker, root] = run.stdout.split('\0')
  return run.exitCode === 0 && marker && root ? { marker, root } : undefined
}

// A function declaration: the engine follows $ past an import only into one.
export async function repoState($: EngineInterface, root: string) {
  const run = await $.process.run(['sh', '-c', STATE, 'sh', root], { timeoutMs: 20000 })
  return run.exitCode === 0 ? run.stdout : undefined
}

// A function declaration: the engine follows $ past an import only into one.
export async function changedSince($: EngineInterface, root: string, marker: string, state: string) {
  const tokens = state.slice(state.indexOf('\n') + 1).split('\0')
  const paths: string[] = []
  for (let i = 0; i < tokens.length; i++) {
    const entry = tokens[i] ?? ''
    if (entry.length < 4) continue
    paths.push(`./${entry.slice(3)}`)
    if ('RC'.includes(entry[0] ?? ' ') || 'RC'.includes(entry[1] ?? ' ')) i++
  }
  for (let i = 0; i < paths.length; i += CHUNK) {
    const run = await $.process.run(['sh', '-c', NEWER, 'sh', root, marker, ...paths.slice(i, i + CHUNK)], { timeoutMs: 20000 })
    if (run.exitCode === 0 && run.stdout.trim() !== '') return true
  }
  return false
}
