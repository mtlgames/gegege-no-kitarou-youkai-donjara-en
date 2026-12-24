"""st.py: run a skill script with Sufami Turbo (.st) support.

    python -X utf8 tools/st.py fetch_emu.py st-bios            # BIOS -> tools/mesen/Firmware/SufamiTurbo.sfc
    python -X utf8 tools/st.py emu.py build/donjara_en.st --out work/qa/smoke --smoke
    python -X utf8 tools/st.py scene_states.py regen ...       # any script of the skill, same arguments

Mesen maps the cart behind the Sufami Turbo BIOS only when the file is named *.st; as .sfc it runs as a bare LoROM and
stays black. The skill's emu.py does not know .st, so this adds it in memory (the skill folder is shared by other
projects). Skill scripts that start emu.py as a new process are sent back through this file."""
import importlib
import os
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.pop(0)  # tools/: a repo module must not shadow a skill one
sys.path.append(str(HERE))
from skill import SCRIPTS  # noqa: E402

sys.path.insert(0, SCRIPTS)
STBIOS = ("Nintendo/SuFami%20Turbo/STBIOS.bin", "mesen/Firmware/SufamiTurbo.sfc",
          "ef86ea192eed03d5c413fdbbfd46043be1d7a127")


def reroute(cmd):
    """[python, .../scripts/emu.py, ...] -> [python, tools/st.py, emu.py, ...]; other commands unchanged."""
    if isinstance(cmd, (list, tuple)):
        for i, arg in enumerate(cmd):
            script = os.path.basename(str(arg))
            if script in ("emu.py", "humanqa.py") and os.path.samefile(os.path.dirname(arg) or ".", SCRIPTS):
                return [*cmd[:i], str(Path(__file__).resolve()), script, *cmd[i + 1:]]
    return cmd


class Popen(subprocess.Popen):
    def __init__(self, args, *a, **kw):
        super().__init__(reroute(args), *a, **kw)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    name = Path(sys.argv[1]).stem
    script = os.path.join(SCRIPTS, name + ".py")
    if not os.path.isfile(script):
        sys.exit(f"no skill script {name}.py in {SCRIPTS}")
    import emu
    import fetch_emu
    emu.SYSTEMS[".st"] = "snes"
    fetch_emu.BIOS["st-bios"] = STBIOS
    runs = name == "emu" and any(a.lower().endswith(".st") for a in sys.argv[2:])
    if runs and not (HERE / STBIOS[1]).is_file():
        sys.exit("no Sufami Turbo BIOS: run python -X utf8 tools/st.py fetch_emu.py st-bios")
    subprocess.Popen = Popen
    sys.argv = [script, *sys.argv[2:]]
    if name == "humanqa":  # its Orca tab imports it as a module, so .st must be added there and not in __main__
        importlib.import_module(name).SYSTEM_OF[".st"] = "snes"
    if name in ("emu", "fetch_emu", "humanqa"):
        sys.exit(importlib.import_module(name).main())
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
