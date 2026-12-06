import { afterAll, describe, expect, test } from 'bun:test'
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'

const root = realpathSync(mkdtempSync('/tmp/claude-guards-test-'))
const home = join(root, 'home')
const xdgState = join(root, 'xdg-state')
const state = join(root, 'tmp')
const taskStore = join(root, 'task-store')
const guardState = join(state, 'claude-guards')
const repoTaskDir = resolve(import.meta.dir, '../../home/exact_lib/exact_,task')
const repoTaskMain = join(repoTaskDir, 'main.py')
mkdirSync(join(home, 'bin'), { recursive: true })
// Real `,task` backed by an isolated store, plus stubbed `,behavior-map` and `chezmoi` on PATH.
writeFileSync(join(home, 'bin', ',task'), `#!/bin/sh\nexec python3 '${repoTaskMain}' "$@"\n`)
writeFileSync(join(home, 'bin', ',behavior-map'), '#!/bin/sh\n[ -f "$HOME/affected" ] && cat "$HOME/affected"\nexit 0\n')
writeFileSync(join(home, 'bin', 'chezmoi'), '#!/bin/sh\ncase "$1" in managed) echo "$HOME/.zshrc" ;; source-path) [ -n "$2" ] && echo "/src/dot_zshrc" || echo "${TEST_CHEZMOI_SRC:-/nonexistent}" ;; esac\n')
for (const tool of [',task', ',behavior-map', 'chezmoi']) chmodSync(join(home, 'bin', tool), 0o755)
afterAll(() => rmSync(root, { recursive: true, force: true }))

const GUARDS_SCRIPT = resolve(import.meta.dir, '../../home/dot_claude/exact_guards/guards.ts')

type Out = { hookSpecificOutput?: { permissionDecision?: string; permissionDecisionReason?: string; additionalContext?: string } }

const cleanEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('GIT_')))

const hook = (payload: object, extraEnv: Record<string, string> = {}): Out => {
  const pathEnv = extraEnv.PATH ?? `${join(home, 'bin')}:${cleanEnv.PATH ?? ''}`
  const done = Bun.spawnSync([process.execPath, GUARDS_SCRIPT], {
    stdin: Buffer.from(JSON.stringify(payload)),
    env: { ...cleanEnv, HOME: home, XDG_STATE_HOME: xdgState, TMPDIR: state, AGENT_TASK_DIR: taskStore, ...extraEnv, PATH: pathEnv },
  })
  return JSON.parse(done.stdout.toString()) as Out
}
const bash = (command: string, extra: Record<string, unknown> = {}) => ({
  session_id: 's1', cwd: root, hook_event_name: 'PreToolUse', tool_name: 'Bash', tool_input: { command }, tool_use_id: 'c1', ...extra,
})
const denial = (out: Out) => out.hookSpecificOutput?.permissionDecisionReason

const literalClauses = (samples: string[]): Array<Array<[string[], string]> | null> => {
  const done = Bun.spawnSync([
    'python3',
    '-c',
    'import json, sys; sys.path.insert(0, sys.argv[1]); import guards; print(json.dumps([guards.literal_clauses(s) for s in json.loads(sys.stdin.read())]))',
    repoTaskDir,
  ], { stdin: Buffer.from(JSON.stringify(samples)) })
  return JSON.parse(done.stdout.toString()) as Array<Array<[string[], string]> | null>
}

const checkBeforeBatch = (cases: Array<{ command: string; cwd?: string; session?: string }>, extraEnv: Record<string, string> = {}): Array<string | null> => {
  const done = Bun.spawnSync(
    [
      'python3',
      '-c',
      'import json, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import guards; cases = json.loads(sys.stdin.read()); print(json.dumps([guards.check_before(c.get("session", "s1"), Path(c.get("cwd", sys.argv[2])), is_shell=True, is_write=False, command=c["command"], log=lambda *_: None) for c in cases]))',
      repoTaskDir,
      root,
    ],
    {
      stdin: Buffer.from(JSON.stringify(cases)),
      env: { ...cleanEnv, HOME: home, XDG_STATE_HOME: xdgState, TMPDIR: state, AGENT_TASK_DIR: taskStore, ...extraEnv, PATH: `${join(home, 'bin')}:${cleanEnv.PATH ?? ''}` },
    },
  )
  expect(done.exitCode, done.stderr.toString()).toBe(0)
  return JSON.parse(done.stdout.toString()) as Array<string | null>
}

test('shell commands split into literal (argv, op) clauses; other syntax stays opaque', () => {
  const samples = [
    "cd 'app' && git push",
    'a; b || c\nd',
    "printf '%s' 'a && b; c'",
    'pass show x | head -1',
    'echo "$(gh auth token)"',
    'sleep 1 &',
    'X=1 make test',
    "bash -c 'x' > out",
  ]
  expect(literalClauses(samples)).toEqual([
    [[['cd', 'app'], '&&'], [['git', 'push'], '']],
    [[['a'], ';'], [['b'], '||'], [['c'], '\n'], [['d'], '']],
    [[['printf', '%s', 'a && b; c'], '']],
    null,
    null,
    null,
    null,
    null,
  ])
})

test('a refusal ends the guard chain before ,task records a pending snapshot', () => {
  rmSync(taskStore, { recursive: true, force: true })
  expect(denial(hook(bash('pass show work/token', { session_id: 's-refuse', tool_use_id: 'refused-call' })))).toMatch(/common secret-output command/)
  const stateFiles = existsSync(taskStore) ? readdirSync(taskStore, { recursive: true }).map(String).filter(p => p.endsWith('state.json')) : []
  for (const rel of stateFiles) {
    expect(readFileSync(join(taskStore, rel), 'utf8')).not.toContain('refused-call')
  }
  expect(hook(bash('git status', { session_id: 's-refuse', tool_use_id: 'allowed-call' }))).toEqual({})
  const afterFiles = readdirSync(taskStore, { recursive: true }).map(String).filter(p => p.endsWith('state.json'))
  expect(afterFiles.some(rel => readFileSync(join(taskStore, rel), 'utf8').includes('allowed-call'))).toBe(true)
})

test('logs each call that ran, for stop-review, until the session ends', () => {
  const log = join(guardState, 'stop-review.s5.calls')
  const edit = { session_id: 's5', cwd: root, tool_name: 'Edit', tool_input: { file_path: '/elsewhere/a.ts' }, tool_use_id: 'e5', agent_id: 'w1' }
  for (const event of ['PreToolUse', 'PostToolUseFailure', 'PostToolUse']) hook({ ...edit, hook_event_name: event })
  hook({ ...bash('false', { session_id: 's5', agent_id: 'w1' }), hook_event_name: 'PostToolUseFailure' })
  expect(readFileSync(log, 'utf8')).toBe('{"tool":"Edit","path":"/elsewhere/a.ts","agent":"w1"}\n{"tool":"Bash","agent":"w1"}\n')
  hook({ session_id: 's5', cwd: root, hook_event_name: 'SessionEnd' })
  expect(readdirSync(guardState)).not.toContain('stop-review.s5.calls')
})

describe('sop-guard', () => {
  test('refuses edits of chezmoi-managed and script-managed targets, also through symlinks', () => {
    writeFileSync(join(home, '.zshrc'), '')
    symlinkSync(join(home, '.zshrc'), join(home, 'zshrc-link'))
    mkdirSync(join(home, '.claude'), { recursive: true })
    const claudeSettings = join(home, '.claude', 'settings.json')
    const claudeGlobal = join(home, '.claude.json')
    writeFileSync(claudeSettings, '{}')
    writeFileSync(claudeGlobal, '{}')
    symlinkSync(claudeSettings, join(home, 'claude-settings-link'))
    mkdirSync(join(xdgState, 'chezmoi'), { recursive: true })
    writeFileSync(
      join(xdgState, 'chezmoi', 'managed_configs.tsv'),
      `${claudeSettings}\tdeadbeef\t2026-12-05T00:00:00Z\n${claudeGlobal}\tdeadbeef\t2026-12-05T00:00:00Z\n`,
    )
    const edit = (file_path: string, session_id = 's-chezmoi') => ({ session_id, cwd: root, hook_event_name: 'PreToolUse', tool_name: 'Edit', tool_input: { file_path }, tool_use_id: 'e1' })
    for (const path of ['.zshrc', 'zshrc-link']) expect(denial(hook(edit(join(home, path)))), path).toMatch(/managed by chezmoi.*\/src\/dot_zshrc/)
    for (const path of ['.claude/settings.json', 'claude-settings-link']) {
      expect(denial(hook(edit(join(home, path)))), path).toMatch(/overwritten by chezmoi run scripts.*~\/*\.claude\.local\.json/)
    }
    const globalDenial = denial(hook(edit(claudeGlobal)))
    expect(globalDenial).toMatch(/overwritten by chezmoi run scripts/)
    expect(globalDenial).not.toContain('.claude.local.json')
    // Unmanaged and machine-local paths are not refused by sop-guard (subagent calls skip card-refusal).
    for (const path of ['other', 'new/file.ts', '.claude.local.json']) expect(denial(hook({ ...edit(join(home, path)), agent_id: 'sub' })), path).toBeUndefined()
  })

  test('refuses a secret-output command, also after a Code Mode cd prefix or timeout', () => {
    const denied = [
      'pass show work/token',
      'timeout 10 pass show work/token',
      "cd '/repo' && gh auth token",
      'true; op read op://v/i/f',
      'cat .env.local',
      'git remote -v',
      'git --exec-path=/tmp remote -v',
      'git --attr-source=HEAD remote -v',
      'git --attr-source HEAD remote -v',
      'git remote --ver',
      'git remote -v --',
      'git remote -v --end-of-options',
      'git remote --n -v',
      'git remote --no get-url origin',
      'git remote -v show',
      'git remote show origin',
      'git remote show -n origin',
      'git remote show -n -',
      'git remote show -- origin',
      'git remote show -n -- origin',
      'git remote show -n --end-of-options origin',
      'git -C /repo remote get-url origin',
      'git remote get-url -',
      'git remote get-url --end-of-options origin',
    ]
    const allowed = [
      'pass show work/token | pbcopy',
      'pass -c work/token',
      'cat .env.example',
      'git push',
      'git remote',
      'git remote -v --no-verbose',
      'git remote -v --no-v',
      'git remote -v --n',
      'git remote --no- -v',
      'git remote --unknown -v',
      'git --exec-path remote -v',
      'git --list-cmds=main remote -v',
      'git --list-cmds main remote -v',
      'git --super-prefix=x remote -v',
      'git -C/tmp remote -v',
      'git -ca.b=1 remote -v',
      'git remote show',
      'git remote show -n',
      'git remote show --',
      'git remote show --end-of-options',
      'git remote show --unknown origin',
      'git remote -v --end-of-options show',
      'git remote get-url --n origin',
      'git remote get-url origin | sed s/x/y/',
      'git remote get-url --help',
    ]
    expect(denial(hook(bash('pass show work/token')))).toMatch(/common secret-output command/)
    expect(denial(hook(bash('git remote show -n origin')))).toMatch(/common secret-output command/)
    expect(denial(hook(bash('git remote -v --no-verbose')))).toBeUndefined()
    const reasons = checkBeforeBatch([...denied, ...allowed].map(command => ({ command })))
    denied.forEach((command, i) => expect(reasons[i] ?? undefined, command).toMatch(/common secret-output command/))
    allowed.forEach((command, i) => expect(reasons[denied.length + i] ?? undefined, command).toBeUndefined())
  })

  test('refuses git stash drop/clear and stops git reset --hard once per session', () => {
    expect(denial(hook(bash('git -C /repo stash drop stash@{0}', { session_id: 's-git' })))).toMatch(/never run git stash/)
    expect(denial(hook(bash('git reset --hard HEAD~1', { session_id: 's-git' })))).toMatch(/git reset --hard/)
    expect(denial(hook(bash('git reset --hard HEAD~1', { session_id: 's-git' })))).toBeUndefined()
    const cases = [
      { command: 'git stash drop', session: 's-git-b' },
      { command: "git -C /repo stash drop 'stash@{0}'", session: 's-git-b' },
      { command: 'git stash clear', session: 's-git-b' },
      { command: 'git reset --hard @{u}', session: 's-git-reflog' },
      { command: 'git reset --h HEAD~1', session: 's-git-h' },
      { command: 'git reset --ha HEAD~1', session: 's-git-ha' },
      { command: 'git reset --hard --end-of-options', session: 's-git-eoo' },
      { command: 'git stash pop', session: 's-git-b' },
      { command: 'git stash list', session: 's-git-b' },
      { command: 'git stash drop --help', session: 's-git-b' },
      { command: 'git stash --end-of-options drop', session: 's-git-b' },
      { command: 'git reset --soft HEAD~1', session: 's-git-b' },
      { command: 'git reset --soft HEAD', session: 's-git-b' },
      { command: 'git reset -- --hard', session: 's-git-b' },
      { command: 'git reset --end-of-options --hard', session: 's-git-b' },
      { command: 'git reset --h --help', session: 's-git-b' },
    ]
    const reasons = checkBeforeBatch(cases)
    for (let i = 0; i < 3; i++) expect(reasons[i] ?? undefined, cases[i].command).toMatch(/never run git stash/)
    for (let i = 3; i < 7; i++) expect(reasons[i] ?? undefined, cases[i].command).toMatch(/git reset --hard/)
    for (let i = 7; i < cases.length; i++) expect(reasons[i] ?? undefined, cases[i].command).toBeUndefined()
    expect(literalClauses(['git reset --hard HEAD~1', 'git stash drop stash@{0}', 'cat ~/x', 'cat --f=~/x', 'cat a:~/x', 'echo {a,b}', 'echo @{a,b}', 'echo @{1..3}', 'echo @{}', "echo '@'{0}"])).toEqual([
      [[['git', 'reset', '--hard', 'HEAD~1'], '']],
      [[['git', 'stash', 'drop', 'stash@{0}'], '']],
      null,
      null,
      null,
      null,
      null,
      null,
      null,
      null,
    ])
  })

  test('refuses shell grep on files or recursive grep while allowing stdin, pipelines, and help/version', () => {
    for (const command of [
      'grep foo bar.py',
      'egrep -rn foo',
      'timeout 10 grep -efoo bar.py',
      'grep -d recurse foo',
      'grep -f pats.txt target.py',
      'grep -- -foo bar.py',
      'grep -C 2 foo bar.py',
      'grep foo bar.py -n',
    ]) {
      expect(denial(hook(bash(command))), command).toMatch(/scoped rg instead of shell (?:e?grep) on files/)
    }
    for (const command of ['grep foo', 'grep foo -', 'grep -e foo', 'grep -C 2 foo', 'grep --help', 'grep -V', 'git status | grep modified', 'grep --unknown foo bar.py']) {
      expect(denial(hook(bash(command))), command).toBeUndefined()
    }
  })

  test('refuses human-reserved dotfiles checks inside the chezmoi repo and linked worktrees only', () => {
    const chezmoiRepo = join(root, 'chezmoi-repo')
    const chezmoiWorktree = join(root, 'chezmoi-wt')
    const otherRepo = join(root, 'other-repo')
    mkdirSync(join(chezmoiRepo, 'home'), { recursive: true })
    mkdirSync(join(otherRepo, 'sub'), { recursive: true })
    symlinkSync(join(chezmoiRepo, 'home'), join(otherRepo, 'dotlink'))
    symlinkSync(join(otherRepo, 'sub'), join(chezmoiRepo, 'outlink'))
    const gitEnv = {
      ...cleanEnv,
      GIT_CONFIG_GLOBAL: '/dev/null',
      GIT_CONFIG_NOSYSTEM: '1',
      GIT_AUTHOR_NAME: 't',
      GIT_AUTHOR_EMAIL: 't@t',
      GIT_COMMITTER_NAME: 't',
      GIT_COMMITTER_EMAIL: 't@t',
    }
    for (const argv of [
      ['git', '-C', chezmoiRepo, 'init', '-q'],
      ['git', '-C', chezmoiRepo, 'commit', '--allow-empty', '-m', 'init', '-q'],
      ['git', '-C', chezmoiRepo, 'worktree', 'add', '-q', '--detach', chezmoiWorktree],
    ]) {
      expect(Bun.spawnSync(argv, { env: gitEnv }).exitCode).toBe(0)
    }
    const env = { TEST_CHEZMOI_SRC: join(chezmoiRepo, 'home') }
    const deniedCases: Array<[string, string]> = [
      ['make check-full', chezmoiRepo],
      [`cd '${chezmoiRepo}' && make test`, otherRepo],
      [`make -C '${chezmoiRepo}' test`, otherRepo],
      ['timeout -k 5 600 python3 scripts/test_runner.py', chezmoiRepo],
      ['./bin/check --full', chezmoiRepo],
      ['uv run scripts/check.py --full', chezmoiRepo],
      ['uv run python3 scripts/test_runner.py', chezmoiRepo],
      [`python3 '${chezmoiRepo}/scripts/test_runner.py'`, otherRepo],
      ['make test', chezmoiWorktree],
      ['../chezmoi-wt/scripts/test_runner.py', otherRepo],
      ['cd ../other-repo || make test', chezmoiRepo],
      [`cd '${otherRepo}' || true && cd '../chezmoi-repo' && make test`, otherRepo],
      [`cd '/tmp' || true && cd '${chezmoiRepo}' && make test`, otherRepo],
      ["cd '~' && make test", chezmoiRepo],
      ['cd dotlink && cd -P .. && make test', otherRepo],
    ]
    const allowedCases: Array<[string, string]> = [
      ['make check', chezmoiRepo],
      ['make test', otherRepo],
      [`cd '${otherRepo}' && make test`, chezmoiRepo],
      ['cd .. && make test', chezmoiRepo],
      ['make -C ../other-repo test', chezmoiRepo],
      ['../other-repo/scripts/test_runner.py', chezmoiRepo],
      [`cd '${chezmoiRepo}' || make test`, otherRepo],
      [`true || cd '${chezmoiRepo}' && make test`, otherRepo],
      [`cd '${chezmoiRepo}' && false || make test`, otherRepo],
      [`cd '${chezmoiRepo}' || true && make test`, otherRepo],
      [`false && cd '${chezmoiRepo}'; make test`, otherRepo],
      ['git add scripts/test_runner.py', chezmoiRepo],
      ['rg -n "make test" docs', chezmoiRepo],
      ["python3 -c 'print(1)' scripts/test_runner.py", chezmoiRepo],
      ['make test | tee log', chezmoiRepo],
      ['if cd /tmp; then\nmake test\nfi', chezmoiRepo],
      ['! cd ../other-repo || make test', chezmoiRepo],
      ['builtin cd ../other-repo && make test', chezmoiRepo],
      ['./foo/test_runner.py', chezmoiRepo],
      ['test_runner.py', chezmoiRepo],
      ['make -f /tmp/other.mk test', chezmoiRepo],
      ['cd dotlink && cd .. && make test', otherRepo],
      ['cd dotlink && cd -L .. && make test', otherRepo],
      ['cd -L outlink/.. && make test', chezmoiRepo],
      ['cd -P -L dotlink/.. && make test', otherRepo],
      [`python3 '${otherRepo}/scripts/test_runner.py'`, chezmoiRepo],
    ]
    expect(denial(hook(bash('make check-full', { cwd: chezmoiRepo }), env))).toMatch(/reserved for the human/)
    expect(denial(hook(bash('make test', { cwd: chezmoiWorktree }), env))).toMatch(/reserved for the human/)
    expect(denial(hook(bash('make test', { cwd: otherRepo }), env))).toBeUndefined()
    const reasons = checkBeforeBatch([...deniedCases, ...allowedCases].map(([command, cwd]) => ({ command, cwd })), env)
    deniedCases.forEach(([command, cwd], i) => {
      expect(reasons[i] ?? undefined, `${command} @ ${cwd}`).toMatch(/reserved for the human/)
    })
    allowedCases.forEach(([command, cwd], i) => {
      expect(reasons[deniedCases.length + i] ?? undefined, `${command} @ ${cwd}`).toBeUndefined()
    })
  })

  test('stops a default herdr teardown once per session, until the session ends', () => {
    expect(denial(hook(bash('herdr pane close w1:p2')))).toMatch(/tears down/)
    expect(denial(hook(bash('herdr pane close w1:p2')))).toBeUndefined()
    expect(denial(hook(bash('herdr pane close w1:p2', { session_id: 's2' })))).toMatch(/tears down/)
    expect(hook({ session_id: 's1', cwd: root, hook_event_name: 'SessionEnd' })).toEqual({})
    expect(readdirSync(guardState).filter(name => name.startsWith('sop-guard.s1.'))).toEqual([])
    expect(denial(hook(bash('herdr server stop')))).toMatch(/never stop the default herdr session/)
    expect(denial(hook(bash('herdr --session mine server stop')))).toBeUndefined()
  })
})

describe('behavior-map-guard', () => {
  const repo = '/'
  const bmapBin = join(root, 'bmap-bin')
  mkdirSync(bmapBin, { recursive: true })
  writeFileSync(join(bmapBin, 'git'), `#!/bin/sh
case "$1 $2" in
  'rev-parse --show-toplevel') echo / ;;
  '--no-optional-locks status') printf '?? %s/a.ts\\0' "\${HOME#/}" ;;
  *) exit 1 ;;
esac
`, { mode: 0o755 })
  const bmapEnv = { PATH: `${bmapBin}:${join(home, 'bin')}:${process.env.PATH}` }
  const edit = (event: string, session = 's1') => ({
    session_id: session, cwd: repo, hook_event_name: event, tool_name: 'Edit', tool_input: { file_path: join(repo, 'src', 'a.ts') }, tool_use_id: 'e1', agent_id: 'sub',
  })

  test('refuses an edit in an unmapped directory once per session', () => {
    writeFileSync(join(home, 'affected'), 'unmapped: src\n')
    expect(denial(hook(edit('PreToolUse'), bmapEnv))).toMatch(/src in .* has no behavior-map area/)
    expect(hook(edit('PreToolUse'), bmapEnv)).toEqual({})
    expect(denial(hook(edit('PreToolUse', 's3'), bmapEnv))).toMatch(/no behavior-map area/)
  })

  test('notes the entries a shell write touched, after it ran', () => {
    writeFileSync(join(home, 'affected'), 'entry app/core: src/a.ts\n')
    const call = bash('touch src/a.ts', { cwd: repo, session_id: 's4' })
    expect(hook(call, bmapEnv)).toEqual({})
    writeFileSync(join(home, 'a.ts'), 'x')
    const after = hook({ ...call, hook_event_name: 'PostToolUse' }, bmapEnv)
    expect(after.hookSpecificOutput?.additionalContext).toMatch(/this edit touches app\/core/)
  })
})
