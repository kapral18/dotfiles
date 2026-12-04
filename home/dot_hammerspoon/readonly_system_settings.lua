local M = {}

local fold = require("search_text")

local EXTENSIONS_DIR = "/System/Library/ExtensionKit/Extensions"
local UI_EXTENSION_POINT = "com.apple.Settings.extension.ui"
local SCHEME = "x-apple.systempreferences:"
local ROOT_LABEL = "System Settings"
local SEPARATOR = " → "

local PANE_OVERRIDES = {
  ["com.apple.Battery-Settings.extension"] = { name = "Battery", keywords = "energy saver power" },
  ["com.apple.ControlCenter-Settings.extension"] = { keywords = "control center" },
  ["com.apple.HeadphoneSettings"] = { name = "Headphones" },
  ["com.apple.wifi-settings-extension"] = { keywords = "wifi" },
}

-- Static sub-page titles for legacy .searchTerms description entries (avoids parsing multi-MB Localizable.loctables at load).
local ANCHOR_TITLES = {
  ["com.apple.AirDrop-Handoff-Settings.extension"] = {
    AirDrop_Handoff = { ["Allow Handoff"] = "Handoff" },
  },
  ["com.apple.Date-Time-Settings.extension"] = {
    ["24HourTime"] = "24-Hour Time",
    TimeZonePref = "Time Zone",
  },
  ["com.apple.Keyboard-Settings.extension"] = {
    CustomizeModifierKeys = "Modifier Keys",
    Shortcuts = "Keyboard Shortcuts",
    TouchBarSettings = { ["Customize Touch Bar or Control Strip"] = "Touch Bar Settings" },
  },
  ["com.apple.Network-Settings.extension"] = {
    Bluetooth = { ["Connect or disconnect Bluetooth"] = "Bluetooth" },
    Bond = { ["Manage Link Aggregates"] = "Link Aggregate" },
    Firewall = { ["Turn firewall on or off"] = "Firewall" },
    Modem = { ["Connect or disconnect modem"] = "Modem" },
    Thunderbolt = { ["Configure Thunderbolt networking"] = "Thunderbolt" },
    VPN = { ["Connect or disconnect VPN"] = "VPN" },
    VirtualInterfaces = "Virtual Interfaces",
    WWAN = { ["Connect or disconnect WWAN"] = "WWAN" },
  },
  ["com.apple.Screen-Time-Settings.extension"] = {
    ["path=always-allowed"] = "Always Allowed",
    ["path=app-limits"] = "App Limits",
    ["path=app-usage"] = "App Usage",
    ["path=communication-limits"] = "Communication Limits",
    ["path=content-and-privacy"] = { ["Choose Screen Time content and privacy settings"] = "Content & Privacy" },
    ["path=downtime"] = "Downtime",
    ["path=notifications"] = "Notifications",
    ["path=pickups"] = "Pickups",
    ["path=requests"] = "Requests",
    ["path=screen-distance"] = "Screen Distance",
  },
  ["com.apple.Spotlight-Settings.extension"] = {
    privacy = "Search Privacy",
  },
  ["com.apple.Transfer-Reset-Settings.extension"] = {
    primary = {
      ["Transfer information from another Mac or PC"] = "Migration Assistant",
      ["Erase all contents and settings"] = "Erase All Content and Settings",
    },
  },
  ["com.apple.settings.PrivacySecurity.extension"] = {
    Privacy_Accessibility = "Accessibility",
    Privacy_AllFiles = "Full Disk Access",
    Privacy_Analytics = "Analytics & Improvements",
    Privacy_AppBundles = "App Management",
    Privacy_AudioCapture = "System Audio Recording Only",
    Privacy_Automation = "Automation",
    Privacy_Bluetooth = "Bluetooth",
    Privacy_Calendars = "Calendars",
    Privacy_Camera = "Camera",
    Privacy_Contacts = "Contacts",
    Privacy_DevTools = { ["Allow applications to use developer tools"] = "Developer Tools" },
    Privacy_FilesAndFolders = "Files & Folders",
    Privacy_Focus = "Focus",
    Privacy_HomeKit = "Home",
    Privacy_ListenEvent = "Input Monitoring",
    Privacy_LocationServices = "Location Services",
    Privacy_Media = "Media & Apple Music",
    Privacy_Microphone = "Microphone",
    Privacy_Motion = "Motion & Fitness",
    Privacy_NudityDetection = "Sensitive Content Warning",
    Privacy_PasskeyAccess = "Passkeys Access for Web Browsers",
    Privacy_Photos = "Photos",
    Privacy_Reminders = "Reminders",
    Privacy_RemoteDesktop = "Remote Desktop",
    Privacy_ScreenCapture = "Screen & System Audio Recording",
    Privacy_SpeechRecognition = "Speech Recognition",
    Privacy_SystemServices = "System Services",
  },
}

-- Anchors embedded in sibling extension binaries (*Intents*.appex, InternationalSettingsExtension.appex)
-- for panes that omit en.lproj/*.searchTerms.
local EXTRA_ANCHORS = {
  ["com.apple.ControlCenter-Settings.extension"] = {
    { "Clock", "Clock Options", "time date menu bar" },
  },
  ["com.apple.Desktop-Settings.extension"] = {
    { "Desktop", "Desktop" },
    { "Dock", "Dock" },
    { "MissionControl", "Mission Control", "spaces expose" },
    { "Widgets", "Widgets" },
    { "Windows", "Windows", "tiling stage manager" },
  },
  ["com.apple.Localization-Settings.extension"] = {
    { "PREFERRED_LANGUAGE_GROUP", "Preferred Languages" },
    { "ADD_PREFERRED_LANGUAGE", "Add Preferred Language" },
    { "LOCALE", "Region", "country locale" },
    { "CALENDAR", "Calendar" },
    { "TEMPERATURE_UNIT", "Temperature", "celsius fahrenheit" },
    { "MEASUREMENT_SYSTEM", "Measurement System", "metric imperial" },
    { "FIRST_WEEKDAY", "First Day of Week" },
    { "DATE_FORMAT", "Date Format" },
    { "NUMBER_FORMAT", "Number Format" },
    { "LIVE_TEXT_GROUP", "Live Text" },
    { "translation", "Translation Languages" },
    { "translation-privacy", "On-Device Mode", "translation privacy" },
  },
  ["com.apple.Mouse-Settings.extension"] = {
    { "PointAndClick", "Point & Click", "tracking speed scrolling" },
    { "MoreGestures", "More Gestures" },
  },
  ["com.apple.Notifications-Settings.extension"] = {
    { "Summarization", "Summarize Notifications" },
  },
  ["com.apple.Trackpad-Settings.extension"] = {
    { "PointAndClick", "Point & Click", "tap click tracking" },
    { "ScrollAndZoom", "Scroll & Zoom", "natural scrolling" },
    { "MoreGestures", "More Gestures", "swipe mission control" },
  },
}

local entries = {}
local loaded = false

local function clean(text)
  return (text:gsub("\194\160", " "):gsub("\226\128\145", "-"))
end

local function nonempty(value)
  if type(value) ~= "string" then
    return nil
  end
  local trimmed = clean(value):match("^%s*(.-)%s*$")
  return trimmed ~= "" and trimmed or nil
end

local function append_words(base, extra)
  if extra == "" then
    return base
  end
  if base == "" then
    return extra
  end
  return base .. " " .. extra
end

local function encode_anchor(anchor)
  return (anchor:gsub("([^%w%-_%.~=/])", function(byte)
    return string.format("%%%02X", string.byte(byte))
  end))
end

local function read_plist(path)
  local ok, data = pcall(hs.plist.read, path)
  return ok and type(data) == "table" and data or nil
end

local function list_dir(path)
  local names = {}
  if hs.fs.attributes(path, "mode") ~= "directory" then
    return names
  end
  pcall(function()
    for name in hs.fs.dir(path) do
      if name:sub(1, 1) ~= "." then
        names[#names + 1] = name
      end
    end
  end)
  table.sort(names)
  return names
end

local function resolve_name(bundle_path, bundle_name, info, settings_attrs, override)
  if override and override.name then
    return override.name
  end
  local alt = nonempty(settings_attrs.alt_name)
  if alt then
    return alt
  end
  local loctable = read_plist(bundle_path .. "/Contents/Resources/InfoPlist.loctable")
  local en = loctable and type(loctable.en) == "table" and loctable.en or nil
  return (en and (nonempty(en.CFBundleDisplayName) or nonempty(en.NSPrefPaneIconLabel) or nonempty(en.CFBundleName)))
    or nonempty(info.CFBundleDisplayName)
    or nonempty(info.CFBundleName)
    or clean(bundle_name:sub(1, -7))
end

local function breadcrumb_parts(id, panes, parents)
  local chain = {}
  local seen = { [id] = true }
  local current = parents[id]
  while current and not seen[current] and panes[current] do
    seen[current] = true
    table.insert(chain, 1, panes[current].name)
    current = parents[current]
  end
  table.insert(chain, 1, ROOT_LABEL)
  return chain
end

local function collect_panes()
  local panes, parents, ids = {}, {}, {}
  for _, bundle_name in ipairs(list_dir(EXTENSIONS_DIR)) do
    if bundle_name:lower():sub(-6) == ".appex" then
      local bundle_path = EXTENSIONS_DIR .. "/" .. bundle_name
      local info = hs.fs.attributes(bundle_path, "mode") == "directory"
          and read_plist(bundle_path .. "/Contents/Info.plist")
        or nil
      local attrs = info and type(info.EXAppExtensionAttributes) == "table" and info.EXAppExtensionAttributes or nil
      local settings_attrs = attrs
          and attrs.EXExtensionPointIdentifier == UI_EXTENSION_POINT
          and type(attrs.SettingsExtensionAttributes) == "table"
          and attrs.SettingsExtensionAttributes
        or nil
      local id = settings_attrs
          and settings_attrs.allowsXAppleSystemPreferencesURLScheme == true
          and nonempty(info.CFBundleIdentifier)
        or nil
      if id and not panes[id] then
        local override = PANE_OVERRIDES[id]
        panes[id] = {
          id = id,
          path = bundle_path,
          name = resolve_name(bundle_path, bundle_name, info, settings_attrs, override),
          keywords = override and override.keywords or "",
        }
        ids[#ids + 1] = id
        if type(settings_attrs.hosted_bundles) == "table" then
          for _, child in ipairs(settings_attrs.hosted_bundles) do
            if type(child) == "string" and not parents[child] then
              parents[child] = id
            end
          end
        end
      end
    end
  end
  table.sort(ids)
  return panes, parents, ids
end

local function collect_raw_entries(panes, parents, ids)
  local raw = {}
  for _, id in ipairs(ids) do
    local pane = panes[id]
    local parts = breadcrumb_parts(id, panes, parents)
    local parent_label = table.concat(parts, SEPARATOR)
    local pane_scope = append_words(table.concat(parts, " ", 2), pane.name)
    raw[#raw + 1] = {
      paneId = id,
      isPane = true,
      text = pane.name,
      subText = parent_label,
      url = SCHEME .. id,
      scope = pane_scope,
      keywords = pane.keywords,
    }

    local anchor_subtext = parent_label .. SEPARATOR .. pane.name
    local anchor_scope = pane_scope .. " "
    local pane_titles = ANCHOR_TITLES[id]
    local seen_anchors = {}
    local lproj = pane.path .. "/Contents/Resources/en.lproj"
    for _, file in ipairs(list_dir(lproj)) do
      if file:sub(-12) == ".searchTerms" then
        local terms = read_plist(lproj .. "/" .. file)
        if terms then
          local anchors = {}
          for anchor, value in pairs(terms) do
            if type(anchor) == "string" and anchor ~= "" and type(value) == "table" then
              anchors[#anchors + 1] = anchor
            end
          end
          table.sort(anchors)
          for _, anchor in ipairs(anchors) do
            local items = terms[anchor].localizableStrings
            if type(items) == "table" then
              local url = SCHEME .. id .. "?" .. encode_anchor(anchor)
              local override = pane_titles and pane_titles[anchor] or nil
              for _, item in ipairs(items) do
                local raw_title = type(item) == "table" and nonempty(item.title) or nil
                if raw_title then
                  seen_anchors[anchor] = true
                  local display_title = type(override) == "string" and override
                    or (type(override) == "table" and override[raw_title])
                    or raw_title
                  local subtext = anchor_subtext
                  local keywords = nonempty(item.index) or ""
                  if display_title ~= raw_title then
                    subtext = anchor_subtext .. " · " .. raw_title
                    keywords = append_words(raw_title, keywords)
                  end
                  raw[#raw + 1] = {
                    paneId = id,
                    isPane = false,
                    text = display_title,
                    subText = subtext,
                    url = url,
                    scope = anchor_scope .. display_title,
                    keywords = keywords,
                  }
                end
              end
            end
          end
        end
      end
    end

    for _, extra in ipairs(EXTRA_ANCHORS[id] or {}) do
      local anchor, title, keywords = extra[1], extra[2], extra[3] or ""
      if not seen_anchors[anchor] then
        raw[#raw + 1] = {
          paneId = id,
          isPane = false,
          text = title,
          subText = anchor_subtext,
          url = SCHEME .. id .. "?" .. encode_anchor(anchor),
          scope = anchor_scope .. title,
          keywords = keywords,
        }
      end
    end
  end
  return raw
end

local function make_entry(item, search_title, search_scope, search_keywords)
  return {
    choice = { text = item.text, subText = item.subText, url = item.url },
    isPane = item.isPane,
    searchTitle = search_title,
    searchScope = search_scope,
    searchKeywords = search_keywords,
  }
end

local function load_entries()
  local panes, parents, ids = collect_panes()
  local raw = collect_raw_entries(panes, parents, ids)
  local texts = {}
  for index, item in ipairs(raw) do
    local offset = (index - 1) * 3
    texts[offset + 1] = item.text
    texts[offset + 2] = item.scope
    texts[offset + 3] = item.keywords
  end
  local folded = #texts > 0 and fold(texts) or {}

  local result, by_pane, by_anchor = {}, {}, {}
  for index, item in ipairs(raw) do
    local offset = (index - 1) * 3
    local search_title = folded[offset + 1]
    local search_scope = folded[offset + 2]
    local search_keywords = folded[offset + 3]
    if item.isPane then
      local entry = make_entry(item, search_title, search_scope, search_keywords)
      result[#result + 1] = entry
      by_pane[item.paneId] = entry
    else
      local pane_entry = by_pane[item.paneId]
      local key = item.url .. "\0" .. search_title
      local existing = search_title == pane_entry.searchTitle and pane_entry or by_anchor[key]
      if existing then
        existing.searchKeywords = append_words(existing.searchKeywords, search_keywords)
      else
        local entry = make_entry(item, search_title, search_scope, search_keywords)
        result[#result + 1] = entry
        by_anchor[key] = entry
      end
    end
  end

  for _, entry in ipairs(result) do
    entry.searchAll = append_words(entry.searchScope, entry.searchKeywords)
    entry.searchKeywords = nil
  end
  entries = result
  loaded = true
end

local function strip_root_words(words)
  local filtered = {}
  local index = 1
  while index <= #words do
    if words[index] == "system" and words[index + 1] == "settings" then
      index = index + 2
    elseif words[index] == "settings" then
      index = index + 1
    else
      filtered[#filtered + 1] = words[index]
      index = index + 1
    end
  end
  return #filtered > 0 and filtered or words
end

local function contains_all(haystack, words)
  for _, word in ipairs(words) do
    if not haystack:find(word, 1, true) then
      return false
    end
  end
  return true
end

local function rank_tier(entry, query, words)
  local tier
  if entry.searchTitle == query then
    tier = 1
  elseif entry.searchTitle:sub(1, #query) == query then
    tier = 3
  elseif contains_all(entry.searchTitle, words) then
    tier = 5
  elseif contains_all(entry.searchScope, words) then
    tier = 7
  else
    tier = 9
  end
  return entry.isPane and tier or (tier + 1)
end

function M.refresh()
  -- System extensions reside on macOS's sealed read-only system volume and change only across reboot/reload.
  if not loaded then
    load_entries()
  end
end

function M.search(term)
  M.refresh()
  local full_words = {}
  for word in fold(clean(term)):gmatch("%S+") do
    full_words[#full_words + 1] = word
  end
  if #full_words == 0 then
    return {}
  end
  local words = strip_root_words(full_words)
  local has_root = #words < #full_words
  local full_query = table.concat(full_words, " ")
  local query = has_root and table.concat(words, " ") or full_query
  local matched, ranks = {}, {}
  for _, entry in ipairs(entries) do
    if contains_all(entry.searchAll, words) then
      matched[#matched + 1] = entry
      local tier = rank_tier(entry, query, words)
      if has_root and contains_all(entry.searchAll, full_words) then
        ranks[entry] = math.min(tier, rank_tier(entry, full_query, full_words)) * 2 - 1
      else
        ranks[entry] = tier * 2
      end
    end
  end
  table.sort(matched, function(left, right)
    local a, b = ranks[left], ranks[right]
    if a ~= b then
      return a < b
    end
    local lc, rc = left.choice, right.choice
    if lc.text ~= rc.text then
      return lc.text < rc.text
    end
    if lc.subText ~= rc.subText then
      return lc.subText < rc.subText
    end
    return lc.url < rc.url
  end)
  local choices = {}
  for index, entry in ipairs(matched) do
    choices[index] = entry.choice
  end
  return choices
end

return M
