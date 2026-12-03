#!/usr/bin/env python3
"""Headless tests for the Etsy Listing QA Checker — Desktop Edition.

Run:  python3 test_desktop.py
No display needed. Exit 0 = all tests pass.

Covers:
  1. Engine on the bundled samples (same counts as CLI v1.0):
     good = 0 errors, bad = 6 errors + 11 warnings.
  2. The 5 desktop-only checks (X01-X05) on crafted inputs.
  3. Licence-key validation (format + checksum).
  4. Free/Pro gate: 10 rows free, 40 rows Pro.
  5. app.py imports without a display (no Tk() at import time).
  6. CSV import conversion.
  7. Photo-compliance checks (E31-E34, v1.1.0) on crafted images.
"""

import io
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app  # noqa: E402
import etsy_listing_qa as engine  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PASSED = 0


def check(name, cond, detail=""):
    global PASSED
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
    if cond:
        PASSED += 1
    else:
        raise AssertionError(f"FAILED: {name} {detail}")


def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


def main():
    total = 0

    # --- 1. Engine on bundled samples (must match CLI v1.0) ---------------
    good = os.path.join(HERE, "sample_good.txt")
    bad = os.path.join(HERE, "sample_bad.txt")
    f_good = engine.check(good)
    f_bad = engine.check(bad)
    e_good = sum(1 for f in f_good if f[0] == "ERROR")
    e_bad = sum(1 for f in f_bad if f[0] == "ERROR")
    w_bad = sum(1 for f in f_bad if f[0] == "WARNING")
    check("sample_good: 0 errors", e_good == 0, f"errors={e_good}")
    check("sample_good: 0 findings at all", len(f_good) == 0,
          f"findings={len(f_good)}")
    check("sample_bad: 6 errors", e_bad == 6, f"errors={e_bad}")
    check("sample_bad: 11 warnings", w_bad == 11, f"warnings={w_bad}")
    total += 4

    # --- 2. Desktop checks --------------------------------------------------
    base = ("Title: Handmade Soy Candle\n"
            "Tags: soy candle, lavender gift, ceramic jar\n"
            "Price: 24.99 USD\nQuantity: 5\nCategory: Home\n"
            "Photos: 2\nDescription:\n"
            "A lovely handmade candle. Ships in 2 days, returns accepted.\n")

    # X02: tag phrase repeated in the title
    rows = app.run_checks(base, pro=True)
    x02 = next(r for r in rows if r["code"] == "X02")
    check("X02 flags tag phrase in title", x02["status"] == "WARN",
          x02["message"])
    no_dup = base.replace("Tags: soy candle, lavender gift, ceramic jar",
                          "Tags: wax melt, bath soak, gift box")
    x02b = next(r for r in app.run_checks(no_dup, pro=True)
                if r["code"] == "X02")
    check("X02 passes when no tag repeats title", x02b["status"] == "PASS",
          x02b["message"])
    total += 2

    # X03: risky claim words
    risky = base.replace("A lovely handmade candle.",
                         "A candle guaranteed to cure insomnia.")
    x03 = next(r for r in app.run_checks(risky, pro=True)
               if r["code"] == "X03")
    check("X03 flags 'guaranteed'/'cure'", x03["status"] == "WARN",
          x03["message"])
    x03b = next(r for r in rows if r["code"] == "X03")
    check("X03 passes clean text", x03b["status"] == "PASS")
    total += 2

    # X04: link liveness — never FAIL; offline reports "could not check"
    with_link = base.replace("Ships in 2 days",
                             "See https://www.example-shop.com/candle "
                             "for details. Ships in 2 days")
    x04 = next(r for r in app.run_checks(with_link, pro=True)
               if r["code"] == "X04")
    check("X04 never FAILs on a link", x04["status"] in ("WARN", "PASS",
                                                         "INFO"),
          f"{x04['status']}: {x04['message'][:90]}")
    x04b = next(r for r in rows if r["code"] == "X04")
    check("X04 INFO when no links", x04b["status"] == "INFO",
          x04b["message"])
    total += 2

    # X01: image size/dimensions (Pillow-generated test images)
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        small = os.path.join(tmp, "small.png")
        big = os.path.join(tmp, "big.png")
        Image.new("RGB", (100, 100), "white").save(small)
        Image.new("RGB", (2000, 2000), "white").save(big)
        x01s = app._check_x01([small])
        check("X01 warns on 100x100 image", x01s[0] == "WARN", x01s[1])
        x01b = app._check_x01([big])
        check("X01 passes 2000x2000 image", x01b[0] == "PASS", x01b[1])
        x01n = app._check_x01([])
        check("X01 INFO with no image", x01n[0] == "INFO")
        total += 3

        # X05: image count vs Photos: field (base says Photos: 2)
        x05a = app._check_x05({"photos": "2"}, [small, big])
        check("X05 passes when count matches Photos:",
              x05a[0] == "PASS", x05a[1])
        x05b = app._check_x05({"photos": "2"}, [small])
        check("X05 warns on count mismatch", x05b[0] == "WARN", x05b[1])
        x05c = app._check_x05({}, [small])
        check("X05 INFO with no Photos: line", x05c[0] == "INFO")
        total += 3

    # --- 3. Licence keys -----------------------------------------------------
    check("licence: ETSYPRO-00000000 valid (checksum 0)",
          app.validate_licence("ETSYPRO-00000000"))
    check("licence: ETSYPRO-00000001 invalid (checksum 1)",
          not app.validate_licence("ETSYPRO-00000001"))
    check("licence: lowercase accepted",
          app.validate_licence("etsypro-00000000"))
    check("licence: non-hex rejected",
          not app.validate_licence("ETSYPRO-ABCDEFGH"))
    check("licence: wrong prefix rejected",
          not app.validate_licence("PRO-00000000"))
    check("licence: empty rejected", not app.validate_licence(""))
    # find another valid key programmatically and verify the checksum rule
    found = None
    for i in range(1, 0x10000):
        cand = f"{i:08X}"
        if sum(int(c, 16) for c in cand) % 16 == 0:
            found = "ETSYPRO-" + cand
            break
    check("licence: generated key validates",
          found is not None and app.validate_licence(found), found or "")
    total += 7

    # licence file loading (temp dir, does not touch the real licence.txt)
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "licence.txt"), "w") as f:
            f.write("ETSYPRO-00000000\n")
        check("licence file loads as Pro", app.is_pro(tmp))
        with open(os.path.join(tmp, "licence.txt"), "w") as f:
            f.write("ETSYPRO-00000001\n")
        check("bad licence file is not Pro", not app.is_pro(tmp))
    check("no licence file is not Pro", not app.is_pro(
        tempfile.mkdtemp()))
    total += 3

    # --- 4. Free/Pro gate ----------------------------------------------------
    free_rows = app.run_checks(read("sample_good.txt"), pro=False)
    check("Free tier runs exactly 10 checks", len(free_rows) == 10,
          f"rows={len(free_rows)}")
    check("Free tier covers only the 10 core codes",
          [r["code"] for r in free_rows] == app.FREE_CODES)
    pro_rows = app.run_checks(read("sample_good.txt"), pro=True)
    check("Pro tier runs exactly 40 checks", len(pro_rows) == 40,
          f"rows={len(pro_rows)}")
    check("Free tier has no E31-E34 rows",
          not any(r["code"] in ("E31", "E32", "E33", "E34")
                  for r in free_rows))
    # sample_good has exactly one advisory warning: X02 — the tag
    # "soy candle" also appears in the title. That is a genuine
    # best-practice note (the engine itself reports 0 findings).
    # The 4 new photo checks are INFO with no images added.
    check("Pro sample_good scores 39/40 (1 warning: X02)",
          app.score(pro_rows) == (39, 40, 0, 1),
          f"score={app.score(pro_rows)}")
    check("Pro sample_good warning is X02 only",
          [r["code"] for r in pro_rows if r["status"] == "WARN"] == ["X02"])
    bad_rows = app.run_checks(read("sample_bad.txt"), pro=True)
    bp, bt, be, bw = app.score(bad_rows)
    # 6 error findings from the engine, but only 5 FAIL rows: T02 fires
    # twice (two too-long tags) on one row. Desktop checks add X02 + X04
    # warnings on top of the engine's 10 warning codes.
    check("Pro sample_bad has 5 FAIL rows (6 error findings, 5 codes)",
          be == 5, f"errors={be}")
    check("Pro sample_bad has 12 warnings (10 engine + X02 + X04)",
          bw == 12, f"warnings={bw}")
    check("Pro sample_bad scores 23/40",
          (bp, bt, be, bw) == (23, 40, 5, 12),
          f"score={(bp, bt, be, bw)}")
    total += 9

    # --- 5. app.py imports without a display ----------------------------------
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    res = subprocess.run([sys.executable, "-c",
                          "import sys; sys.path.insert(0, sys.argv[1]); "
                          "import app; print('import ok, no window')",
                          HERE],
                         capture_output=True, text=True, env=env)
    check("app.py imports headless (no display, no window)",
          res.returncode == 0 and "import ok" in res.stdout,
          (res.stdout + res.stderr).strip()[-200:])
    total += 1

    # --- 6. CSV import --------------------------------------------------------
    csv_text = ("Title,Tags,Price,Quantity,Description\n"
                "\"Test Candle\",\"soy candle, gift\",19.99 USD,3,"
                "\"Nice candle. Ships fast.\"\n")
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False,
                                     encoding="utf-8") as tmp:
        tmp.write(csv_text)
        csv_path = tmp.name
    try:
        converted = app.load_file_text(csv_path)
        check("CSV converts to listing format",
              "Title: Test Candle" in converted
              and "Tags: soy candle, gift" in converted
              and "Description:" in converted, converted[:120])
        rows_csv = app.run_checks(converted, pro=False)
        check("CSV-converted listing checks without error",
              len(rows_csv) == 10)
        total += 2
    finally:
        os.unlink(csv_path)

    # --- 7. Photo checks E31-E34 (v1.1.0) ----------------------------------
    from PIL import Image as _Img
    from PIL.PngImagePlugin import PngInfo as _PngInfo

    def _row(rows, code):
        return next(r for r in rows if r["code"] == code)

    def _jpeg_exif(path, size=(2000, 2000)):
        exif = _Img.Exif()
        exif[271] = "Canon"
        exif[272] = "EOS R5"
        exif[306] = "2026:12:01 10:00:00"
        exif[36867] = "2026:12:01 10:00:00"
        _Img.new("RGB", size, "white").save(path, "JPEG", exif=exif)

    def _png_software(path, size=(2000, 2000), software="Midjourney v6"):
        info = _PngInfo()
        info.add_text("Software", software)
        _Img.new("RGB", size, "white").save(path, "PNG", pnginfo=info)

    def _plain_png(path, size=(2000, 2000)):
        _Img.new("RGB", size, "white").save(path, "PNG")

    def _noise_png(path, size=(1200, 1200)):
        # Random pixels barely compress: a 1200x1200 noise PNG is >1 MB.
        data = os.urandom(size[0] * size[1] * 3)
        _Img.frombytes("RGB", size, data).save(path, "PNG")

    with tempfile.TemporaryDirectory() as tmp:
        real_jpg = os.path.join(tmp, "real_photo.jpg")
        _jpeg_exif(real_jpg)
        stripped_png = os.path.join(tmp, "stripped.png")
        _plain_png(stripped_png)
        ai_png = os.path.join(tmp, "ai_photo.png")
        _png_software(ai_png)
        small_png = os.path.join(tmp, "small.png")
        _plain_png(small_png, size=(634, 634))
        mid_png = os.path.join(tmp, "mid.png")
        _plain_png(mid_png, size=(1000, 1000))
        big_png = os.path.join(tmp, "big.png")
        _noise_png(big_png)

        # E31: at least one photo with original EXIF
        r = _row(app.run_checks(base, images=[real_jpg], pro=True), "E31")
        check("E31 passes with an EXIF photo", r["status"] == "PASS",
              r["message"])
        r = _row(app.run_checks(base, images=[stripped_png], pro=True),
                 "E31")
        check("E31 warns when no photo has EXIF",
              r["status"] == "WARN", r["message"])
        check("E31 warn states metadata is only a signal",
              "only a signal" in r["message"])
        r = _row(app.run_checks(base, images=[], pro=True), "E31")
        check("E31 INFO with no images", r["status"] == "INFO")
        # E31 real-photo flag: via "Real photo:" listing line
        flagged = base.replace("Photos: 2",
                               "Photos: 2\nReal photo: real_photo.jpg")
        r = _row(app.run_checks(flagged, images=[real_jpg, stripped_png],
                                pro=True), "E31")
        check("E31 passes for flagged real photo (text line)",
              r["status"] == "PASS", r["message"])
        # ... and via the run_checks argument
        r = _row(app.run_checks(base, images=[real_jpg], pro=True,
                                real_photo="real_photo.jpg"), "E31")
        check("E31 passes for flagged real photo (argument)",
              r["status"] == "PASS", r["message"])
        r = _row(app.run_checks(base, images=[stripped_png], pro=True,
                                real_photo="stripped.png"), "E31")
        check("E31 warns for flagged photo without EXIF",
              r["status"] == "WARN", r["message"])
        r = _row(app.run_checks(base, images=[real_jpg], pro=True,
                                real_photo="missing.jpg"), "E31")
        check("E31 warns for flagged file that was not added",
              r["status"] == "WARN", r["message"])
        total += 8

        # E32: stripped EXIF / AI-generator metadata
        r = _row(app.run_checks(base, images=[ai_png], pro=True), "E32")
        check("E32 warns on Midjourney metadata",
              r["status"] == "WARN" and "Midjourney" in r["message"],
              r["message"])
        check("E32 warn states metadata is only a signal",
              "only a signal" in r["message"])
        r = _row(app.run_checks(base, images=[stripped_png], pro=True),
                 "E32")
        check("E32 warns on a fully stripped photo",
              r["status"] == "WARN", r["message"])
        r = _row(app.run_checks(base, images=[real_jpg], pro=True), "E32")
        check("E32 passes on an EXIF photo with no AI marker",
              r["status"] == "PASS", r["message"])
        r = _row(app.run_checks(base, images=[], pro=True), "E32")
        check("E32 INFO with no images", r["status"] == "INFO")
        total += 5

        # E33: Etsy 635 px minimum / 2000 px recommendation
        r = _row(app.run_checks(base, images=[small_png], pro=True), "E33")
        check("E33 FAILs a 634 px photo", r["status"] == "FAIL",
              r["message"])
        r = _row(app.run_checks(base, images=[mid_png], pro=True), "E33")
        check("E33 warns on a 1000 px photo", r["status"] == "WARN",
              r["message"])
        r = _row(app.run_checks(base, images=[real_jpg], pro=True), "E33")
        check("E33 passes a 2000 px photo", r["status"] == "PASS",
              r["message"])
        r = _row(app.run_checks(base, images=[], pro=True), "E33")
        check("E33 INFO with no images", r["status"] == "INFO")
        total += 4

        # E34: 1 MB upload warning (no Pillow needed)
        r = _row(app.run_checks(base, images=[big_png], pro=True), "E34")
        check("E34 warns on a file over 1 MB", r["status"] == "WARN",
              r["message"][:120])
        check("E34 big file really is over 1 MB",
              os.path.getsize(big_png) > 1024 * 1024,
              f"{os.path.getsize(big_png)} bytes")
        r = _row(app.run_checks(base, images=[stripped_png], pro=True),
                 "E34")
        check("E34 passes a small file", r["status"] == "PASS",
              r["message"])
        r = _row(app.run_checks(base, images=[], pro=True), "E34")
        check("E34 INFO with no images", r["status"] == "INFO")
        total += 4

        # E31-E34 without Pillow degrade to WARN (E34 still works:
        # it only reads file sizes, so it still passes a small file).
        saved_pil = app._PILImage
        app._PILImage = None
        try:
            r = _row(app.run_checks(base, images=[real_jpg], pro=True),
                     "E31")
            check("E31 warns without Pillow", r["status"] == "WARN")
            r = _row(app.run_checks(base, images=[real_jpg], pro=True),
                     "E32")
            check("E32 warns without Pillow", r["status"] == "WARN")
            r = _row(app.run_checks(base, images=[real_jpg], pro=True),
                     "E33")
            check("E33 warns without Pillow", r["status"] == "WARN")
            r = _row(app.run_checks(base, images=[stripped_png], pro=True),
                     "E34")
            check("E34 still passes a small file without Pillow",
                  r["status"] == "PASS", r["message"])
        finally:
            app._PILImage = saved_pil
        total += 4

    # --- 8. Engine recognises the "Real photo:" field ------------------------
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                     encoding="utf-8") as tmp:
        tmp.write(base.replace("Photos: 2",
                               "Photos: 2\nReal photo: real_photo.jpg"))
        real_path = tmp.name
    try:
        f_real = engine.check(real_path)
        check("'Real photo:' line causes no F02 finding",
              not any(f[1] == "F02" for f in f_real),
              f"findings={[f[1] for f in f_real]}")
        total += 1
    finally:
        os.unlink(real_path)

    print(f"\n{PASSED}/{total} headless tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
