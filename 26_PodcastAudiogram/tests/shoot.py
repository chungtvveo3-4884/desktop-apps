#!/usr/bin/env python3
"""Take the 3 Store screenshots for Podcast Audiogram Maker.

Run from the 26_PodcastAudiogram folder:
    /tmp/audiogram-shot-venv/bin/python tests/shoot.py

Uses its own Xvfb display :97. Never pkill Xvfb by pattern —
kill it by PID (the script records the PID and kills that PID
only). Needs mss installed in the venv used to run it.
"""

import os
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(
    os.path.expanduser("~"), "workspace", "your_files",
    "TrienKhai_Vong11", "00_MSIX_Packaging", "screenshots")


def shoot(mode, out):
    proc = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "app.py"),
         "--screenshot", out, mode],
        cwd=ROOT, env={**os.environ, "DISPLAY": ":97"})
    proc.wait(timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"screenshot {mode} failed "
                           f"(exit {proc.returncode})")
    print("wrote", out)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    xvfb = subprocess.Popen(
        ["Xvfb", ":97", "-screen", "0", "1280x800x24"])
    try:
        time.sleep(2)
        names = {"good": "audiogram_good.png",
                 "bad": "audiogram_bad.png",
                 "pro": "audiogram_pro.png"}
        for mode, name in names.items():
            shoot(mode, os.path.join(SHOTS, name))
    finally:
        xvfb.send_signal(signal.SIGTERM)
        try:
            xvfb.wait(timeout=5)
        except subprocess.TimeoutExpired:
            xvfb.kill()


if __name__ == "__main__":
    main()
