---
name: k-letsfg
description: "Use when searching flights, fares, routes, airlines, dates, or prices with LetsFG connectors."
tool_version: "letsfg 2026.4.66 (uv tool; --version unavailable); playwriter 0.1.0 fallback"
---

# LetsFG

Use this CLI skill instead of MCP.
Prefer local CLI via `,letsfg-docker` (runs connector browsers inside Docker/Podman Xvfb with no visible host Chrome) over hosted `letsfg.co` (which gates booking links behind unlock/pay flows).

## Boundaries & safety

- Search is read-only and free.
- NEVER run `unlock`, `book`, `register`, `star`, or `setup-payment` — or complete checkout, passenger entry, payment, or account creation —
  without explicit user request and confirmation of real-money/account side effects.
- Open airline/OTA booking URLs only when the user asks.
- For bookings, use only user-provided passenger details matching passport/ID exactly; never invent fields.
- Do not start host Chrome or Playwriter for search-only tasks.
  For rendered-UI checks/regressions, MUST read `~/.agents/skills/k-letsfg/references/browser-fallback.md` in full first.
- Do not patch installed package files in place.

## Usage

1. Check availability (`command -v letsfg`; if missing, `uv tool install letsfg` — persistent source:
   `home/readonly_dot_default-uv-tools.tmpl`). Run `letsfg --help` / `letsfg search --help` for flags.
2. Resolve city/airport names to IATA codes with `letsfg locations <query>` when needed.
3. Single date / round trip (prefer `--mode fast` interactively; use default full mode only when asked for max coverage):
   `,letsfg-docker search AMS EVN 2026-05-13 --mode fast --limit 10 --json --max-browsers 2`
   Pass `--return YYYY-MM-DD`, `--currency <code>`, `--cabin M|W|C|F`, or `--direct` / `--max-stops 0` only when requested.
4. Flexible / nearby / cheapest dates (default: next 14 days from today): use `~/.agents/skills/k-letsfg/references/flexible-date-search.md`.

## Runtime notes

- `letsfg --version` is unsupported; check version via `uv tool list` (`letsfg==2026.4.66`).
- No `--headless` flag exists; set `LETSFG_BROWSERS=0` to disable browser connectors.
- Prefer direct `booking_url` (`source_tier: "free"`, `is_locked: false`); never fabricate hosted `/book/...` URLs.
- Invoke the `letsfg` executable rather than importing in system Python (isolated uv tool env).

## Output

Return a concise ranked list with price, airline, route, departure/arrival, duration, stops, source, direct `booking_url` (when returned), exact command/script path, and searched date range (for flexible searches).
On failure, include the error and smallest next verification step.
