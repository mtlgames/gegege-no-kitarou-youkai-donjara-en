"""boxtour.py: a cold-boot shot of every text box, from any build.

    python -X utf8 tools/boxtour.py [ROM] [--out work/qa/shots/boxes] [--only select_desc,...]

Default ROM: build/donjara_marker.st (`build.py --marker`). Writes one PNG per text group of docs/boxes.tsv; the runs
stay in <out>/_runs. Exits 1 when a box was never drawn. About a minute with 6 emulators at a time.
"""
import argparse
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WARP, BOXES, VIEW = (f"tools/debug/{n}.lua" for n in ("warp", "boxshots", "string_viewer"))

# run -> (frames, scripts, vars, extra emu.py arguments)
RUNS = {
    "select": (4500, [VIEW], ["VIEW_BLOCK='select'"], []),
    # played, not warped: the state one screen leaves (inverted glyphs) reaches the next
    "warm": (1500, [WARP], ["SCENE='select_tourn'"], ["--mash", "200", "--shots", "900,1150,1450"]),
    "slotb_view":(4500, [VIEW], ["VIEW_BLOCK='slotb'"], []),
    "slotb": (1700, [WARP], ["SCENE='slotb_coin'"], ["--mash", "20", "--shot-every", "20"]),
    "tourn": (3000, [VIEW], ["VIEW_BLOCK='tourn'"], []),
    "tourn_b": (1310, [WARP], ["SCENE='tourn_win_basic'"], ["--mash", "20", "--shots", "1300"]),
    "credits": (2400, [WARP], ["SCENE='credits'"], ["--shot-every", "200"]),
    "options": (900, [WARP], ["SCENE='options'"], []),
    "player_count": (900, [WARP], ["SCENE='player_count'"], []),
    "tri": (900, [WARP], ["SCENE='tri_intro_2'"], []),
    "order": (900, [WARP], ["SCENE='donjara_order'"], []),
    "roll": (900, [WARP], ["SCENE='donjara_roll'"], []),
    "pata": (1000, [WARP], ["SCENE='pata_pata'"], []),
    "charsel": (1200, [WARP, BOXES], ["SCENE='char_select'"], ["--mash", "20", "--shots", "690"]),
    "tourn_intro": (1300, [WARP], ["SCENE='tourn_intro'"], ["--shot-every", "10"]),
    "continue": (760, [WARP], ["SCENE='results_free'"], ["--mash", "60"]),
    "pair_c": (4000, [WARP, BOXES], ["SCENE='pair_match'", "CPU=1", "HALF=1"], []),
    "pair_b": (4000, [WARP, BOXES], ["SCENE='pair_match'", "CPU=1", "DOUBLE=1"], []),
    "pay_all": (3400, [WARP, BOXES], ["SCENE='donjara_order'", "WIN=0x14", "HAND=2", "CHIPS=1"], ["--mash", "30"]),
    "pay_one": (3400, [WARP, BOXES], ["SCENE='donjara_order'", "WIN=0x15", "HAND=3"], ["--mash", "30"]),
}
# group -> shots (run, file pattern; the last match counts). All must exist.
SHOTS = {
    "select_desc": [("select", f"select_0{n}_*.png") for n in range(5)],
    "select_menu": [("select", "select_05_*.png"), ("select", "select_06_*.png"), ("warm", "f000900.png")],
    "slotb": [("slotb_view", "slotb_00_*.png"), ("slotb", "f001320.png"), ("slotb_view", "slotb_05_*.png")],
    "tourn_win": [("tourn", "tourn_00_*.png"), ("tourn", "tourn_01_*.png"), ("tourn_b", "f001300.png")],
    "credits": [("credits", "f002200.png")],
    "yaku": [("pay_all", "donjara_pay_hand2_*.png"), ("pay_one", "donjara_pay_hand3_*.png")],
    "bg3_donjara_a1": [("order", "final.png"), ("roll", "final.png"), ("pay_all", "donjara_turn_1.png"),
                       ("pay_all", "donjara_pay_hand2_*.png"), ("pay_one", "donjara_pay_hand3_*.png")],
    "bg3_charsel": [("charsel", "f000690.png"), ("charsel", "charsel_go_1.png"), ("warm", "f001150.png")],
    "bg3_tourn_intro": [("tourn_intro", "f000900.png"), ("tourn_intro", "f001100.png"), ("warm", "f001450.png")],
    "bg3_continue": [("continue", "final.png")],
    "bg3_playercnt": [("player_count", "final.png")],
    "bg3_tri_header": [("tri", "final.png")],
    "bg3_options": [("options", "final.png")],
    "bg3_pairmatch": [("pair*", "pair_turn_1.png"), ("pair*", "pair_score_2.png"), ("pair*", "pair_double_1.png"),
                      ("pair*", "pair_half_1.png")],
    "bg3_patapata": [("pata", "final.png")],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom", nargs="?", default=str(ROOT / "build/donjara_marker.st"))
    ap.add_argument("--out", type=Path, default=ROOT / "work/qa/shots/boxes")
    ap.add_argument("--only", help="comma-separated groups")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    groups = {g: s for g, s in SHOTS.items() if not a.only or g in a.only.split(",")}
    runs = a.out / "_runs"
    need = [r for r in RUNS if any(Path(r).match(pat) for s in groups.values() for pat, _ in s)]
    need.sort(key=lambda r: -RUNS[r][0])  # longest first: the pool ends sooner

    def run(name: str) -> str | None:
        frames, scripts, vars_, extra = RUNS[name]
        out = runs / name
        shutil.rmtree(out, ignore_errors=True)
        cmd = [sys.executable, "-X", "utf8", str(ROOT / "tools/st.py"), "emu.py", a.rom, "--out", str(out),
               "--frames", str(frames), *extra]
        for s in scripts:
            cmd += ["--script", str(ROOT / s)]
        for v in vars_:
            cmd += ["--var", v]
        got = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT)
        return f"{name}: emu.py exit {got.returncode}\n{got.stdout[-400:]}{got.stderr[-400:]}" if got.returncode else None

    with ThreadPoolExecutor(a.jobs) as pool:
        bad = [r for r in pool.map(run, need) if r]
    for group, shots in groups.items():
        found = []
        for pat, name in shots:
            hits = sorted(runs.glob(f"{pat}/{name}"))
            if hits:
                found.append(Image.open(hits[-1]).convert("RGB"))
            else:
                bad.append(f"{group}: no {pat}/{name}, the box was never drawn")
        if found:
            w = max(i.width for i in found)
            cols = min(3, len(found))
            sheet = Image.new("RGB", (cols * w, (len(found) + cols - 1) // cols * found[0].height))
            for n, im in enumerate(found):
                sheet.paste(im, (n % cols * w, n // cols * found[0].height))
            sheet.resize((sheet.width * 2, sheet.height * 2), 0).save(a.out / f"{group}.png")
    print("\n".join(bad + [f"boxtour: {len(groups)} groups, {len(bad)} problems"]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
