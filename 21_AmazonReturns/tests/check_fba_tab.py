#!/usr/bin/env python3
"""One-off check: open the FBA tab with the sample reports loaded
and screenshot it (verification only — not a Store screenshot).

Run: DISPLAY=:95 python3 tests/check_fba_tab.py
Writes /tmp/fba_tab_check.png.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import app as app_module  # noqa: E402


def main():
    gui = app_module.App()
    gui.load_fba_samples()
    gui.tabs.select(gui.fba_tab)
    gui.update_idletasks()
    time.sleep(1)
    gui.update()
    time.sleep(1)
    code = ("import mss\n"
            "with mss.mss() as s:\n"
            "    s.shot(mon=1, output='/tmp/fba_tab_check.png')\n")
    import subprocess
    subprocess.run(["/tmp/amazret-shot-venv/bin/python", "-c", code],
                   check=True)
    print("wrote /tmp/fba_tab_check.png")
    gui.destroy()


if __name__ == "__main__":
    main()
