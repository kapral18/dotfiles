local select_keymaps = {
  ["aa"] = "@parameter.outer",
  ["ia"] = "@parameter.inner",
  ["af"] = "@function.outer",
  ["if"] = "@function.inner",
  ["ac"] = "@class.outer",
  ["ic"] = "@class.inner",
  ["a/"] = "@comment.outer",
  ["i/"] = "@comment.inner",
  ["a?"] = "@conditional.outer",
  ["i?"] = "@conditional.inner",
  ["a:"] = "@loop.outer",
  ["i:"] = "@loop.inner",
  ["aj"] = "@jsx_attr",
  ["ij"] = "@jsx_attr",
}

local default_fm, default_fm_info

local function capture_default_foldmethod()
  default_fm = vim.api.nvim_get_option_value("foldmethod", { scope = "global" })
  default_fm_info = vim.api.nvim_get_option_info2("foldmethod", { scope = "global" })
end

local function apply_ts_folds_to_win(win, foldexpr)
  if not vim.api.nvim_win_is_valid(win) or vim.wo[win].diff then
    return
  end
  local fm = vim.api.nvim_get_option_value("foldmethod", { win = win, scope = "local" })
  local info = vim.api.nvim_get_option_info2("foldmethod", { win = win, scope = "local" })
  local is_default_fm = (fm == "manual" and not info.was_set)
    or (
      fm == "indent"
      and fm == default_fm
      and info.was_set == default_fm_info.was_set
      and info.last_set_sid == default_fm_info.last_set_sid
      and info.last_set_linenr == default_fm_info.last_set_linenr
    )
  if is_default_fm then
    vim.api.nvim_set_option_value("foldmethod", "expr", { win = win, scope = "local" })
    fm = "expr"
  end
  if fm == "expr" then
    local fe = vim.api.nvim_get_option_value("foldexpr", { win = win, scope = "local" })
    if fe == "" or fe == "0" then
      vim.api.nvim_set_option_value("foldexpr", foldexpr, { win = win, scope = "local" })
    end
  end
end

return {
  {
    "nvim-treesitter/nvim-treesitter",
    branch = "main",
    version = false,
    init = capture_default_foldmethod,
    build = function()
      local TS = require("nvim-treesitter")
      if not TS.get_installed then
        vim.notify("Please restart Neovim and run `:TSUpdate`", vim.log.levels.ERROR)
        return
      end
      local ts_util = require("util.treesitter")
      ts_util.build(function()
        TS.update(nil, { summary = true })
      end)
    end,
    event = { "BufReadPost", "BufNewFile" },
    cmd = {
      "TSUpdate",
      "TSInstall",
      "TSUninstall",
      "TSInstallFromGrammar",
    },
    opts = function(_, opts)
      opts.indent = { enable = true }
      opts.highlight = { enable = true }
      opts.folds = { enable = true }
      opts.ensure_installed = vim.list_extend(opts.ensure_installed or {}, {
        "bash",
        "c",
        "dockerfile",
        "graphql",
        "printf",
        "query",
        "regex",
        "ruby",
        "vim",
        "vimdoc",
      })
      return opts
    end,
    config = function(_, opts)
      local TS = require("nvim-treesitter")
      local ts_util = require("util.treesitter")

      ts_util.prefer_bundled_parser("markdown")

      if not TS.get_installed then
        vim.notify("Please update nvim-treesitter", vim.log.levels.ERROR)
        return
      end

      if type(opts.ensure_installed) ~= "table" then
        vim.notify("ensure_installed must be a table", vim.log.levels.ERROR)
        return
      end

      TS.setup(opts)
      ts_util.get_installed(true)

      local install = vim.tbl_filter(function(lang)
        return not ts_util.have(lang)
      end, opts.ensure_installed or {})

      if #install > 0 then
        ts_util.build(function()
          TS.install(install, { summary = true }):await(function()
            ts_util.get_installed(true)
          end)
        end)
      end

      local function enabled(ft, feat, query)
        local lang = vim.treesitter.language.get_lang(ft)
        local f = opts[feat] or {}
        return f.enable ~= false
          and not (type(f.disable) == "table" and vim.tbl_contains(f.disable, lang))
          and ts_util.have(ft, query)
      end

      local ts_group = vim.api.nvim_create_augroup("treesitter_features", { clear = true })
      if default_fm == nil then
        capture_default_foldmethod()
      end

      vim.api.nvim_create_autocmd("FileType", {
        group = ts_group,
        callback = function(ev)
          local ft = ev.match
          if not ts_util.have(ft) then
            return
          end

          if enabled(ft, "highlight", "highlights") then
            pcall(vim.treesitter.start, ev.buf)
          end

          if enabled(ft, "indent", "indents") then
            if vim.api.nvim_get_option_value("indentexpr", { buf = ev.buf }) == "" then
              vim.api.nvim_set_option_value("indentexpr", ts_util.indentexpr, { buf = ev.buf })
            end
          end

          if enabled(ft, "folds", "folds") then
            for _, win in ipairs(vim.fn.win_findbuf(ev.buf)) do
              apply_ts_folds_to_win(win, ts_util.foldexpr)
            end
          end
        end,
      })

      vim.api.nvim_create_autocmd("BufWinEnter", {
        group = ts_group,
        callback = function(ev)
          local win = (ev.win and ev.win ~= 0) and ev.win or vim.api.nvim_get_current_win()
          if not vim.api.nvim_win_is_valid(win) or vim.api.nvim_win_get_buf(win) ~= ev.buf then
            return
          end
          local ft = vim.bo[ev.buf].filetype
          if ft ~= "" and enabled(ft, "folds", "folds") then
            apply_ts_folds_to_win(win, ts_util.foldexpr)
          end
        end,
      })
    end,
  },
  {
    "nvim-treesitter/nvim-treesitter-textobjects",
    branch = "main",
    opts = {
      select = {
        enable = true,
        lookahead = true,
        include_surrounding_whitespace = true,
        keymaps = select_keymaps,
      },
      move = {
        enable = true,
        keys = {
          goto_next_start = { ["]r"] = "@return.outer" },
          goto_next_end = { ["]R"] = "@return.outer" },
          goto_previous_start = { ["[r"] = "@return.outer" },
          goto_previous_end = { ["[R"] = "@return.outer" },
        },
      },
    },
    keys = function(_, keys)
      local select = {}
      for lhs, query in pairs(select_keymaps) do
        local desc = "Select " .. query:gsub("@", ""):gsub("%.", " "):gsub("^%l", string.upper)
        table.insert(select, {
          lhs,
          function()
            require("nvim-treesitter-textobjects.select").select_textobject(query, "textobjects")
          end,
          mode = { "x", "o" },
          desc = desc,
        })
      end
      vim.list_extend(keys, select)
      return keys
    end,
  },
  {
    { "wellle/visual-split.vim", version = false },
  },
  {
    "aaronik/treewalker.nvim",
    version = false,

    opts = {
      highlight = true,

      highlight_duration = 250,

      highlight_group = "CursorLine",
    },

    keys = {
      { "<A-S-k>", "<cmd>Treewalker Up<cr>", mode = { "n", "x" } },
      { "<A-S-j>", "<cmd>Treewalker Down<cr>", mode = { "n", "x" } },
      { "<A-S-l>", "<cmd>Treewalker Right<cr>", mode = { "n", "x" } },
      { "<A-S-h>", "<cmd>Treewalker Left<cr>", mode = { "n", "x" } },

      { "<C-S-j>", "<cmd>Treewalker SwapDown<cr>" },
      { "<C-S-k>", "<cmd>Treewalker SwapUp<cr>" },
      { "<C-S-l>", "<cmd>Treewalker SwapRight<CR>" },
      { "<C-S-h>", "<cmd>Treewalker SwapLeft<CR>" },
    },
  },
  {
    "nmac427/guess-indent.nvim",
    version = false,
    event = "BufReadPre",
    opts = {},
  },
  {
    "junegunn/vim-easy-align",
    version = false,
    keys = {
      { "<leader>la", "<Plug>(EasyAlign)", mode = { "n", "x" }, desc = "Easy align" },
      { "<leader>lA", "<Plug>(LiveEasyAlign)", mode = { "n", "x" }, desc = "Live Easy align" },
    },
  },
  {
    "ckolkey/ts-node-action",
    version = false,
    dependencies = { "nvim-treesitter" },
    opts = {},
    keys = {
      { "<leader>j", "<cmd>NodeAction<cr>", mode = "n", desc = "Node action" },
    },
  },
  {
    "windwp/nvim-ts-autotag",
    version = false,
    event = { "BufReadPost", "BufNewFile" },
    config = function()
      require("nvim-ts-autotag").setup({
        opts = {
          enable_close_on_slash = true,
        },
      })
    end,
  },
}
