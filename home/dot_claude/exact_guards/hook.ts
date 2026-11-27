import { rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

// A Claude Code command-hook payload (PreToolUse, PostToolUse, PostToolUseFailure, SessionEnd).
export type HookInput = {
  session_id: string
  cwd: string
  hook_event_name: string
  tool_name?: string
  tool_input?: Record<string, unknown>
  tool_use_id?: string
  agent_id?: string
}

export type HookOutput = { hookSpecificOutput: Record<string, unknown> } | undefined

export const deny = (reason: string): HookOutput => ({
  hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'deny', permissionDecisionReason: reason },
})

export type Ran = { exitCode: number; stdout: string }

export const run = (argv: string[], options: { cwd?: string; stdin?: string; timeoutMs?: number } = {}): Ran => {
  try {
    const stdin = options.stdin === undefined ? 'ignore' : Buffer.from(options.stdin)
    const done = Bun.spawnSync(argv, { cwd: options.cwd, stdin, timeout: options.timeoutMs ?? 15000, stdout: 'pipe', stderr: 'ignore' })
    return { exitCode: done.exitCode ?? 1, stdout: done.stdout.toString() }
  } catch {
    return { exitCode: 127, stdout: '' }
  }
}

// Per-session call logs, removed at SessionEnd.
export const stateDir = () => join(tmpdir(), 'claude-guards')
export const safe = (text: string) => text.replace(/[^\w.-]/g, '_')
export const sessionPath = (guard: string, session: string, suffix: string) => join(stateDir(), `${guard}.${safe(session)}.${suffix}`)

export const endSession = (guard: string, session: string) => {
  const prefix = `${guard}.${safe(session)}.`
  try {
    for (const name of new Bun.Glob(`${prefix}*`).scanSync(stateDir())) rmSync(join(stateDir(), name), { force: true })
  } catch { /* Nothing was saved. */ }
}

// Reads one payload from stdin and prints the answer; a handler that throws answers nothing, so the call goes on.
export const main = async (handle: (input: HookInput, raw: string) => HookOutput) => {
  let out: HookOutput
  try {
    const raw = await Bun.stdin.text()
    out = handle(JSON.parse(raw) as HookInput, raw)
  } catch {
    out = undefined
  }
  process.stdout.write(`${JSON.stringify(out ?? {})}\n`)
}
