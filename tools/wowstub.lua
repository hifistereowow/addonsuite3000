-- Minimal WoW widget simulation for layout checks: frames, textures, font strings, anchors, draw order.
-- Not the real thing: it only knows what the Addon Suite 3000 code uses. Unknown CamelCase methods are
-- recorded in MISSING and treated as no-ops.
MISSING = {}
CALLS = {}
local STRATA = { BACKGROUND = 1, LOW = 2, MEDIUM = 3, HIGH = 4, DIALOG = 5, FULLSCREEN = 6, FULLSCREEN_DIALOG = 7, TOOLTIP = 8 }
local LAYER = { BACKGROUND = 1, BORDER = 2, ARTWORK = 3, OVERLAY = 4, HIGHLIGHT = 5 }
local PX = { TOPLEFT = { 0, 0 }, TOP = { .5, 0 }, TOPRIGHT = { 1, 0 }, LEFT = { 0, .5 }, CENTER = { .5, .5 }, RIGHT = { 1, .5 },
             BOTTOMLEFT = { 0, 1 }, BOTTOM = { .5, 1 }, BOTTOMRIGHT = { 1, 1 } }
local FONTOBJ = {
  GameFontNormal = { 12, { 1, .82, 0 } }, GameFontHighlight = { 12, { 1, 1, 1 } }, GameFontNormalLarge = { 16, { 1, .82, 0 } },
  GameFontNormalSmall = { 10, { 1, .82, 0 } }, GameFontHighlightSmall = { 10, { 1, 1, 1 } }, GameFontDisable = { 12, { .5, .5, .5 } },
  GameFontHighlightLarge = { 16, { 1, 1, 1 } },
}
local NOFIELD = { NineSlice = 1, Center = 1, Border = 1, Text = 1, Icon = 1, Bg = 1, Background = 1, Overlay = 1, Highlight = 1 }
local seq = 0
ALL, REG = {}, {}
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"

local function noop() end
local function strip(s) return (tostring(s or ""):gsub("|H[^|]*|h(.-)|h", "%1"):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|T.-|t", "")) end

local Region = {}
Region.__index = Region
local VERBS = { "Set", "Get", "Is", "Has", "Enable", "Disable", "Register", "Unregister", "Add", "Clear", "Create", "Show", "Hide", "Raise", "Lower",
  "Start", "Stop", "Click", "Can", "Update", "Play", "Pause", "Apply", "Reset", "Lock", "Unlock", "Toggle", "Make", "Remove", "Insert", "Fire",
  "Run", "Send", "Cancel", "Rotate", "Use", "Fade", "Flash", "Mark", "Move", "Open", "Close", "Snap", "Sync", "Take", "Track", "Hook", "Unhook" }
local function isVerb(k)
  for _, v in ipairs(VERBS) do
    if k:sub(1, #v) == v and (#k == #v or k:sub(#v + 1, #v + 1):match("%u")) then return true end
  end
  return false
end
setmetatable(Region, { __index = function(_, k)
  if type(k) == "string" and k:match("^%u") and isVerb(k) then MISSING[k] = (MISSING[k] or 0) + 1; return noop end
  return nil
end })
local Frame = setmetatable({}, { __index = Region })
Frame.__index = Frame
local Texture = setmetatable({}, { __index = Region })
Texture.__index = Texture
local FontString = setmetatable({}, { __index = Region })
FontString.__index = FontString

-------------------------------------------------------------- common
local function parsePoint(self, point, a, b, c, d)
  local rel, relPoint, x, y
  if type(a) == "table" or type(a) == "string" then
    rel = a
    if type(b) == "string" then relPoint = b; x, y = c, d else x, y = b, c end
  else x, y = a, b end
  if type(rel) == "string" then rel = _G[rel] end
  return { point = point, rel = rel or self._parent or UIParent, relPoint = relPoint or point, x = x or 0, y = y or 0 }
end
function Region:SetPoint(point, a, b, c, d)
  if not PX[point] then error("bad anchor point " .. tostring(point)) end
  local p = parsePoint(self, point, a, b, c, d)
  for i, q in ipairs(self._points) do if q.point == point then table.remove(self._points, i); break end end
  self._points[#self._points + 1] = p
end
function Region:ClearAllPoints() self._points = {} end
function Region:SetAllPoints(rel)
  rel = rel or self._parent
  self._points = { { point = "TOPLEFT", rel = rel, relPoint = "TOPLEFT", x = 0, y = 0 }, { point = "BOTTOMRIGHT", rel = rel, relPoint = "BOTTOMRIGHT", x = 0, y = 0 } }
end
function Region:SetSize(w, h) self._w, self._h = w, h end
function Region:SetWidth(w) self._w = w end
function Region:SetHeight(h) self._h = h end
function Region:GetWidth() local l, t, r, b = RECT(self); if l then return r - l end return self._w or 0 end
function Region:GetHeight() local l, t, r, b = RECT(self); if l then return b - t end return self._h or 0 end
-- (SHOWHIDE_EVENTS is off unless a test turns it on: then showing or hiding a frame runs its OnShow / OnHide handlers and hooks)
SHOWHIDE_EVENTS = false
local function setShown(self, on)
  local was = self._shown ~= false
  self._shown = on
  if SHOWHIDE_EVENTS and self._frame and was ~= on then self:Fire(on and "OnShow" or "OnHide") end
end
function Region:Show() setShown(self, true) end
function Region:Hide() setShown(self, false) end
function Region:SetShown(on) setShown(self, on and true or false) end
function Region:IsShown() return self._shown ~= false end
function Region:SetAlpha(a) self._alpha = a end
function Region:GetAlpha() return self._alpha or 1 end
function Region:GetParent() return self._parent end
function Region:GetObjectType() return self._type end
function Region:GetName() return self._name end
function Region:IsVisible() local o = self; while o do if o._shown == false then return false end; o = o._parent end; return true end
function Region:GetPoint(i) local p = self._points[i or 1]; if p then return p.point, p.rel, p.relPoint, p.x, p.y end end
function Region:GetNumPoints() return #self._points end
function Region:GetEffectiveScale() local s, o = 1, self; while o do s = s * (o._scale or 1); o = o._parent end return s end
function Region:SetFrameLevel(n) self._level = n end

-------------------------------------------------------------- layout
CACHE = {}
local W, H = 1920, 1080
local rect_
function RECT(o) CACHE = {}; return rect_(o, 0) end
function rect_(o, depth)
  depth = depth or 0
  if depth > 60 then return nil end
  local c = CACHE[o]
  if c ~= nil then if c then return c[1], c[2], c[3], c[4] end return nil end
  if o == UIParent then CACHE[o] = { 0, 0, W, H }; return 0, 0, W, H end
  local pts = o._points
  if not pts or #pts == 0 then CACHE[o] = false; return nil end
  local L, R, T, B, CX, CY
  for _, p in ipairs(pts) do
    local rl, rt, rr, rb = rect_(p.rel, depth + 1)
    if not rl then CACHE[o] = false; return nil end
    local f = PX[p.relPoint]
    local ax = rl + (rr - rl) * f[1] + p.x
    local ay = rt + (rb - rt) * f[2] - p.y
    local m = PX[p.point]
    if m[1] == 0 then L = ax elseif m[1] == 1 then R = ax else CX = ax end
    if m[2] == 0 then T = ay elseif m[2] == 1 then B = ay else CY = ay end
  end
  local w, h = o:_w_(), o:_h_()
  if L and R then elseif L then R = L + (w or 0) elseif R then L = R - (w or 0) elseif CX then L = CX - (w or 0) / 2; R = L + (w or 0) end
  if T and B then elseif T then B = T + (h or 0) elseif B then T = B - (h or 0) elseif CY then T = CY - (h or 0) / 2; B = T + (h or 0) end
  if not (L and R and T and B) then CACHE[o] = false; return nil end
  CACHE[o] = { L, T, R, B }
  return L, T, R, B
end
function Region:_w_() return self._w end
function Region:_h_() return self._h end

-------------------------------------------------------------- frames
local function newFrame(kind, name, parent, template)
  seq = seq + 1
  local f = setmetatable({ _type = kind, _name = name, _parent = parent, _points = {}, _kids = {}, _regions = {}, _scripts = {}, _hooks = {},
                           _seq = seq, _level = parent and (parent._level + 1) or 0, _strata = parent and parent._strata or "MEDIUM", _frame = true }, Frame)
  if name then _G[name] = f end
  if parent then parent._kids[#parent._kids + 1] = f end
  ALL[#ALL + 1] = f
  return f
end
function Frame:SetFrameStrata(s) self._strata = s end
function Frame:GetFrameStrata() return self._strata end
function Frame:GetFrameLevel() return self._level end
function Frame:SetClipsChildren(on) self._clips = on and true or false end
function Frame:SetMovable() end
function Frame:SetEnabled(on) self._enabled = (on ~= false) end
function Frame:IsEnabled() return self._enabled ~= false end
function Frame:EnableMouse() end
function Frame:EnableMouseWheel() end
function Frame:RegisterForDrag() end
function Frame:RegisterForClicks() end
function Frame:SetScale(v) self._scale = v end
function Frame:GetScale() return self._scale or 1 end
function Frame:EnableKeyboard(on) self._kb = on and true or false end
function Frame:SetPropagateKeyboardInput(on) self._prop = on and true or false end
function Frame:GetPropagateKeyboardInput() return self._prop end
function Frame:RegisterEvent() end
function Frame:RegisterUnitEvent() end
function Frame:SetAttribute(k, v) self._attr = self._attr or {}; self._attr[k] = v end
function Frame:SetFrameRef(label, ref) self._refs = self._refs or {}; self._refs[label] = ref end
function Frame:GetAttribute(k) return self._attr and self._attr[k] end
function Frame:SetClampedToScreen() end
function Frame:SetClampRectInsets(l, r, t, b) self._clamp = { l, r, t, b } end
function Frame:SetBackdrop(b) self._backdrop = b end
function Frame:SetBackdropBorderColor(...) self._bbc = { ... } end
function Frame:SetBackdropColor(...) self._bc = { ... } end
function Frame:SetScript(k, fn) self._scripts[k] = fn end
function Frame:GetScript(k) return self._scripts[k] end
function Frame:HookScript(k, fn) self._hooks[k] = self._hooks[k] or {}; table.insert(self._hooks[k], fn) end
function Frame:Fire(k, ...)
  local f = self._scripts[k]; if f then f(self, ...) end
  for _, h in ipairs(self._hooks[k] or {}) do h(self, ...) end
end
function Frame:StartMoving() end
function Frame:StopMovingOrSizing() end
function Frame:Raise() end
function Frame:GetRegions() return unpack(self._regions) end
function Frame:GetChildren() return unpack(self._kids) end
function Frame:GetCenter() local l, t, r, b = RECT(self); if l then return (l + r) / 2, H - (t + b) / 2 end end
function Frame:CreateTexture(name, layer, template, sub)
  seq = seq + 1
  local t = setmetatable({ _type = "Texture", _parent = self, _points = {}, _layer = layer or "ARTWORK", _sub = sub or 0, _seq = seq }, Texture)
  self._regions[#self._regions + 1] = t; REG[#REG + 1] = t
  return t
end
function Frame:CreateMaskTexture() return self:CreateTexture(nil, "BACKGROUND") end
function Frame:CreateLine() local t = self:CreateTexture(nil, "BACKGROUND"); t._line = true; return t end
function Frame:CreateFontString(name, layer, template)
  seq = seq + 1
  local fs = setmetatable({ _type = "FontString", _parent = self, _points = {}, _layer = layer or "ARTWORK", _sub = 0, _seq = seq,
                            _size = 12, _color = { 1, 1, 1, 1 }, _text = "", _jh = "CENTER", _wrap = true }, FontString)
  if template and FONTOBJ[template] then fs._size = FONTOBJ[template][1]; fs._color = { FONTOBJ[template][2][1], FONTOBJ[template][2][2], FONTOBJ[template][2][3], 1 } end
  self._regions[#self._regions + 1] = fs; REG[#REG + 1] = fs
  return fs
end
-- button / checkbutton
local function ensureFS(self)
  if not self._fs then
    local fs = self:CreateFontString(nil, "OVERLAY", "GameFontNormal"); fs:SetPoint("CENTER"); self._fs = fs
  end
  return self._fs
end
function Frame:SetText(s) ensureFS(self):SetText(s) end
function Frame:GetText() return self._fs and self._fs:GetText() end
function Frame:GetFontString() return self._fs end
function Frame:SetFontString(fs) self._fs = fs end
-- status bars: the value they were given (a test reads it back)
function Frame:SetMinMaxValues(a, b) self._min, self._max = a, b end
function Frame:GetMinMaxValues() return self._min or 0, self._max or 1 end
function Frame:SetValue(v) self._value = v end
function Frame:GetValue() return self._value or 0 end
function Frame:GetTextWidth() return self._fs and self._fs:GetStringWidth() or 0 end
function Frame:SetNormalFontObject(o)
  local fs = ensureFS(self)
  if FONTOBJ[o] then fs._size = FONTOBJ[o][1]; fs._color = { FONTOBJ[o][2][1], FONTOBJ[o][2][2], FONTOBJ[o][2][3], 1 } end
end
local function stateTex(self, key)
  if not self._state then self._state = {} end
  return self._state[key]
end
function Frame:SetNormalTexture(p) local t = stateTex(self, "normal"); if t then t._file = (p ~= "" and p) or nil; t._shown = p ~= "" end end
function Frame:SetPushedTexture(p) end
function Frame:SetDisabledTexture(p) end
function Frame:SetHighlightTexture(p) end
function Frame:GetNormalTexture() return stateTex(self, "normal") end
function Frame:GetPushedTexture() return stateTex(self, "pushed") end
function Frame:GetHighlightTexture() return stateTex(self, "highlight") end
function Frame:GetCheckedTexture() return stateTex(self, "checked") end
function Frame:GetDisabledCheckedTexture() return stateTex(self, "dchecked") end
function Frame:GetDisabledTexture() return nil end
function Frame:SetChecked(v) self._checked = v and true or false end
function Frame:GetChecked() return self._checked end
function Frame:Click() local f = self._scripts.OnClick; if self._type == "CheckButton" then self._checked = not self._checked end; if f then f(self, "LeftButton") end; for _, h in ipairs(self._hooks.OnClick or {}) do h(self, "LeftButton") end end

-- the part of the stock templates that matters for restyling checks (drawn bright green so left-overs show)
local function templateArt(f, kind, template)
  if template == "UIPanelButtonTemplate" then
    for _, k in ipairs({ "Left", "Middle", "Right" }) do
      local t = f:CreateTexture(nil, "BACKGROUND"); t._tpl = true; f[k] = t
    end
    f.Left:SetPoint("TOPLEFT"); f.Left:SetPoint("BOTTOMLEFT"); f.Left:SetWidth(12)
    f.Right:SetPoint("TOPRIGHT"); f.Right:SetPoint("BOTTOMRIGHT"); f.Right:SetWidth(12)
    f.Middle:SetPoint("TOPLEFT", f.Left, "TOPRIGHT"); f.Middle:SetPoint("BOTTOMRIGHT", f.Right, "BOTTOMLEFT")
    for _, k in ipairs({ "LeftDisabled", "MiddleDisabled", "RightDisabled" }) do f[k] = f:CreateTexture(nil, "BACKGROUND"); f[k]._shown = false end
    local fs = f:CreateFontString(nil, "OVERLAY", "GameFontNormal"); fs:SetPoint("CENTER"); fs._jh = "CENTER"; f._fs = fs
  elseif template == "UICheckButtonTemplate" then
    f._state = {}
    local n = f:CreateTexture(nil, "ARTWORK"); n._tpl = true; n:SetAllPoints(f); f._state.normal = n
    local c = f:CreateTexture(nil, "ARTWORK", nil, 1); c._tpl = true; c._checkedOnly = true; c:SetAllPoints(f); f._state.checked = c
    f._state.pushed = f:CreateTexture(nil, "ARTWORK"); f._state.pushed._shown = false
    f._state.highlight = f:CreateTexture(nil, "HIGHLIGHT"); f._state.dchecked = f:CreateTexture(nil, "ARTWORK"); f._state.dchecked._shown = false
  elseif template == "UIPanelCloseButton" then
    local n = f:CreateTexture(nil, "ARTWORK"); n._tpl = true; n:SetAllPoints(f); f._state = { normal = n }
  end
end

function CreateFrame(kind, name, parent, template)
  local f = newFrame(kind, name, parent or UIParent, template)
  templateArt(f, kind, template)
  return f
end

-------------------------------------------------------------- textures
function Texture:SetTexture(p, ...) self._file = p; self._color = nil; if p == nil then self._file = nil end end
function Texture:SetColorTexture(r, g, b, a) self._file = nil; self._color = { r, g, b, a or 1 }; self._grad = nil end
function Texture:SetVertexColor(r, g, b, a) self._vc = { r, g, b, a or 1 } end
function Texture:SetTexCoord(...) self._tc = { ... } end
function Texture:SetBlendMode(m) self._blend = m end
function Texture:SetGradient(o, mn, mx) self._grad = { o, { mn.r, mn.g, mn.b, mn.a }, { mx.r, mx.g, mx.b, mx.a } } end
function Texture:SetDrawLayer(l, s) self._layer = l; self._sub = s or 0 end
function Texture:SetRotation(r) self._rot = r end
function Texture:SetDesaturated(on) self._desat = on and true or false end
function Texture:IsDesaturated() return self._desat or false end
function Texture:AddMaskTexture() end
function Texture:SetSnapToPixelGrid() end
function Texture:SetThickness() end
function Texture:SetStartPoint() end
function Texture:SetEndPoint() end
function Texture:GetTexture() return self._file end
function Texture:SetAtlas() end
function Texture:GetObjectType() return "Texture" end

-------------------------------------------------------------- font strings
function FontString:SetText(s) self._text = s == nil and "" or tostring(s) end
function FontString:GetText() return self._text end
function FontString:SetFormattedText(fmt, ...) self._text = string.format(fmt, ...) end
function FontString:SetFont(path, size, flags) self._font = path; self._size = size; self._flags = flags or ""; return true end
function FontString:GetFont() return self._font or "Fonts\\FRIZQT__.TTF", self._size, self._flags or "" end
function FontString:SetFontObject(o)
  local d = FONTOBJ[o]; if not d then MISSING["fontobj:" .. tostring(o)] = 1; return end
  self._size = d[1]; self._color = { d[2][1], d[2][2], d[2][3], 1 }; self._flags = ""; self._shadow = nil
end
function FontString:SetTextColor(r, g, b, a) self._color = { r, g, b, a or 1 } end
function FontString:SetJustifyH(j) self._jh = j end
function FontString:SetJustifyV(j) self._jv = j end
function FontString:SetWordWrap(w) self._wrap = w end
function FontString:SetSpacing(s) self._spacing = s end
function FontString:SetShadowColor() end
function FontString:SetShadowOffset() end
function FontString:GetStringWidth() return PY_MEASURE(strip(self._text), self._size, self._flags or "") end
function FontString:GetStringHeight()
  local w = (self._w and self._w > 0) and self._w or nil
  local n = (w and self._wrap) and PY_LINES(strip(self._text), self._size, w) or (1 + select(2, strip(self._text):gsub("\n", "")))
  return n * (self._size * 1.17) + (n - 1) * (self._spacing or 0)
end
function FontString:_w_() if self._w and self._w > 0 then return self._w end; return self:GetStringWidth() end
function FontString:_h_() if self._h and self._h > 0 then return self._h end; return self:GetStringHeight() end
function FontString:GetObjectType() return "FontString" end

-------------------------------------------------------------- globals
UIParent = newFrame("Frame", "UIParent", nil)
UIParent._level = 0; UIParent._strata = "MEDIUM"
Minimap = newFrame("Frame", "Minimap", UIParent); Minimap:SetSize(140, 140); Minimap:SetPoint("TOPRIGHT", -20, -20)
GameTooltip = newFrame("Frame", "GameTooltip", UIParent)
function GameTooltip:SetOwner() end
function GameTooltip:SetText() end
function GameTooltip:AddLine() end
function GameTooltip:Show() end
function GameTooltip:Hide() end
GameTooltip_Hide = function() end
function CreateColor(r, g, b, a) return { r = r, g = g, b = b, a = a or 1, GetRGBA = function(s) return s.r, s.g, s.b, s.a end } end
tinsert = table.insert
function wipe(t) for k in pairs(t) do t[k] = nil end return t end
UISpecialFrames = {}
SlashCmdList = {}
StaticPopupDialogs = {}
function StaticPopup_Show(n) CALLS.popup = n end
function ReloadUI() CALLS.reload = true end
IN_COMBAT = false
function InCombatLockdown() return IN_COMBAT == true end
-- taint: a test marks what the game would report as tainted, e.g. TAINT[_G] = { StaticPopupDialogs = "MageSuite" }
TAINT = {}
function issecurevariable(t, k)
  if k == nil then k = t; t = _G end
  local who = TAINT[t] and TAINT[t][k]
  if who then return false, who end
  return true
end
C_Timer = { After = function(_, fn) fn() end }
C_AddOns = { GetAddOnMetadata = function(n, k) if k == "X-Bundle-Version" then return BUNDLE or "9.9.9" end return "1.0" end }
PLAYER_CLASS = "MAGE"                                      -- (a test changes this: the class file name that the game gives the player)
function UnitClass() local c = PLAYER_CLASS; if not c then return end return c:sub(1, 1) .. c:sub(2):lower(), c end
function UnitName() return "Tester" end
function GetRealmName() return "Testrealm" end
FACTION, PLAYER_LEVEL, SHIFT = "Alliance", 60, false           -- (a test changes these)
function UnitFactionGroup() return FACTION end
function UnitLevel() return PLAYER_LEVEL end
function IsShiftKeyDown() return SHIFT == true end
function GetCursorPosition() return 0, 0 end
function GetTime() return 0 end
function hooksecurefunc(o, k, fn)
  if type(o) == "string" then fn = k; k = o; o = _G end
  local orig = o[k]; o[k] = function(...) local r = orig(...); fn(...); return r end
end

-------------------------------------------------------------- dump
local function eff(o)       -- shown? alpha, clip
  local a, clip = 1, nil
  local f = o
  if o._frame == nil then a = o._alpha or 1; if o._shown == false then return false end; f = o._parent end
  local chain = {}
  while f do
    if f._shown == false then return false end
    a = a * (f._alpha or 1)
    chain[#chain + 1] = f
    f = f._parent
  end
  for i = #chain, 1, -1 do
    local fr = chain[i]
    if fr._clips and fr ~= o._parent then
      local l, t, r, b = rect_(fr, 0)
      if l then
        if not clip then clip = { l, t, r, b } else clip = { math.max(clip[1], l), math.max(clip[2], t), math.min(clip[3], r), math.min(clip[4], b) } end
      end
    end
  end
  return true, a, clip
end

-- (a window's backdrop is only drawn when a preview asks for it: DRAW_BACKDROPS = true)
DRAW_BACKDROPS = false
local function backdropItems(f, out)
  local bd = f._backdrop
  local ok, alpha, clip = eff(f)
  if not ok then return false end
  local l, t, r, b = rect_(f, 0)
  if not l then return false end
  local drew = false
  local function add(l1, t1, r1, b1, c)
    out[#out + 1] = { k = "tex", col = { c[1], c[2], c[3], c[4] or 1 }, a = alpha, l = l1, t = t1, r = r1, b = b1, clip = clip, fr = f._seq, owner = "backdrop" }
    drew = true
  end
  if bd.bgFile and f._bc then add(l, t, r, b, f._bc) end
  if bd.edgeFile and f._bbc then
    local e = bd.edgeSize or 1
    local c = f._bbc
    add(l, t, r, t + e, c); add(l, b - e, r, b, c); add(l, t + e, l + e, b - e, c); add(r - e, t + e, r, b - e, c)
  end
  return drew
end

function DUMP()
  CACHE = {}
  local frames = {}
  for _, f in ipairs(ALL) do frames[#frames + 1] = f end
  table.sort(frames, function(a, b)
    local sa, sb = STRATA[a._strata] or 3, STRATA[b._strata] or 3
    if sa ~= sb then return sa < sb end
    if a._level ~= b._level then return a._level < b._level end
    return a._seq < b._seq
  end)
  local out, ties = {}, {}
  local lastKey, lastF
  for _, f in ipairs(frames) do
    local regs = {}
    for _, r in ipairs(f._regions) do regs[#regs + 1] = r end
    table.sort(regs, function(a, b)
      local la, lb = LAYER[a._layer] or 3, LAYER[b._layer] or 3
      if la ~= lb then return la < lb end
      if a._sub ~= b._sub then return a._sub < b._sub end
      return a._seq < b._seq
    end)
    local drew = false
    if DRAW_BACKDROPS and f._backdrop then drew = backdropItems(f, out) end
    for _, r in ipairs(regs) do
      local ok, alpha, clip = eff(r)
      if ok and r._layer ~= "HIGHLIGHT" then
        local l, t, rr, b = rect_(r, 0)
        if l then
          local item
          if r._type == "Texture" then
            if r._tpl and (r._shown == false or (r._checkedOnly and not f._checked)) then
            elseif r._line then
            elseif r._tpl then
              item = { k = "tex", tpl = true, a = alpha * (r._alpha or 1) }
            elseif r._file or r._color or r._grad then
              item = { k = "tex", file = r._file, col = r._color, vc = r._vc, a = alpha, blend = r._blend, tc = r._tc, grad = r._grad, desat = r._desat }
            end
          elseif r._type == "FontString" and r._text ~= "" then
            item = { k = "txt", text = r._text, size = r._size, col = r._color, jh = r._jh, jv = r._jv, wrap = r._wrap and r._w and r._w > 0, a = alpha, flags = r._flags, spacing = r._spacing }
          end
          if item and (item.a or 1) <= 0.001 then item = nil end
          if item then
            item.l, item.t, item.r, item.b = l, t, rr, b
            item.clip = clip
            item.n = r._name
            item.fr = f._seq
            item.owner = (f._type or '?') .. ':' .. tostring(f._fs and f._fs._text or f._name or '') .. '@' .. tostring(f._level)
            out[#out + 1] = item; drew = true
          end
        end
      end
    end
    if drew then
      local key = (STRATA[f._strata] or 3) * 100000 + f._level
      if lastKey == key and lastF then
        local l1, t1, r1, b1 = rect_(lastF, 0)
        local l2, t2, r2, b2 = rect_(f, 0)
        if l1 and l2 and l1 < r2 and l2 < r1 and t1 < b2 and t2 < b1 then ties[#ties + 1] = (lastF._seq .. "/" .. f._seq .. "@" .. f._level) end
      end
      lastKey, lastF = key, f
    end
  end
  return out, ties
end

function FRAME_BY_NAME(n) return _G[n] end
