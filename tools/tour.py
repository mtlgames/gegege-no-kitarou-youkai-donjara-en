"""tour.py: Phase 8 QA emulator tour (EN or JP ROM) with coverage logging and readable 2x contact sheets.

    python -X utf8 tools/tour.py [ROM] [--out work/qa/tour] [--cover work/qa/cover] [--only SCENE,...] [--jobs 6]

Default ROM: build/donjara_en.st. Builds one readable PNG sheet per scene under --out, and logs every reached string's
address under --cover/<scene>/log.txt (plus a copy of build/strings.tsv when touring build/donjara_en.st).
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS  # noqa: E402
sys.path.append(SCRIPTS)
from pool import run_cmd, run_pool  # noqa: E402

WARP = "tools/debug/warp.lua"
BOXES = "tools/debug/boxshots.lua"
VIEW = "tools/debug/string_viewer.lua"
COVER = "tools/debug/cover.lua"
HOOKS = "tools/debug/tour_hooks.lua"

# scene -> (frames, scripts, vars, extra_args, shot_globs, crop_box_or_None, cols)
# Every scene logs TEXT coverage via COVER and produces <out>/<scene>.png at 2x scale.
SCENES: dict[str, tuple] = {
    # 1. Boot intro flying logo (#1), Title logo & copyright (#2, #3), Start prompt (#4)
    "boot_title": (
        1180, [COVER], [],
        ["--shots", "230,310,390,620,1080,1150"],
        ["f000230.png", "f000310.png", "f000390.png", "f000620.png", "f001080.png", "f001150.png"],
        None, 2,
    ),
    # 2. Title A-B-B-A + Start -> Game Select film strip across all 5 cards incl. Triathlon (#5, #6)
    "select_cards": (
        2100, [COVER], [],
        ["--route-str",
         "1080 -;6 a;18 -;6 b;18 -;6 b;18 -;6 a;24 -;8 start;260 -;"
         "6 down;90 -;6 down;90 -;6 down;90 -;6 down;90 -",
         "--shots", "1390,1490,1590,1690,1790,1850"],
        ["f001390.png", "f001490.png", "f001590.png", "f001690.png", "f001790.png", "f001850.png"],
        None, 2,
    ),
    # 3. All 7 Game Select dynamic text strings (select_00..06)
    "select_text": (
        4500, [VIEW, COVER], ["VIEW_BLOCK='select'"], [],
        ["select_00_*.png", "select_01_*.png", "select_02_*.png", "select_03_*.png",
         "select_04_*.png", "select_05_*.png", "select_06_*.png"],
        None, 2,
    ),
    # 4. Options menu: initial + cycle Difficulty (Easy/Normal/Hard) + Sound (Stereo/Mono) + stress 99
    "options": (
        1500, [WARP, COVER, HOOKS], ["SCENE='options'", "OPT_STRESS=1"],
        ["--route-str",
         "780 -;6 left;40 -;6 right;40 -;6 right;40 -;6 down;30 -;6 down;30 -;6 down;30 -;6 down;30 -;6 right;40 -;"
         "6 up;30 -;6 up;30 -;6 right;30 -;6 up;30 -;6 right;30 -;6 up;30 -;6 right;30 -",
         "--shots", "760,810,895,1090,1260,1450"],
        ["f000760.png", "f000810.png", "f000895.png", "f001090.png", "f001260.png", "f001450.png"],
        None, 2,
    ),
    # 5. Player Count (#6 How Many Players? + bg3_playercnt_00)
    "player_count": (
        1050, [WARP, COVER], ["SCENE='player_count'"],
        ["--route-str", "800 -;8 right;45 -;8 right;45 -", "--shots", "780,860,920"],
        ["f000780.png", "f000860.png", "f000920.png"],
        None, 2,
    ),
    # 6. Character Select (#6 Character Select + bg3_charsel_00 + bg3_charsel_code_00)
    "char_select": (
        1250, [WARP, BOXES, COVER], ["SCENE='char_select'"],
        ["--mash", "20", "--shots", "740,860"],
        ["f000740.png", "f000860.png", "charsel_go_1.png"],
        None, 2,
    ),
    # 7. Played warm chain (Game Select -> Basic/Special -> Char Select -> Tourn Intro, checks inversion carry-over)
    "warm_chain": (
        1600, [WARP, COVER], ["SCENE='select_tourn'"],
        ["--mash", "200", "--shots", "900,1150,1450"],
        ["f000900.png", "f001150.png", "f001450.png"],
        None, 2,
    ),
    # 8. Donjara Order + Dice Roll
    "donjara_order": (
        950, [WARP, COVER], ["SCENE='donjara_order'"], ["--shots", "850"],
        ["f000850.png"], None, 1,
    ),
    "donjara_roll": (
        950, [WARP, COVER], ["SCENE='donjara_roll'"], ["--shots", "850"],
        ["f000850.png"], None, 1,
    ),
    # 9. Donjara main table + REACH badge (#7)
    "donjara_table": (
        4800, [WARP, HOOKS, COVER], ["SCENE='donjara_order'", "REACH_DEMO=1"], ["--mash", "30"],
        ["donjara_play.png", "donjara_reach.png"], None, 2,
    ),
    # 10. Donjara turn box + all 8 yaku hands (pay_all 1..4 with Special chips=99, pay_one 5..8 with chips=12)
    "donjara_yaku_1": (
        5800, [WARP, HOOKS, BOXES, COVER],
        ["SCENE='donjara_order'", "WIN_SC=0x14", "HAND_RANGE='1,4'", "CHIPS_VAL=99", "BOXWAIT=20"],
        ["--mash", "30"],
        ["donjara_turn_1.png", "yaku_hand1_sc14.png", "yaku_hand2_sc14.png",
         "yaku_hand3_sc14.png", "yaku_hand4_sc14.png"],
        None, 2,
    ),
    "donjara_yaku_2": (
        5800, [WARP, HOOKS, BOXES, COVER],
        ["SCENE='donjara_order'", "WIN_SC=0x15", "HAND_RANGE='5,8'", "CHIPS_VAL=12", "BOXWAIT=20"],
        ["--mash", "30"],
        ["yaku_hand5_sc15.png", "yaku_hand6_sc15.png", "yaku_hand7_sc15.png", "yaku_hand8_sc15.png"],
        None, 2,
    ),
    # The winner's bubble and flying letters, and the drawn hand (#13-#15)
    "donjara_won": (
        4000, [WARP, BOXES, HOOKS, COVER], ["SCENE='donjara_order'", "WIN=0x14", "WIN_SHOTS='80,152,185,210'"],
        ["--mash", "30"], ["win_080.png", "win_152.png", "win_185.png", "win_210.png"], None, 2,
    ),
    "donjara_reach": (
        # CHIPS_VAL turns Special rules on: only Special has Reach
        9000, [WARP, BOXES, HOOKS, COVER], ["SCENE='donjara_order'", "REACH_BUBBLE=1", "CHIPS_VAL=50"],
        ["--mash", "30"], ["reach_bubble.png"], None, 1,
    ),
    "donjara_drawn": (
        4000, [WARP, BOXES, HOOKS, COVER], ["SCENE='donjara_order'", "WIN=0x16", "WIN_SHOTS='40,65,80'"],
        ["--mash", "30"], ["win_040.png", "win_065.png", "win_080.png"], None, 2,
    ),
    # The player wins: the ball opens after A on the podium (#16, #17)
    "podium_won": (
        1700, [WARP, COVER], ["SCENE='podium_won'"],
        ["--route-str", "900 -;6 a;700 -", "--shots", "960,1040,1070,1280,1400,1600"],
        ["f000960.png", "f001040.png", "f001070.png", "f001280.png", "f001400.png", "f001600.png"], None, 2,
    ),
    # 11. Tournament Intro & Bracket (#8 Donjara Tournament, A/B Block, Finals + both BG3 boxes)
    "tourn_bracket": (
        1600, [WARP, COVER], ["SCENE='tourn_intro'"],
        ["--route-str", "840 -;8 a;260 -;8 a;300 -", "--shots", "820,1080,1280,1520"],
        ["f000820.png", "f001080.png", "f001280.png", "f001520.png"],
        None, 2,
    ),
    # 12. Podium -> Tournament Basic Victory (real portrait + both pages of tourn_win_basic)
    "tourn_win_basic": (
        3200, [WARP, COVER, HOOKS], ["SCENE='podium'", "PODIUM_WIN=0"],
        ["--mash", "40"],
        ["podium.png", "tourn_win_p1.png", "tourn_win_p2.png"],
        None, 2,
    ),
    # 13. Podium -> Tournament Special Victory (real portrait + both pages of tourn_win_special, A-B-B-A hint)
    "tourn_win_special": (
        3200, [WARP, COVER, HOOKS], ["SCENE='podium'", "PODIUM_WIN=1"],
        ["--mash", "40"],
        ["podium.png", "tourn_win_p1.png", "tourn_win_p2.png"],
        None, 2,
    ),
    # 14. Results screens: Free Play + Continue prompt, Tournament (Finalist! / Eliminated #9), Pair, Pata, Tri + Ties/9999 stress (#10)
    "results_free": (
        1100, [WARP, BOXES, COVER, HOOKS], ["SCENE='results_free'", "RESULTS_STRESS=1"],
        ["--route-str", "800 -;8 a;80 -", "--shots", "760,960"],
        ["f000760.png", "f000960.png"],
        None, 2,
    ),
    "results_tourn": (
        1000, [WARP, COVER, HOOKS], ["SCENE='results_tourn'", "RESULTS_TOURN=1"],
        ["--shots", "760,860"],
        ["f000760.png", "f000860.png"],
        None, 2,
    ),
    "results_other": (
        950, [WARP, COVER], ["SCENE='results_pair'"], ["--shots", "800"],
        ["f000800.png"], None, 1,
    ),
    "results_pata": (
        950, [WARP, COVER], ["SCENE='results_pata'"], ["--shots", "800"],
        ["f000800.png"], None, 1,
    ),
    "results_tri": (
        950, [WARP, COVER], ["SCENE='results_tri'"], ["--shots", "800"],
        ["f000800.png"], None, 1,
    ),
    # 15. Pair Match: turn, score (+10/+5/+1, Go again!), double, half, Finished! (#12)
    "pair_double": (
        4200, [WARP, BOXES, COVER], ["SCENE='pair_match'", "CPU=1", "DOUBLE=1"], [],
        ["pair_turn_1.png", "pair_score_3.png", "pair_double_1.png"],
        None, 2,
    ),
    "pair_half_finish": (
        4200, [WARP, BOXES, COVER, HOOKS], ["SCENE='pair_match'", "CPU=1", "HALF=1"], [],
        ["pair_half_1.png"],
        None, 1,
    ),
    "pair_finish": (
        1600, [WARP, HOOKS, COVER], ["SCENE='pair_match'", "PAIR_FINISH=1"], ["--route-str", "800 -;8 a;800 -"],
        ["pair_finished.png"],
        None, 1,
    ),
    # 16. Pata-Pata: turn + turns-left stress 99 + Finished! (#12)
    "pata_pata": (
        1600, [WARP, HOOKS, BOXES, COVER], ["SCENE='pata_pata'", "PATA_TURNS=99", "PATA_FINISH=1"],
        ["--shots", "780"],
        ["f000780.png", "pata_turn_1.png", "pata_finished.png"],
        None, 2,
    ),
    # 17. Triathlon Event Intros 1, 2, 3 (Event 1..3 + Pair Match Game, Pata-Pata Territory, Donjara #10)
    "tri_intro_1": (950, [WARP, COVER], ["SCENE='tri_intro_1'"], ["--shots", "820"], ["f000820.png"], None, 1),
    "tri_intro_2": (950, [WARP, COVER], ["SCENE='tri_intro_2'"], ["--shots", "820"], ["f000820.png"], None, 1),
    "tri_intro_3": (950, [WARP, COVER], ["SCENE='tri_intro_3'"], ["--shots", "820"], ["f000820.png"], None, 1),
    # 18. Slot-B Coin Link: played flow (pages 0..3 -> slotb_gap Yes/No -> #11) + string_viewer (all 7 ptrs incl. slotb_05/06)
    "slotb_flow": (
        1800, [WARP, COVER], ["SCENE='slotb_coin'"],
        ["--mash", "25", "--shots", "760,920,1080,1220,1360,1520"],
        ["f000760.png", "f000920.png", "f001080.png", "f001220.png", "f001360.png", "f001520.png"],
        None, 2,
    ),
    "slotb_text": (
        4500, [VIEW, COVER], ["VIEW_BLOCK='slotb'"], [],
        ["slotb_00_*.png", "slotb_01_*.png", "slotb_02_*.png", "slotb_03_*.png",
         "slotb_05_*.png", "slotb_06_*.png"],
        None, 2,
    ),
    # 19. Staff Credits (every card from credits_01 through credits_25 = The End)
    "credits": (
        5900, [WARP, COVER, HOOKS], ["SCENE='credits'", "CREDITS_SHOTS=1"], [],
        [f"cred_{i:02d}.png" for i in range(1, 14)],
        None, 3,
    ),
}


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    h.update(path.read_bytes())
    return h.hexdigest()


def build_sheet(run_dir: Path, globs: list[str], crop: tuple | None, cols: int, dest: Path) -> list[str]:
    missing = []
    imgs = []
    for pat in globs:
        hits = sorted(run_dir.glob(pat))
        if not hits:
            missing.append(f"{dest.stem}: missing {pat}")
        else:
            im = Image.open(hits[-1]).convert("RGB")
            if crop:
                im = im.crop(crop)
            imgs.append(im)
    if not imgs:
        return missing
    w, h = max(i.width for i in imgs), max(i.height for i in imgs)
    c = min(cols, len(imgs))
    r = (len(imgs) + c - 1) // c
    sheet = Image.new("RGB", (c * w, r * h), (20, 20, 20))
    for idx, im in enumerate(imgs):
        sheet.paste(im, (idx % c * w, idx // c * h))
    # 2x nearest-neighbour so every pixel-font character is crisp and >= 512 px wide
    sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.Resampling.NEAREST)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest)
    return missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom", nargs="?", default=str(ROOT / "build/donjara_en.st"))
    ap.add_argument("--out", type=Path, default=ROOT / "work/qa/tour")
    ap.add_argument("--cover", type=Path, default=None, help="dir for per-scene log.txt (default: work/qa/cover for EN)")
    ap.add_argument("--only", help="comma-separated scene names")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--force", action="store_true", help="ignore cached markers")
    a = ap.parse_args()

    rom = Path(a.rom).resolve()
    if not rom.is_file():
        sys.exit(f"ROM not found: {rom}")
    cover = a.cover or (ROOT / "work/qa/cover" if rom.name == "donjara_en.st" else a.out / "_runs")
    names = [n for n in SCENES if not a.only or n in a.only.split(",")]
    if not names:
        sys.exit("no matching scenes")

    rom_hash = sha1_file(rom)
    scripts_hash = hashlib.sha1(b"".join(
        (ROOT / p).read_bytes() for p in (WARP, BOXES, VIEW, COVER, HOOKS, "tools/tour.py")
    )).hexdigest()[:12]

    def job_key(n: str) -> str:
        return f"{rom_hash}:{scripts_hash}:{n}"

    def run_one(n: str) -> int:
        frames, scripts, vars_, extra, *_ = SCENES[n]
        out_dir = cover / n
        if out_dir.exists():
            shutil.rmtree(out_dir, ignore_errors=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            sys.executable, "-X", "utf8", str(ROOT / "tools/st.py"), "emu.py",
            str(rom), "--out", str(out_dir), "--frames", str(frames), *extra,
        ]
        for s in scripts:
            cmd += ["--script", str(ROOT / s)]
        for v in vars_:
            cmd += ["--var", v]
        timeout = max(90, int(frames / 10) + 60)
        return run_cmd(cmd, out_dir / "emu_run.log", timeout)

    res = run_pool(
        names, run_one, workers=a.jobs,
        key=None if a.force else job_key,
        marker=None if a.force else (lambda n: cover / n / "done"),
        cost=lambda n: SCENES[n][0],
    )

    bad = [f"{n}: {s}" for n, s in res.items() if s.startswith("FAIL")]
    for n in names:
        if res.get(n, "").startswith("FAIL"):
            continue
        _, _, _, _, globs, crop, cols = SCENES[n]
        bad += build_sheet(cover / n, globs, crop, cols, a.out / f"{n}.png")

    strings_src = ROOT / "build/strings.tsv"
    if rom.name == "donjara_en.st" and strings_src.is_file():
        cover.mkdir(parents=True, exist_ok=True)
        shutil.copy2(strings_src, cover / "strings.tsv")

    for n in names:
        print(f"  {n:20s} {res[n]}")
    if bad:
        print("ERRORS:\n  " + "\n  ".join(bad))
        return 1
    print(f"tour: {len(names)} scenes -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
