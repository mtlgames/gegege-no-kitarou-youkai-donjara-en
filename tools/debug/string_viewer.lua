-- Dynamic string viewer for Gegege no Kitarou: Youkai Donjara (Sufami Turbo).
-- Warps cold into the matching host scene (with its real text box) and steps through every string in VIEW_BLOCK,
-- logging "TEXT <hex addr>" for textcover.py and saving one screenshot per string page.
--   python -X utf8 tools/st.py emu.py build/donjara_en.st --out work/qa/viewer_select \
--     --script tools/debug/string_viewer.lua --var "VIEW_BLOCK='select'" --frames 3600
-- Blocks: 'select' ($A2:D66E, 7 ptrs), 'slotb' ($A2:C71F, 7 ptrs), 'tourn' ($A2:CC64/$CD06, 2 ptrs),
--         'credits' ($AB:B4DB, 1 chain).

-- Guard mesen_lib.lua hook(): on Sufami Turbo, emu.convertAddress(0xFFFFFF, snesMemory) returns nil.
if SYSTEM == "snes" then
  local _conv = emu.convertAddress
  emu.convertAddress = function(addr, mt)
    return _conv(addr, mt) or { address = -1, memType = mt }
  end
end

local function peek(a) return emu.read(a, emu.memType.snesMemory) end
local function poke(a, v) return emu.write(a, v, emu.memType.snesMemory) end

local BLOCKS = {
  select  = { sc = 0x04, list = { 0xA2D67C, 0xA2D6F6, 0xA2D796, 0xA2D80E, 0xA2D88A, 0xA2D8E0, 0xA2D910 } },
  slotb   = { sc = 0x0D, list = { 0xA2C72D, 0xA2C765, 0xA2C799, 0xA2C7D1, 0xA2C80B, 0xA2C849, 0xA2C873 } },
  tourn   = { sc = 0x0F, list = { 0xA2CC64, 0xA2CD06 } },
  credits = { sc = 0x19, list = { 0xABB4DB } },
}

local blk = BLOCKS[VIEW_BLOCK or "select"]
if not blk then error("string_viewer.lua: unknown VIEW_BLOCK " .. tostring(VIEW_BLOCK)) end

local warped = false
local idx = 0
local hold = 0
local need_trigger = false
local active_ptr = nil

L.on_exec(0xA0A3C6, 0xA0A3C6, function()
  if need_trigger and active_ptr then
    need_trigger = false
    poke(0x7E0097, active_ptr & 0xFF)
    poke(0x7E0098, (active_ptr >> 8) & 0xFF)
    poke(0x7E0099, (active_ptr >> 16) & 0xFF)
    poke(0x7E11DD, 1)
    if VIEW_BLOCK == "slotb" then
      poke(0x7E11DA, 1) -- slotb[1..6] inherit 2bpp font mode from slotb[0]
      poke(0x7E11DB, 1) -- and invert-on-blue flag
    end
    L.log(string.format("TEXT %06X", active_ptr))
  end
end)

L.on_frame(function(n)
  -- Keep typing instant
  poke(0x7E11DD, 1)
  if not warped then
    if peek(0x7E0081) == 0x03 and peek(0x7E0080) == 1 and n >= 600 then
      active_ptr = blk.list[1]
      need_trigger = true
      poke(0x7E1294, blk.sc == 0x0F and 1 or 0)
      poke(0x7E1295, 0)
      poke(0x7E15A9, 1)
      poke(0x7E0082, 0)
      poke(0x7E0083, 0)
      poke(0x7E0081, blk.sc)
      poke(0x7E0080, 3)
      warped = true
      idx = 1
      hold = 40
      L.log("VIEW_START " .. tostring(VIEW_BLOCK) .. " frame " .. n)
    end
    return
  end

  if hold > 0 then
    hold = hold - 1
    return
  end

  -- First shot after previous string finished drawing (when $11DC is 0 or 2=wait)
  local st = peek(0x7E11DC)
  if st == 1 then return end

  if idx > 0 then
    L.shot(string.format("%s_%02d_%06X.png", VIEW_BLOCK or "select", idx - 1, active_ptr))
    L.log(string.format("SHOT %s_%02d_%06X f%d st=%d", VIEW_BLOCK or "select", idx - 1, active_ptr, n, st))
  end

  idx = idx + 1
  if idx > #blk.list then
    L.log("VIEW_DONE " .. tostring(VIEW_BLOCK))
    L.finish(0)
    return
  end

  active_ptr = blk.list[idx]
  poke(0x7E0082, 0)
  poke(0x7E0083, 0)
  poke(0x7E0081, blk.sc)
  poke(0x7E0080, 3)
  need_trigger = true
  hold = 30
end)
