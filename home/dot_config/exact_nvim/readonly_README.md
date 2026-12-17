# Neovim Configuration

Personal Neovim 0.13+ setup managed with `chezmoi`, using built-in `vim.pack` and [`dash-paq.nvim`](https://github.com/kapral18/dash-paq.nvim).

## Usage

1. Run `chezmoi apply` (deploys `~/.config/mise/config.toml` from `home/dot_config/mise/config.toml.tmpl` and runs `mise install --yes` when `mise` is installed).
2. If `mise` was installed later, run `mise install neovim`.
3. Launch `nvim`. Plugin keys: `<leader>ll` (dashboard), `<leader>lL` (status), `<leader>lt` (load trace). Save sessions with `:AutoSession save` (`<localleader>ss`).
4. Customize under `exact_lua/exact_core/readonly_options.lua`, `exact_lua/exact_core/readonly_keymaps.lua`, and `exact_lua/exact_plugins/`.
