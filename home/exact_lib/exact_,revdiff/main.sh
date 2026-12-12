#!/usr/bin/env bash

set -euo pipefail

show_help() {
  cat << 'EOF_HELP'
Usage: ,revdiff [revdiff args...]

From an agent's herdr pane (e.g. `! ,revdiff main` in Claude Code): open revdiff
in a zoomed split and return at once. On quit with annotations, the split types
"Address my revdiff annotations in <file>" into the agent pane without pressing
Enter, then closes itself. Anywhere else: run revdiff in the current terminal.

Examples:
    ,revdiff                 review staged and unstaged changes (diff against HEAD)
    ,revdiff main            review the branch against main
    ,revdiff HEAD~1 HEAD     review the last commit
    ,revdiff --staged        review staged changes

Flags:
    -h, --help      Show this help message
EOF_HELP
}

log_error() { echo "❌ $1" >&2; }

case "${1:-}" in
  -h | --help)
    show_help
    exit 0
    ;;
esac

[ "$#" -eq 0 ] && set -- HEAD

agent=""
if [ -n "${HERDR_PANE_ID:-}" ]; then
  agent="$(herdr pane get "$HERDR_PANE_ID" 2> /dev/null | jq -r '.result.pane.agent // empty')" || agent=""
fi
[ -z "$agent" ] && exec revdiff "$@"

work="$(mktemp -d /tmp/revdiff.XXXXXX)"
pane=""
dispatched=0
cleanup() {
  [ "$dispatched" = 1 ] && return
  if [ -n "$pane" ]; then
    herdr pane close "$pane" > /dev/null 2>&1 || true
  fi
  rm -rf "$work"
}
trap cleanup EXIT

split="$(herdr pane split --pane "$HERDR_PANE_ID" --direction right --cwd "$PWD" --focus)"
pane="$(jq -r '.result.pane.pane_id // empty' <<< "$split")"
if [ -z "$pane" ]; then
  log_error "herdr pane split returned no pane id: $split"
  exit 1
fi

out="$work/annotations.md"
{
  printf 'revdiff --output %q' "$out"
  for arg in "$@"; do printf ' %q' "$arg"; done
  printf ' || { printf "revdiff exited %%s; press Enter to close" "$?"; read -r _; }\n'
  printf 'if [ -s %q ]; then\n' "$out"
  printf '  herdr pane send-text %q %q\n' "$HERDR_PANE_ID" "Address my revdiff annotations in $out"
  printf '  rm -f %q\nelse\n  rm -rf %q\nfi\n' "$work/run.sh" "$work"
  printf 'herdr pane close %q\n' "$pane"
} > "$work/run.sh"

herdr pane zoom "$pane" --on > /dev/null
herdr pane run "$pane" " bash '$work/run.sh'" > /dev/null
dispatched=1
