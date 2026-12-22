-- Dump video memory and take a shot when a sprite tile is on screen (labels that only show in the middle of a game).
-- Load after warp.lua:
--   TILE=0xCE [TILE2=0xCE]   first and last OBJ tile number to wait for (bit 8 = second name table)
--   [LEFT=2]      Pair Match: tiles left ($166E), written once 600 frames after the warp
--   [CPU=1]       every player is the computer (Pair Match, Pata-Pata; Donjara skips to the results)
--   [TURNS=1]     turn count ($1293)
--   [REACH=1]     Donjara: every player has called reach ($13F0-$13F3), and Down (show the discards) on the human turn
--   [EVERY=20]    frames between shots, [COUNT=6] shots; the run ends after the last
-- Reach badge:          SCENE='donjara_order' TILE=0xCE REACH=1 --mash 30 --frames 6000
-- End of a Pair Match:  SCENE='pair_match' TILE=0x120 TILE2=0x17F CPU=1 LEFT=2 --frames 3000
local OAM, WRAM = emu.memType.snesSpriteRam, emu.memType.snesWorkRam
local seen, last = 0, -1000
TILE2 = TILE2 or TILE

local function poke(a, v) emu.write(a, v, WRAM) end
local function peek(a) return emu.read(a, WRAM) end

if REACH then  -- $A1:DA15 reads the pressed buttons of the player on turn: hold Down there until the view is open
  L.on_exec(0xA1DA15, 0xA1DA15, function()
    if peek(0x149D) == 0 then for i = 0, 3 do poke(0x121 + i, peek(0x121 + i) | 4) end end
  end)
end

L.on_frame(function(f)
  if f > 640 then
    if CPU then for i = 0, 3 do poke(0x129D + i, 0) end end
    if TURNS and f < 760 then poke(0x1293, TURNS) end
    if LEFT and f == 1300 then poke(0x166E, LEFT) end
  end
  if REACH and f > 1400 and peek(0x81) == 0x10 then for i = 0, 3 do poke(0x13F0 + i, 1 + 2 * i) end end
  if f < 800 or f - last < (EVERY or 20) then return end
  for i = 0, 127 do
    local y = emu.read(i * 4 + 1, OAM)
    local t = emu.read(i * 4 + 2, OAM) | (emu.read(i * 4 + 3, OAM) & 1) << 8
    if t >= TILE and t <= TILE2 and y < 224 then
      seen, last = seen + 1, f
      L.log(string.format("tile %03X at frame %d: sprite %d x %d y %d", t, f, i, emu.read(i * 4, OAM), y))
      L.dump_ppu(string.format("ppu_%06d", f))
      L.shot(string.format("tile_%02d.png", seen))
      if seen >= (COUNT or 6) then L.stop() end
      return
    end
  end
end)
