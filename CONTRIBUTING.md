# Contributing

## Edit the source

Chezmoi deploys [`home/`](home/) into `$HOME`; edit sources, not deployed copies, then apply (`chezmoi apply --no-tty <target>`).

- **Packages:** prefer Homebrew, then Cargo, Go, Gems, pnpm, uv, then custom release installers. Honor `@install-priority-exception` unless asked to change it, and verify upstream identity before picking a manager. Homebrew partials live in `home/.chezmoitemplates/brews/`; other registries are `home/readonly_dot_default-*`.
- **Shell hooks:** keep shell as glue; put parsing and non-trivial logic in standard-library helpers under `scripts/`.
- **Commands:** add `home/exact_bin/executable_,<name>` (for large commands, keep internals in `home/exact_lib/exact_,<name>/`) and keep matching Fish (`home/dot_config/fish/completions/readonly_,<name>.fish`) and existing zsh (`home/dot_zsh/completions/`) completions in sync. Deployed commands must not depend on repo-only `scripts/` helpers at runtime.

## Validate

```sh
make fmt
make check
```

`make check` checks formatting, lints imports, and runs affected gates and isolated tests against `HEAD` (including untracked files; selection rules live in [`scripts/check.py`](scripts/check.py)). Use disposable temp `HOME`/XDG paths and fakes; default checks must never deploy dotfiles, install packages, hit live services, or mutate user files. Direct test runs outside `scripts/test_runner.py` need their own isolation.

Optional pre-commit hook: `git config core.hooksPath .githooks` (formats staged files and runs `bin/check --staged`; refuses partially staged files).
