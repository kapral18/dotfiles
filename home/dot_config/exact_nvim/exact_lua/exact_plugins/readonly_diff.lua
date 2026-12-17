local augrp = vim.api.nvim_create_augroup
local aucmd = vim.api.nvim_create_autocmd

augrp("k18", {})

return {
  {

    "AndrewRadev/linediff.vim",
    version = false,
    config = function()
      aucmd({ "WinEnter", "BufEnter" }, {
        group = "k18",
        pattern = "*",
        callback = function()
          if vim.wo.diff then
            vim.keymap.set("n", "q", ":LinediffReset<CR>", { buf = 0, desc = "Reset linediff" })
          end
        end,
      })
    end,
  },
}
