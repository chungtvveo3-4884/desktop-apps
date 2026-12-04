#!/usr/bin/env python3
"""Capture the 3 Store screenshots (1280x800) for Shift Scheduler.
Run: /tmp/shift-venv/bin/python tests/shoot.py
Starts its own Xvfb :91; the app captures itself via mss and exits.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.expanduser(
    "~/workspace/your_files/TrienKhai_Vong11/00_MSIX_Packaging/"
    "screenshots")
VENV = "/tmp/shift-venv/bin/python"

SHOTS = [("shift_good.png", "good"),
         ("shift_bad.png", "bad"),
         ("shift_pro.png", "pro")]


def main():
    os.makedirs(OUT, exist_ok=True)
    env = dict(os.environ, DISPLAY=":91")
    xvfb = subprocess.Popen(["Xvfb", ":91", "-screen", "0",
                             "1280x800x24"])
    try:
        time.sleep(2)
        for name, mode in SHOTS:
            path = os.path.join(OUT, name)
            if os.path.exists(path):
                os.remove(path)
            proc = subprocess.run(
                [VENV, "app.py", "--screenshot", path, mode],
                cwd=ROOT, env=env, capture_output=True, text=True,
                timeout=90)
            print(f"{name}: rc={proc.returncode} "
                  f"{proc.stdout.strip()} {proc.stderr.strip()[-200:]}")
            if not os.path.exists(path):
                print(f"  MISSING {path}")
                sys.exit(1)
            size = os.path.getsize(path)
            print(f"  {size} bytes")
    finally:
        xvfb.terminate()


if __name__ == "__main__":
    main()
