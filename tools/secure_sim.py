"""The game's protected frames, combat lockdown and secure click snippets, for the widget simulation.

  * a frame made with a template whose name contains "Secure" (SecureActionButtonTemplate, SecureHandlerClickTemplate,
    SecureHandlerBaseTemplate ...) is protected. A frame is also protected when it holds a protected child frame or when a protected
    frame is anchored to it (the game can not hide it or move it without touching the protected one).
  * in combat, the protected calls (Show, Hide, SetShown, SetPoint, ClearAllPoints, SetSize, SetWidth, SetHeight, SetScale, SetAttribute,
    StartMoving, EnableMouse, SetFrameRef ...) on a protected frame are refused, as the game does: nothing happens, and the call is
    written to VIOLATIONS ("SetShown MageScrollsFrame").
  * a stricter rule of ours: in combat, no layout call (anchor, size, show / hide) on any part of a secure frame, texts and colours only.
    Those calls are written to VIOLATIONS too ("note SetPoint ...") but go through.
  * a secure handler frame made from SEVERAL templates has none of the secure handler methods (SetFrameRef ...), see CreateFrame below
  * a click on a SecureHandlerClickTemplate button runs its "_onclick" snippet in a restricted environment: the snippet sees only handles
    of protected frames (GetFrameRef answers nothing for another frame) and may call Show / Hide / IsShown on them.
  * SCLICK(frame, button) is a click with the mouse: nothing happens when the frame is hidden or sits under a hidden frame. A secure
    action button ("type" = macro) writes its macro text to RAN. PreClick / PostClick of the addon run around it.

    import secure_sim; secure_sim.install(sim)       (after the addon's frames are made, or before: it wraps CreateFrame and the widget methods)
"""

LUA = r'''
VIOLATIONS = {}
RAN = {}                    -- what secure action buttons executed: { frame = name, button = "LeftButton", text = macrotext }
SNIPPET_ERRORS = {}
SNIPPET_RUNS = 0
SNIPPET_DISABLED = false    -- true: the game does not run the snippet at all (to test the safety net of the addon)
SECURE_NOW = false          -- true while the game's own code runs (a snippet)
local Frame = getmetatable(UIParent)
local Region = getmetatable(Frame).__index

local origCreate = CreateFrame
function CreateFrame(kind, name, parent, template)
  local f = origCreate(kind, name, parent, template)
  f._template = template
  if template and template:find("Secure") then f._prot = true end
  if template and template:find("SecureHandler") then f._handler = true end
  -- the game adds the methods of a secure handler (Execute, SetFrameRef, WrapScript, UnwrapScript) in the OnLoad script of the base template.
  -- A frame made from that template AND another one (CreateFrame(..., "SecureHandlerClickTemplate,BackdropTemplate")) may get another OnLoad
  -- instead, and then has none of them. (The game's own function SecureHandlerSetFrameRef still works.)
  if template and template:find("SecureHandler") and template:find(",") then
    for _, m in ipairs({ "Execute", "SetFrameRef", "WrapScript", "UnwrapScript" }) do
      f[m] = function() error("attempt to call method '" .. m .. "' (a nil value)", 2) end
    end
  end
  return f
end

local function label(o)
  if o._name then return o._name end
  local p = o._parent
  return (o._type or "?") .. " of " .. (p and (p._name or ("a " .. (p._type or "?"))) or "nothing")
end

-- protected: explicitly, or by holding a protected child, or by having a protected frame anchored to it
local function isProtected(f, seen)
  if f._prot then return true end
  if f == UIParent then return false end
  seen = seen or {}
  if seen[f] then return false end
  seen[f] = true
  for _, k in ipairs(f._kids or {}) do if isProtected(k, seen) then return true end end
  for _, g in ipairs(ALL) do
    if g ~= f and g._points then
      for _, p in ipairs(g._points) do
        if p.rel == f and isProtected(g, seen) then return true end
      end
    end
  end
  return false
end
function IS_PROTECTED(f) return isProtected(f) end
function Frame:IsProtected() return isProtected(self), self._prot and true or false end      -- (protected, explicitly protected), as the game answers

local function underSecure(o)                      -- a part (region or child frame) of a protected frame
  local p = o._parent
  while p and p ~= UIParent do
    if p._prot then return true end
    p = p._parent
  end
  return false
end

local BLOCKED = { Show = 1, Hide = 1, SetShown = 1, SetPoint = 1, ClearAllPoints = 1, SetAllPoints = 1, SetParent = 1, SetSize = 1, SetWidth = 1,
  SetHeight = 1, SetScale = 1, SetAttribute = 1, StartMoving = 1, StopMovingOrSizing = 1, SetFrameStrata = 1, SetFrameLevel = 1, EnableMouse = 1,
  SetEnabled = 1, RegisterForClicks = 1, SetFrameRef = 1 }
local LAYOUT = { Show = 1, Hide = 1, SetShown = 1, SetPoint = 1, ClearAllPoints = 1, SetAllPoints = 1, SetSize = 1, SetWidth = 1, SetHeight = 1 }
local NOCOMBAT_REGION_OK = {}                       -- (nothing: even a text's anchors stay as they are in a fight)

local function wrap(T, name)
  local orig = rawget(T, name)
  if not orig then return end
  T[name] = function(self, ...)
    if IN_COMBAT and not SECURE_NOW then
      if self._frame and isProtected(self) then
        VIOLATIONS[#VIOLATIONS + 1] = name .. " " .. label(self)
        return
      elseif LAYOUT[name] and underSecure(self) then
        VIOLATIONS[#VIOLATIONS + 1] = "note " .. name .. " " .. label(self)
      end
    end
    return orig(self, ...)
  end
end
for name in pairs(BLOCKED) do wrap(Region, name); wrap(Frame, name) end


-- what a secure snippet is allowed to see: handles of protected frames only
local function handleOf(f)
  if not f or not f._prot then return nil end
  local h = {}
  function h.IsShown() return f:IsShown() end
  function h.Show() SECURE_NOW = true; f:Show(); SECURE_NOW = false end
  function h.Hide() SECURE_NOW = true; f:Hide(); SECURE_NOW = false end
  function h.GetAttribute(_, k) return f._attr and f._attr[k] end
  function h.GetFrameRef(_, lbl)
    local r = f._refs and f._refs[lbl]
    if r and not r._prot then SNIPPET_ERRORS[#SNIPPET_ERRORS + 1] = "GetFrameRef: " .. label(r) .. " is not a protected frame" end
    return handleOf(r)
  end
  return setmetatable(h, { __index = function(_, k) error("the snippet may not use " .. tostring(k), 2) end })
end

local function runSnippet(frame, code, button, down)
  if SNIPPET_DISABLED then return end
  SNIPPET_RUNS = SNIPPET_RUNS + 1
  local fn, err = loadstring(code, "snippet")
  if not fn then SNIPPET_ERRORS[#SNIPPET_ERRORS + 1] = "syntax: " .. tostring(err); return end
  setfenv(fn, { self = handleOf(frame), button = button, down = down })
  local was = SECURE_NOW
  SECURE_NOW = true
  local ok, e = pcall(fn)
  SECURE_NOW = was
  if not ok then SNIPPET_ERRORS[#SNIPPET_ERRORS + 1] = tostring(e) end
end

-- Click() as the game does it: PreClick, the secure part (snippet), PostClick
local origClick = Frame.Click
function Frame:Click(button, down)
  button = button or "LeftButton"
  if self._handler and self._attr and self._attr._onclick then
    if self._scripts.PreClick then self._scripts.PreClick(self, button, down) end
    runSnippet(self, self._attr._onclick, button, down)
    if self._scripts.PostClick then self._scripts.PostClick(self, button, down) end
    for _, h in ipairs(self._hooks.PostClick or {}) do h(self, button, down) end
    return
  end
  -- every other button: the game runs PreClick, then OnClick, then PostClick for a click with the mouse
  if self._scripts.PreClick then self._scripts.PreClick(self, button, down) end
  local r = origClick(self, button)
  if self._scripts.PostClick then self._scripts.PostClick(self, button, down) end
  for _, h in ipairs(self._hooks.PostClick or {}) do h(self, button, down) end
  return r
end

-- the attribute the game looks up for a click: prefix .. name .. suffix, then "*" .. name .. suffix, prefix .. name .. "*", "*" .. name .. "*", then the bare name
-- (prefix = the modifiers held, such as "shift-" or "ctrl-shift-"; suffix = the button number: "1" left, "2" right, "3" middle)
function SATTR(frame, name, button, prefix)
  local a = frame._attr or {}
  local suffix = ({ LeftButton = "1", RightButton = "2", MiddleButton = "3" })[button] or ""
  prefix = prefix or ""
  for _, k in ipairs({ prefix .. name .. suffix, "*" .. name .. suffix, prefix .. name .. "*", "*" .. name .. "*", name }) do
    if a[k] ~= nil then return a[k] end
  end
end

-- a click with the mouse (prefix: the modifiers held, "shift-" and so on). SKEY is a key binding that clicks the button:
-- it works on a hidden button too. SCLICKDIR is what the macro command /click does: ONE click, a press (down = true) or a release
-- (down = false); the game's secure handler acts only on the half that matches "cast on key press" (the CVar ActionButtonUseKeyDown,
-- or the button's own attribute useOnKeyDown). A mouse click or a key binding sends both halves, so exactly one of them acts.
local function doClick(frame, button, prefix, key, down)
  button = button or "LeftButton"
  if not key and not frame:IsVisible() then return false end
  if frame._template and frame._template:find("SecureActionButtonTemplate") then
    if frame._scripts.PreClick then frame._scripts.PreClick(frame, button, down) end
    local acts = true
    if down ~= nil then
      local use = (frame._attr or {}).useOnKeyDown
      if use == nil and GetCVarBool then use = GetCVarBool("ActionButtonUseKeyDown") end
      acts = ((down and true or false) == (use and true or false))
    end
    local t = SATTR(frame, "type", button, prefix)
    if acts and t == "macro" then RAN[#RAN + 1] = { frame = frame._name, button = button, text = (SATTR(frame, "macrotext", button, prefix) or "") } end
    if frame._scripts.PostClick then frame._scripts.PostClick(frame, button, down) end
    for _, h in ipairs(frame._hooks.PostClick or {}) do h(frame, button, down) end
    return true
  end
  frame:Click(button)
  return true
end
function SCLICKDIR(frame, button, down, prefix) return doClick(frame, button, prefix, true, down and true or false) end
function SCLICK(frame, button, prefix) return doClick(frame, button, prefix, false) end
function SKEY(frame, button, prefix) return doClick(frame, button, prefix, true) end
function SECURE_RESET() VIOLATIONS = {}; RAN = {}; SNIPPET_ERRORS = {}; SNIPPET_RUNS = 0 end
-- the game's own function behind the frames' SetFrameRef method (there when a frame lacks the method)
function SecureHandlerSetFrameRef(frame, lbl, ref)
  if IN_COMBAT and not SECURE_NOW and isProtected(frame) then VIOLATIONS[#VIOLATIONS + 1] = "SecureHandlerSetFrameRef " .. label(frame) return end
  frame._refs = frame._refs or {}; frame._refs[lbl] = ref
end
'''


def install(sim):
    sim.run(LUA)
