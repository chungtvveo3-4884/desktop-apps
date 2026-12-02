"""Generate the mixed file set for the v2 "All file types" tests.

Layout (all under tests/files/):
  report.pdf / report_copy.pdf   - byte-identical PDFs (exact group)
  notes.docx / notes_copy.docx   - byte-identical DOCX (exact group)
  data.zip / data_copy.zip       - byte-identical ZIP (exact group)
  song.mp3 / song_copy.mp3       - byte-identical MP3 (exact group)
  subA/budget.xlsx               - same name + size as subB copy, different
  subB/budget.xlsx                 content (possible-duplicate group)
  memo.txt                       - unique, mtime 2023-08-15 (sort target)
  clip.mp4                       - unique, mtime 2024-01-20 (sort target)
  base.jpg / base_small.jpg / base_lowq.jpg - copies from tests/photos
                                   (similar-photo group, still works in
                                   all-mode; images-mode finds only these 3)
Contents are fake but deterministic byte strings — the engine only hashes
and reads sizes/mtimes, it never parses these formats.
Run: python3 gen_files.py
"""
import os
import shutil
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "files")
PHOTOS = os.path.join(HERE, "photos")


def _write(path, data, mtime=None):
    with open(path, "wb") as f:
        f.write(data)
    if mtime is not None:
        ts = datetime(*mtime).timestamp()
        os.utime(path, (ts, ts))


def _ts(y, m, d, hh=12, mm=0):
    return (y, m, d, hh, mm)


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "subA"))
    os.makedirs(os.path.join(OUT, "subB"))

    pdf = b"%PDF-1.4 fake report content " * 40          # 1160 bytes
    _write(os.path.join(OUT, "report.pdf"), pdf, _ts(2022, 3, 10, 9))
    _write(os.path.join(OUT, "report_copy.pdf"), pdf, _ts(2022, 3, 11, 9))

    docx = b"PK\x03\x04 fake docx content " * 50         # 1300 bytes
    _write(os.path.join(OUT, "notes.docx"), docx, _ts(2023, 8, 15, 12))
    _write(os.path.join(OUT, "notes_copy.docx"), docx, _ts(2023, 8, 16, 12))

    zipdata = b"PK\x03\x04 fake zip archive " * 60        # 1500 bytes
    _write(os.path.join(OUT, "data.zip"), zipdata, _ts(2021, 12, 1, 10))
    _write(os.path.join(OUT, "data_copy.zip"), zipdata, _ts(2021, 12, 2, 10))

    mp3 = b"\xff\xfb fake mp3 audio " * 80                # 1520 bytes
    _write(os.path.join(OUT, "song.mp3"), mp3, _ts(2024, 6, 30, 18))
    _write(os.path.join(OUT, "song_copy.mp3"), mp3, _ts(2024, 7, 1, 18))

    # Same name + same size (200 bytes), different content -> "possible".
    _write(os.path.join(OUT, "subA", "budget.xlsx"), b"A" * 200,
           _ts(2023, 1, 5, 8))
    _write(os.path.join(OUT, "subB", "budget.xlsx"), b"B" * 200,
           _ts(2023, 1, 6, 8))

    _write(os.path.join(OUT, "memo.txt"),
           b"Meeting notes, unique file.\n", _ts(2023, 8, 15, 12))
    _write(os.path.join(OUT, "clip.mp4"),
           b"\x00\x00\x00\x18ftyp fake video " * 40, _ts(2024, 1, 20, 15))

    for name in ("base.jpg", "base_small.jpg", "base_lowq.jpg"):
        shutil.copyfile(os.path.join(PHOTOS, name),
                        os.path.join(OUT, name))

    total = sum(len(fs) for _r, _d, fs in os.walk(OUT))
    print("generated %d files in %s" % (total, OUT))


if __name__ == "__main__":
    main()
