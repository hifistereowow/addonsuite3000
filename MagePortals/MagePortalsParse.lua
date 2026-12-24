-- Mage Portals: reads one chat line and says whether somebody asks for a portal, which city they want and what they offer.
--
-- Only plain functions of the text: nothing here touches the game. MagePortals.Parse(text) gives
--   kind    "request" (somebody wants a portal), "advert" (another mage offers portals) or "none"
--   dest    the city asked for (key from MagePortals_Data), dests every city named, from the city they say they are in
--   offer   the price they offer in copper, free / tip: they ask for it free / promise a tip
--   ads     for an advert: { { key = "SW", price = 50000 }, ... } what that mage asks per city
--   score   > 0 leans to a buyer, < 0 to a seller; why: the words that decided
-- Chat lines are short, written fast and full of abbreviations, so this is a set of weighed hints and not a grammar.

local D = MagePortals_Data
if not D then return end
MagePortals_Parse = {}
local P = MagePortals_Parse

---------------------------------------------------------------- cleaning and splitting
local function Clean(text)
  local link = text:find("|H", 1, true) ~= nil
  text = text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")
  text = text:gsub("|H.-|h(.-)|h", "%1"):gsub("|T.-|t", "")
  text = text:gsub("{[%a%d]+}", " ")                                  -- {rt1} ... raid icons
  text = text:gsub("\226\128[\152\153]", "'")                            -- curly apostrophes
  return text, link
end

local function IsUpper(s) return #s >= 2 and s:upper() == s and s:lower() ~= s end

-- the words of a line: { w = lower case, raw = as written }
local function Tokens(text)
  text = text:gsub("'", "")
  text = text:gsub("[%-=]*>+", " to ")                               -- "sw -> if" reads "sw to if"
  text = text:gsub("[^%w%s\128-\255]", " ")
  local out = {}
  for raw in text:gmatch("%S+") do out[#out + 1] = { w = raw:lower(), raw = raw } end
  return out
end

---------------------------------------------------------------- prices
-- every price in the line, in the order it stands: { pos =, copper = }. "5g", "5 gold", "2.5g", "50s", "2g50s", "1g 50s".
function P.Prices(text)
  local s = (Clean(text)):lower():gsub(",", ".")
  local out, used = {}, {}
  local function add(pos, e, copper)
    if copper > 0 and copper <= D.maxPrice then out[#out + 1] = { pos = pos, copper = math.floor(copper + 0.5) } end
    used[#used + 1] = { pos, e }
  end
  local function number(n) return tonumber(n) end
  -- gold, then the silver that may follow it
  local init = 1
  while true do
    local a, b, n = s:find("(%d+%.?%d*)%s*gold%f[%A]", init)
    local a2, b2, n2 = s:find("(%d+%.?%d*)%s*gp%f[%A]", init)
    local a3, b3, n3 = s:find("(%d+%.?%d*)%s*g%f[%A]", init)
    if a2 and (not a or a2 < a) then a, b, n = a2, b2, n2 end
    if a3 and (not a or a3 < a) then a, b, n = a3, b3, n3 end
    if not a then break end
    local g = number(n) or 0
    local sa, sb, sn = s:find("^%s*(%d+)%s*s%f[%A]", b + 1)
    if not sa then sa, sb, sn = s:find("^%s*(%d+)%s*silver%f[%A]", b + 1) end
    if sa then add(a, sb, g * 10000 + (number(sn) or 0) * 100); init = sb + 1
    else add(a, b, g * 10000); init = b + 1 end
  end
  -- silver on its own
  for _, pat in ipairs({ "(%d+)%s*silver%f[%A]", "(%d+)%s*s%f[%A]" }) do
    local i = 1
    while true do
      local a, b, n = s:find(pat, i)
      if not a then break end
      local inside = false
      for _, u in ipairs(used) do if a >= u[1] and b <= u[2] then inside = true end end
      if not inside and (a == 1 or not s:sub(a - 1, a - 1):find("[%d%.]")) then add(a, b, (number(n) or 0) * 100) end
      i = b + 1
    end
  end
  table.sort(out, function(x, y) return x.pos < y.pos end)
  return out
end

---------------------------------------------------------------- the city names
local ALIAS = {}                      -- first word -> list of { words, key, short }
local COMMON = { ["if"] = true, darn = true, thunder = true }       -- short names that are ordinary words as well
local function AddAlias(text, key, short)
  local words = {}
  for w in text:gmatch("%S+") do words[#words + 1] = w end
  local first = words[1]
  ALIAS[first] = ALIAS[first] or {}
  table.insert(ALIAS[first], { words = words, key = key, short = short })
  table.sort(ALIAS[first], function(a, b) return #a.words > #b.words end)
end
for _, d in ipairs(D.dest) do
  for _, n in ipairs(d.names) do AddAlias(n, d.key, false) end
  for _, n in ipairs(d.short) do AddAlias(n, d.key, true) end
end

local function AliasAt(toks, i)
  local list = ALIAS[toks[i].w]
  if not list then return nil end
  for _, a in ipairs(list) do
    local ok = true
    for k = 2, #a.words do
      if not (toks[i + k - 1] and toks[i + k - 1].w == a.words[k]) then ok = false; break end
    end
    if ok then return a end
  end
  return nil
end

---------------------------------------------------------------- phrases
local function HasPhrase(toks, words, consumed)
  local n = #words
  for i = 1, #toks - n + 1 do
    local ok = true
    for k = 1, n do
      if toks[i + k - 1].w ~= words[k] or consumed[i + k - 1] then ok = false; break end
    end
    if ok then return i end
  end
  return nil
end

local phraseCache = {}
local function Split(p)
  local c = phraseCache[p]
  if not c then c = {}; for w in p:gmatch("%S+") do c[#c + 1] = w end; phraseCache[p] = c end
  return c
end

---------------------------------------------------------------- the parser
-- opt.whisper: the line was whispered to the player: any line about ports is a request unless it plainly offers them
function P.Parse(text, opt)
  opt = opt or {}
  local res = { kind = "none", dests = {}, ads = {}, score = 0, why = {} }
  if type(text) ~= "string" or text == "" then return res end
  local clean, link = Clean(text)
  res.link = link
  local toks = Tokens(clean)
  local n = #toks
  if n == 0 then return res end
  local questions = select(2, clean:gsub("%?", ""))
  local function why(t) res.why[#res.why + 1] = t end

  -- port words ("dark portal" is a place, not a portal)
  local hasPort, hasMage = false, false
  for i, t in ipairs(toks) do
    if D.portWords[t.w] and not (toks[i - 1] and toks[i - 1].w == "dark" and t.w:sub(1, 6) == "portal") then hasPort = true end
    if D.mageWords[t.w] then hasMage = true end
  end
  res.hasPort, res.hasMage = hasPort, hasMage

  -- the cities
  local occ = {}
  local i = 1
  while i <= n do
    local a = AliasAt(toks, i)
    local len, ok = a and #a.words or 1, false
    if a then
      if not a.short then ok = true
      else
        local w, raw = toks[i].w, toks[i].raw
        local prev, nxt = toks[i - 1] and toks[i - 1].w, toks[i + len] and toks[i + len].w
        local last = occ[#occ]
        local adjacent = last and last.j == i - 1
        local cueB, cueA = prev and (D.cueBefore[prev] or D.mageWords[prev]), nxt and D.cueAfter[nxt]
        if COMMON[w] then
          if nxt and D.notAfterIf[nxt] then ok = false
          elseif cueB or cueA then ok = true
          elseif IsUpper(raw) and hasPort then ok = true
          elseif adjacent and (nxt == nil or ALIAS[nxt] or nxt:find("%d")) then ok = true end
        else
          ok = (cueB or cueA or IsUpper(raw) or (adjacent and true)) and true or false
        end
      end
    end
    if ok then occ[#occ + 1] = { i = i, j = i + len - 1, key = a.key }; i = i + len else i = i + 1 end
  end

  -- origin ("from sw", "sw to if", "i am in sw") and destination
  for _, o in ipairs(occ) do
    local prev = toks[o.i - 1] and toks[o.i - 1].w
    local nxt = toks[o.j + 1] and toks[o.j + 1].w
    o.origin = (prev == "from" or prev == "von" or prev == "ab" or prev == "in" or prev == "at" or nxt == "to" or nxt == "nach") and true or false
    if prev == "to" or prev == "nach" or prev == "for" then o.origin = false end
  end
  local seen = {}
  for _, o in ipairs(occ) do
    if o.origin then if not res.from then res.from = o.key end
    elseif not seen[o.key] then seen[o.key] = true; res.dests[#res.dests + 1] = o.key end
  end
  if res.from and seen[res.from] and #res.dests == 1 then res.from = nil end          -- "sw port to sw": nothing sensible to say about the start
  res.dest = res.dests[1]
  res.named = #occ

  -- what they say about money
  local prices = P.Prices(clean)
  res.prices = prices
  for _, t in ipairs(toks) do
    if t.w == "tip" or t.w == "tips" or t.w == "tipping" or t.w == "tipped" then res.tip = true end
  end
  for k, t in ipairs(toks) do
    if t.w == "free" or t.w == "gratis" or t.w == "umsonst" then
      local pv, nx = toks[k - 1] and toks[k - 1].w, toks[k + 1] and toks[k + 1].w
      local idle = (pv == "feel" or pv == "are" or pv == "im" or pv == "youre" or pv == "you" or pv == "ur" or pv == "if" or pv == "when" or pv == "be" or pv == "not")
        or nx == "to" or nx == "time" or nx == "slot" or nx == "slots" or nx == "spot" or nx == "spots" or nx == "now" or nx == "today"
      if not idle then res.free = true end
    end
  end

  -- the weighing
  local score, consumed = 0, {}
  local function mark(at, words) for k = 0, #words - 1 do consumed[at + k] = true end end
  local seenBuyer, seenSeller = {}, {}
  local buyerStrong = false
  for _, p in ipairs(D.buyerPhrases) do
    local words = Split(p)
    local at = HasPhrase(toks, words, consumed)
    if at then mark(at, words); score = score + 3; buyerStrong = true; why("+3 \"" .. p .. "\"") end
  end
  for _, p in ipairs(D.sellerPhrases) do
    local words = Split(p)
    local at = HasPhrase(toks, words, consumed)
    if at and not (p == "mage here" and at ~= 1) then
      mark(at, words)
      local w = (p == "portals to" or p == "ports to" or p == "portals for" or p == "ports for" or p == "free portals" or p == "free ports") and -2 or -4
      score = score + w; why(w .. " \"" .. p .. "\"")
    end
  end
  for k, t in ipairs(toks) do
    if not consumed[k] then
      local w = t.w
      if D.buyerStrong[w] and not seenBuyer[w] then
        seenBuyer[w] = true; score = score + 3; buyerStrong = true; why("+3 " .. w)
      elseif D.buyerWeak[w] and not seenBuyer[w] then
        seenBuyer[w] = true; score = score + 1; why("+1 " .. w)
      end
      if D.sellerStrong[w] and not seenSeller[w] then
        seenSeller[w] = true; score = score - 4; why("-4 " .. w)
      elseif D.sellerSoft[w] and not seenSeller[w] then
        seenSeller[w] = true; score = score - 1; why("-1 " .. w)
      elseif D.sellerWeak[w] and not seenSeller[w] then
        seenSeller[w] = true
        local v = (w == "pst") and -2 or -1
        score = score + v; why(v .. " " .. w)
      end
    end
  end
  if questions > 0 then score = score + 1; why("+1 ?") end
  if #prices > 0 and not buyerStrong and not res.tip then score = score - 2; why("-2 price") end
  if res.tip and not buyerStrong then
    -- "tips welcome" is a seller, "I will tip" a buyer (that one is already a phrase)
    score = score - 1; why("-1 tip")
  end
  if #res.dests >= 3 then score = score - 6; why("-6 three or more cities") end
  if link then score = score - 4; why("-4 link") end
  res.score = score

  -- a whisper to the player: anything about ports is meant for them
  local kind = "none"
  local short = n <= 9
  if score <= -2 then kind = "advert"
  elseif score >= 2 then kind = "request"
  elseif short and hasPort and (res.dest or questions > 0 or hasMage) then kind = "request"
  end
  if opt.whisper and hasPort and score > -2 and not link then kind = "request" end
  -- "lf mage for zf" is a group looking for a mage: without a word for port a request needs a mage and a city
  if kind == "request" and not hasPort and not (hasMage and res.dest) then kind = "none" end
  if kind == "advert" and not (hasPort or (hasMage and #res.dests > 0)) then kind = "none" end
  -- a place no mage can port anybody to ("port to dalaran")
  if kind == "request" and not res.dest then
    for _, t in ipairs(toks) do if D.foreign[t.w] then kind = "none"; why("foreign place " .. t.w); break end end
  end
  res.kind = kind

  if kind == "advert" then
    -- pair the prices with the cities: one price counts for every city, several prices only when there are as many as cities
    local dests = res.dests
    if res.from and #dests == 0 then dests = { res.from } end
    if #prices == 1 then
      for _, k in ipairs(dests) do res.ads[#res.ads + 1] = { key = k, price = prices[1].copper } end
    elseif #prices > 1 and #prices == #dests then
      for idx, k in ipairs(dests) do res.ads[#res.ads + 1] = { key = k, price = prices[idx].copper } end
    end
  elseif kind == "request" then
    if #prices > 0 then res.offer = prices[1].copper end
  end
  return res
end

-- words for the test command and the debug output
function P.Describe(r)
  local t = { r.kind }
  if r.dest then t[#t + 1] = "to " .. r.dest end
  if #r.dests > 1 then t[#t + 1] = "(" .. table.concat(r.dests, ",") .. ")" end
  if r.from then t[#t + 1] = "from " .. r.from end
  if r.offer then t[#t + 1] = "offer " .. r.offer end
  if r.free then t[#t + 1] = "free" end
  if r.tip then t[#t + 1] = "tip" end
  t[#t + 1] = "score " .. r.score
  return table.concat(t, " ")
end
