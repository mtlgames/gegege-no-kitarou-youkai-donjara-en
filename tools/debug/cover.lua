-- Coverage logger for Gegege no Kitarou: Youkai Donjara (Sufami Turbo).
-- Logs "TEXT <6-hex>" for every dynamic string, yaku hand name, and pre-drawn BG3 text span actually shown.
-- Pairs with build/strings.tsv and textcover.py (--mask 0x7FFFFF).

if SYSTEM == "snes" then
  local _conv = emu.convertAddress
  emu.convertAddress = function(addr, mt)
    return _conv(addr, mt) or { address = -1, memType = mt }
  end
end

local function rd(a) return emu.read(a, emu.memType.snesMemory) end
local seen = {}
local function hit(addr)
  if not seen[addr] then
    seen[addr] = true
    L.log(string.format("TEXT %06X", addr))
  elseif L.text then
    L.text(addr)  -- humanqa: name it on every read, log it once
  end
end

-- Load dynamic string start addresses from build/strings.tsv (if present; works on EN build, harmless on JP).
local dyn = {}
local f = io.open(ROOT .. "build/strings.tsv", "r")
if f then
  for line in f:lines() do
    if line ~= "" and line:sub(1, 1) ~= "#" then
      local _, hex = line:match("^([^\t]+)\t([0-9A-Fa-f]+)")
      if hex then
        local a = tonumber(hex, 16)
        if a and a >= 0xB00000 and a < 0xC00000 then
          dyn[a] = true
        end
      end
    end
  end
  f:close()
end

-- Dynamic text engine: $A0:A43C executes `LDA [$97]` for every 16-bit code read (catches entry & fall-through).
local function check_dyn()
  local addr = rd(0x7E0097) | (rd(0x7E0098) << 8) | (rd(0x7E0099) << 16)
  if dyn[addr] then hit(addr) end
end
L.on_exec(0xA0A3C6, 0xA0A3C6, check_dyn)
L.on_exec(0xA0A43C, 0xA0A43C, check_dyn)

-- Yaku hand names ($A1:D87C + 4*(hand-1)) and Donjara pay boxes ($A1:D6A6)
L.on_exec(0xA1D6A6, 0xA1D6A6, function()
  local h = rd(0x7E12B3)
  if h >= 1 and h <= 8 then
    hit(0xA1D87C + (h - 1) * 4)
  end
  local sc = rd(0x7E0081)
  if sc == 0x14 then
    hit(0x700004); hit(0x700005)
  elseif sc == 0x15 then
    hit(0x700006); hit(0x700007)
  end
end)

-- Pre-drawn BG3 screens and boxes (indices match script/ui_bg3.json -> 0x700000 + idx)
local BG3_HOOKS = {
  [0xA186DD] = { 0x700000, 0x700001 }, -- donjara_roll (dice)
  [0xA1D577] = { 0x700002, 0x700003 }, -- donjara_turn
  [0xA2B818] = { 0x700008, 0x700009 }, -- donjara_order
  [0xA18CD0] = { 0x70000A },           -- charsel_00
  [0xA19031] = { 0x700035 },           -- charsel_code_00
  [0xA19D0B] = { 0x70000B, 0x70000C }, -- tourn_intro box 1
  [0xA1A140] = { 0x70000D, 0x70000E }, -- tourn_intro box 2
  [0xA2A00B] = { 0x70000F, 0x700010, 0x700011, 0x700012, 0x700013 }, -- continue
  [0xA29DAD] = { 0x700014 },           -- playercnt
  [0xA2CDD1] = { 0x700015 },           -- tri_header_00
  [0xA2D063] = { 0x700017, 0x700018, 0x700019, 0x70001A, 0x70001B, 0x70001C, 0x70001D, 0x70001E, 0x70001F }, -- options_00..08
  [0xA2DFAF] = { 0x700025, 0x700026 }, -- pair_turn
  [0xA2DFBC] = { 0x700028, 0x70002A }, -- pair_score
  [0xA2DFC9] = { 0x70002C, 0x70002D }, -- pair_double
  [0xA2DFD6] = { 0x70002E, 0x70002F }, -- pair_half
  [0xA2E99B] = { 0x700030, 0x700031, 0x700032 }, -- pata_turn
}
for pc, ids in pairs(BG3_HOOKS) do
  L.on_exec(pc, pc, function()
    for _, id in ipairs(ids) do hit(id) end
  end)
end

-- Options dynamic rows: sound ($180A: 0=Stereo, 1=Mono) and difficulty ($1292: 0..2)
L.on_exec(0xA2D415, 0xA2D415, function()
  hit(rd(0x7E180A) == 0 and 0x700020 or 0x700021)
end)
L.on_exec(0xA2D441, 0xA2D441, function()
  local d = rd(0x7E1292)
  if d <= 2 then hit(0x700022 + d) end
end)
