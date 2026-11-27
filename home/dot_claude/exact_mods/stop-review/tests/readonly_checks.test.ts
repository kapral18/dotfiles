import type { On } from 'claude-code'
import { expect, test } from 'claude-code/testing'

const ran = (stdout: string, exitCode = 0) => ({ exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false })
const edit = (file_path: string) => ({ tool: 'Edit', file_path, old_string: 'a', new_string: 'b' }) as const
const bash = (command: string) => ({ tool: 'Bash', command, description: 'test' }) as const
const stop = (last_assistant_message: string, stop_hook_active = false) => ({ stop_hook_active, last_assistant_message })
const running = [{ id: 'a1', type: 'subagent', status: 'running', description: 'review' }]

// Stand-in for `,task hook evidence` at the subprocess seam; CommonMark and prompt edge cases are tested directly against `evidence.py` in `test_task_evidence.py`.
const mockEvidence = (raw: string | undefined) => {
  const data = raw ? (JSON.parse(raw) as { answer?: string; prompt?: string; active?: boolean; changed?: boolean; paused?: boolean }) : {}
  const answer = data.answer ?? ''
  const prompt = data.prompt ?? ''
  const hasChecked = /^[\s*_#+-]*Checked(?:\*\*|__)?(?::|[ \t]*$)/m.test(answer) && !answer.startsWith('```') && !answer.startsWith('>')
  const asksUser = answer.replace(/`[^`\n]*`|\bhttps?:\/\/\S+/g, '').includes('?') || /^[\s>*_#-]*Decision needed(\*\*)?:/m.test(answer)
  if (data.paused) return ran(JSON.stringify({ asks_user: asksUser, messages: [], checks: {}, card: null, findings: [] }))
  const messages: string[] = []
  const checks: Record<string, boolean> = {}
  checks.unreported = Boolean(data.changed) && !hasChecked
  if (checks.unreported) messages.push('Files changed this turn, and the final message has no `Checked:` list.')
  if (data.active && !/\blist the next steps\b/i.test(prompt)) {
    const m = /^(?:#{1,6}\s+)?(?:\*\*)?(?:Known gaps|Next steps?):?/im.exec(answer)
    checks.deferred = m !== null
    if (m) messages.push(`The final message lists work under \`${m[0].trim()}\`, which the ~/AGENTS.md §3 step 8 report has no slot for.`)
  }
  if (data.active && !/\bask me\b/i.test(prompt)) {
    const q = /\?\s*$/.test(answer.trim()) && !/Decision needed:/i.test(answer) && !/Open:/i.test(answer)
    checks.question = q
    if (q) messages.push('The final message ends with a question outside `Decision needed:`.')
  }
  return ran(JSON.stringify({ asks_user: asksUser, messages, checks, card: null, findings: [] }))
}

type Answer = { deny?: string; result?: never; isError?: true }
const LOG = '/tmp/claude-guards/stop-review.s1.calls'
const transcript = (on: On, answer: (e: { tool: string; agentId?: string; tool_use_id: string } & Record<string, unknown>) => Answer) => {
  const rows: unknown[] = []
  let log = ''
  on('tool.call', ($, e) => {
    const out = answer(e as never)
    const { tool, tool_use_id, agentId, ...input } = e as unknown as Record<string, unknown>
    const failed = out.deny !== undefined || out.isError === true
    if (!failed || (tool === 'Bash' && out.deny === undefined)) log += `${JSON.stringify({ tool, path: input.file_path, agent: agentId })}\n`
    if (agentId === undefined) rows.push({ role: 'assistant', text: '', toolUses: [{ tool, tool_use_id, input, ...(failed ? { isError: true } : {}) }] })
    return out
  })
  on('session.messages', () => ({ value: rows as never }))
  on('session.id', () => ({ value: 's1' }))
  on('env.get', ($, e) => ({ value: e.name === 'TMPDIR' ? '/tmp/' : undefined }))
  on('fs.stat', ($, e) => {
    if (e.path !== LOG || log === '') throw new Error('ENOENT')
    return { value: { kind: 'file', size: log.length, mtimeMs: 0, isLink: false } }
  })
  on('fs.read', ($, e) => ({ value: log.slice(e.offset ?? 0, (e.offset ?? 0) + (e.length ?? log.length)) }))
}

const engine = (on: On, isRepo = true) => {
  let clock = 0
  let head = 0
  const writes: number[] = []
  const repo = { write: () => void writes.push(++clock), commit: () => void head++ }
  on('turn.start', ($, e) => ({ turnId: e.turnId }))
  on('process.run', ($, e) => {
    if (e.argv[0] === ',task' && e.argv[2] === 'evidence') return { value: mockEvidence(typeof e.init?.stdin === 'string' ? e.init.stdin : undefined) }
    if (e.argv[0] !== 'sh') return { value: ran('') }
    if (String(e.argv[2]).includes('mktemp')) return { value: isRepo ? ran(`/tmp/stop-review.${++clock}\0/repo`) : ran('', 3) }
    if (String(e.argv[2]).includes('status')) return { value: ran(`head ${head}\n${writes.length > 0 ? ' M a.ts\0' : ''}`) }
    const made = Number(String(e.argv[5]).split('.').pop())
    return { value: ran(writes.some(at => at > made) ? './a.ts' : '') }
  })
  transcript(on, e => (e.tool === 'Edit' && String(e.file_path).endsWith('denied.ts') ? { deny: 'no' } : { result: {} as never }))
  on('classic.Stop', () => ({}))
  on('settings.read', () => ({ value: {} }))
  return repo
}

const toolEngine = (on: On) => {
  on('turn.start', ($, e) => ({ turnId: e.turnId }))
  on('process.run', ($, e) => ({
    value: e.argv[0] === ',task' && e.argv[2] === 'evidence' ? mockEvidence(typeof e.init?.stdin === 'string' ? e.init.stdin : undefined) : ran('same'),
  }))
  transcript(on, () => ({ result: {} as never }))
  on('classic.Stop', () => ({}))
  on('settings.read', () => ({ value: {} }))
}

test('sends a turn that edited files back once when Checked: is missing', async ($, on) => {
  engine(on)
  await $.turn.start({ text: 'fix it', turnId: 't1' })
  await $.tool.call(edit('/repo/a.ts'))
  expect((await $.classic.Stop(stop('Done.'))).block).toMatch(/no `Checked:` list/)
  expect((await $.classic.Stop(stop('Done.', true))).block).toBeUndefined()
  await $.turn.start({ text: 'again', turnId: 't2' })
  await $.tool.call(edit('/repo/a.ts'))
  expect((await $.classic.Stop(stop('Done.\n\n**Checked:**\n- tests pass'))).block).toBeUndefined()
})

test('passes a turn without changes, or with only scratch, plan, or refused edits', async ($, on) => {
  const repo = engine(on)
  await $.turn.start({ text: 'explain', turnId: 't1' })
  expect((await $.classic.Stop(stop('Answer.'))).block).toBeUndefined()
  await $.tool.call(edit('/tmp/x/a.ts'))
  await $.tool.call(edit('/Users/u/.claude/plans/p.md'))
  await $.tool.call(edit('/repo/denied.ts'))
  await $.tool.call({ tool: 'Read', file_path: '/repo/a.ts' })
  repo.write()
  expect((await $.classic.Stop(stop('Answer.'))).block).toBeUndefined()
})

test('catches a change made through Bash by its change time', async ($, on) => {
  const repo = engine(on)
  await $.turn.start({ text: 'sed it', turnId: 't1' })
  await $.tool.call({ tool: 'Bash', command: "sed -i '' s/a/b/ a.ts" })
  repo.write()
  expect((await $.classic.Stop(stop('Done.'))).block).toMatch(/Checked:/)
  await $.turn.start({ text: 'look', turnId: 't2' })
  await $.tool.call({ tool: 'Bash', command: 'git log -1' })
  expect((await $.classic.Stop(stop('Answer.'))).block).toBeUndefined()
})

test('after a reload mid-turn, the main agent\'s edits since the last prompt count and a pass adopts them', async ($, on) => {
  engine(on)
  await $.tool.call(edit('/repo/a.ts'))
  expect((await $.classic.Stop(stop('Done.\n\nChecked:\n- tests pass'))).block).toBeUndefined()
  expect((await $.classic.Stop(stop('', true))).block).toBeUndefined()
})

test('waits out a pause on a subagent, then checks the answer that ends the turn', async ($, on) => {
  engine(on)
  await $.turn.start({ text: 'fix it', turnId: 't1' })
  await $.tool.call(edit('/repo/a.ts'))
  expect((await $.classic.Stop({ ...stop('Reviewers are running.'), background_tasks: running })).block).toBeUndefined()
  await $.turn.start({ text: '<task-notification>\n<task-id>a1</task-id>', turnId: 'notice' })
  const shell = [{ id: 's1', type: 'shell', status: 'running', description: 'dev server' }]
  expect((await $.classic.Stop({ ...stop('Done.'), background_tasks: shell })).block).toMatch(/no `Checked:` list/)
  await $.turn.start({ text: '<task-notification>\n<task-id>s1</task-id>', turnId: 'later' })
  expect((await $.classic.Stop(stop('The server stopped.'))).block).toBeUndefined()
})

test('a typed prompt during a pause starts a new turn while carrying subagent edits', async ($, on) => {
  const repo = engine(on)
  await $.turn.start({ text: 'fix it', turnId: 't1' })
  await $.tool.call(edit('/repo/a.ts'))
  await $.classic.Stop({ ...stop('Reviewers are running.'), background_tasks: running })
  await $.turn.start({ text: 'what is left?', turnId: 't2' })
  expect((await $.classic.Stop(stop('Nothing.'))).block).toBeUndefined()
  await $.classic.Stop({ ...stop('Waiting on the fix.'), background_tasks: running })
  await $.tool.call({ ...edit('/elsewhere/b.ts'), agentId: 'a1' } as never)
  await $.turn.start({ text: 'status?', turnId: 't3' })
  expect((await $.classic.Stop(stop('Fixed.'))).block).toMatch(/no `Checked:` list/)
  await $.classic.Stop(stop('Fixed.\n\nChecked:\n- b.ts edited', true))
  repo.write()
  await $.classic.Stop({ ...stop('Waiting on the build.'), background_tasks: running })
  await $.tool.call({ tool: 'Bash', command: "sed -i '' s/a/b/ a.ts", agentId: 'a1' } as never)
  repo.write()
  await $.turn.start({ text: 'done yet?', turnId: 't5' })
  expect((await $.classic.Stop(stop('Built.'))).block).toMatch(/no `Checked:` list/)
})

test('counts a commit or a discard since turn start as a change', async ($, on) => {
  const repo = engine(on)
  await $.turn.start({ text: 'commit it', turnId: 't1' })
  await $.tool.call({ tool: 'Bash', command: 'git commit -am wip' })
  repo.commit()
  expect((await $.classic.Stop(stop('Committed.'))).block).toMatch(/no `Checked:` list/)
})

test('leaves an answer another Stop hook sends back, such as /goal, and checks the answer that ends the turn', async ($, on) => {
  let isGoalMet = false
  on('turn.start', ($, e) => ({ turnId: e.turnId }))
  on('process.run', ($, e) => ({
    value: e.argv[0] === ',task' && e.argv[2] === 'evidence' ? mockEvidence(typeof e.init?.stdin === 'string' ? e.init.stdin : undefined) : ran('same'),
  }))
  transcript(on, () => ({ result: {} as never }))
  on('classic.Stop', () => (isGoalMet ? {} : { block: 'goal not met yet' }))
  on('settings.read', () => ({ value: {} }))
  await $.turn.start({ text: 'fix', turnId: 't1' })
  await $.tool.call(edit('/repo/a.ts'))
  expect((await $.classic.Stop(stop('Still working.'))).block).toBe('goal not met yet')
  expect((await $.classic.Stop(stop('Still working.', true))).block).toBe('goal not met yet')
  isGoalMet = true
  const block = (await $.classic.Stop(stop('Fixed it. Want me to push?', true))).block
  expect(block).toMatch(/no `Checked:` list[\s\S]*ends with a question/)
  expect(block?.match(/Your reply replaces your last answer/g)).toHaveLength(1)
  expect((await $.classic.Stop(stop('Fixed it. Want me to push?', true))).block).toBeUndefined()
})

test('sends every finding in one send-back, then none for the rest of the turn', async ($, on) => {
  toolEngine(on)
  await $.turn.start({ text: 'fix it', turnId: 't1' })
  await $.tool.call(edit('/repo/a.ts'))
  const block = (await $.classic.Stop(stop('Done.\n\nNext steps:\n- rerun make check\n\nShould I push it?'))).block ?? ''
  expect(block).toMatch(/no `Checked:` list[\s\S]*lists work under `Next steps:`[\s\S]*ends with a question[\s\S]*Your reply replaces your last answer[^\n]*$/)
  expect((await $.classic.Stop(stop('Done.\n\nKnown gaps:\n- x'))).block).toBeUndefined()
  await $.turn.start({ text: 'next request', turnId: 't2' })
  await $.tool.call(bash('ls'))
  expect((await $.classic.Stop(stop('Want me to push?'))).block).toMatch(/ends with a question/)
})

test('after an answer passes, a later Stop in the turn needs Checked: only for later changes', async ($, on) => {
  const repo = engine(on)
  await $.turn.start({ text: 'fix it', turnId: 't1' })
  await $.tool.call(edit('/repo/a.ts'))
  expect((await $.classic.Stop(stop('Done.\n\nChecked:\n- make check passed'))).block).toBeUndefined()
  await $.tool.call({ tool: 'Bash', command: 'git status' })
  expect((await $.classic.Stop(stop('', true))).block).toBeUndefined()
  await $.tool.call({ tool: 'Bash', command: "sed -i '' s/a/b/ a.ts" })
  repo.write()
  expect((await $.classic.Stop(stop('Fixed the rest.', true))).block).toMatch(/no `Checked:` list/)
})

test('a turn woken by a background job keeps the typed prompt\'s request for a list', async ($, on) => {
  engine(on)
  await $.turn.start({ text: 'run the benchmark and list the next steps', turnId: 't1' })
  await $.tool.call({ tool: 'Read', file_path: '/repo/a.ts' })
  expect((await $.classic.Stop(stop('Started the benchmark in the background.'))).block).toBeUndefined()
  await $.turn.start({ text: '<task-notification>done</task-notification>', turnId: 't2' })
  expect((await $.classic.Stop(stop('Benchmark done.\n\nNext steps:\n- tune the cache'))).block).toBeUndefined()
})
