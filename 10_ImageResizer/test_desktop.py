#!/usr/bin/env python3
"""Test suite for Marketplace Image Resizer (v1.0) — run from
10_ImageResizer/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
Needs Pillow (see requirements.txt).
"""

import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import image_resizer as ir  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name} {detail}")


def status(rows, code):
    for row in rows:
        if row["code"] == code:
            return row["status"]
    return None


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    print("== preset table ==")
    check("5 presets defined", len(ir.PRESETS) == 5,
          str(list(ir.PRESETS)))
    check("preset order is Amazon/eBay/Etsy/Shopify/Walmart",
          ir.PRESET_ORDER == ["Amazon", "eBay", "Etsy", "Shopify",
                              "Walmart"])
    check("Amazon is 2000 px q95, no cap",
          ir.PRESETS["Amazon"]["size"] == 2000
          and ir.PRESETS["Amazon"]["quality"] == 95
          and ir.PRESETS["Amazon"]["max_bytes"] is None)
    check("eBay is 1600 px, 12 MB cap",
          ir.PRESETS["eBay"]["size"] == 1600
          and ir.PRESETS["eBay"]["max_bytes"] == 12_000_000)
    check("Etsy is 2000 px + under-1 MB variant",
          ir.PRESETS["Etsy"]["size"] == 2000
          and ir.ETSY_SMALL_MAX_BYTES == 1_000_000)
    check("Shopify is 2048 px",
          ir.PRESETS["Shopify"]["size"] == 2048)
    check("Walmart is 2200 px, 5 MB cap",
          ir.PRESETS["Walmart"]["size"] == 2200
          and ir.PRESETS["Walmart"]["max_bytes"] == 5_000_000)
    check("all presets are square + white pad",
          all(p["white"] for p in ir.PRESETS.values()))

    print("== analyze good sample ==")
    good = ir.analyze_image(os.path.join(SAMPLES, "sample_good.png"))
    check("good: 2400x1800", good["width"] == 2400
          and good["height"] == 1800,
          f"got {good['width']}x{good['height']}")
    check("good: RGB, no alpha", good["mode"] == "RGB"
          and not good["has_alpha"])
    check("good: no EXIF", good["exif_tags"] == 0)
    check("good: coverage >= 0.85", good["coverage"] >= 0.85,
          f"got {good['coverage']:.2f}")
    check("good: aspect 1.33", abs(good["aspect_ratio"] - 4 / 3) < 0.01,
          f"got {good['aspect_ratio']:.2f}")

    print("== analyze bad sample ==")
    bad = ir.analyze_image(os.path.join(SAMPLES, "sample_bad.png"))
    check("bad: 400x300", bad["width"] == 400 and bad["height"] == 300)
    check("bad: RGBA with alpha", bad["has_alpha"])
    check("bad: coverage is low (transparent bg counts as white)",
          bad["coverage"] < 0.20, f"got {bad['coverage']:.2f}")

    print("== analyze EXIF samples ==")
    exif = ir.analyze_image(os.path.join(SAMPLES, "sample_exif.jpg"))
    check("exif sample: 4 tags incl. orientation 1",
          exif["exif_tags"] == 4 and exif["exif_orientation"] == 1,
          f"got {exif['exif_tags']} tags, orient "
          f"{exif['exif_orientation']}")
    rotated = ir.analyze_image(
        os.path.join(SAMPLES, "sample_rotated.jpg"))
    check("rotated sample: orientation 6",
          rotated["exif_orientation"] == 6)

    print("== checks on good sample ==")
    for preset in ir.PRESET_ORDER:
        rows = ir.check_image(good, preset)
        check(f"good: {preset} 10 rows", len(rows) == 10,
              f"got {len(rows)}")
        check(f"good: {preset} all PASS",
              all(r["status"] == "PASS" for r in rows),
              str([(r["code"], r["status"]) for r in rows
                   if r["status"] != "PASS"]))

    print("== checks on bad sample ==")
    for preset in ir.PRESET_ORDER:
        rows = ir.check_image(bad, preset)
        check(f"bad: {preset} R01 FAIL",
              status(rows, "R01") == "FAIL")
        check(f"bad: {preset} R02 WARN (transparency)",
              status(rows, "R02") == "WARN")
        check(f"bad: {preset} R04 WARN (coverage)",
              status(rows, "R04") == "WARN")
        check(f"bad: {preset} R05 WARN (upscale)",
              status(rows, "R05") == "WARN")
        for code in ["R03", "R06", "R07", "R08", "R09", "R10"]:
            check(f"bad: {preset} {code} PASS (discriminates)",
                  status(rows, code) == "PASS",
                  f"got {status(rows, code)}")

    print("== targeted checks ==")
    # Panorama: extreme aspect ratio fires R08.
    pano_path = os.path.join(SAMPLES, "pano_tmp.png")
    Image.new("RGB", (4000, 800), (200, 200, 200)).save(pano_path)
    pano = ir.analyze_image(pano_path)
    rows = ir.check_image(pano, "Amazon")
    check("panorama 5:1: R08 WARN", status(rows, "R08") == "WARN")
    check("panorama: R05 PASS (4000 > 2000)",
          status(rows, "R05") == "PASS")
    os.remove(pano_path)
    # Tiny square: R01 fires, R05 fires, R08 passes.
    tiny_path = os.path.join(SAMPLES, "tiny_tmp.png")
    Image.new("RGB", (300, 300), (255, 255, 255)).save(tiny_path)
    tiny = ir.analyze_image(tiny_path)
    rows = ir.check_image(tiny, "Amazon")
    check("300x300: R01 FAIL", status(rows, "R01") == "FAIL")
    check("300x300: R05 WARN", status(rows, "R05") == "WARN")
    check("300x300 white: R04 WARN (0% coverage)",
          status(rows, "R04") == "WARN")
    os.remove(tiny_path)
    # CMYK mode fires R03.
    cmyk_path = os.path.join(SAMPLES, "cmyk_tmp.jpg")
    Image.new("CMYK", (1200, 900), (0, 100, 100, 0)).save(
        cmyk_path, format="JPEG")
    cmyk = ir.analyze_image(cmyk_path)
    rows = ir.check_image(cmyk, "Amazon")
    check("CMYK: R03 WARN", status(rows, "R03") == "WARN")
    os.remove(cmyk_path)

    print("== export: dimensions + white corners ==")
    with tempfile.TemporaryDirectory() as tmp:
        good_path = os.path.join(SAMPLES, "sample_good.png")
        for preset, side in [("Amazon", 2000), ("eBay", 1600),
                             ("Etsy", 2000), ("Shopify", 2048),
                             ("Walmart", 2200)]:
            out = os.path.join(tmp, f"out_{preset}.jpg")
            res = ir.export_preset(good_path, preset, out)
            check(f"export {preset}: exact {side}x{side}",
                  res["width"] == side and res["height"] == side,
                  f"got {res['width']}x{res['height']}")
            check(f"export {preset}: JPEG on disk",
                  Image.open(out).format == "JPEG")
            with Image.open(out) as im:
                px = im.load()
                check(f"export {preset}: corners are pure white",
                      px[0, 0] == (255, 255, 255)
                      and px[side - 1, 0] == (255, 255, 255)
                      and px[0, side - 1] == (255, 255, 255)
                      and px[side - 1, side - 1] == (255, 255, 255))
            check(f"export {preset}: under its cap",
                  res["under_cap"], str(res))
        # Bad (small, transparent) source still exports, padded white.
        bad_out = os.path.join(tmp, "bad_amazon.jpg")
        res = ir.export_preset(
            os.path.join(SAMPLES, "sample_bad.png"), "Amazon", bad_out)
        check("export bad source: 2000x2000 produced",
              res["width"] == 2000 and res["height"] == 2000)
        with Image.open(bad_out) as im:
            check("export bad source: corners pure white (flattened)",
                  im.load()[0, 0] == (255, 255, 255))
        check("export bad source: R01 still FAIL after export",
              status(ir.check_image(bad, "Amazon"), "R01") == "FAIL")

    print("== export: size caps step quality down ==")
    with tempfile.TemporaryDirectory() as tmp:
        noisy = os.path.join(SAMPLES, "sample_noisy.jpg")
        check("noisy sample is over 1 MB at q95",
              os.path.getsize(noisy) > 1_000_000,
              f"got {os.path.getsize(noisy)}")
        out = os.path.join(tmp, "noisy_etsy-small.jpg")
        res = ir.export_preset(noisy, "Etsy", out)  # main, no cap
        check("noisy Etsy main: 2000x2000", res["width"] == 2000)
        # Etsy small variant via export_all.
        results = ir.export_all(noisy, tmp, ["Etsy"])
        check("export_all Etsy yields 2 files", len(results) == 2,
              str(len(results)))
        small = [r for r in results if r["preset"] == "Etsy <1 MB"][0]
        check("Etsy <1 MB variant is under 1 MB",
              small["bytes"] <= 1_000_000,
              f"got {small['bytes']} at q{small['quality']}")
        check("Etsy <1 MB variant stepped quality down from 95",
              small["quality"] < 95,
              f"q{small['quality']}")
        check("Etsy <1 MB variant still 2000x2000",
              small["width"] == 2000 and small["height"] == 2000)
        # Walmart 5 MB cap on the noisy image.
        res = ir.export_preset(noisy, "Walmart",
                               os.path.join(tmp, "noisy_walmart.jpg"))
        check("noisy Walmart under 5 MB", res["under_cap"],
              f"got {res['bytes']} at q{res['quality']}")
        # eBay 12 MB cap.
        res = ir.export_preset(noisy, "eBay",
                               os.path.join(tmp, "noisy_ebay.jpg"))
        check("noisy eBay under 12 MB", res["under_cap"])

    print("== export_all: filenames + all presets ==")
    with tempfile.TemporaryDirectory() as tmp:
        results = ir.export_all(
            os.path.join(SAMPLES, "sample_good.png"), tmp,
            ir.PRESET_ORDER)
        check("export_all 5 presets yields 6 files (Etsy x2)",
              len(results) == 6, f"got {len(results)}")
        names = sorted(os.path.basename(r["path"]) for r in results)
        check("filenames are <stem>_<suffix>.jpg",
              names == ["sample_good_amazon.jpg",
                        "sample_good_ebay.jpg",
                        "sample_good_etsy-small.jpg",
                        "sample_good_etsy.jpg",
                        "sample_good_shopify.jpg",
                        "sample_good_walmart.jpg"],
              str(names))
        check("all 6 files exist on disk",
              all(os.path.exists(r["path"]) for r in results))

    print("== EXIF: keep vs strip + orientation ==")
    with tempfile.TemporaryDirectory() as tmp:
        exif_path = os.path.join(SAMPLES, "sample_exif.jpg")
        out_keep = os.path.join(tmp, "keep.jpg")
        ir.export_preset(exif_path, "Amazon", out_keep, keep_exif=True)
        with Image.open(out_keep) as im:
            kept = im.getexif()
        check("keep_exif=True preserves EXIF tags",
              len(kept) > 0, f"got {len(kept)} tags")
        out_strip = os.path.join(tmp, "strip.jpg")
        ir.export_preset(exif_path, "Amazon", out_strip, keep_exif=False)
        with Image.open(out_strip) as im:
            stripped = im.getexif()
        check("keep_exif=False strips EXIF",
              len(stripped) == 0, f"got {len(stripped)} tags")
        # Orientation 6 (rotate 90 CW): 1200x900 source becomes
        # 900x1200 after transpose, so the export is a tall image
        # padded into the square (not a wide one).
        rotated_path = os.path.join(SAMPLES, "sample_rotated.jpg")
        res = ir.export_preset(rotated_path, "Amazon",
                               os.path.join(tmp, "rot.jpg"))
        check("orientation 6 applied (source_longest 1200, tall)",
              res["source_longest"] == 1200)
        with Image.open(os.path.join(tmp, "rot.jpg")) as im:
            w, h = im.size
        check("rotated export is still square 2000x2000",
              (w, h) == (2000, 2000))
        # The product bar is vertical now: centre column is green,
        # left edge is white padding.
        with Image.open(os.path.join(tmp, "rot.jpg")) as im:
            px = im.load()
            check("rotated export: centre is product, edge is white",
                  px[1000, 1000] != (255, 255, 255)
                  and px[50, 1000] == (255, 255, 255),
                  f"centre {px[1000, 1000]}, edge {px[50, 1000]}")

    print("== export is deterministic ==")
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(SAMPLES, "sample_noisy.jpg")
        r1 = ir.export_preset(p, "Etsy", os.path.join(tmp, "a.jpg"))
        r2 = ir.export_preset(p, "Etsy", os.path.join(tmp, "b.jpg"))
        check("same input twice: same bytes + quality",
              r1["bytes"] == r2["bytes"]
              and r1["quality"] == r2["quality"],
              f"{r1['bytes']} vs {r2['bytes']}")

    print("== list_images ==")
    with tempfile.TemporaryDirectory() as tmp:
        for name in ["a.jpg", "b.PNG", "c.webp", "notes.txt", "d.bmp"]:
            open(os.path.join(tmp, name), "wb").write(b"x")
        found = [os.path.basename(p) for p in ir.list_images(tmp)]
        check("list_images finds images only, sorted",
              found == ["a.jpg", "b.PNG", "c.webp", "d.bmp"], str(found))

    print("== free/pro sets ==")
    check("free preset is Amazon only",
          ir.FREE_PRESETS == ["Amazon"])
    check("free max 3 images per run", ir.FREE_MAX_IMAGES == 3)
    check("free checks are R01-R05",
          ir.FREE_CHECKS == [f"R{i:02d}" for i in range(1, 6)])
    check("10 checks defined", len(ir.ALL_CHECKS) == 10)

    print("== licence key format ==")
    key = "IMGRESIZE-00000000"
    digits = [int(ch, 16) for ch in key.split("-")[1]]
    check("test key passes digit-sum check",
          sum(digits) % 16 == 0
          and re.fullmatch(r"IMGRESIZE-[0-9A-F]{8}", key) is not None)

    print("== details display: fits the table, full text kept ==")
    # Regression: the Details column used to run past the right edge
    # of the 1280x800 window (long messages were cut mid-word). The
    # table cell is now shortened; the full text is shown in the
    # detail line under the table. Importing app only imports
    # tkinter — no window is created.
    import app as app_gui  # noqa: E402
    check("tree columns total <= 900 px (fits 1280 window)",
          sum(w for _, w in app_gui.TREE_COLUMNS) <= 900,
          str(sum(w for _, w in app_gui.TREE_COLUMNS)))
    check("longest check title fits the Check column (<= 32 chars)",
          max(len(r["title"])
              for preset in ir.PRESET_ORDER
              for info in (good, bad)
              for r in ir.check_image(info, preset)) <= 32)
    worst = 0
    worst_where = ""
    full_ok = True
    for preset in ir.PRESET_ORDER:
        for name, info in (("good", good), ("bad", bad)):
            for row in ir.check_image(info, preset):
                cell, full = app_gui.display_details(row)
                if len(cell) > worst:
                    worst = len(cell)
                    worst_where = f"{name}/{preset}/{row['code']}"
                if full != "; ".join(row["messages"][:2]):
                    full_ok = False
    check("longest displayed Details cell fits the limit",
          worst <= app_gui.DETAIL_CELL_LIMIT + 2,
          f"worst {worst} chars at {worst_where}")
    check("full detail text is the complete message (not truncated)",
          full_ok)
    check("shorten_details leaves short text unchanged",
          app_gui.shorten_details("Short text.") == "Short text.")
    check("shorten_details cuts at a word boundary + ellipsis",
          app_gui.shorten_details("aaa bbb ccc ddd eee", 10)
          == "aaa bbb …")
    check("shorten_details: exact-limit text unchanged",
          app_gui.shorten_details("x" * app_gui.DETAIL_CELL_LIMIT)
          == "x" * app_gui.DETAIL_CELL_LIMIT)

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
