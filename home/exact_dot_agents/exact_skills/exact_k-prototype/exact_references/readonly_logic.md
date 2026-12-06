# Logic Prototype

Tiny interactive terminal app for driving a state model, transition table, or data shape by hand.
For layout/visual questions, use `~/.agents/skills/k-prototype/references/ui.md`.

## Process

1. **State the question:** record the state model and question in the task card (not a code comment or separate planning file).
2. **Use the host language/tooling:** do not add a new package manager or runtime (ask if the repo has none).
3. **Isolate pure logic:** place the core model behind a portable, pure interface with no I/O, terminal code, or `console.log` control flow (reducer `(state, action) => state`, explicit state machine, pure functions, or stateful module).
   Dependencies flow strictly `TUI → logic`.
4. **Minimal single-screen TUI:** clear and re-render the full frame per keystroke (no growing scrollback):
   - pretty-printed, diff-friendly current state (ANSI `\x1b[1m` bold names, `\x1b[2m` dim context, `\x1b[0m` reset)
   - keyboard shortcuts at bottom (`[a] add [d] delete [t] tick [q] quit`)
     Read one keystroke at a time, dispatch, re-render, loop until quit.
5. **One-command runner:** add an entry to the disposable copy's task runner (or give the exact command if none exists).
6. **Hand over & conclude:** give the run command; once answered, record the conclusion in the task record, delete the TUI shell, and either delete the logic or absorb it in scope with `~/AGENTS.md` §3 behavioral tests.

Avoid: durable test suites during exploration, wiring to a real DB (unless testing persistence), generalizing beyond the one question, leaking terminal code into the logic module, or shipping the TUI shell.
