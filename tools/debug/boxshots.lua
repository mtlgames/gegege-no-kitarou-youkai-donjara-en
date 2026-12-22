-- Screenshot of each pre-drawn box when the game draws it (use with warp.lua and --mash or CPU=1).
--   python -X utf8 tools/st.py emu.py build/donjara_en.st --out work/qa/boxes/pair --script tools/debug/warp.lua \
--     --script tools/debug/boxshots.lua --var "SCENE='pair_match'" --var CPU=1 --frames 12000
--   CPU=1     the four players are computers, so the match plays itself
--   WIN=0x14  after 300 frames of Donjara play, jump to the win scene (0x14 = paid by all, 0x15 = paid by one player)
--   DOUBLE=1  Pair Match: after the third pair, jump to the double-points box (HALF=1: the half-points box)
--   CHIPS=1  show the Special tournament's chip count
--   HAND=1-8force that winning hand on the Donjara pay box, to see each name
--   BOXMAX=n  shots per box (default 3); BOXWAIT=n frames after the draw (default 40)
local function rd(a) return emu.read(a, emu.memType.snesMemory) end
local function wr(a, v) return emu.write(a, v, emu.memType.snesMemory) end

local DRAWS = {  -- routine entry -> box
  [0xA19031] = "charsel_go", [0xA1D577] = "donjara_turn", [0xA1D6A6] = "donjara_pay",
  [0xA2DFAF] = "pair_turn", [0xA2DFBC] = "pair_score", [0xA2DFC9] = "pair_double", [0xA2DFD6] = "pair_half",
  [0xA29BED] = "continue_set", [0xA2A00B] = "continue_box", [0xA2E99B] = "pata_turn",
}
local count, due, double_in = {}, {}, 0
for addr, name in pairs(DRAWS) do
  L.on_exec(addr, addr, function()
    if name == "donjara_pay" then
      if HAND then wr(0x7E12B3, HAND) end
      if rd(0x7E12B3) ~= 0 then name = "donjara_pay_hand" .. rd(0x7E12B3) .. "_sc" .. rd(0x7E0081) end
    end
    count[name] = (count[name] or 0) + 1
    if count[name] <= (BOXMAX or 3) then due[#due + 1] = { n = nil, name = name .. "_" .. count[name] } end
    if (DOUBLE or HALF) and name == "pair_score" and count[name] == 3 then double_in = 60 end
    L.log("BOX " .. name)
    if name:sub(1, 11) == "donjara_pay" then name = "donjara_pay" end
  end)
end

local inplay = 0
L.on_frame(function(n)
  local sc = rd(0x7E0081)
  if double_in > 0 then
    double_in = double_in - 1
    if double_in == 0 then wr(0x7E0082, HALF and 0x1A or 0x21); wr(0x7E0083, 0) end  -- states of $A2:B25A, $A2:B362
  end
  if CHIPS and sc >= 0x10 and sc <= 0x16 then  -- the Special tournament's extra chip count in both Donjara boxes
    wr(0x7E1295, 1); wr(0x7E13EF, 12)
  end
  if WIN and sc == 0x10 and rd(0x7E0080) == 1 then
    inplay = inplay + 1
    if inplay == 300 then
      wr(0x7E1296, 1)
      local payer = rd(0x7E1298)  -- as $A1:AEC3 leaves it when the next player claims the tile
      for y = 0, 3 do wr(0x7E12AD + y, y == (payer + 1) % 4 and 1 or 0) end
      wr(0x7E12B1, payer); wr(0x7E12B4, 1)
      wr(0x7E0081, WIN); wr(0x7E0080, 2)  -- init only, as $A1:8261 / $A1:83DF do
      L.log("WIN scene " .. WIN .. " frame " .. n)
    end
  end
  if CPU and sc ~= 0x03 and sc ~= 0x0A then  -- the turn-order box waits for a human's button
    for a = 0x7E129D, 0x7E12A0 do wr(a, 0) end
  end
  for i = #due, 1, -1 do
    local d = due[i]
    d.n = d.n or n + (BOXWAIT or 40)
    if n >= d.n then
      L.shot(d.name .. ".png")
      table.remove(due, i)
    end
  end
end)
