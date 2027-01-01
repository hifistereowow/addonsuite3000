-- Addon Suite 3000: "First Class" window style.
-- A sunset drive scene behind frosted glass panels, with animated palms, rays, road dashes, a mage in
-- a convertible and a sheep next to them. The pictures are in the Media folder (TGA, power-of-two).
--
-- MageSuite.lua builds the window with FC.Build() inside pcall: if anything here fails, the window falls
-- back to the Miami look. The animation is one OnUpdate on a child frame, so it only runs while the
-- window is open, and the "Animate the background" setting switches it off (the scene then stands still).
MageSuite = MageSuite or {}
local Suite = MageSuite
local FC = {}
Suite.FirstClass = FC

local D                                                   -- placement data (ThemeFCData.lua)
local FONT = STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF"

local PINK, CYAN, GOLD = { 1.00, 0.31, 0.63 }, { 0.435, 0.90, 0.94 }, { 1.00, 0.77, 0.42 }
local TXT, MUTED, DIM, ROW = { 0.965, 0.93, 1.0 }, { 0.725, 0.65, 0.85 }, { 0.66, 0.58, 0.78 }, { 0.87, 0.82, 0.95 }
FC.pink, FC.cyan, FC.gold, FC.txt, FC.muted, FC.dim = PINK, CYAN, GOLD, TXT, MUTED, DIM

-- window style: "firstclass" (default), "miami" or "plain"
function FC.Style()
  local db = MageSuiteDB
  if db and db.theme == false then return "plain" end
  if db and db.style == "miami" then return "miami" end
  return "firstclass"
end
function FC.Active() return Suite.FCData ~= nil and FC.Style() == "firstclass" end

---------------------------------------------------------------- small helpers
local LAYERS = { "BACKGROUND", "BORDER", "ARTWORK", "OVERLAY" }
-- the n-th texture of a frame, counted from the bottom (0..63)
local function Z(f, n, file)
  local t = f:CreateTexture(nil, LAYERS[math.floor(n / 16) + 1], nil, n % 16 - 8)
  if file then t:SetTexture(D.media .. file) end
  return t
end

local function Grad(t, orient, c1, a1, c2, a2)               -- min -> max (left -> right, or bottom -> top)
  local ok = pcall(function()
    t:SetColorTexture(1, 1, 1, 1)
    t:SetGradient(orient, CreateColor(c1[1], c1[2], c1[3], a1), CreateColor(c2[1], c2[2], c2[3], a2))
  end)
  if not ok then t:SetColorTexture((c1[1] + c2[1]) / 2, (c1[2] + c2[2]) / 2, (c1[3] + c2[3]) / 2, (a1 + a2) / 2) end
end

-- a horizontal line made of gradient pieces: stops = { {fraction, color, alpha}, ... }
local function GLine(parent, anchor, x, y, w, stops, layer, sub)
  for i = 1, #stops - 1 do
    local s0, s1 = stops[i], stops[i + 1]
    local t = parent:CreateTexture(nil, layer or "ARTWORK", nil, sub or 3)
    t:SetPoint("TOPLEFT", anchor, "TOPLEFT", x + s0[1] * w, -y)
    t:SetSize((s1[1] - s0[1]) * w, 1)
    Grad(t, "HORIZONTAL", s0[2], s0[3], s1[2], s1[3])
  end
end

-- A rounded shape drawn as 9 pieces of one 64x64 picture. c = corner size in px, out = how far the shape
-- reaches beyond its parent (for glows), edgeOnly = no centre piece (rings, glows).
local function Slice(parent, file, layer, sub, c, out, edgeOnly)
  local o = { p = {} }
  local e = 1 / 64
  local function piece(l, r, t, b)
    local tx = parent:CreateTexture(nil, layer, nil, sub)
    tx:SetTexture(D.media .. file)
    tx:SetTexCoord(l, r, t, b)
    o.p[#o.p + 1] = tx
    return tx
  end
  out = out or 0
  local tl = piece(0, .5, 0, .5);   tl:SetSize(c, c); tl:SetPoint("TOPLEFT", parent, "TOPLEFT", -out, out)
  local tr = piece(.5, 1, 0, .5);   tr:SetSize(c, c); tr:SetPoint("TOPRIGHT", parent, "TOPRIGHT", out, out)
  local bl = piece(0, .5, .5, 1);   bl:SetSize(c, c); bl:SetPoint("BOTTOMLEFT", parent, "BOTTOMLEFT", -out, -out)
  local br = piece(.5, 1, .5, 1);   br:SetSize(c, c); br:SetPoint("BOTTOMRIGHT", parent, "BOTTOMRIGHT", out, -out)
  local t = piece(.5, .5 + e, 0, .5);  t:SetPoint("TOPLEFT", tl, "TOPRIGHT");     t:SetPoint("BOTTOMRIGHT", tr, "BOTTOMLEFT")
  local b = piece(.5, .5 + e, .5, 1);  b:SetPoint("TOPLEFT", bl, "TOPRIGHT");     b:SetPoint("BOTTOMRIGHT", br, "BOTTOMLEFT")
  local l = piece(0, .5, .5, .5 + e);  l:SetPoint("TOPLEFT", tl, "BOTTOMLEFT");   l:SetPoint("BOTTOMRIGHT", bl, "TOPRIGHT")
  local r = piece(.5, 1, .5, .5 + e);  r:SetPoint("TOPLEFT", tr, "BOTTOMLEFT");   r:SetPoint("BOTTOMRIGHT", br, "TOPRIGHT")
  if not edgeOnly then
    local m = piece(.5, .5 + e, .5, .5 + e); m:SetPoint("TOPLEFT", tl, "BOTTOMRIGHT"); m:SetPoint("BOTTOMRIGHT", br, "TOPLEFT")
  end
  function o.Color(r_, g_, b_, a_) for _, x in ipairs(o.p) do x:SetVertexColor(r_, g_, b_, a_ or 1) end end
  function o.ColorT(col, a_) o.Color(col[1], col[2], col[3], a_) end
  function o.Show(on) for _, x in ipairs(o.p) do x:SetShown(on) end end
  function o.Blend(mode) for _, x in ipairs(o.p) do x:SetBlendMode(mode) end end
  return o
end
FC.Slice = function(...) return Slice(...) end

-- soft glow behind a rounded shape (corner radius c, glow reaches c beyond the shape)
local function Glow(parent, layer, sub, c)
  local g = Slice(parent, "fc_glow.tga", layer, sub, 2 * c, c, true)
  local color = g.Color
  g.Color = function(r, gg, b, a) color(r, gg, b, (a or 1) * 0.5) end      -- picture is 1.0 at the edge, a CSS shadow is 0.5
  return g
end

local function Font(fs, size, flags) fs:SetFont(FONT, size, flags or "") end
FC.Font = Font
FC.Grad, FC.GLine = Grad, GLine

---------------------------------------------------------------- animation maths (window pixels, y down)
local function ease(x) return x * x * (3 - 2 * x) end
local function wave(t, period, delay)                         -- 0 -> 1 -> 0, eased, like "ease-in-out" keyframes at 0/50/100 %
  if delay then t = t - delay; if t < 0 then return 0 end end
  local u = (t / period) % 1
  if u < 0.5 then return ease(u * 2) end
  return ease(2 - u * 2)
end
local function lerp(a, b, x) return a + (b - a) * x end

-- where a destination point came from: undo the translation, then the outer rotation, then the inner one
local function inv(X, Y, dx, dy, a1, p1x, p1y, a2, p2x, p2y)
  X, Y = X - dx, Y - dy
  if a2 and a2 ~= 0 then
    local r = math.rad(a2); local c, s = math.cos(r), math.sin(r)
    local vx, vy = X - p2x, Y - p2y
    X, Y = p2x + c * vx + s * vy, p2y - s * vx + c * vy
  end
  if a1 and a1 ~= 0 then
    local r = math.rad(a1); local c, s = math.cos(r), math.sin(r)
    local vx, vy = X - p1x, Y - p1y
    X, Y = p1x + c * vx + s * vy, p1y - s * vx + c * vy
  end
  return X, Y
end

-- Draw sprite s rotated by a1 degrees (clockwise) about P1, then by a2 about P2, then moved by (dx, dy).
-- Done with texture coordinates, so the quad stays put (the pictures carry a transparent margin for this).
local function Pose(s, dx, dy, a1, p1x, p1y, a2, p2x, p2y)
  local x0, y0, x1, y1 = s.x, s.y, s.x + s.w, s.y + s.h
  local ax, ay = inv(x0, y0, dx, dy, a1, p1x, p1y, a2, p2x, p2y)
  local bx, by = inv(x0, y1, dx, dy, a1, p1x, p1y, a2, p2x, p2y)
  local cx, cy = inv(x1, y0, dx, dy, a1, p1x, p1y, a2, p2x, p2y)
  local ex, ey = inv(x1, y1, dx, dy, a1, p1x, p1y, a2, p2x, p2y)
  local ku, kv = s.uw / s.w, s.vh / s.h
  local u0, v0 = s.u0, s.v0
  s.tex:SetTexCoord(u0 + (ax - s.x) * ku, v0 + (ay - s.y) * kv, u0 + (bx - s.x) * ku, v0 + (by - s.y) * kv,
                    u0 + (cx - s.x) * ku, v0 + (cy - s.y) * kv, u0 + (ex - s.x) * ku, v0 + (ey - s.y) * kv)
end

local function Sprite(parent, n, key, blend, alpha, ov)
  local d = D[key]
  if ov then d = { file = d.file, x = ov.x, y = ov.y, w = ov.w, h = ov.h, cols = d.cols, rows = d.rows, n = d.n } end   -- same picture, other place / size
  local t = Z(parent, n, d.file .. ".tga")
  t:SetSize(d.w, d.h)
  t:SetPoint("TOPLEFT", parent, "TOPLEFT", d.x, -d.y)
  if blend then t:SetBlendMode(blend) end
  if alpha then t:SetAlpha(alpha) end
  return { tex = t, x = d.x, y = d.y, w = d.w, h = d.h, cols = d.cols, rows = d.rows, count = d.n,
           u0 = 0, v0 = 0, uw = 1, vh = 1 }
end

local function Cell(s, k)                                     -- pick frame k (0-based) of a sprite sheet
  local cols, rows = s.cols or 1, s.rows or 1
  s.uw, s.vh = 1 / cols, 1 / rows
  s.u0, s.v0 = (k % cols) / cols, math.floor(k / cols) / rows
end

-- frosted glass panel: the picture, a pink glow, a pink frame and a neon hairline along the top edge
local function Panel(glass, stage, base, key, c1, c2)
  local d = D[key]
  local pf = CreateFrame("Frame", nil, glass)
  pf:SetPoint("TOPLEFT", stage, "TOPLEFT", d.x, -d.y); pf:SetSize(d.w, d.h); pf:SetFrameLevel(base + 5)
  local t = pf:CreateTexture(nil, "BACKGROUND", nil, -4)
  t:SetTexture(D.media .. d.file .. ".tga"); t:SetAllPoints(pf)
  local gl = Slice(pf, "fc_panel_glow.tga", "BACKGROUND", -8, 32, 24, true); gl.Color(1, 0.235, 0.63, 0.22 * 0.5)
  local rg = Slice(pf, "fc_panel_ring.tga", "BORDER", 1, 32, 24, true);      rg.Color(PINK[1], PINK[2], PINK[3], 0.6)
  GLine(pf, pf, 0, 0, d.w, { { 0.05, c1, 0 }, { 0.33, c1, 1 }, { 0.66, c2, 1 }, { 0.95, c2, 0 } }, "ARTWORK", 3)
  return pf
end

-- header line under the title (at y, 57 unless given) and the window border (drawn on top of everything painted)
local function Chrome(frame, base, w, y)
  local chrome = CreateFrame("Frame", nil, frame)
  chrome:SetAllPoints(frame); chrome:SetFrameLevel(base + 6)
  GLine(chrome, frame, 20, y or 57, w - 40, { { 0, PINK, 0 }, { 0.18, PINK, 0.8 }, { 0.82, CYAN, 0.8 }, { 1, CYAN, 0 } })
  local function Edge(p1, p2, x1, y1, x2, y2, ew, eh, c, a)
    local t = chrome:CreateTexture(nil, "OVERLAY", nil, 6)
    t:SetColorTexture(c[1], c[2], c[3], a)
    t:SetPoint(p1, frame, p1, x1, y1); t:SetPoint(p2, frame, p2, x2, y2)
    if ew then t:SetWidth(ew) end
    if eh then t:SetHeight(eh) end
    return t
  end
  Edge("TOPLEFT", "TOPRIGHT", 0, 0, 0, 0, nil, 2, PINK, 1)
  Edge("BOTTOMLEFT", "BOTTOMRIGHT", 0, 0, 0, 0, nil, 2, PINK, 1)
  Edge("TOPLEFT", "BOTTOMLEFT", 0, 0, 0, 0, 2, nil, PINK, 1)
  Edge("TOPRIGHT", "BOTTOMRIGHT", 0, 0, 0, 0, 2, nil, PINK, 1)
  Edge("TOPLEFT", "TOPRIGHT", 2, -2, -2, -2, nil, 1, CYAN, 0.45)
  Edge("BOTTOMLEFT", "BOTTOMRIGHT", 2, 2, -2, 2, nil, 1, CYAN, 0.45)
  Edge("TOPLEFT", "BOTTOMLEFT", 2, -2, 2, 2, 1, nil, CYAN, 0.45)
  Edge("TOPRIGHT", "BOTTOMRIGHT", -2, -2, -2, 2, 1, nil, CYAN, 0.45)
  local glowC = { 1, 0.235, 0.63 }
  local g1 = Edge("TOPLEFT", "TOPRIGHT", 3, -3, -3, -3, nil, 34, glowC, 1);     Grad(g1, "VERTICAL", glowC, 0, glowC, 0.25)
  local g2 = Edge("BOTTOMLEFT", "BOTTOMRIGHT", 3, 3, -3, 3, nil, 34, glowC, 1); Grad(g2, "VERTICAL", glowC, 0.25, glowC, 0)
  local g3 = Edge("TOPLEFT", "BOTTOMLEFT", 3, -3, 3, 3, 34, nil, glowC, 1);     Grad(g3, "HORIZONTAL", glowC, 0.25, glowC, 0)
  local g4 = Edge("TOPRIGHT", "BOTTOMRIGHT", -3, -3, -3, 3, 34, nil, glowC, 1); Grad(g4, "HORIZONTAL", glowC, 0, glowC, 0.25)
  return chrome
end

-- neon title flicker: brightness factor 0.7 .. 1 for time t (a short double flicker every 7 seconds)
local function Flicker(t)
  local u = (t / 7) % 1
  local f = 1
  if u >= 0.18 and u < 0.20 then f = lerp(1, 0.78, (u - 0.18) / 0.02)
  elseif u >= 0.20 and u < 0.21 then f = lerp(0.78, 0.95, (u - 0.20) / 0.01)
  elseif u >= 0.21 and u < 0.22 then f = lerp(0.95, 1, (u - 0.21) / 0.01)
  elseif u >= 0.62 and u < 0.63 then f = lerp(1, 0.7, (u - 0.62) / 0.01)
  elseif u >= 0.63 and u < 0.64 then f = lerp(0.7, 1, (u - 0.63) / 0.01) end
  return f
end

-- drifting soft lights: list = { {x, y, size, r, g, b, alpha, period, delay}, ... }. Returns the next free texture number and
-- the function that moves them for time t (they rise `amp` px, 9 unless given, and fall back).
local function MakeBlobs(art, n, list, amp)
  amp = amp or 9
  local blobs = {}
  for _, b in ipairs(list) do
    local t = Z(art, n, "fc_blob.tga"); n = n + 1
    t:SetSize(b[3], b[3]); t:SetBlendMode("ADD"); t:SetVertexColor(b[4], b[5], b[6], b[7])
    blobs[#blobs + 1] = { tex = t, x = b[1], y = b[2], period = b[8], delay = b[9] }
  end
  return n, function(t)
    for _, b in ipairs(blobs) do
      local w = wave(t, b.period, b.delay)
      b.tex:ClearAllPoints(); b.tex:SetPoint("TOPLEFT", art, "TOPLEFT", b.x, -(b.y - amp * w))
      b.tex:SetAlpha(lerp(0.55, 1, w))
    end
  end
end

---------------------------------------------------------------- the window
-- layout of the pieces MageSuite.lua puts on top of the art
FC.W, FC.H = 780, 600
-- vis: rows that fit in the glass panel; more rows scroll (MageSuite.lua)
FC.LIST = { x = 28, y = 97, w = 184, h = 32, gap = 3, vis = 8 }
-- The scroll pane is a little larger than the visible text column (inset / top) so the glow of buttons that sit at its edge is not cut off.
FC.PANE = { x = 238, y = 75, w = 500, right = 42, bottom = 224, inset = 14, top = 6 }

local function Build(frame)
  D = Suite.FCData
  local base = frame:GetFrameLevel()
  local ui = { W = 780, H = 600, level = base + 8, base = base }
  FC.partial = ui
  frame:SetSize(780, 600)
  pcall(frame.SetBackdrop, frame, nil)
  if frame.bg then frame.bg:Hide() end
  ui.made = {}

  -- everything painted lives in `stage`, which clips to the window
  local stage = CreateFrame("Frame", nil, frame)
  stage:SetAllPoints(frame); stage:SetFrameLevel(base + 1); stage:SetClipsChildren(true)
  ui.made[#ui.made + 1] = stage
  Sprite(stage, 0, "bg_top")
  Sprite(stage, 1, "bg_bot")

  -- sun rays: a clip frame cuts them off at the horizon
  local rayClip = CreateFrame("Frame", nil, stage)
  rayClip:SetPoint("TOPLEFT", stage, "TOPLEFT", 0, 0); rayClip:SetSize(780, 532)
  rayClip:SetFrameLevel(base + 2); rayClip:SetClipsChildren(true)
  local rayHold = CreateFrame("Frame", nil, rayClip)
  rayHold:SetPoint("TOPLEFT", stage, "TOPLEFT", 0, 0); rayHold:SetSize(780, 600); rayHold:SetFrameLevel(base + 3)
  local rays = Sprite(rayHold, 0, "rays", "ADD", 0.6)

  -- the scene, bottom to top
  local art = CreateFrame("Frame", nil, stage)
  art:SetAllPoints(stage); art:SetFrameLevel(base + 4)
  local n = 0
  local function A(key, blend, alpha) local s = Sprite(art, n, key, blend, alpha); n = n + 1; return s end
  local dashes = A("dashes", "ADD")
  local pml, pmr = A("palm_ml"), A("palm_mr")
  A("road_spill", "ADD")
  A("car_back")
  local mage, scarf, hat = A("mage"), A("scarf"), A("hat")
  local sheep = A("sheep")
  A("car_front")
  local tail, star = A("tail_glow", "ADD"), A("star_glow", "ADD")
  local plt, plc, prt, prc = A("palm_l_trunk"), A("palm_l_crown"), A("palm_r_trunk"), A("palm_r_crown")
  local moveBlobs
  n, moveBlobs = MakeBlobs(art, n, {
    { 96, 468, 34, 1.0, 0.43, 0.75, 0.50, 6, 0 },
    { 620, 452, 46, 0.43, 0.90, 0.94, 0.38, 8, 1 },
    { 176, 540, 22, 1.0, 0.75, 0.47, 0.55, 5, 2 },
    { 572, 548, 26, 1.0, 0.43, 0.75, 0.50, 7, 0.5 },
  })
  local title = A("title", "ADD")

  -- frosted glass panels with a pink frame, a glow and a neon hairline
  local glass = CreateFrame("Frame", nil, stage)
  glass:SetAllPoints(stage); glass:SetFrameLevel(base + 5)
  ui.listPanel = Panel(glass, stage, base, "glass_l", PINK, CYAN)
  ui.panePanel = Panel(glass, stage, base, "glass_r", CYAN, PINK)
  local cap = ui.listPanel:CreateFontString(nil, "OVERLAY")            -- small caption above the addon list
  Font(cap, 10, ""); cap:SetPoint("TOPLEFT", ui.listPanel, "TOPLEFT", 14, -12)
  cap:SetTextColor(MUTED[1], MUTED[2], MUTED[3]); cap:SetText("A D D O N S")

  -- header line, window border (drawn on top of everything painted)
  local chrome = Chrome(frame, base, 780)
  ui.made[#ui.made + 1] = chrome

  -- scroll indicator at the right edge of the options panel
  local sb = CreateFrame("Frame", nil, frame)
  sb:SetPoint("TOPLEFT", frame, "TOPLEFT", 752, -80); sb:SetSize(3, 294); sb:SetFrameLevel(base + 7)
  local track = sb:CreateTexture(nil, "BACKGROUND"); track:SetAllPoints(sb); track:SetColorTexture(1, 1, 1, 0.08)
  local thumb = sb:CreateTexture(nil, "ARTWORK"); Grad(thumb, "VERTICAL", CYAN, 1, PINK, 1)
  thumb:SetPoint("TOPLEFT", sb, "TOPLEFT", 0, 0); thumb:SetSize(3, 100)
  sb:Hide()
  ui.made[#ui.made + 1] = sb
  function ui.SetScroll(scrollY, contentH, paneH)
    if contentH <= paneH + 1 then sb:Hide(); return end
    sb:Show()
    local th = math.max(24, 294 * paneH / contentH)
    local maxS = contentH - paneH
    thumb:SetHeight(th)
    thumb:ClearAllPoints(); thumb:SetPoint("TOPLEFT", sb, "TOPLEFT", 0, -((294 - th) * math.min(1, scrollY / maxS)))
  end

  -- scroll indicator at the right edge of the addon list (first visible row, number of rows, rows that fit)
  local lh = FC.LIST.vis * (FC.LIST.h + FC.LIST.gap) - FC.LIST.gap
  local lsb = CreateFrame("Frame", nil, frame)
  lsb:SetPoint("TOPLEFT", frame, "TOPLEFT", FC.LIST.x + FC.LIST.w + 2, -FC.LIST.y); lsb:SetSize(3, lh); lsb:SetFrameLevel(base + 10)
  local ltrack = lsb:CreateTexture(nil, "BACKGROUND"); ltrack:SetAllPoints(lsb); ltrack:SetColorTexture(1, 1, 1, 0.08)
  local lthumb = lsb:CreateTexture(nil, "ARTWORK"); Grad(lthumb, "VERTICAL", CYAN, 1, PINK, 1)
  lthumb:SetPoint("TOPLEFT", lsb, "TOPLEFT", 0, 0); lthumb:SetSize(3, 100)
  lsb:Hide()
  ui.made[#ui.made + 1] = lsb
  ui.listBar = lsb; lsb.thumb = lthumb
  function ui.SetListScroll(first, total, vis)
    if total <= vis then lsb:Hide(); return end
    lsb:Show()
    local th = math.max(24, lh * vis / total)
    lthumb:SetHeight(th)
    lthumb:ClearAllPoints(); lthumb:SetPoint("TOPLEFT", lsb, "TOPLEFT", 0, -((lh - th) * (first - 1) / (total - vis)))
  end

  -- animation ---------------------------------------------------------------
  local function Animate(t)
    Pose(rays, 0, 0, (t * 360 / 220) % 360, 390, 468)
    local k = math.floor((t / 0.65 % 1) * 8); if k > 7 then k = 7 end
    dashes.tex:SetTexCoord(0, 1, k / 8, (k + 1) / 8)
    Pose(pml, 0, 0, lerp(-0.7, 0.8, wave(t, 8)), 104, 566)
    Pose(pmr, 0, 0, lerp(-0.7, 0.8, wave(t, 9.5)), 676, 566)
    local bob = -1.2 * wave(t, 1.7)
    Pose(mage, 0, bob)
    k = math.floor((t / 0.55 % 1) * 6); if k > 5 then k = 5 end
    Cell(scarf, k); Pose(scarf, 0, bob)
    Pose(hat, 0, bob, lerp(-2.2, 2.6, wave(t, 2.8)), 328, 467)
    local ws = wave(t, 1.9, 0.3)
    Pose(sheep, 0, -1.8 * ws, 1.1 * ws, 451.5, 521.5)
    tail.tex:SetAlpha(lerp(0.8, 1, wave(t, 2.4)))
    local wt = wave(t, 1.8)
    star.tex:SetAlpha(lerp(0.45, 1, wt))
    local sc = lerp(0.8, 1.12, wt); local m = 0.5 / sc
    star.tex:SetTexCoord(0.5 - m, 0.5 + m, 0.5 - m, 0.5 + m)
    local gl, gc = wave(t, 10), lerp(-1.5, 1.7, wave(t, 5.5))
    Pose(plt, 0, 0, lerp(-0.7, 0.8, gl), 14, 616)
    Pose(plc, 0, 0, gc, 76.5, 116, lerp(-0.7, 0.8, gl), 14, 616)
    local gr, grc = wave(t, 11), lerp(-1.5, 1.7, wave(t, 6.5))
    Pose(prt, 0, 0, lerp(-0.7, 0.8, gr), 766, 616)
    Pose(prc, 0, 0, grc, 703.5, 116, lerp(-0.7, 0.8, gr), 766, 616)
    moveBlobs(t)
    title.tex:SetAlpha(Flicker(t))
  end
  ui.Animate = Animate
  Animate(0)

  local drv = CreateFrame("Frame", nil, frame)
  local t, acc = 0, 0
  drv:SetScript("OnUpdate", function(_, dt)
    acc = acc + dt
    if acc < 0.033 then return end
    t = t + acc; acc = 0
    Animate(t)
  end)
  ui.driver = drv
  drv:SetShown(Suite.Theme == nil or Suite.Theme.Animated())
  frame.animDriver = drv
  return ui
end

function FC.Build(frame)
  FC.partial = nil
  local ok, res = pcall(Build, frame)
  if ok then FC.ui = res; return res end
  FC.error = tostring(res)
  if FC.partial then for _, f in ipairs(FC.partial.made) do pcall(f.Hide, f) end end      -- leave nothing half drawn behind
  FC.partial = nil
  return nil, FC.error
end

---------------------------------------------------------------- Dungeon Upgrades window (860 x 650)
-- The same drive scene in a wider, taller window: neon title on top, one big glass table for the list, and the
-- road with the convertible along the bottom edge. Pictures of the main window are reused (the car is scaled down).
-- DungeonUpgrades.lua puts its buttons, texts and rows where FC.DU says, on top of this art.
FC.DU = {
  W = 860, H = 650,
  panel = { x = 16, y = 66, w = 828, h = 448 },
  tools = 78,                                       -- y of the row of buttons
  status = 111, heads = 129, line = 146,            -- status text, column titles, hairline under them
  rows = { x = 26, y = 150, w = 808, h = 22, count = 16 },
}

-- opt (optional) lets other windows reuse the same scene: layout = the table with W, H, panel, rows (FC.DU by default),
-- title = the neon sign picture ("du_title"), partial = where the half built window is kept for clean up.
local function BuildDU(frame, opt)
  D = Suite.FCData
  opt = opt or {}
  local titleKey, partialKey = opt.title or "du_title", opt.partial or "partialDU"
  for _, k in ipairs({ "du_bg_top", "du_bg_bot", "du_glass", titleKey }) do
    if not D[k] then error("picture " .. k .. " is missing (is the Media folder up to date?)") end
  end
  local M = opt.layout or FC.DU
  local base = frame:GetFrameLevel()
  local ui = { W = M.W, H = M.H, level = base + 8, base = base, made = {} }
  FC[partialKey] = ui
  frame:SetSize(M.W, M.H)
  pcall(frame.SetBackdrop, frame, nil)
  if frame.bg then frame.bg:Hide() end

  local stage = CreateFrame("Frame", nil, frame)
  stage:SetAllPoints(frame); stage:SetFrameLevel(base + 1); stage:SetClipsChildren(true)
  ui.made[#ui.made + 1] = stage
  Sprite(stage, 0, "du_bg_top")
  Sprite(stage, 1, "du_bg_bot")

  local art = CreateFrame("Frame", nil, stage)
  art:SetAllPoints(stage); art:SetFrameLevel(base + 4)
  local n = 0
  local function A(key, blend, ov) local s_ = Sprite(art, n, key, blend, nil, ov); n = n + 1; return s_ end
  -- The convertible of the main window at 62 %, standing on the horizon (y = 601) in the middle of the road.
  -- (x, y) in main window pixels -> pixels of this window.
  local K, CX, CT = 0.62, 430, 566
  local function ct(x, y) return CX + (x - 390) * K, CT + (y - 475) * K end
  local function car(key)
    local d = D[key]; local x, y = ct(d.x, d.y)
    return { x = x, y = y, w = d.w * K, h = d.h * K }
  end
  -- the road picture is 780 x 69 in the main window, here 860 x 49 (the lines still run to the same vanishing point)
  local dashes = A("dashes", "ADD", { x = 0, y = 601, w = 860, h = 49 })
  A("road_spill", "ADD", { x = 0, y = 619.5, w = 860, h = 30.5 })
  A("car_back", nil, car("car_back"))
  local mage, scarf, hat = A("mage", nil, car("mage")), A("scarf", nil, car("scarf")), A("hat", nil, car("hat"))
  local sheep = A("sheep", nil, car("sheep"))
  A("car_front", nil, car("car_front"))
  local tail, star = A("tail_glow", "ADD", car("tail_glow")), A("star_glow", "ADD", car("star_glow"))
  -- the palms at both edges: trunks reach 50 px further down than in the main window, the right pair sits 80 px further right
  local TX, TY = 80, 50
  local function palm(key, dx, dh) local d = D[key]; return { x = d.x + dx, y = d.y, w = d.w, h = d.h + dh } end
  local plt, plc = A("palm_l_trunk", nil, palm("palm_l_trunk", 0, TY)), A("palm_l_crown", nil, palm("palm_l_crown", 0, 0))
  local prt, prc = A("palm_r_trunk", nil, palm("palm_r_trunk", TX, TY)), A("palm_r_crown", nil, palm("palm_r_crown", TX, 0))
  local moveBlobs
  n, moveBlobs = MakeBlobs(art, n, {
    { 112, 548, 30, 1.0, 0.43, 0.75, 0.50, 6, 0 },
    { 744, 534, 40, 0.43, 0.90, 0.94, 0.38, 8, 1 },
    { 236, 612, 20, 1.0, 0.75, 0.47, 0.55, 5, 2 },
    { 626, 604, 24, 1.0, 0.43, 0.75, 0.50, 7, 0.5 },
  })
  local title = A(titleKey, "ADD")

  -- the glass table under the list, with a second hairline below the column titles
  local glass = CreateFrame("Frame", nil, stage)
  glass:SetAllPoints(stage); glass:SetFrameLevel(base + 5)
  local pf = Panel(glass, stage, base, "du_glass", PINK, CYAN)
  ui.panel = pf
  if M.line then
    GLine(pf, pf, 12, M.line - M.panel.y, M.panel.w - 24, { { 0, PINK, 0 }, { 0.06, PINK, 0.5 }, { 0.94, CYAN, 0.5 }, { 1, CYAN, 0 } }, "ARTWORK", 3)
  end

  local chrome = Chrome(frame, base, M.W)
  ui.made[#ui.made + 1] = chrome

  -- scroll indicator at the right end of the list
  local sh = M.rows.h * M.rows.count
  local sb = CreateFrame("Frame", nil, frame)
  sb:SetPoint("TOPLEFT", frame, "TOPLEFT", M.rows.x + M.rows.w + 4, -M.rows.y); sb:SetSize(3, sh); sb:SetFrameLevel(base + 7)
  local track = sb:CreateTexture(nil, "BACKGROUND"); track:SetAllPoints(sb); track:SetColorTexture(1, 1, 1, 0.08)
  local thumb = sb:CreateTexture(nil, "ARTWORK"); Grad(thumb, "VERTICAL", CYAN, 1, PINK, 1)
  thumb:SetPoint("TOPLEFT", sb, "TOPLEFT", 0, 0); thumb:SetSize(3, 100)
  sb:Hide()
  ui.made[#ui.made + 1] = sb
  -- first = number of rows scrolled away, total = rows in the list, visible = rows on screen
  function ui.SetScroll(first, total, visible)
    if total <= visible then sb:Hide(); return end
    sb:Show()
    local th = math.max(24, sh * visible / total)
    thumb:SetHeight(th)
    thumb:ClearAllPoints(); thumb:SetPoint("TOPLEFT", sb, "TOPLEFT", 0, -((sh - th) * math.min(1, first / (total - visible))))
  end

  -- window opacity: the picture fades, the texts and buttons stay
  function ui.SetAlpha(a)
    stage:SetAlpha(a); glass:SetAlpha(a); chrome:SetAlpha(math.max(a, 0.35)); sb:SetAlpha(math.max(a, 0.5))
  end

  local function Animate(t)
    local k = math.floor((t / 0.65 % 1) * 8); if k > 7 then k = 7 end
    dashes.tex:SetTexCoord(0, 1, k / 8, (k + 1) / 8)
    local bob = -1.2 * K * wave(t, 1.7)
    Pose(mage, 0, bob)
    k = math.floor((t / 0.55 % 1) * 6); if k > 5 then k = 5 end
    Cell(scarf, k); Pose(scarf, 0, bob)
    local hx, hy = ct(328, 467)
    Pose(hat, 0, bob, lerp(-2.2, 2.6, wave(t, 2.8)), hx, hy)
    local ws = wave(t, 1.9, 0.3)
    local sx, sy = ct(451.5, 521.5)
    Pose(sheep, 0, -1.8 * K * ws, 1.1 * ws, sx, sy)
    tail.tex:SetAlpha(lerp(0.8, 1, wave(t, 2.4)))
    local wt = wave(t, 1.8)
    star.tex:SetAlpha(lerp(0.45, 1, wt))
    local sc = lerp(0.8, 1.12, wt); local m = 0.5 / sc
    star.tex:SetTexCoord(0.5 - m, 0.5 + m, 0.5 - m, 0.5 + m)
    local gl, gc = wave(t, 10), lerp(-1.5, 1.7, wave(t, 5.5))
    Pose(plt, 0, 0, lerp(-0.7, 0.8, gl), 14, 616 + TY)
    Pose(plc, 0, 0, gc, 76.5, 116, lerp(-0.7, 0.8, gl), 14, 616 + TY)
    local gr, grc = wave(t, 11), lerp(-1.5, 1.7, wave(t, 6.5))
    Pose(prt, 0, 0, lerp(-0.7, 0.8, gr), 766 + TX, 616 + TY)
    Pose(prc, 0, 0, grc, 703.5 + TX, 116, lerp(-0.7, 0.8, gr), 766 + TX, 616 + TY)
    moveBlobs(t)
    title.tex:SetAlpha(Flicker(t))
  end
  ui.Animate = Animate
  Animate(0)

  local drv = CreateFrame("Frame", nil, frame)
  local t, acc = 0, 0
  drv:SetScript("OnUpdate", function(_, dt)
    acc = acc + dt
    if acc < 0.033 then return end
    t = t + acc; acc = 0
    Animate(t)
  end)
  ui.driver = drv
  drv:SetShown(Suite.Theme == nil or Suite.Theme.Animated())
  return ui
end

-- Same contract as FC.Build: returns the window pieces, or nil and the error text (nothing half drawn stays visible).
function FC.BuildDU(frame)
  FC.partialDU = nil
  local ok, res = pcall(BuildDU, frame)
  if ok then FC.duUI = res; return res end
  FC.duError = tostring(res)
  if FC.partialDU then for _, f in ipairs(FC.partialDU.made) do pcall(f.Hide, f) end end
  FC.partialDU = nil
  return nil, FC.duError
end

---------------------------------------------------------------- Mage Library window (860 x 650)
-- The Dungeon Upgrades scene and glass table with its own neon sign. MageLibrary.lua puts the bookcase on the left of the
-- table and the progress, rewards and the list of missing books on the right. The list sits at rows (its scroll indicator
-- is drawn at the right end, like in the Dungeon Upgrades window).
FC.ML = {
  W = 860, H = 650,
  panel = { x = 16, y = 66, w = 828, h = 448 },
  rows = { x = 436, y = 312, w = 388, h = 20, count = 9 },
}

-- Same contract as FC.BuildDU.
function FC.BuildML(frame)
  FC.partialML = nil
  local ok, res = pcall(BuildDU, frame, { layout = FC.ML, title = "ml_title", partial = "partialML" })
  if ok then FC.mlUI = res; return res end
  FC.mlError = tostring(res)
  if FC.partialML then for _, f in ipairs(FC.partialML.made) do pcall(f.Hide, f) end end
  FC.partialML = nil
  return nil, FC.mlError
end

---------------------------------------------------------------- Mage Reagents window (860 x 650)
-- The same scene and glass table with the neon sign "Mage Reagents". MageReagents.lua puts the heading and the tools at the top
-- of the table, the column titles under them, and the list of reagents at rows (its scroll indicator is drawn at the right end).
FC.MR = {
  W = 860, H = 650,
  panel = { x = 16, y = 66, w = 828, h = 448 },
  line = 149,                                       -- hairline under the column titles (y in the window)
  rows = { x = 26, y = 154, w = 792, h = 26, count = 11 },
}

-- Same contract as FC.BuildDU.
function FC.BuildMR(frame)
  FC.partialMR = nil
  local ok, res = pcall(BuildDU, frame, { layout = FC.MR, title = "mr_title", partial = "partialMR" })
  if ok then FC.mrUI = res; return res end
  FC.mrError = tostring(res)
  if FC.partialMR then for _, f in ipairs(FC.partialMR.made) do pcall(f.Hide, f) end end
  FC.partialMR = nil
  return nil, FC.mrError
end

---------------------------------------------------------------- Paladin Reagents window (860 x 650)
-- The same scene and glass table with the neon sign "Paladin Reagents". PaladinReagents.lua puts the heading and the tools at the top
-- of the table, the column titles under them, and the list of reagents at rows (its scroll indicator is drawn at the right end).
FC.PR = {
  W = 860, H = 650,
  panel = { x = 16, y = 66, w = 828, h = 448 },
  line = 149,                                       -- hairline under the column titles (y in the window)
  rows = { x = 26, y = 154, w = 792, h = 26, count = 11 },
}

-- Same contract as FC.BuildDU.
function FC.BuildPR(frame)
  FC.partialPR = nil
  local ok, res = pcall(BuildDU, frame, { layout = FC.PR, title = "pr_title", partial = "partialPR" })
  if ok then FC.prUI = res; return res end
  FC.prError = tostring(res)
  if FC.partialPR then for _, f in ipairs(FC.partialPR.made) do pcall(f.Hide, f) end end
  FC.partialPR = nil
  return nil, FC.prError
end

---------------------------------------------------------------- Mage Portals window (860 x 650)
-- The same scene and glass table with the neon sign "Mage Portals". MagePortals.lua puts the heading and the view tabs at the top
-- of the table, the column titles under them, and the list of requests at rows (its scroll indicator is drawn at the right end).
FC.MP = {
  W = 860, H = 650,
  panel = { x = 16, y = 66, w = 828, h = 448 },
  line = 149,                                       -- hairline under the column titles (y in the window)
  rows = { x = 26, y = 154, w = 792, h = 26, count = 11 },
}

-- Same contract as FC.BuildDU.
function FC.BuildMP(frame)
  FC.partialMP = nil
  local ok, res = pcall(BuildDU, frame, { layout = FC.MP, title = "mp_title", partial = "partialMP" })
  if ok then FC.mpUI = res; return res end
  FC.mpError = tostring(res)
  if FC.partialMP then for _, f in ipairs(FC.partialMP.made) do pcall(f.Hide, f) end end
  FC.partialMP = nil
  return nil, FC.mpError
end

---------------------------------------------------------------- Intellect window (300 x 210)
-- The drive scene in a small window for Mage Intel: neon title on top, a glass panel for the buff list and the road with the
-- convertible along the bottom edge. Pictures of the main window are reused at a small scale (car 25 %, palms 35 %).
-- MageIntel.lua puts its button and texts where FC.MI says, on top of this art.
FC.MI = {
  W = 300, H = 210,
  panel = { x = 12, y = 50, w = 276, h = 108 },
  line = 43,                                        -- hairline under the title
  hz = 189,                                         -- horizon: the road starts here
  button = { x = 24, y = 60, size = 44 },           -- the cast button
  names = { x = 80, y = 60, w = 200 },              -- up to 4 names and "+N more", 15 px per line
  info = { x = 22, y = 143, w = 256 },              -- one line along the bottom of the panel
}

local function BuildMI(frame)
  D = Suite.FCData
  for _, k in ipairs({ "mi_bg_top", "mi_bg_mid", "mi_bg_bot", "mi_glass", "mi_title" }) do
    if not D[k] then error("picture " .. k .. " is missing (is the Media folder up to date?)") end
  end
  local M = FC.MI
  local base = frame:GetFrameLevel()
  local ui = { W = M.W, H = M.H, level = base + 8, base = base, made = {} }
  FC.partialMI = ui
  frame:SetSize(M.W, M.H)
  pcall(frame.SetBackdrop, frame, nil)
  if frame.bg then frame.bg:Hide() end

  local stage = CreateFrame("Frame", nil, frame)
  stage:SetAllPoints(frame); stage:SetFrameLevel(base + 1); stage:SetClipsChildren(true)
  ui.made[#ui.made + 1] = stage
  Sprite(stage, 0, "mi_bg_top")
  Sprite(stage, 1, "mi_bg_mid")
  Sprite(stage, 2, "mi_bg_bot")

  local art = CreateFrame("Frame", nil, stage)
  art:SetAllPoints(stage); art:SetFrameLevel(base + 4)
  local n = 0
  local function A(key, blend, ov) local s_ = Sprite(art, n, key, blend, nil, ov); n = n + 1; return s_ end
  -- The convertible of the main window at 25 %, standing on the horizon in the middle of the road.
  -- (x, y) in main window pixels -> pixels of this window.
  local K, CX, CT = 0.25, 150, 175
  local function ct(x, y) return CX + (x - 390) * K, CT + (y - 475) * K end
  local function car(key)
    local d = D[key]; local x, y = ct(d.x, d.y)
    return { x = x, y = y, w = d.w * K, h = d.h * K }
  end
  local dashes = A("dashes", "ADD", { x = 0, y = M.hz, w = M.W, h = M.H - M.hz })
  A("road_spill", "ADD", { x = 0, y = M.H - 12, w = M.W, h = 12 })
  A("car_back", nil, car("car_back"))
  local mage, scarf, hat = A("mage", nil, car("mage")), A("scarf", nil, car("scarf")), A("hat", nil, car("hat"))
  local sheep = A("sheep", nil, car("sheep"))
  A("car_front", nil, car("car_front"))
  local tail, star = A("tail_glow", "ADD", car("tail_glow")), A("star_glow", "ADD", car("star_glow"))
  -- the palms of the main window (780 x 600), as tall as this window: the left pair against the left edge, the right pair against the right edge
  local PK = M.H / 600
  local PR = M.W - 780 * PK
  local function palm(key, right)
    local d = D[key]
    return { x = (right and PR or 0) + d.x * PK, y = d.y * PK, w = d.w * PK, h = d.h * PK }
  end
  local function pv(x, y, right) return (right and PR or 0) + x * PK, y * PK end          -- a pivot point of the main window
  local plt, plc = A("palm_l_trunk", nil, palm("palm_l_trunk")), A("palm_l_crown", nil, palm("palm_l_crown"))
  local prt, prc = A("palm_r_trunk", nil, palm("palm_r_trunk", true)), A("palm_r_crown", nil, palm("palm_r_crown", true))
  local ltx, lty = pv(14, 616);           local lcx, lcy = pv(76.5, 116)
  local rtx, rty = pv(766, 616, true);    local rcx, rcy = pv(703.5, 116, true)
  local moveBlobs
  n, moveBlobs = MakeBlobs(art, n, {
    { 40, 182, 14, 1.0, 0.43, 0.75, 0.50, 6, 0 },
    { 262, 178, 18, 0.43, 0.90, 0.94, 0.38, 8, 1 },
    { 92, 200, 9, 1.0, 0.75, 0.47, 0.55, 5, 2 },
    { 214, 198, 11, 1.0, 0.43, 0.75, 0.50, 7, 0.5 },
  }, 4)
  local title = A("mi_title", "ADD")

  -- the glass panel under the buff list
  local glass = CreateFrame("Frame", nil, stage)
  glass:SetAllPoints(stage); glass:SetFrameLevel(base + 5)
  ui.panel = Panel(glass, stage, base, "mi_glass", PINK, CYAN)

  local chrome = Chrome(frame, base, M.W, M.line)
  ui.made[#ui.made + 1] = chrome

  local function Animate(t)
    local k = math.floor((t / 0.65 % 1) * 8); if k > 7 then k = 7 end
    dashes.tex:SetTexCoord(0, 1, k / 8, (k + 1) / 8)
    local bob = -1.2 * K * wave(t, 1.7)
    Pose(mage, 0, bob)
    k = math.floor((t / 0.55 % 1) * 6); if k > 5 then k = 5 end
    Cell(scarf, k); Pose(scarf, 0, bob)
    local hx, hy = ct(328, 467)
    Pose(hat, 0, bob, lerp(-2.2, 2.6, wave(t, 2.8)), hx, hy)
    local ws = wave(t, 1.9, 0.3)
    local sx, sy = ct(451.5, 521.5)
    Pose(sheep, 0, -1.8 * K * ws, 1.1 * ws, sx, sy)
    tail.tex:SetAlpha(lerp(0.8, 1, wave(t, 2.4)))
    local wt = wave(t, 1.8)
    star.tex:SetAlpha(lerp(0.45, 1, wt))
    local sc = lerp(0.8, 1.12, wt); local m = 0.5 / sc
    star.tex:SetTexCoord(0.5 - m, 0.5 + m, 0.5 - m, 0.5 + m)
    local gl, gc = wave(t, 10), lerp(-1.5, 1.7, wave(t, 5.5))
    Pose(plt, 0, 0, lerp(-0.7, 0.8, gl), ltx, lty)
    Pose(plc, 0, 0, gc, lcx, lcy, lerp(-0.7, 0.8, gl), ltx, lty)
    local gr, grc = wave(t, 11), lerp(-1.5, 1.7, wave(t, 6.5))
    Pose(prt, 0, 0, lerp(-0.7, 0.8, gr), rtx, rty)
    Pose(prc, 0, 0, grc, rcx, rcy, lerp(-0.7, 0.8, gr), rtx, rty)
    moveBlobs(t)
    title.tex:SetAlpha(Flicker(t))
  end
  ui.Animate = Animate
  Animate(0)

  local drv = CreateFrame("Frame", nil, frame)
  local t, acc = 0, 0
  drv:SetScript("OnUpdate", function(_, dt)
    acc = acc + dt
    if acc < 0.033 then return end
    t = t + acc; acc = 0
    Animate(t)
  end)
  ui.driver = drv
  drv:SetShown(Suite.Theme == nil or Suite.Theme.Animated())
  return ui
end

-- Same contract as FC.Build: returns the window pieces, or nil and the error text (nothing half drawn stays visible).
function FC.BuildMI(frame)
  FC.partialMI = nil
  local ok, res = pcall(BuildMI, frame)
  if ok then FC.miUI = res; return res end
  FC.miError = tostring(res)
  if FC.partialMI then for _, f in ipairs(FC.partialMI.made) do pcall(f.Hide, f) end end
  FC.partialMI = nil
  return nil, FC.miError
end

-- called by Theme.SetAnimated
function FC.SetAnimated(on)
  for _, ui in ipairs({ FC.ui or false, FC.duUI or false, FC.miUI or false }) do
    if ui then
      ui.driver:SetShown(on)
      if not on then ui.Animate(0) end
    end
  end
end

---------------------------------------------------------------- controls
local KINDS = {
  primary   = { fill = { 0.89, 0.29, 0.62, 1 }, ring = { 1, 0.71, 0.87, 1 }, glow = { 1, 0.31, 0.63, 0.65 }, text = { 1, 1, 1 }, press = { 0.70, 0.18, 0.48, 1 } },
  secondary = { fill = { 0.055, 0.016, 0.14, 0.55 }, ring = { CYAN[1], CYAN[2], CYAN[3], 1 }, glow = { CYAN[1], CYAN[2], CYAN[3], 0.30 }, text = CYAN, press = { 0.10, 0.20, 0.30, 0.75 } },
  pill      = { fill = { 0.086, 0.024, 0.204, 0.72 }, ring = { PINK[1], PINK[2], PINK[3], 0.6 }, glow = { PINK[1], PINK[2], PINK[3], 0.35 }, text = CYAN, press = { 0.25, 0.06, 0.40, 0.9 } },
  foot      = { fill = { 0.055, 0.016, 0.14, 0.72 }, ring = { CYAN[1], CYAN[2], CYAN[3], 0.4 }, text = CYAN, press = { 0.10, 0.10, 0.25, 0.9 } },
  footp     = { fill = { 0.055, 0.016, 0.14, 0.72 }, ring = { PINK[1], PINK[2], PINK[3], 0.6 }, text = TXT, press = { 0.25, 0.06, 0.40, 0.9 } },
  -- the ON / OFF button at the top of an addon page: green with a glow while the addon is on, a quiet grey outline when it is off
  on        = { fill = { 0.11, 0.50, 0.31, 1 }, ring = { 0.62, 1, 0.80, 1 }, glow = { 0.37, 0.88, 0.54, 0.55 }, text = { 1, 1, 1 }, press = { 0.07, 0.38, 0.22, 1 } },
  off       = { fill = { 0.055, 0.016, 0.14, 0.55 }, ring = { 0.46, 0.46, 0.52, 0.9 }, text = { 0.66, 0.66, 0.72 }, press = { 0.10, 0.08, 0.20, 0.8 } },
}

local function HideTemplateArt(b)
  for _, k in ipairs({ "Left", "Middle", "Right", "LeftDisabled", "MiddleDisabled", "RightDisabled" }) do
    if b[k] then b[k]:Hide() end
  end
  pcall(function()
    b:SetNormalTexture(""); b:SetPushedTexture(""); b:SetDisabledTexture(""); b:SetHighlightTexture("")
  end)
end

-- Pill button: a UIPanelButtonTemplate button (or any Button) dressed as a rounded neon pill.
function FC.Button(b, kind)
  local K = KINDS[kind or "secondary"] or KINDS.secondary
  local st = b.fc
  if not st then
    st = {}
    b.fc = st
    HideTemplateArt(b)
    local c = math.floor((b:GetHeight() or 26) / 2)
    st.c = c
    st.fill = Slice(b, "fc_disc.tga", "BACKGROUND", -6, c, 0)
    st.ring = Slice(b, "fc_ring_p.tga", "BORDER", 1, c, 0, true)
    st.glow = Glow(b, "BACKGROUND", -8, c)
    st.hl = Slice(b, "fc_disc.tga", "HIGHLIGHT", 0, c, 0)
    st.hl.Color(CYAN[1], CYAN[2], CYAN[3], 0.20); st.hl.Blend("ADD")
    b:HookScript("OnMouseDown", function() st.fill.Color(unpack(st.K.press)) end)
    b:HookScript("OnMouseUp", function() st.fill.Color(unpack(st.K.fill)) end)
  end
  st.K = K
  st.fill.Color(unpack(K.fill))
  st.ring.Color(unpack(K.ring))
  if K.glow then st.glow.Color(unpack(K.glow)); st.glow.Show(true) else st.glow.Show(false) end
  local fs = b:GetFontString()
  if fs then Font(fs, 12); fs:SetTextColor(K.text[1], K.text[2], K.text[3]) end
end

function FC.Fit(b, minW, pad)
  local w = (b.GetTextWidth and b:GetTextWidth()) or 0
  b:SetWidth(math.max(minW or 0, math.ceil(w) + (pad or 34)))
end

-- Icon button (the Intellect cast button): the icon inside a rounded neon frame with a soft glow. Returns an object that
-- stands in for the classic coloured border: border:SetBackdropBorderColor(r, g, b, a) colours the frame and the glow.
function FC.IconButton(b)
  local st = {}
  b.fc = st
  local c = 9
  st.glow = Glow(b, "BACKGROUND", -8, c)
  st.fill = Slice(b, "fc_disc.tga", "BACKGROUND", -6, c, 0); st.fill.Color(0.07, 0.02, 0.17, 0.92)
  st.ring = Slice(b, "fc_ring_s.tga", "BORDER", 1, c, 0, true)
  for _, r in ipairs({ b.icon or false, b.hl or false }) do                  -- the picture sits 4 px inside the frame
    if r then r:ClearAllPoints(); r:SetPoint("TOPLEFT", b, "TOPLEFT", 4, -4); r:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", -4, 4) end
  end
  local border = {}
  function border:SetBackdropBorderColor(r, g, bl, a)
    st.ring.Color(r, g, bl, a or 1)
    st.glow.Color(r, g, bl, 0.7)
  end
  border:SetBackdropBorderColor(CYAN[1], CYAN[2], CYAN[3], 1)
  return border
end

-- Toggle switch on a CheckButton
function FC.Toggle(cb)
  if cb.fc then return end
  local st = {}
  cb.fc = st
  for _, g in ipairs({ "GetNormalTexture", "GetPushedTexture", "GetHighlightTexture", "GetCheckedTexture", "GetDisabledCheckedTexture", "GetDisabledTexture" }) do
    pcall(function() local t = cb[g](cb); if t then t:SetAlpha(0) end end)
  end
  cb:SetSize(34, 18)
  st.glow = Glow(cb, "BACKGROUND", -8, 9)
  st.track = Slice(cb, "fc_disc.tga", "BACKGROUND", -6, 9, 0)
  st.ring = Slice(cb, "fc_ring_p.tga", "BORDER", 1, 9, 0, true)
  st.knob = cb:CreateTexture(nil, "ARTWORK", nil, 2)
  st.knob:SetTexture(D.media .. "fc_disc.tga"); st.knob:SetSize(14, 14)
  function cb.fcRefresh()
    st.knob:ClearAllPoints()
    if cb:GetChecked() then
      st.track.Color(0.10, 0.74, 0.86, 1); st.ring.Color(1, 1, 1, 0.35)
      st.glow.Color(CYAN[1], CYAN[2], CYAN[3], 0.65); st.glow.Show(true)
      st.knob:SetVertexColor(1, 1, 1, 1); st.knob:SetPoint("RIGHT", cb, "RIGHT", -2, 0)
    else
      st.track.Color(0.10, 0.04, 0.24, 0.9); st.ring.Color(0.63, 0.43, 0.86, 0.5)
      st.glow.Show(false)
      st.knob:SetVertexColor(0.72, 0.64, 0.85, 1); st.knob:SetPoint("LEFT", cb, "LEFT", 2, 0)
    end
  end
  cb:HookScript("OnClick", function() cb.fcRefresh() end)
  if cb.lbl then
    Font(cb.lbl, 13); cb.lbl:SetTextColor(TXT[1], TXT[2], TXT[3])
    cb.lbl:ClearAllPoints(); cb.lbl:SetPoint("LEFT", cb, "RIGHT", 10, 0)
  end
  cb.fcRefresh()
end

-- [ - 5 min + ] control: one rounded box with two dividers
function FC.NewStepper(parent, boxX, width)
  local f = CreateFrame("Frame", nil, parent); f:SetSize(width or 486, 24)
  f.lbl = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight"); f.lbl:SetPoint("LEFT", 0, 0)
  Font(f.lbl, 13); f.lbl:SetTextColor(TXT[1], TXT[2], TXT[3])
  local box = CreateFrame("Frame", nil, f); box:SetSize(92, 24); box:SetPoint("LEFT", f, "LEFT", boxX or 300, 0)
  local fill = Slice(box, "fc_disc.tga", "BACKGROUND", -6, 6, 0); fill.Color(0.07, 0.02, 0.17, 0.7)
  local ring = Slice(box, "fc_ring_s.tga", "BORDER", 1, 6, 0, true); ring.Color(PINK[1], PINK[2], PINK[3], 0.6)
  for _, x in ipairs({ 22, 70 }) do
    local d = box:CreateTexture(nil, "BORDER", nil, 2)
    d:SetColorTexture(PINK[1], PINK[2], PINK[3], 0.3); d:SetPoint("TOPLEFT", box, "TOPLEFT", x, -1); d:SetSize(1, 22)
  end
  local function Mini(label, point, x)
    local b = CreateFrame("Button", nil, box); b:SetSize(22, 24); b:SetPoint(point, box, point, x, 0)
    local fs = b:CreateFontString(nil, "OVERLAY"); Font(fs, 14); fs:SetPoint("CENTER", 0, 1)
    fs:SetText(label); fs:SetTextColor(CYAN[1], CYAN[2], CYAN[3]); b:SetFontString(fs)
    local hl = b:CreateTexture(nil, "HIGHLIGHT"); hl:SetAllPoints(); hl:SetColorTexture(CYAN[1], CYAN[2], CYAN[3], 0.18)
    return b
  end
  f.minus = Mini("-", "LEFT", 0)
  f.plus = Mini("+", "RIGHT", 0)
  f.val = box:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  Font(f.val, 12); f.val:SetTextColor(1, 1, 1); f.val:SetWidth(48); f.val:SetPoint("CENTER", box, "CENTER", 0, 0)
  return f
end

function FC.NewChoice(parent)
  local f = CreateFrame("Frame", nil, parent); f:SetSize(486, 28)
  f.lbl = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight"); f.lbl:SetPoint("LEFT", 0, 0)
  Font(f.lbl, 13); f.lbl:SetTextColor(TXT[1], TXT[2], TXT[3])
  f.btn = CreateFrame("Button", nil, f, "UIPanelButtonTemplate"); f.btn:SetHeight(26)
  f.btn:SetPoint("LEFT", f, "LEFT", 300, 0)
  f.btn:RegisterForClicks("LeftButtonUp", "RightButtonUp")
  return f
end

-- group chip (a selectable rounded box)
function FC.NewChip(parent)
  local b = CreateFrame("Button", nil, parent); b:SetSize(54, 27)
  local st = {}
  b.fc = st
  st.glow = Glow(b, "BACKGROUND", -8, 6)
  st.fill = Slice(b, "fc_disc.tga", "BACKGROUND", -6, 6, 0)
  st.ring = Slice(b, "fc_ring_s.tga", "BORDER", 1, 6, 0, true)
  st.hl = Slice(b, "fc_disc.tga", "HIGHLIGHT", 0, 6, 0); st.hl.Color(1, 1, 1, 0.10); st.hl.Blend("ADD")
  b.text = b:CreateFontString(nil, "OVERLAY"); Font(b.text, 11); b.text:SetPoint("CENTER", 0, 0)
  b:SetFontString(b.text)
  function b.SetSel(on)
    if on then
      st.fill.Color(0.28, 0.62, 0.70, 0.55); st.ring.Color(CYAN[1], CYAN[2], CYAN[3], 1)
      st.glow.Color(CYAN[1], CYAN[2], CYAN[3], 0.35); st.glow.Show(true); b.text:SetTextColor(1, 1, 1)
    else
      st.fill.Color(0.07, 0.02, 0.17, 0.62); st.ring.Color(0.63, 0.43, 0.86, 0.45)
      st.glow.Show(false); b.text:SetTextColor(MUTED[1], MUTED[2], MUTED[3])
    end
  end
  b.SetSel(false)
  return b
end

-- small outlined tag ("v1.5")
function FC.NewTag(parent)
  local f = CreateFrame("Frame", nil, parent); f:SetHeight(16); f:SetWidth(40)
  local ring = Slice(f, "fc_ring_p.tga", "BORDER", 1, 8, 0, true); ring.Color(0.80, 0.73, 0.93, 0.45)
  f.fs = f:CreateFontString(nil, "OVERLAY"); Font(f.fs, 10); f.fs:SetPoint("CENTER", 0, 0)
  f.fs:SetTextColor(0.80, 0.73, 0.93)
  function f:SetText(s) self.fs:SetText(s); self:SetWidth(math.max(26, self.fs:GetStringWidth() + 16)) end
  return f
end

-- section header: cyan diamond, spaced caps, a line that fades out to the right
function FC.NewHeader(parent)
  local f = CreateFrame("Frame", nil, parent); f:SetSize(486, 16)
  local gl = f:CreateTexture(nil, "ARTWORK", nil, 1); gl:SetTexture(D.media .. "fc_blob.tga"); gl:SetBlendMode("ADD")
  gl:SetSize(20, 20); gl:SetPoint("LEFT", f, "LEFT", -5.5, 0); gl:SetVertexColor(CYAN[1], CYAN[2], CYAN[3], 0.42)
  local dia = f:CreateTexture(nil, "ARTWORK", nil, 2); dia:SetTexture(D.media .. "fc_diamond.tga")
  dia:SetSize(9, 9); dia:SetPoint("LEFT", f, "LEFT", 0, 0); dia:SetVertexColor(CYAN[1], CYAN[2], CYAN[3], 1)
  f.fs = f:CreateFontString(nil, "OVERLAY"); Font(f.fs, 12, ""); f.fs:SetPoint("LEFT", f, "LEFT", 16, 0)
  f.fs:SetTextColor(CYAN[1], CYAN[2], CYAN[3])
  local line = f:CreateTexture(nil, "ARTWORK", nil, 1)
  line:SetPoint("LEFT", f.fs, "RIGHT", 8, 0); line:SetPoint("RIGHT", f, "RIGHT", 0, 0); line:SetHeight(1)
  Grad(line, "HORIZONTAL", CYAN, 0.5, CYAN, 0)
  function f:SetText(s) self.fs:SetText(string.upper(s)) end
  return f
end

-- a row in the addon list
function FC.Row(b)
  local st = {}
  b.fc = st
  local hl = b:CreateTexture(nil, "HIGHLIGHT"); hl:SetAllPoints(); hl:SetColorTexture(1, 1, 1, 0.07)
  -- the selected look: glow, gradient, frame and a bar on the left; b.sel:SetShown(...) switches it
  local gl = Glow(b, "BACKGROUND", -8, 6); gl.Color(PINK[1], PINK[2], PINK[3], 0.28)
  local bg = b:CreateTexture(nil, "BACKGROUND", nil, -5); bg:SetAllPoints(b)
  Grad(bg, "HORIZONTAL", PINK, 0.34, PINK, 0.06)
  local rg = Slice(b, "fc_ring_s.tga", "BORDER", 1, 6, 0, true); rg.Color(1, 0.47, 0.75, 0.45)
  local bar = b:CreateTexture(nil, "ARTWORK", nil, 1); bar:SetColorTexture(PINK[1], PINK[2], PINK[3], 1)
  bar:SetPoint("TOPLEFT", b, "TOPLEFT", 0, -5); bar:SetPoint("BOTTOMLEFT", b, "BOTTOMLEFT", 0, 5); bar:SetWidth(3)
  local function show(on) gl.Show(on); bg:SetShown(on); rg.Show(on); bar:SetShown(on) end
  show(false)
  b.sel = { SetShown = function(_, on) show(on and true or false) end,
            Show = function() show(true) end, Hide = function() show(false) end }
  local ir = b:CreateTexture(nil, "ARTWORK", nil, -1); ir:SetColorTexture(1, 1, 1, 0.22)
  b.icon = b:CreateTexture(nil, "ARTWORK", nil, 0); b.icon:SetSize(22, 22); b.icon:SetPoint("LEFT", 8, 0)
  b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
  ir:SetPoint("TOPLEFT", b.icon, "TOPLEFT", -1, 1); ir:SetPoint("BOTTOMRIGHT", b.icon, "BOTTOMRIGHT", 1, -1)
  b.text = b:CreateFontString(nil, "OVERLAY"); Font(b.text, 12)
  b.text:SetPoint("LEFT", b.icon, "RIGHT", 9, 0); b.text:SetWidth(118); b.text:SetJustifyH("LEFT")
  b.text:SetTextColor(ROW[1], ROW[2], ROW[3])
  local dot = b:CreateTexture(nil, "ARTWORK", nil, 3); dot:SetTexture(D.media .. "fc_disc.tga"); dot:SetSize(6, 6)
  dot:SetPoint("RIGHT", b, "RIGHT", -9, 0); dot:SetVertexColor(0.37, 0.88, 0.54, 1)
  local dg = b:CreateTexture(nil, "ARTWORK", nil, 2); dg:SetTexture(D.media .. "fc_blob.tga"); dg:SetBlendMode("ADD")
  dg:SetSize(16, 16); dg:SetPoint("CENTER", dot, "CENTER", 0, 0); dg:SetVertexColor(0.37, 0.88, 0.54, 0.6)
  st.dot, st.glow = dot, dg
  -- the status dot: green with a glow while the addon is switched on, plain grey without a glow when it is off (MageSuite.lua decides which)
  function b.SetActive(on)
    local c = on and { 0.37, 0.88, 0.54 } or { 0.46, 0.46, 0.52 }
    dot:SetVertexColor(c[1], c[2], c[3], 1)
    dg:SetVertexColor(c[1], c[2], c[3], 0.6)
    dg:SetShown(on and true or false)
  end
  function b.SetSelected(on)
    show(on and true or false)
    if on then b.text:SetTextColor(1, 1, 1) else b.text:SetTextColor(ROW[1], ROW[2], ROW[3]) end
  end
end

-- header pill with a "NEW" badge (Changelog) and a round close button
function FC.ChangelogButton(b, isNew)
  FC.Button(b, "pill")
  local fs = b:GetFontString()
  if not b.badge then
    local bd = CreateFrame("Frame", nil, b); bd:SetSize(30, 14); bd:SetFrameLevel(b:GetFrameLevel() + 2)
    local f1 = Slice(bd, "fc_disc.tga", "BACKGROUND", 1, 7, 0); f1.Color(0.88, 0.14, 0.24, 1)
    local g1 = Glow(bd, "BACKGROUND", -2, 7); g1.Color(1, 0.2, 0.31, 0.8)
    bd.fs = bd:CreateFontString(nil, "OVERLAY"); Font(bd.fs, 9, ""); bd.fs:SetPoint("CENTER", 0, 0)
    bd.fs:SetTextColor(1, 1, 1); bd.fs:SetText("NEW")
    b.badge = bd
  end
  if fs then fs:ClearAllPoints(); fs:SetPoint("LEFT", b, "LEFT", 11, 0) end
  b.badge:ClearAllPoints()
  if fs then b.badge:SetPoint("LEFT", fs, "RIGHT", 7, 0) end
  b.badge:SetShown(isNew and true or false)
  local w = (b.GetTextWidth and b:GetTextWidth()) or 60
  b:SetWidth(math.ceil(w) + 22 + (isNew and 37 or 0))
end

function FC.Close(parent, level)
  local c = CreateFrame("Button", nil, parent)
  c:SetSize(26, 26); c:SetPoint("TOPRIGHT", parent, "TOPRIGHT", -16, -16)
  if level then c:SetFrameLevel(level) end
  c:SetNormalFontObject("GameFontNormal"); c:SetText("x")
  c:SetScript("OnClick", function() parent:Hide() end)
  FC.Button(c, "pill")
  local fs = c:GetFontString(); if fs then Font(fs, 13) end
  return c
end

-- footer pills
function FC.Footer(frame, level, onThemeClick)
  local ver = Suite.bundleVersion
  local left = CreateFrame("Frame", nil, frame); left:SetHeight(22); left:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 18, 7)
  left:SetFrameLevel(level)
  local lf = Slice(left, "fc_disc.tga", "BACKGROUND", -6, 11, 0); lf.ColorT(KINDS.foot.fill)
  local lr = Slice(left, "fc_ring_p.tga", "BORDER", 1, 11, 0, true); lr.ColorT(KINDS.foot.ring)
  local ls = left:CreateFontString(nil, "OVERLAY"); Font(ls, 10); ls:SetPoint("LEFT", 11, 0)
  ls:SetText("ADDON SUITE 3000" .. (ver and ("  |cffb9a6d8v" .. ver .. "|r") or ""))
  ls:SetTextColor(CYAN[1], CYAN[2], CYAN[3])
  left:SetWidth(math.ceil(ls:GetStringWidth()) + 24)

  local right = CreateFrame("Button", nil, frame); right:SetHeight(22); right:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -20, 7)
  right:SetFrameLevel(level)
  local rf = Slice(right, "fc_disc.tga", "BACKGROUND", -6, 11, 0); rf.ColorT(KINDS.footp.fill)
  local rr = Slice(right, "fc_ring_p.tga", "BORDER", 1, 11, 0, true); rr.ColorT(KINDS.footp.ring)
  local rh = Slice(right, "fc_disc.tga", "HIGHLIGHT", 0, 11, 0); rh.Color(CYAN[1], CYAN[2], CYAN[3], 0.18); rh.Blend("ADD")
  right.fs = right:CreateFontString(nil, "OVERLAY"); Font(right.fs, 10); right.fs:SetPoint("LEFT", 11, 0)
  right:SetFontString(right.fs)
  function right.SetStyleName(name)
    right.fs:SetText("|cffb9a6d8Theme|r  " .. name .. "  |cff6fe6f0v|r")
    right.fs:SetTextColor(TXT[1], TXT[2], TXT[3])
    right:SetWidth(math.ceil(right.fs:GetStringWidth()) + 24)
  end
  right:SetScript("OnClick", function() if onThemeClick then onThemeClick() end end)
  right:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_TOPRIGHT"); GameTooltip:SetText("Window style", 1, 0.82, 0)
    GameTooltip:AddLine("Click to switch between First Class, Miami and Plain.", 1, 1, 1, true)
    GameTooltip:AddLine("The change applies after /reload.", 0.7, 0.7, 0.7, true)
    GameTooltip:Show()
  end)
  right:SetScript("OnLeave", function() GameTooltip:Hide() end)
  return left, right
end

function FC.TitleText(fs)                                      -- gold page title with a warm glow
  Font(fs, 20, "")
  fs:SetTextColor(GOLD[1], GOLD[2], GOLD[3])
  fs:SetShadowColor(1, 0.55, 0.15, 0.6); fs:SetShadowOffset(0, 0)
end

-- the changelog overlay: dark glass with a pink frame
function FC.StyleOverlay(clog)
  if clog.bg then clog.bg:SetColorTexture(0, 0, 0, 0) end                  -- rounded fill instead of the square one
  local fill = Slice(clog, "fc_disc.tga", "BACKGROUND", -6, 6, 0); fill.Color(0.04, 0.015, 0.10, 1)
  local rg = Slice(clog, "fc_ring_s.tga", "BORDER", 1, 6, 0, true); rg.Color(PINK[1], PINK[2], PINK[3], 0.6)
end
