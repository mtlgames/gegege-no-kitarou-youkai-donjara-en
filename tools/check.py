"""check.py: the repo's one-command check (text lint, width gate, tests). The pre-commit hook runs it; exit code gates the commit."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

for args in (["tools/batches.py", "check"], ["tools/batches.py", "lint"], ["tools/fit.py"],
             ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]):
    if subprocess.call([sys.executable, "-X", "utf8", *args], cwd=ROOT):
        sys.exit(f"check.py: failed: {' '.join(args)}")
