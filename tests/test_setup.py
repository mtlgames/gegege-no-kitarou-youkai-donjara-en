"""The dump is the supported one, and tools/st.py sends the skill's own emu.py calls back through itself."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom/kitarou-donjara.st"


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_dump():
    assert subprocess.run([sys.executable, "tools/check_rom.py"], cwd=ROOT).returncode == 0
    assert ROM.read_bytes()[:14] == b"BANDAI SFC-ADX"


def test_reroute():
    r = subprocess.run([sys.executable, "tools/skill.py"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        pytest.skip("skill not installed")
    code = ("import json, sys; sys.path.insert(0, ''); sys.path.insert(0, 'tools'); import st; "
            "print(json.dumps([st.reroute(['py', st.SCRIPTS + '/emu.py', 'a.st']), st.reroute(['mesen.exe', 'a.st']), "
            "st.reroute(['py', st.SCRIPTS + '/humanqa.py', 'play'])]))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    routed, other, human = json.loads(out)
    assert routed == ["py", str(ROOT / "tools/st.py"), "emu.py", "a.st"]
    assert human == ["py", str(ROOT / "tools/st.py"), "humanqa.py", "play"]
    assert other == ["mesen.exe", "a.st"]
