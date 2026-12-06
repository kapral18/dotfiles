---
name: k-prototype
description: "Use when building a throwaway prototype to sanity-check logic/state or explore UI direction before committing."
---

# Prototype

Point-of-use throwaway exception to `k-code-quality` artifact necessity and minimal edit scope:
build disposable code to answer one question, then delete or absorb it.

## Pick a branch

- **Logic / state model** ("does this state machine/data model feel right?") → `~/.agents/skills/k-prototype/references/logic.md` (interactive terminal app).
- **UI direction** ("what should this look like?") → `~/.agents/skills/k-prototype/references/ui.md` (radically different UI variants on one route via `?variant=` + floating bottom bar).

Ask if ambiguous; if the user is unreachable, match surrounding code (backend → logic, page/component → UI) and record the assumption.

## Shared rules

1. **Throwaway & isolated under `/tmp`:** put disposable exploration under `/tmp` (use a disposable project copy when needing repo layout/runtime).
   Mark clearly as a prototype; keep throwaway routes inside that copy following existing routing conventions.
2. **One command to run:** wire into the existing task runner (`package.json`, `Makefile`, `justfile`, `pyproject.toml`) inside the disposable copy.
3. **In-memory by default:** only use persistence if testing persistence itself (scratch DB or file marked `PROTOTYPE — wipe me`).
4. **Skip polish:** no durable test suite, speculative abstractions, or extra error handling beyond answering the question.
5. **Surface state:** print or render full relevant state after every action (logic) or variant switch (UI).
6. **Delete or absorb when done:** record the question, verdict, and destination in the task record, then delete the prototype or absorb validated behavior within authorized scope (meeting `~/AGENTS.md` §3's test-value rule).
   Never mark complete while cleanup is only scheduled.
