-- Debug warp for Gegege no Kitarou: Youkai Donjara (Sufami Turbo, SNES).
-- From a cold boot, wait for the Title screen ($81=$03, $80=$01, frame>=600), write one scene's RAM and trigger
-- $80=3 (init + fade-in).
--   python -X utf8 tools/st.py emu.py build/donjara_en.st --out work/qa/warp --script tools/debug/warp.lua \
--     --var "SCENE='options'" --frames 900 --sheet
--   options, each --var NAME=1:
--     GOD=1   (unused: no HP/timer fail state in Donjara)
--     NOENC=1 (unused: no random encounters)
--     FAST=1  (sets dynamic text typing delay $11DD=1 every frame)
--     VIEW_STR=0xAABBCC  (override next $A0:A3C6 text pointer once, e.g. 0xA2D6F6)
--   scene_states.py regen also passes SCENE_FLAG/SCENE_VAL: logs "SCENE_OK <scene>" / "SCENE_FAIL <scene>".

-- Guard mesen_lib.lua hook(): on Sufami Turbo, emu.convertAddress(0xFFFFFF, snesMemory) returns nil.
if SYSTEM == "snes" then
  local _conv = emu.convertAddress
  emu.convertAddress = function(addr, mt)
    return _conv(addr, mt) or { address = -1, memType = mt }
  end
end

local function peek(a) return emu.read(a, emu.memType.snesMemory) end
local function poke(a, v) return emu.write(a, v, emu.memType.snesMemory) end

-- PROJECT 1: Title screen idle ($81 = 0x03, $80 = 0x01) after BIOS & intro logo settle.
local SAFE_ADDR, SAFE_VAL = 0x7E0081, 0x03
local SAFE_MIN_FRAME = 600

-- Game-select description pointers: table $A2:D66E, text bank in the operand at $A2:D65C (the English build moves both)
local function select_ptr(i)
  return peek(0xA2D66E + i * 2) | peek(0xA2D66F + i * 2) << 8 | peek(0xA2D65C) << 16
end

-- Common player setup so portraits, turn order, and AI flags are valid regardless of warp target.
local function default_players()
  poke(0x7E1298, 0)
  poke(0x7E1299, 0); poke(0x7E129A, 1); poke(0x7E129B, 2); poke(0x7E129C, 3)
  poke(0x7E129D, 1); poke(0x7E129E, 0); poke(0x7E129F, 0); poke(0x7E12A0, 0)
  poke(0x7E12A1, 0); poke(0x7E12A2, 1); poke(0x7E12A3, 2); poke(0x7E12A4, 3)
  poke(0x7E12CB, 1)
  poke(0x7E17ED, 0)
  poke(0x7E17FB, 0)
end

-- PROJECT 2: per scene, target $81 scene id and WRAM writes.
-- Entries use "sc" for $81 (nil = stay on title) and "ram" for extra WRAM bytes.
local SCENES = {
  title             = { sc = nil,  ram = {} },
  select_free       = { sc = 0x04, sel = 0, ram = { [0x7E15A9] = 0 } },
  select_tourn      = { sc = 0x04, sel = 1, ram = { [0x7E15A9] = 1 } },
  select_pair       = { sc = 0x04, sel = 2, ram = { [0x7E15A9] = 1 } },
  select_pata       = { sc = 0x04, sel = 3, ram = { [0x7E15A9] = 1 } },
  select_tri        = { sc = 0x04, sel = 4, ram = { [0x7E15A9] = 1 } },
  options           = { sc = 0x18, ram = {} },
  player_count      = { sc = 0x06, ram = { [0x7E1294] = 0 } },
  char_select       = { sc = 0x13, ram = { [0x7E1294] = 0 } },
  donjara_order     = { sc = 0x0A, ram = { [0x7E1294] = 0 } },
  donjara_roll      = { sc = 0x12, ram = { [0x7E1294] = 0 } },
  donjara           = { sc = 0x11, ram = { [0x7E1294] = 0 } },
  tourn_intro       = { sc = 0x09, ram = { [0x7E1294] = 1, [0x7E1295] = 0 } },
  tourn_win_basic   = { sc = 0x0F, ram = { [0x7E1294] = 1, [0x7E1295] = 0 } },
  tourn_win_special = { sc = 0x0F, ram = { [0x7E1294] = 1, [0x7E1295] = 1 } },
  results_free      = { sc = 0x05, ram = { [0x7E1294] = 0, [0x7E1297] = 0 } },
  results_tourn     = { sc = 0x05, ram = { [0x7E1294] = 1, [0x7E1297] = 0 } },
  results_pair      = { sc = 0x05, ram = { [0x7E1294] = 2, [0x7E1297] = 0 } },
  results_pata      = { sc = 0x05, ram = { [0x7E1294] = 3, [0x7E1297] = 0 } },
  results_tri       = { sc = 0x05, ram = { [0x7E1294] = 4, [0x7E1297] = 0 } },
  podium            = { sc = 0x07, ram = { [0x7E1294] = 0 } },
  -- the ball with the streamer opens only when first place's character ($12A1[$1299]) is the player's own ($15D1)
  podium_won        = { sc = 0x07, ram = { [0x7E1294] = 1, [0x7E1297] = 0, [0x7E15D1] = 0 } },
  donjara_draw      = { sc = 0x16, ram = { [0x7E1294] = 0 } },
  donjara_won       = { sc = 0x14, ram = { [0x7E1294] = 0 } },
  pair_match        = { sc = 0x08, ram = { [0x7E1294] = 2 } },
  pata_pata         = { sc = 0x0C, ram = { [0x7E1294] = 3 } },
  tri_intro_1       = { sc = 0x17, ram = { [0x7E1294] = 2, [0x7E1297] = 1 } },
  tri_intro_2       = { sc = 0x17, ram = { [0x7E1294] = 2, [0x7E1297] = 2 } },
  tri_intro_3       = { sc = 0x17, ram = { [0x7E1294] = 2, [0x7E1297] = 3 } },
  slotb_coin        = { sc = 0x0D, ram = {} },
  credits           = { sc = 0x19, ram = {} },
  credits_end       = { sc = 0x19, ram = {} },
}

local cfg = SCENE and SCENES[SCENE] or nil
local warped = SCENE == nil or SCENE == ""
if not warped and not cfg then error("warp.lua: no scene " .. tostring(SCENE)) end

-- PROJECT 3: trigger scene init + fade-in via main dispatcher ($80=3, $81=sc).
local function trigger(sc)
  if sc ~= nil then
    poke(0x7E0082, 0)
    poke(0x7E0083, 0)
    poke(0x7E0081, sc)
    poke(0x7E0080, 3)
  end
end

-- Hook for Game Select description override (s04 init resets $15B4=0 and prints D67C)
local sel_hook_done = false
if cfg and cfg.sel ~= nil and cfg.sel ~= 0 then
  L.on_exec(0xA2D653, 0xA2D653, function()
    if not sel_hook_done then
      sel_hook_done = true
      poke(0x7E15B4, cfg.sel)
      poke(0x7E15B5, 5)
      local ptr = select_ptr(cfg.sel)
      poke(0x7E0097, ptr & 0xFF)
      poke(0x7E0098, (ptr >> 8) & 0xFF)
      poke(0x7E0099, ptr >> 16)
    end
  end)
end

-- Optional single-string override at $A0:A3C6 (for quick inspection)
local view_swapped = false
if VIEW_STR then
  L.on_exec(0xA0A3C6, 0xA0A3C6, function()
    if not view_swapped then
      view_swapped = true
      poke(0x7E0097, VIEW_STR & 0xFF)
      poke(0x7E0098, (VIEW_STR >> 8) & 0xFF)
      poke(0x7E0099, (VIEW_STR >> 16) & 0xFF)
      poke(0x7E11DD, 1)
      L.log(string.format("TEXT %06X", VIEW_STR))
    end
  end)
end

-- PROJECT 4: opt-in cheats, applied every frame.
local function cheats()
  if FAST then poke(0x7E11DD, 1) end
  -- GOD / NOENC: not applicable (board game has no HP or random encounters)
end

local last
local wait_title = (SCENE == "title")
L.on_frame(function(n)
  cheats()
  if not warped and peek(SAFE_ADDR) == SAFE_VAL and peek(0x7E0080) == 1 and n >= SAFE_MIN_FRAME then
    if wait_title and n < 1080 then return end
    if cfg.sc ~= nil then default_players() end
    for a, v in pairs(cfg.ram) do poke(a, v) end
    trigger(cfg.sc)
    warped = true
    L.log("WARP " .. SCENE .. " frame " .. n)
  end
  if SCENE_FLAG then
    local ok = warped and peek(SCENE_FLAG) == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
