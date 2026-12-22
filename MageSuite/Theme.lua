-- Miami / synthwave look shared by all Mage addons.
-- Static art only (textures and lines created once): no OnUpdate, no per-frame cost.
MageSuite = MageSuite or {}
local T = {}
MageSuite.Theme = T

T.pink   = { 1.00, 0.18, 0.62 }
T.cyan   = { 0.15, 0.90, 1.00 }
T.mint   = { 0.20, 1.00, 0.75 }
T.orange = { 1.00, 0.70, 0.20 }
T.top    = { 0.17, 0.03, 0.32 }     -- deep purple sky
T.bottom = { 0.02, 0.00, 0.07 }     -- near black

function T.Enabled() return not (MageSuiteDB and MageSuiteDB.theme == false) end
function T.Animated() return not (MageSuiteDB and MageSuiteDB.animate == false) end
function T.SetAnimated(on)
  for f in pairs(T.skinned or {}) do if f.animDriver then f.animDriver:SetShown(on) end end
  if MageSuite.FirstClass and MageSuite.FirstClass.SetAnimated then MageSuite.FirstClass.SetAnimated(on) end
end

local function Gradient(tex, top, bottom, a)
  local ok = pcall(function()
    tex:SetColorTexture(1, 1, 1, 1)
    tex:SetGradient("VERTICAL", CreateColor(bottom[1], bottom[2], bottom[3], a or 1), CreateColor(top[1], top[2], top[3], a or 1))
  end)
  if not ok then tex:SetColorTexture((top[1] + bottom[1]) / 2, (top[2] + bottom[2]) / 2, (top[3] + bottom[3]) / 2, a or 1) end
end

-- neon title: cyan text with a hot pink drop shadow
function T.Title(fs)
  fs:SetTextColor(T.cyan[1], T.cyan[2], T.cyan[3])
  fs:SetShadowColor(T.pink[1], T.pink[2], T.pink[3], 1)
  fs:SetShadowOffset(2, -2)
end

-- Skin a BackdropTemplate window: gradient sky, sun with stripes, perspective grid, neon border.
function T.Skin(f)
  if f.themed then return end
  f.themed = true
  local W, H = f:GetWidth(), f:GetHeight()
  local art = {}
  f.art = art
  local function add(r) art[#art + 1] = r; return r end

  f:SetBackdrop({ edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 2 })
  f.borderRGB = T.pink
  f:SetBackdropBorderColor(T.pink[1], T.pink[2], T.pink[3], 1)

  -- sky
  f.bg = f.bg or f:CreateTexture(nil, "BACKGROUND")
  f.bg:ClearAllPoints(); f.bg:SetPoint("TOPLEFT", 2, -2); f.bg:SetPoint("BOTTOMRIGHT", -2, 2)
  f.bg:SetDrawLayer("BACKGROUND", 0)
  Gradient(f.bg, T.top, T.bottom, 1)

  local gh = math.min(170, H * 0.32)           -- height of the grid floor
  local hy = H - gh                            -- horizon, measured from the top
  local R = math.min(W * 0.17, H * 0.26)       -- sun radius
  local cy = hy - R * 0.25                     -- sun centre (a little above the horizon)

  -- sun (circle via mask), warm gradient
  local sun = add(f:CreateTexture(nil, "BACKGROUND", nil, 1))
  sun:SetSize(R * 2, R * 2); sun:SetPoint("CENTER", f, "TOPLEFT", W / 2, -cy)
  Gradient(sun, T.orange, T.pink, 0.55)
  local mask = f:CreateMaskTexture()
  mask:SetTexture("Interface\\CharacterFrame\\TempPortraitAlphaMask", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE")
  mask:SetAllPoints(sun)
  sun:AddMaskTexture(mask)
  -- sky-coloured stripes cut into the lower half of the sun
  for i = 1, 4 do
    local dy = R * (0.12 + i * 0.17)                         -- distance below the sun centre
    if dy < R then
      local y = cy + dy
      local t = y / H
      local bar = add(f:CreateTexture(nil, "BACKGROUND", nil, 2))
      bar:SetColorTexture(T.top[1] + (T.bottom[1] - T.top[1]) * t, T.top[2] + (T.bottom[2] - T.top[2]) * t,
                          T.top[3] + (T.bottom[3] - T.top[3]) * t, 1)
      bar:SetSize(2 * math.sqrt(R * R - dy * dy), 1 + i)
      bar:SetPoint("CENTER", f, "TOPLEFT", W / 2, -y)
    end
  end

  -- ground (hides the lower part of the sun) and glow line on the horizon
  local ground = add(f:CreateTexture(nil, "BACKGROUND", nil, 3))
  ground:SetPoint("TOPLEFT", f, "TOPLEFT", 2, -hy); ground:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", -2, 2)
  Gradient(ground, { 0.10, 0.01, 0.20 }, T.bottom, 1)
  local glow = add(f:CreateTexture(nil, "BACKGROUND", nil, 4))
  glow:SetColorTexture(T.pink[1], T.pink[2], T.pink[3], 0.9)
  glow:SetPoint("TOPLEFT", f, "TOPLEFT", 2, -hy); glow:SetPoint("TOPRIGHT", f, "TOPRIGHT", -2, -hy); glow:SetHeight(2)

  -- perspective grid (all coordinates inside the frame, so nothing needs clipping)
  local function line(x1, y1, x2, y2, c, a, th)
    local l = add(f:CreateLine(nil, "BACKGROUND", nil, 5))
    l:SetThickness(th or 1); l:SetColorTexture(c[1], c[2], c[3], a)
    l:SetStartPoint("TOPLEFT", f, x1, -y1); l:SetEndPoint("TOPLEFT", f, x2, -y2)
  end
  local bottom = H - 2
  for i = -4, 4 do
    local xb = W / 2 + i * (W / 8 - 0.5)
    local xh = W / 2 + i * (W / 8) * 0.16
    line(xh, hy + 2, xb, bottom, T.pink, 0.40)
  end
  -- horizontal lines scroll toward the viewer (driving toward the sun); static when animation is off
  local NH = 7
  local hl = {}
  for k = 1, NH do
    local l = add(f:CreateLine(nil, "BACKGROUND", nil, 5))
    l:SetThickness(1); l:SetColorTexture(T.pink[1], T.pink[2], T.pink[3], 1)
    l.anim = true
    hl[k] = l
  end
  f.winAlpha = 1
  local function Place(phase)
    for k = 1, NH do
      local t = (k - 1 + phase) / NH
      local y = hy + 2 + t * t * (gh - 4)
      local l = hl[k]
      l:SetStartPoint("TOPLEFT", f, 3, -y); l:SetEndPoint("TOPLEFT", f, W - 3, -y)
      l:SetAlpha((0.12 + 0.5 * t) * f.winAlpha)
    end
  end
  f.placeLines = Place
  Place(0)
  local drv = CreateFrame("Frame", nil, f)        -- its OnUpdate only runs while the window is visible
  local phase, acc = 0, 0
  drv:SetScript("OnUpdate", function(_, dt)
    acc = acc + dt
    if acc < 0.04 then return end                  -- ~25 updates per second
    phase = (phase + acc * 0.4) % 1; acc = 0
    Place(phase)
  end)
  f.animDriver = drv
  drv:SetShown(T.Animated())
  T.skinned = T.skinned or setmetatable({}, { __mode = "k" })
  T.skinned[f] = true

  -- dark scrim over the art below the title, so body text stays readable on top of sun and grid
  local scrim = add(f:CreateTexture(nil, "BACKGROUND", nil, 6))
  scrim:SetColorTexture(0.02, 0, 0.06, 0.45)
  scrim:SetPoint("TOPLEFT", f, "TOPLEFT", 2, -50); scrim:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", -2, 2)
  f:HookScript("OnShow", function() T.Touch(f) end)

  -- thin cyan line along the top edge
  local topline = add(f:CreateTexture(nil, "BORDER"))
  topline:SetColorTexture(T.cyan[1], T.cyan[2], T.cyan[3], 0.9)
  topline:SetPoint("TOPLEFT", 2, -2); topline:SetPoint("TOPRIGHT", -2, -2); topline:SetHeight(1)
end

-- window opacity (1 = fully solid)
function T.SetAlpha(f, a)
  if not f.themed then return end
  f.bg:SetAlpha(a)
  f.winAlpha = a
  for _, r in ipairs(f.art) do if not r.anim then r:SetAlpha(a) end end
  if f.placeLines then f.placeLines(0) end
  f:SetBackdropBorderColor(T.pink[1], T.pink[2], T.pink[3], math.max(a, 0.35))
end

-- Size a button to its text (never smaller than minW).
function T.Fit(b, minW, pad)
  local w = (b.GetTextWidth and b:GetTextWidth()) or 0
  b:SetWidth(math.max(minW or 0, math.ceil(w) + (pad or 22)))
end

-- Flat neon button: dark purple fill, pink border, cyan text, cyan glow on hover.
function T.Button(b)
  if b.neon then return end
  b.neon = true
  for _, k in ipairs({ "Left", "Middle", "Right", "LeftDisabled", "MiddleDisabled", "RightDisabled" }) do
    if b[k] then b[k]:Hide() end
  end
  pcall(function()
    b:SetNormalTexture(""); b:SetPushedTexture(""); b:SetDisabledTexture(""); b:SetHighlightTexture("")
  end)
  local bg = b:CreateTexture(nil, "BACKGROUND")
  bg:SetAllPoints(); bg:SetColorTexture(0.12, 0.02, 0.25, 1)
  local function edge(p1, p2, horizontal)
    local t = b:CreateTexture(nil, "BORDER")
    t:SetColorTexture(T.pink[1], T.pink[2], T.pink[3], 1)
    t:SetPoint(p1); t:SetPoint(p2)
    if horizontal then t:SetHeight(1) else t:SetWidth(1) end
  end
  edge("TOPLEFT", "TOPRIGHT", true); edge("BOTTOMLEFT", "BOTTOMRIGHT", true)
  edge("TOPLEFT", "BOTTOMLEFT", false); edge("TOPRIGHT", "BOTTOMRIGHT", false)
  local hl = b:CreateTexture(nil, "HIGHLIGHT")
  hl:SetAllPoints(); hl:SetColorTexture(T.cyan[1], T.cyan[2], T.cyan[3], 0.22)
  b:HookScript("OnMouseDown", function() bg:SetColorTexture(0.30, 0.05, 0.45, 1) end)
  b:HookScript("OnMouseUp", function() bg:SetColorTexture(0.12, 0.02, 0.25, 1) end)
  local fs = b:GetFontString()
  if fs then fs:SetTextColor(T.cyan[1], T.cyan[2], T.cyan[3]) end
end

-- Small neon close button (replaces the stock red X).
function T.CloseButton(parent)
  local c = CreateFrame("Button", nil, parent)
  c:SetSize(22, 22); c:SetPoint("TOPRIGHT", -6, -6)
  c:SetNormalFontObject("GameFontNormal")
  c:SetText("x")
  c:SetScript("OnClick", function() parent:Hide() end)
  T.Button(c)
  return c
end

-- Readability: give every FontString under a frame a dark outline (done once per string),
-- scheduled one frame later so freshly built widgets are included.
local done = setmetatable({}, { __mode = "k" })
local function Outline(frame)
  for _, r in ipairs({ frame:GetRegions() }) do
    if r.GetObjectType and r:GetObjectType() == "FontString" and not done[r] then
      done[r] = true
      local path, size, flags = r:GetFont()
      if path and not (flags and flags:find("OUTLINE")) then r:SetFont(path, size, (flags and flags ~= "" and (flags .. ",") or "") .. "OUTLINE") end
    end
  end
  for _, c in ipairs({ frame:GetChildren() }) do Outline(c) end
end
T.Outline = Outline
local scheduled = setmetatable({}, { __mode = "k" })
function T.Touch(f)
  if scheduled[f] then return end
  scheduled[f] = true
  C_Timer.After(0, function() scheduled[f] = nil; Outline(f) end)
end
