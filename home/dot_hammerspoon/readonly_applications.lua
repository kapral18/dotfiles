local M = {}
local MAX_DEPTH = 3
local applications = {}
local loaded = false
local cache

local fold = require("search_text")

local function app_roots()
  return {
    "/Applications",
    "/System/Applications",
    os.getenv("HOME") .. "/Applications",
    "/System/Library/CoreServices/Applications",
    "/System/Library/CoreServices/Finder.app",
  }
end

local function resolve_target(path)
  local absolute = hs.fs.pathToAbsolute(path)
  if not absolute or hs.fs.attributes(absolute, "mode") ~= "directory" then
    return false
  end
  return absolute
end

local function cache_valid(roots)
  if not cache or #cache.roots ~= #roots then
    return false
  end
  for index, entry in ipairs(cache.roots) do
    if entry.path ~= roots[index] or resolve_target(entry.path) ~= entry.target then
      return false
    end
  end
  for _, entry in ipairs(cache.symlinks) do
    if resolve_target(entry.path) ~= entry.target then
      return false
    end
  end
  for _, entry in ipairs(cache.dirs) do
    local stamp = hs.fs.attributes(entry.path, "change")
    if type(stamp) ~= "number" or stamp ~= entry.stamp then
      return false
    end
  end
  return true
end

function M.refresh()
  local roots = app_roots()
  if cache_valid(roots) then
    return
  end
  local scanned_at = os.time()
  local found, names = {}, {}
  local seen_apps, seen_dirs, seen_symlinks = {}, {}, {}
  local watched_roots, watched_dirs, watched_symlinks = {}, {}, {}
  local cacheable = true

  local function scan(path, depth, is_root)
    local absolute
    if is_root then
      absolute = resolve_target(path)
      watched_roots[#watched_roots + 1] = { path = path, target = absolute }
      if not absolute then
        return
      end
    else
      local mode = hs.fs.symlinkAttributes(path, "mode")
      if mode == "directory" then
        absolute = path
      elseif mode == "link" then
        absolute = resolve_target(path)
        if not seen_symlinks[path] then
          seen_symlinks[path] = true
          watched_symlinks[#watched_symlinks + 1] = { path = path, target = absolute }
        end
        if not absolute then
          return
        end
      else
        return
      end
    end
    if absolute:lower():sub(-4) == ".app" then
      if not seen_apps[absolute] then
        seen_apps[absolute] = true
        local name = absolute:match("([^/]+)$"):sub(1, -5)
        names[#names + 1] = name
        found[#found + 1] = {
          text = name,
          subText = absolute,
          app = absolute,
        }
      end
      return
    end
    if depth >= MAX_DEPTH then
      return
    end
    local previous_depth = seen_dirs[absolute]
    if previous_depth and previous_depth <= depth then
      return
    end
    if not previous_depth then
      local stamp = hs.fs.attributes(absolute, "change")
      if type(stamp) ~= "number" or stamp >= scanned_at then
        cacheable = false
      else
        watched_dirs[#watched_dirs + 1] = { path = absolute, stamp = stamp }
      end
    end
    seen_dirs[absolute] = depth
    -- Unreadable or concurrently removed folders must not break the launcher.
    local ok = pcall(function()
      for name in hs.fs.dir(absolute) do
        if name:sub(1, 1) ~= "." then
          scan(absolute .. "/" .. name, depth + 1, false)
        end
      end
    end)
    if not ok then
      cacheable = false
    end
  end

  for _, root in ipairs(roots) do
    scan(root, 0, true)
  end
  local folded = #names > 0 and fold(names) or {}
  for index, app in ipairs(found) do
    app.searchName = folded[index]
  end
  applications = found
  loaded = true
  cache = cacheable
      and {
        scanned_at = scanned_at,
        roots = watched_roots,
        dirs = watched_dirs,
        symlinks = watched_symlinks,
      }
    or nil
end

function M.search(term)
  if not loaded then
    M.refresh()
  end
  local query = fold(term)
  local choices = {}
  for _, app in ipairs(applications) do
    local name = app.searchName
    local matches = true
    for word in query:gmatch("%S+") do
      if not name:find(word, 1, true) then
        matches = false
        break
      end
    end
    if matches then
      choices[#choices + 1] = app
    end
  end
  local function rank(name)
    -- Names and query already use the same Unicode case/diacritic folding.
    return name == query and 1 or name:sub(1, #query) == query and 2 or 3
  end
  table.sort(choices, function(left, right)
    local a, b = rank(left.searchName), rank(right.searchName)
    if a ~= b then
      return a < b
    end
    if left.text ~= right.text then
      return left.text < right.text
    end
    return left.app < right.app
  end)
  return choices
end

return M
