#!/usr/bin/env python3
"""Take the 3 Store screenshots for Amazon Returns Tracker.

Run from the 21_AmazonReturns folder:
    Xvfb :95 -screen 0 1280x800x24 &   (separate shell, or the
    script starts it — see below)
    DISPLAY=:95 /tmp/amazret-shot-venv/bin/python tests/shoot.py

Uses its own Xvfb display :95. Never pkill Xvfb by pattern.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(
    os.path.expanduser("~"), "workspace", "your_files",
    "TrienKhai_Vong11", "00_MSIX_Packaging", "screenshots")
VENV_PY = "/tmp/amazret-shot-venv/bin/python"


def shoot(mode, out):
    proc = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "app.py"),
         "--screenshot", mode],
        cwd=ROOT, env={**os.environ, "DISPLAY": ":95"})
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
    names = {"good": "amazret_free_good.png",
             "bad": "amazret_free_bad.png",
             "pro": "amazret_pro_good.png"}
    for mode, name in names.items():
        shoot(mode, os.path.join(SHOTS, name))


if __name__ == "__main__":
    main()
