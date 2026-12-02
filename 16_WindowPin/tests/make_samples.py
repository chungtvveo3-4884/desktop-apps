#!/usr/bin/env python3
"""Generate the demo window list for Window Pin + PiP tests.

Run from the 16_WindowPin folder:
    python3 tests/make_samples.py
Writes samples/windows.json — the five fake windows the demo /
fake backend lists (Notepad, Chrome/YouTube, VLC, Word, Explorer).
"""

import json
import os

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

WINDOWS = [
    {"hwnd": 0x1001, "title": "notes.txt - Notepad",
     "process": "notepad.exe"},
    {"hwnd": 0x1002,
     "title": "YouTube (lofi hip hop radio) - Google Chrome",
     "process": "chrome.exe"},
    {"hwnd": 0x1003, "title": "VLC media player", "process": "vlc.exe"},
    {"hwnd": 0x1004, "title": "Document1.docx - Word",
     "process": "WINWORD.EXE"},
    {"hwnd": 0x1005, "title": "File Explorer",
     "process": "explorer.exe"},
]


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    path = os.path.join(SAMPLES_DIR, "windows.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(WINDOWS, fh, indent=2)
    print("wrote %s (%d windows)" % (path, len(WINDOWS)))


if __name__ == "__main__":
    main()
