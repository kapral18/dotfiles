import { appendFileSync, mkdirSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'

import { endSession, type HookInput, type HookOutput, main, run, sessionPath, stateDir } from './hook'

const WRITERS = new Set(['Bash', 'Edit', 'Write', 'NotebookEdit'])

const task = (raw: string): HookOutput => {
  const done = run([join(homedir(), 'bin', ',task'), 'hook', 'claude'], { stdin: raw, timeoutMs: 15000 })
  try {
    const out = JSON.parse(done.stdout) as HookOutput
    return out?.hookSpecificOutput ? out : undefined
  } catch {
    return undefined
  }
}

// Every call that ran, and every failed Bash call, by any agent, one JSON line each: stop-review reads the lines added since its last answer to see the turn's edits.
const logCall = (input: HookInput): void => {
  try {
    const path = input.tool_input?.notebook_path ?? input.tool_input?.file_path
    mkdirSync(stateDir(), { recursive: true })
    appendFileSync(sessionPath('stop-review', input.session_id, 'calls'), `${JSON.stringify({ tool: input.tool_name, path: typeof path === 'string' ? path : undefined, agent: input.agent_id })}\n`)
  } catch { /* Call logging is best-effort. */ }
}

const handle = (input: HookInput, raw: string): HookOutput => {
  if (input.hook_event_name === 'SessionEnd') {
    endSession('stop-review', input.session_id)
    task(raw)
    return undefined
  }
  const writer = WRITERS.has(input.tool_name ?? '')
  if (input.hook_event_name === 'PreToolUse') {
    return writer || input.agent_id === undefined ? task(raw) : undefined
  }
  // A shell command that fails may still have written files; a failed edit wrote nothing.
  if (input.hook_event_name === 'PostToolUse' || input.tool_name === 'Bash') logCall(input)
  return writer || input.agent_id === undefined ? task(raw) : undefined
}

await main(handle)
