#!/usr/bin/env python3
"""Take the 3 Store screenshots for Year-End Sales & Tax Summary.

Run from the 20_YearEndTax folder:
    Xvfb :98 -screen 0 1280x800x24 &   (separate shell)
    DISPLAY=:98 /tmp/yearend-venv/bin/python tests/shoot.py

Uses its own Xvfb display :98. Never pkill Xvfb by pattern.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(
    os.path.expanduser("~"), "workspace", "your_files",
    "TrienKhai_Vong11", "00_MSIX_Packaging", "screenshots")
VENV_PY = "/tmp/yearend-venv/bin/python"


def shoot(mode, out):
    proc = subprocess.Popen(
        [VENV_PY, os.path.join(ROOT, "app.py"),
         "--screenshot", mode],
        cwd=ROOT, env={**os.environ, "DISPLAY": ":98"})
    time.sleep(4)
    code = (
        "import mss\n"
        f"with mss.mss() as s:\n"
        "    s.shot(mon=1, output=" + repr(out) + ")\n")
    subprocess.run([VENV_PY, "-c", code], check=True)
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    print("wrote", out)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    names = {"good": "yearend_free_good.png",
             "bad": "yearend_free_bad.png",
             "pro": "yearend_pro_good.png"}
    for mode, name in names.items():
        shoot(mode, os.path.join(SHOTS, name))


if __name__ == "__main__":
    main()
