#!/usr/bin/env python3
"""Take the 3 Store screenshots for Returns Watcher for Walmart.

Run from the 25_WalmartReturns folder:
    Xvfb :96 -screen 0 1280x800x24 &   (separate shell, or the
    script starts it — see below)
    /tmp/walret-shot-venv/bin/python tests/shoot.py

Uses its own Xvfb display :96. Never pkill Xvfb by pattern —
kill it by PID (the script records the PID and kills that PID
only).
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
        cwd=ROOT, env={**os.environ, "DISPLAY": ":96"})
    proc.wait(timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"screenshot {mode} failed "
                           f"(exit {proc.returncode})")
    print("wrote", out)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    xvfb = subprocess.Popen(
        ["Xvfb", ":96", "-screen", "0", "1280x800x24"])
    try:
        time.sleep(2)
        names = {"good": "walmart_returns_good.png",
                 "bad": "walmart_returns_bad.png",
                 "pro": "walmart_returns_pro.png"}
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
