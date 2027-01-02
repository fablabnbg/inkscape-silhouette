#!/usr/bin/env python3
"""Add pyusb to a copy of the extension: add_pyusb.py <folder of the copy>

The Python that comes with Inkscape for Windows has no pyusb, so the Windows
package includes it. Graphtec.py looks for it in silhouette/pyusb.
Used by distribute.sh and by the tests in .github/workflows/run-tests.yml.
To use a git clone with Inkscape's Python on Windows, run: python distribute/add_pyusb.py .
"""
import shutil
import subprocess
import sys
from pathlib import Path

if len(sys.argv) != 2:
    sys.exit(__doc__)

target = Path(sys.argv[1]) / "silhouette" / "pyusb"
requirements = Path(__file__).resolve().parent / "win-requirements.txt"
shutil.rmtree(target, ignore_errors=True)  # pip does not replace an older version
sys.exit(subprocess.call([
    sys.executable, "-m", "pip", "install", "--target", str(target), "--no-deps", "--no-compile",
    "--only-binary", ":all:", "--require-hashes", "-r", str(requirements)]))
