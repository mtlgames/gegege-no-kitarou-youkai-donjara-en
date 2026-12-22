-- Extra tour hooks for Phase 8 QA (pairs with warp.lua / cover.lua).
-- Optional --var flags:
--   REACH_DEMO=1       : in scene 0x11 (Donjara), force P1 REACH badge ($13F0=3, $149D=1) and shoot
--   HAND_RANGE='1,4'   : cycle winning hands h1..h2 in WIN scene (0x14 or 0x15), shooting each hand
--   CHIPS_VAL=99       : set Special tournament chip count $13EF (and $1295=1)
--   PAIR_FINISH=1      : in Pair Match, trigger Finished! ($82=0x27) after 120 frames of play and shoot
--   PATA_FINISH=1      : in Pata-Pata, trigger Finished! ($82=0x14) after 120 frames of play and shoot
--   PATA_TURNS=99      : stress Pata-Pata turns left counter
--   RESULTS_STRESS=1   : in Results, set tied 4-digit scores (9999, 9999, 1230, 0) for tie + max-digit stress
--   RESULTS_TOURN=1    : in Results (Tournament), set scores so 2 Finalists + 2 Eliminated display clearly
--   PODIUM_WIN=0|1     : in Podium, set Tournament winner ($1294=1, $15D1=0, $1295=PODIUM_WIN) -> transitions to 0x0F with portrait
--   WIN_SHOTS='80,185' : with boxshots.lua's WIN=0x14|0x16 (hand won | nobody wins): shoot that many frames into the scene
--   REACH_BUBBLE=1     : in Donjara (use --mash), shoot the first "Reach!" speech bubble
--   OPT_STRESS=1     : in Options, set max turns/BGM/SFX (99) after cycling Difficulty and Sound
--   CREDITS_SHOTS=1    : in Credits, shoot every card as it finishes fading/typing

local function rd(a) return emu.read(a, emu.memType.snesMemory) end
local function wr(a, v) return emu.write(a, v, emu.memType.snesMemory) end
local function wr16(a, v) wr(a, v & 0xFF); wr(a + 1, (v >> 8) & 0xFF) end

-- Parse HAND_RANGE='lo,hi'
local hand_lo, hand_hi
if HAND_RANGE then
  local a, b = HAND_RANGE:match("^(%d+),(%d+)$")
  hand_lo, hand_hi = tonumber(a), tonumber(b)
end
local cur_hand = hand_lo
local hand_stage = 0
local hand_wait = 0
local hand_shots = 0

if hand_lo then
  L.on_exec(0xA1D6A6, 0xA1D6A6, function()
    if cur_hand and cur_hand <= hand_hi then
      wr(0x7E12B3, cur_hand)
      hand_wait = 45
    end
  end)
end

-- Podium -> Tournament Victory: set tournament mode + human winner before podium init
if PODIUM_WIN ~= nil then
  L.on_exec(0xA2A19F, 0xA2A19F, function()
    wr(0x7E1294, 1)
    wr(0x7E1295, PODIUM_WIN)
    wr(0x7E1297, 0)
    wr(0x7E15D1, 0) -- Kitaro is player 1 ($12A1=0)
    wr(0x7E15E6, 2) -- Finals
  end)
end

-- Results stress / tournament outcomes before scene 0x05 init ($A2:948C)
if RESULTS_STRESS or RESULTS_TOURN then
  L.on_exec(0xA2948C, 0xA2948C, function()
    if RESULTS_STRESS then
      wr16(0x7E1450, 9999); wr16(0x7E1452, 9999); wr16(0x7E1454, 1230); wr16(0x7E1456, 0)
      wr(0x7E1471, 0); wr(0x7E1472, 0); wr(0x7E1473, 2); wr(0x7E1474, 3) -- No. 1, No. 1, No. 3, No. 4
    elseif RESULTS_TOURN then
      wr(0x7E15E6, 0) -- Preliminaries so Finalist! / Eliminated show
      wr16(0x7E1450, 450); wr16(0x7E1452, 320); wr16(0x7E1454, 210); wr16(0x7E1456, 120)
      wr(0x7E1471, 0); wr(0x7E1472, 1); wr(0x7E1473, 2); wr(0x7E1474, 3)
      wr(0x7E1475, 1); wr(0x7E1476, 1); wr(0x7E1477, 0); wr(0x7E1478, 0)
    end
  end)
end

-- Credits: shoot 10 frames AFTER $AB:831D sets $00F9=$17 (BG3 visible) so the credit card is on screen
local cred_idx = 0
local cred_due = 0
if CREDITS_SHOTS then
  L.on_exec(0xAB831D, 0xAB831D, function()
    cred_idx = cred_idx + 1
    cred_due = 10
  end)
end

-- Options stress: force 99 turns / 99 BGM / 99 SFX after a moment
local opt_done = false
local reach_t = 0
local reach_seen = 0
local finish_t = 0
local inplay = 0
local podium_shots = 0
local win_t = 0

if REACH_DEMO then
  L.on_exec(0xA1DA15, 0xA1DA15, function()
    reach_seen = reach_seen + 1
    if reach_seen == 5 then
      L.shot("donjara_play.png")
    elseif reach_seen == 15 then
      wr(0x7E13F0, 3)
      wr(0x7E13F1, 5)
      local y = rd(0x7E1298)
      local x = rd(0x7E1299 + y)
      wr(0x7E0121 + x, rd(0x7E0121 + x) | 0x04)
      reach_t = 1
    end
  end)
end

L.on_frame(function(n)
  local sc = rd(0x7E0081)

  if CHIPS_VAL and sc >= 0x10 and sc <= 0x16 then
    wr(0x7E1295, 1)
    wr(0x7E13EF, CHIPS_VAL)
  end

  if PATA_TURNS and sc == 0x0C then
    wr(0x7E171B, PATA_TURNS)
  end

  if REACH_DEMO and reach_t > 0 then
    reach_t = reach_t + 1
    if reach_t == 45 then
      L.shot("donjara_reach.png")
      L.log("SHOT donjara_reach")
      L.finish(0)
    end
  end

  if PAIR_FINISH and sc == 0x08 and rd(0x7E0080) == 1 then
    finish_t = finish_t + 1
    if finish_t == 220 then
      wr(0x7E0082, 0x27); wr(0x7E0083, 0)
      L.log("PAIR_FINISH triggered")
    elseif finish_t == 460 then
      L.shot("pair_finished.png")
      L.finish(0)
    end
  end

  if PATA_FINISH and sc == 0x0C and rd(0x7E0080) == 1 then
    finish_t = finish_t + 1
    if finish_t == 160 then
      wr(0x7E0082, 0x14); wr(0x7E0083, 0)
      L.log("PATA_FINISH triggered")
    elseif finish_t == 420 then
      L.shot("pata_finished.png")
      L.finish(0)
    end
  end

  if cred_due > 0 then
    cred_due = cred_due - 1
    if cred_due == 0 then
      L.shot(string.format("cred_%02d.png", cred_idx))
      L.log(string.format("CRED_SHOT %02d", cred_idx))
    end
  end

  if hand_lo and WIN_SC then
    if hand_stage == 0 and sc == 0x10 and rd(0x7E0080) == 1 then
      inplay = inplay + 1
      if inplay >= 180 and rd(0x7E0082) == 0 then
        hand_stage = 1
        wr(0x7E1296, 1)
        local payer = 0
        for y = 0, 3 do wr(0x7E12AD + y, y == 1 and 1 or 0) end
        wr(0x7E12B1, payer); wr(0x7E12B4, 1)
        wr(0x7E12B3, cur_hand)
        wr(0x7E0081, WIN_SC); wr(0x7E0080, 2)
      end
    elseif hand_wait > 0 then
      hand_wait = hand_wait - 1
      if hand_wait == 0 then
        hand_shots = hand_shots + 1
        L.shot(string.format("yaku_hand%d_sc%02X.png", cur_hand, WIN_SC))
        cur_hand = cur_hand + 1
        if cur_hand <= hand_hi then
          wr(0x7E12B3, cur_hand)
          wr(0x7E0081, WIN_SC); wr(0x7E0080, 2)
        else
          L.finish(0)
        end
      end
    end
  end

  if REACH_BUBBLE and sc >= 0x10 and sc <= 0x11 then
    if win_t > 0 then
      win_t = win_t + 1
      if win_t == 12 then L.shot("reach_bubble.png"); L.finish(0) end
    else
      for i = 0, 508, 4 do  -- the bubble's first sprite: tile $1C0, on screen
        local function oam(k) return emu.read(i + k, emu.memType.snesSpriteRam) end
        if oam(2) == 0xC0 and oam(3) & 1 == 1 and oam(1) < 0xE0 then win_t = 1 end
      end
    end
  end

  if WIN_SHOTS and WIN and sc == WIN then
    win_t = win_t + 1
    for t in WIN_SHOTS:gmatch("%d+") do
      if tonumber(t) == win_t then L.shot(string.format("win_%03d.png", win_t)) end
    end
    if win_t == 260 then L.finish(0) end
  end

  if PODIUM_WIN ~= nil then
    if sc == 0x07 and rd(0x7E0080) == 1 and podium_shots == 0 and n >= 800 then
      podium_shots = 1
      L.shot("podium.png")
    elseif sc == 0x0F and rd(0x7E0080) == 1 then
      -- Shoot page 1 when waiting ($11DC == 2) and page 2 when done ($11DC == 0)
      local st = rd(0x7E11DC)
      if st == 2 and podium_shots == 1 then
        podium_shots = 2
        L.shot("tourn_win_p1.png")
      elseif st == 0 and podium_shots == 2 then
        podium_shots = 3
        L.shot("tourn_win_p2.png")
      end
    end
  end

  if OPT_STRESS and sc == 0x18 and rd(0x7E0080) == 1 and not opt_done and n >= 1100 then
    opt_done = true
    wr(0x7E1293, 99)
    wr(0x7E1808, 99)
    wr(0x7E1809, 99)
  end
end)
