#!/usr/bin/env bash
# Description: Unified update orchestrator for the dotfiles ecosystem.
# Pulls dotfiles, updates all package managers, and reports what changed.

set -euo pipefail

C_PASS=$'\033[38;5;42m'
C_WARN=$'\033[38;5;214m'
C_FAIL=$'\033[38;5;196m'
C_DIM=$'\033[38;5;244m'
C_HEAD=$'\033[1;38;5;81m'
C_BOLD=$'\033[1m'
C_R=$'\033[0m'

ICON_PASS="${C_PASS}✓${C_R}"
ICON_WARN="${C_WARN}⚠${C_R}"
ICON_FAIL="${C_FAIL}✗${C_R}"
ICON_SKIP="${C_DIM}–${C_R}"
ICON_RUN="${C_HEAD}→${C_R}"

dry_run=0
verbose=0
only=""
skip_list=""
total_updated=0
total_skipped=0
total_failed=0
step_timings=()

show_usage() {
  cat << 'EOF'
Usage: ,update [options]

Unified update orchestrator for the dotfiles ecosystem.
Pulls dotfiles, updates all package managers, and reports what changed.

Categories: dotfiles, brew, casks, gh, mise, cargo, pnpm, gems, go, uv, manual

Options:
  -n, --dry-run       Show what would be updated without doing it
  -o, --only <cat>    Update only the specified category (comma-separated)
  -s, --skip <cat>    Skip the specified category (comma-separated)
  -v, --verbose       Show extra detail on each step
  -h, --help          Show this help message

Examples:
  ,update                     # Update everything
  ,update --dry-run           # Preview what would happen
  ,update --only brew,pnpm    # Update Homebrew formulae, Brewfile installs, and pnpm
  ,update --skip cargo,gems   # Update everything except cargo and gems
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    -n | --dry-run) dry_run=1 ;;
    -v | --verbose) verbose=1 ;;
    -o | --only)
      if [ $# -lt 2 ]; then
        echo "Missing argument for $1" >&2
        show_usage >&2
        exit 1
      fi
      shift
      only="$1"
      ;;
    -s | --skip)
      if [ $# -lt 2 ]; then
        echo "Missing argument for $1" >&2
        show_usage >&2
        exit 1
      fi
      shift
      skip_list="$1"
      ;;
    -h | --help)
      show_usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      show_usage
      exit 1
      ;;
  esac
  shift
done

has_cmd() { command -v "$1" > /dev/null 2>&1; }

should_run() {
  local category="$1"
  if [ -n "$only" ]; then
    echo ",$only," | grep -q ",$category," && return 0
    return 1
  fi
  if [ -n "$skip_list" ]; then
    echo ",$skip_list," | grep -q ",$category," && return 1
  fi
  return 0
}

section() {
  printf '\n%s── %s%s\n' "$C_HEAD" "$1" "$C_R"
}

step_pass() {
  total_updated=$((total_updated + 1))
  printf '  %s  %s' "$ICON_PASS" "$1"
  [ -n "${2:-}" ] && printf '  %s%s%s' "$C_DIM" "$2" "$C_R"
  printf '\n'
}

step_skip() {
  total_skipped=$((total_skipped + 1))
  printf '  %s  %s' "$ICON_SKIP" "$1"
  [ -n "${2:-}" ] && printf '  %s%s%s' "$C_DIM" "$2" "$C_R"
  printf '\n'
}

step_fail() {
  total_failed=$((total_failed + 1))
  printf '  %s  %s' "$ICON_FAIL" "$1"
  [ -n "${2:-}" ] && printf '  %s%s%s' "$C_DIM" "$2" "$C_R"
  printf '\n'
}

step_info() {
  printf '  %s  %s\n' "$ICON_RUN" "$1"
}

# Relay child output to the terminal with the step prefix at every line start.
# A pipe through sed held partial lines until a newline arrived, so an interactive
# prompt such as chezmoi's "... has changed since chezmoi last wrote it [overwrite,skip,quit]"
# stayed invisible while the child blocked on the tty. read -t hands back partial
# input on timeout, so a prompt shows within RELAY_POLL_SECONDS and can be answered:
# the child keeps the terminal as stdin. NUL bytes are dropped (bash cannot hold them).
RELAY_POLL_SECONDS=0.2

_relay_output() {
  local prefix="    ${C_DIM}│${C_R} "
  local chunk line rc at_bol=1
  while :; do
    chunk=""
    IFS= read -r -d '' -n 4096 -t "$RELAY_POLL_SECONDS" chunk
    rc=$?
    while [ -n "$chunk" ]; do
      line=${chunk%%$'\n'*}
      [ "$at_bol" -eq 1 ] && printf '%s' "$prefix"
      if [ "$line" = "$chunk" ]; then
        printf '%s' "$line"
        at_bol=0
        chunk=""
      else
        printf '%s\n' "$line"
        at_bol=1
        chunk=${chunk#*$'\n'}
      fi
    done
    # 0: delimiter (NUL) read; >128: timeout with partial input already emitted; 1: EOF.
    [ "$rc" -eq 1 ] && break
  done
  [ "$at_bol" -eq 0 ] && printf '\n'
  return 0
}

run_timed() {
  local label="$1"
  shift
  local start_ts end_ts elapsed

  start_ts=$(date +%s)
  if [ "$dry_run" -eq 1 ]; then
    step_info "${C_DIM}[dry-run]${C_R} would run: $*"
    step_timings+=("$label: skipped (dry-run)")
    total_skipped=$((total_skipped + 1))
    return 0
  fi

  step_info "$label"

  local rc=0
  set +e
  "$@" 2>&1 | _relay_output
  rc=${PIPESTATUS[0]}
  set -e

  end_ts=$(date +%s)
  elapsed=$((end_ts - start_ts))
  step_timings+=("$label: ${elapsed}s")

  if [ "$rc" -eq 0 ]; then
    step_pass "$label" "${elapsed}s"
  else
    step_fail "$label" "exit $rc (${elapsed}s)"
  fi
  return "$rc"
}

_tmpdir=""

_cleanup() {
  [ -n "$_tmpdir" ] && rm -rf "$_tmpdir"
  _tmpdir=""
  return 0
}
trap _cleanup EXIT

_short_label() {
  printf '%s' "${1#update_}"
}

_active_list() {
  local active="$1"
  shift
  local -a found=()
  local item
  for item in "$@"; do
    [[ "$active" == *" $item "* ]] && found+=("$item")
  done
  local n=${#found[@]}
  [ "$n" -eq 0 ] && return 1
  if [ "$n" -eq 1 ]; then
    printf '%s' "${found[0]}"
    return 0
  fi
  local joined="${found[0]}" i
  for ((i = 1; i < n - 1; i++)); do
    joined+=", ${found[i]}"
  done
  printf '%s and %s' "$joined" "${found[n - 1]}"
}

run_parallel() {
  local -a funcs=("$@")

  local -a active_funcs=()
  local -a active_labels=()
  for fn in "${funcs[@]}"; do
    local cat
    cat=$(_short_label "$fn")
    if should_run "$cat"; then
      active_funcs+=("$fn")
      active_labels+=("$cat")
    fi
  done

  [ ${#active_funcs[@]} -eq 0 ] && return 0

  if [ ${#active_funcs[@]} -eq 1 ] || ! has_cmd dekit || [ "$dry_run" -eq 1 ]; then
    for fn in "${active_funcs[@]}"; do
      "$fn"
    done
    return 0
  fi

  _tmpdir=$(mktemp -d)
  local self
  self=$(realpath "$0")

  local helper="${self%/*}/native_runner.py"
  # Source-tree execution uses chezmoi's readonly_ filename.
  [ -f "$helper" ] || helper="${self%/*}/readonly_native_runner.py"
  local results="$_tmpdir/results"
  local helper_pid rc=0 updated skipped failed
  local -a runner_args=(--script "$self" --results "$results")
  [ "$verbose" -eq 1 ] && runner_args+=(--verbose)

  step_info "running ${#active_funcs[@]} steps in parallel (dekit TUI — q or Q closes updates)"
  local active_str=" ${active_labels[*]} " waiting="" verb=""
  if [[ "$active_str" == *" brew "* ]] && waiting=$(_active_list "$active_str" gh mise uv); then
    if [[ "$waiting" == *" and "* ]]; then verb=start; else verb=starts; fi
    step_info "$waiting $verb after brew"
  fi
  if [[ "$active_str" == *" mise "* ]]; then
    if waiting=$(_active_list "$active_str" cargo pnpm gems go); then
      if [[ "$waiting" == *" and "* ]]; then verb=start; else verb=starts; fi
      step_info "the mise pane waits for its ,mise-bump menu; $waiting $verb after it"
    else
      step_info "the mise pane waits for its ,mise-bump menu"
    fi
  fi
  python3 "$helper" "${runner_args[@]}" "${active_labels[@]}" <&0 &
  helper_pid=$!
  trap '_parallel_signal INT 130' INT
  trap '_parallel_signal TERM 143' TERM
  wait "$helper_pid" || rc=$?
  trap - INT TERM

  if [ -f "$results" ] && read -r updated skipped failed < "$results" \
    && [[ "$updated" =~ ^[0-9]+$ ]] && [[ "$skipped" =~ ^[0-9]+$ ]] && [[ "$failed" =~ ^[0-9]+$ ]]; then
    total_updated=$((total_updated + updated))
    total_skipped=$((total_skipped + skipped))
    total_failed=$((total_failed + failed))
  else
    total_failed=$((total_failed + ${#active_labels[@]}))
    [ "$rc" -ne 0 ] || rc=1
  fi
  if [ "$rc" -ge 128 ]; then
    exit "$rc"
  elif [ "$rc" -ne 0 ]; then
    step_fail "native dekit lifecycle failed" "exit $rc; manual updates skipped"
  fi

  rm -rf "$_tmpdir"
  _tmpdir=""
  return "$rc"
}

_parallel_signal() {
  trap '' INT TERM
  kill -s "$1" "$helper_pid" 2> /dev/null || true
  wait "$helper_pid" || true
  exit "$2"
}

update_dotfiles() {
  should_run "dotfiles" || return 0
  section "Dotfiles (chezmoi)"

  if ! has_cmd chezmoi; then
    step_fail "chezmoi not installed"
    return 1
  fi

  local diff_before
  diff_before=$(chezmoi diff --no-pager 2> /dev/null | wc -l | tr -d ' ')

  if [ "$dry_run" -eq 1 ]; then
    step_info "${C_DIM}[dry-run]${C_R} would run: chezmoi update"
    if [ "$diff_before" -gt 0 ]; then
      step_info "$diff_before lines of pending local changes"
    fi
    total_skipped=$((total_skipped + 1))
    return 0
  fi

  run_timed "pull & apply dotfiles" chezmoi update || true

  local diff_after
  diff_after=$(chezmoi diff --no-pager 2> /dev/null | wc -l | tr -d ' ')
  if [ "$diff_after" -gt 0 ]; then
    step_info "$diff_after lines still pending after update"
  fi
}

update_brew() {
  should_run "brew" || return 0
  section "Homebrew"

  if ! has_cmd brew; then
    step_fail "Homebrew not installed"
    return 1
  fi

  local outdated_before
  outdated_before=$(brew outdated --formula --quiet 2> /dev/null | wc -l | tr -d ' ')
  [ "$verbose" -eq 1 ] && step_info "$outdated_before formulae outdated before update"

  run_timed "brew upgrade --formula" brew upgrade --formula || true
  run_timed "brew bundle (Brewfile)" brew bundle --global --no-upgrade || true

  local outdated_after
  outdated_after=$(brew outdated --formula --quiet 2> /dev/null | wc -l | tr -d ' ')
  if [ "$outdated_after" -gt 0 ]; then
    step_info "$outdated_after formulae still outdated"
  fi
}

# HOMEBREW_NO_AUTO_UPDATE keeps brew on cached data. The parent fetches once before the brew
# and casks lanes run in parallel (brew update holds a single lock), and cleans up once after
# them: brew cleanup deletes cask staging without a lock, so it must not overlap a cask upgrade.
# Lanes started by the dekit runner skip both (UPDATE_BREW_FETCHED).
update_brew_fetch() {
  should_run "brew" || should_run "casks" || return 0
  [ -z "${UPDATE_BREW_FETCHED:-}" ] || return 0
  has_cmd brew || return 0
  section "Homebrew fetch"
  run_timed "brew update (fetch)" brew update || true
}

update_brew_cleanup() {
  should_run "brew" || should_run "casks" || return 0
  [ -z "${UPDATE_BREW_FETCHED:-}" ] || return 0
  has_cmd brew || return 0
  section "Homebrew cleanup"
  run_timed "brew cleanup" brew cleanup --prune=30 -s || true
}

update_casks() {
  should_run "casks" || return 0
  section "Homebrew casks"

  if ! has_cmd brew; then
    step_skip "Homebrew not installed"
    return 0
  fi

  run_timed "brew upgrade --cask" brew upgrade --cask || true

  local outdated_after
  outdated_after=$(brew outdated --cask --quiet 2> /dev/null | wc -l | tr -d ' ')
  if [ "$outdated_after" -gt 0 ]; then
    step_info "$outdated_after casks still outdated"
  fi
}

update_gh() {
  should_run "gh" || return 0
  section "GitHub CLI extensions"

  if ! has_cmd gh; then
    step_skip "gh not installed"
    return 0
  fi

  run_timed "gh extension upgrade --all" gh extension upgrade --all || true
}

update_mise() {
  should_run "mise" || return 0
  section "mise (language runtimes)"

  if ! has_cmd mise; then
    step_skip "mise not installed"
    return 0
  fi

  local clean_path
  clean_path="${PATH}"

  run_timed "mise install --yes" env PATH="$HOME/.local/share/mise/shims${clean_path:+:${clean_path}}" mise install --yes || true
  run_timed "mise reshim" env PATH="$HOME/.local/share/mise/shims${clean_path:+:${clean_path}}" mise reshim || true

  # ,mise-bump owns the terminal: its menu and prompts cannot run through run_timed's output relay.
  if [ "$dry_run" -eq 1 ]; then
    step_info "${C_DIM}[dry-run]${C_R} would run: ,mise-bump"
    total_skipped=$((total_skipped + 1))
  elif ! has_cmd ,mise-bump; then
    step_skip ",mise-bump not installed"
  elif [ ! -t 0 ] || [ ! -t 1 ]; then
    step_skip ",mise-bump" "needs a terminal for its upgrade menu"
  else
    step_info ",mise-bump (pick runtime upgrades)"
    if ,mise-bump; then
      step_pass ",mise-bump"
    else
      step_fail ",mise-bump" "exit $?"
    fi
  fi
}

update_cargo() {
  should_run "cargo" || return 0
  section "Cargo crates"

  if ! has_cmd cargo; then
    step_skip "cargo not installed"
    return 0
  fi

  if has_cmd cargo-install-update; then
    run_timed "cargo install-update --all" cargo install-update --all || true
  else
    step_skip "cargo-update not installed" "install via: cargo install cargo-update"
  fi
}

update_pnpm() {
  should_run "pnpm" || return 0
  section "pnpm global packages"

  if ! has_cmd ,install-pnpm-pkgs; then
    step_skip ",install-pnpm-pkgs not installed"
    return 0
  fi

  run_timed ",install-pnpm-pkgs" ,install-pnpm-pkgs || true
}

update_gems() {
  should_run "gems" || return 0
  section "Ruby gems"

  if ! has_cmd gem; then
    step_skip "gem not installed"
    return 0
  fi

  run_timed "gem update" gem update --no-document || true
}

update_go() {
  should_run "go" || return 0
  section "Go packages"

  if ! has_cmd go; then
    step_skip "go not installed"
    return 0
  fi

  if has_cmd go-global-update; then
    run_timed "go-global-update" go-global-update || true
  else
    step_skip "go-global-update not installed"
  fi
}

update_uv() {
  should_run "uv" || return 0
  section "uv tools (Python)"

  if ! has_cmd uv; then
    step_skip "uv not installed"
    return 0
  fi

  run_timed "uv tool upgrade --all" uv tool upgrade --all || true
}

update_manual() {
  should_run "manual" || return 0
  section "Manual packages (GitHub releases)"

  local script="$HOME/.local/share/chezmoi/home/.chezmoiscripts/run_onchange_after_05-install-custom-packages.sh.tmpl"
  if [ ! -f "$script" ]; then
    step_skip "manual packages script not found"
    return 0
  fi

  if ! has_cmd chezmoi; then
    step_fail "chezmoi required for manual packages"
    return 1
  fi

  local rendered
  rendered=$(mktemp)

  if chezmoi execute-template < "$script" > "$rendered" 2> /dev/null; then
    chmod +x "$rendered"
    run_timed "install/update manual packages" bash "$rendered" || true
  else
    step_fail "failed to render manual packages script"
  fi
  rm -f "$rendered"
}

printf '%s,update%s — dotfiles ecosystem update' "$C_HEAD" "$C_R"
if [ "$dry_run" -eq 1 ]; then
  printf ' %s[dry-run]%s' "$C_WARN" "$C_R"
fi
printf '\n'

overall_start=$(date +%s)

# Phase 1: dotfiles must run first (pulls new package/runtime definitions)
update_dotfiles

update_brew_fetch

parallel_rc=0
run_parallel update_brew update_casks update_gh update_mise update_uv \
  update_cargo update_pnpm update_gems update_go || parallel_rc=$?

# Phase 3: manual packages run after Homebrew cleanup so non-Homebrew apps and
# release assets converge after managed cask cleanup. A failed runner may leave lanes alive,
# so neither runs then.
if [ "$parallel_rc" -eq 0 ]; then
  update_brew_cleanup
  update_manual
fi

# A parallel lane reports its step tally to the parent runner.
if [ -n "${UPDATE_TALLY_FILE:-}" ]; then
  printf '%s %s %s\n' "$total_updated" "$total_skipped" "$total_failed" > "$UPDATE_TALLY_FILE"
fi

overall_end=$(date +%s)
overall_elapsed=$((overall_end - overall_start))

printf '\n%s── Summary%s  %s(%ds total)%s\n' "$C_HEAD" "$C_R" "$C_DIM" "$overall_elapsed" "$C_R"
printf '  %s %s updated' "$ICON_PASS" "$total_updated"
if [ "$total_skipped" -gt 0 ]; then
  printf '   %s %s skipped' "$ICON_SKIP" "$total_skipped"
fi
if [ "$total_failed" -gt 0 ]; then
  printf '   %s %s failed' "$ICON_FAIL" "$total_failed"
fi
printf '\n'

if [ "$verbose" -eq 1 ] && [ "${#step_timings[@]}" -gt 0 ]; then
  printf '\n%s── Timings%s\n' "$C_HEAD" "$C_R"
  for timing in "${step_timings[@]}"; do
    printf '  %s%s%s\n' "$C_DIM" "$timing" "$C_R"
  done
fi

if [ "$total_failed" -gt 0 ]; then
  printf '\n  %sTip:%s Run %s,doctor%s to diagnose failures\n' "$C_WARN" "$C_R" "$C_BOLD" "$C_R"
  exit 1
fi
exit 0
