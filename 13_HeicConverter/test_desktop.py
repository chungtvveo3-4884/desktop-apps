#!/usr/bin/env python3
"""Tests for HEIC to JPG Converter (engine + key + file rules).

Run from the 13_HeicConverter folder with the venv python:
    .venv/bin/python test_desktop.py
Self-contained: fixtures are generated in a temp dir with Pillow +
pillow-heif (real HEIC encode/decode), plus the samples/ files made
by tests/make_samples.py.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image
import pillow_heif

pillow_heif.register_heif_opener()

import heic_convert as hc

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append(f"{name} {extra}")
        print(f"FAIL: {name} {extra}")


def make_heic(path, size=(400, 300), color=(200, 40, 60), exif=None):
    img = Image.new("RGB", size, color)
    kwargs = {"format": "HEIF", "quality": 90}
    if exif is not None:
        kwargs["exif"] = exif
    img.save(path, **kwargs)
    return path


def iphone_exif():
    exif = Image.Exif()
    exif[271] = "Apple"
    exif[272] = "iPhone 15"
    exif[36867] = "2026:12:02 10:00:00"
    return exif


def jpg_exif(path):
    with Image.open(path) as im:
        return im.getexif()


def main():
    tmp = tempfile.mkdtemp(prefix="heic_test_")
    out = os.path.join(tmp, "out")
    os.makedirs(out)

    # ---- licence keys ---------------------------------------------
    check("key: test key valid", hc.validate_key("HEIC2JPG-00000000"))
    # abcdef00: a+b+c+d+e+f = 10+11+12+13+14+15 = 75; 75 % 16 = 11 -> invalid
    check("key: bad checksum rejected",
          not hc.validate_key("HEIC2JPG-ABCDEF00"))
    # 0000000F: sum 15 -> invalid; 0000000E: sum 14 -> invalid;
    # 12345678: 1+2+3+4+5+6+7+8 = 36; 36 % 16 = 4 -> invalid
    check("key: 12345678 rejected", not hc.validate_key("HEIC2JPG-12345678"))
    # 00000088: 8+8 = 16 -> valid
    check("key: 00000088 valid", hc.validate_key("HEIC2JPG-00000088"))
    check("key: lowercase valid key accepted",
          hc.validate_key("heic2jpg-00000088"))
    check("key: wrong prefix rejected",
          not hc.validate_key("HEIC2JPEG-00000088"))
    check("key: short key rejected", not hc.validate_key("HEIC2JPG-0000"))
    check("key: non-hex rejected", not hc.validate_key("HEIC2JPG-ZZZZZZZZ"))
    check("key: surrounding spaces stripped",
          hc.validate_key("  HEIC2JPG-00000088  "))

    # ---- file support by tier --------------------------------------
    check("support: .heic free", hc.is_supported_file("a.heic"))
    check("support: .HEIC uppercase", hc.is_supported_file("a.HEIC"))
    check("support: .heif free", hc.is_supported_file("a.heif"))
    check("support: .png NOT free", not hc.is_supported_file("a.png"))
    check("support: .png pro", hc.is_supported_file("a.png", pro=True))
    check("support: .tiff pro", hc.is_supported_file("a.tiff", pro=True))
    check("support: .tif pro", hc.is_supported_file("a.tif", pro=True))
    check("support: .jpg never", not hc.is_supported_file("a.jpg", pro=True))
    check("support: .txt never", not hc.is_supported_file("a.txt", pro=True))

    # ---- collect_inputs --------------------------------------------
    src_dir = os.path.join(tmp, "src")
    os.makedirs(os.path.join(src_dir, "sub"))
    make_heic(os.path.join(src_dir, "one.heic"))
    make_heic(os.path.join(src_dir, "sub", "two.heif"))
    png = Image.new("RGB", (50, 50), (10, 20, 30))
    png.save(os.path.join(src_dir, "three.png"))
    with open(os.path.join(src_dir, "notes.txt"), "w") as fh:
        fh.write("not an image")
    files, skipped = hc.collect_inputs([src_dir])
    check("collect: free finds 2 heic", len(files) == 2, str(files))
    check("collect: free skips png+txt", len(skipped) == 2, str(skipped))
    files, skipped = hc.collect_inputs([src_dir], pro=True)
    check("collect: pro finds 3", len(files) == 3, str(files))
    check("collect: pro skips only txt", len(skipped) == 1, str(skipped))
    files, skipped = hc.collect_inputs([os.path.join(tmp, "nope.heic")])
    check("collect: missing file skipped",
          files == [] and len(skipped) == 1)

    # ---- convert_one: HEIC -> JPG ----------------------------------
    heic = make_heic(os.path.join(tmp, "photo.heic"), (800, 600),
                     exif=iphone_exif())
    dst = os.path.join(out, "photo.jpg")
    res = hc.convert_one(heic, dst, quality=92, keep_exif=True)
    check("convert: ok status", res["status"] == "ok", res["note"])
    check("convert: dst exists", os.path.exists(dst))
    with Image.open(dst) as im:
        check("convert: jpg format", im.format == "JPEG")
        check("convert: size kept", im.size == (800, 600))
    check("convert: EXIF DateTimeOriginal kept",
          jpg_exif(dst).get(36867) == "2026:12:02 10:00:00")
    check("convert: sizes recorded",
          res["dst_bytes"] > 0 and res["src_bytes"] > 0)

    dst2 = os.path.join(out, "photo_noexif.jpg")
    res = hc.convert_one(heic, dst2, quality=92, keep_exif=False)
    check("convert: strip EXIF ok", res["status"] == "ok", res["note"])
    check("convert: EXIF stripped", len(jpg_exif(dst2)) == 0,
          str(sorted(jpg_exif(dst2).keys())))

    # quality: q95 file must be larger than q85 for the same photo
    q85 = os.path.join(out, "q85.jpg")
    q95 = os.path.join(out, "q95.jpg")
    hc.convert_one(heic, q85, quality=85)
    hc.convert_one(heic, q95, quality=95)
    check("convert: q95 bigger than q85",
          os.path.getsize(q95) > os.path.getsize(q85),
          f"{os.path.getsize(q85)} vs {os.path.getsize(q95)}")
    check("convert: quality options are 85/92/95",
          hc.QUALITY_OPTIONS == (85, 92, 95))

    # no EXIF source converts fine, note says EXIF kept is harmless
    plain = make_heic(os.path.join(tmp, "plain.heic"))
    res = hc.convert_one(plain, os.path.join(out, "plain.jpg"))
    check("convert: no-EXIF source ok", res["status"] == "ok", res["note"])

    # corrupt file fails cleanly (status error, no crash, no dst)
    bad = os.path.join(tmp, "corrupt.heic")
    with open(bad, "wb") as fh:
        fh.write(b"garbage, not a heic file")
    res = hc.convert_one(bad, os.path.join(out, "corrupt.jpg"))
    check("convert: corrupt -> error", res["status"] == "error", res["note"])
    check("convert: corrupt writes no jpg",
          not os.path.exists(os.path.join(out, "corrupt.jpg")))

    # 16-bit source -> 8-bit JPG with an honest note
    deep = Image.new("I;16", (64, 64))
    deep_path = os.path.join(tmp, "deep.png")
    deep.save(deep_path, "PNG")
    res = hc.convert_one(deep_path, os.path.join(out, "deep.jpg"),
                         keep_exif=False)
    check("convert: 16-bit -> ok", res["status"] == "ok", res["note"])
    check("convert: 16-bit note warns about 8-bit",
          "8-bit" in res["note"], res["note"])
    with Image.open(os.path.join(out, "deep.jpg")) as im:
        check("convert: 16-bit output is 8-bit RGB", im.mode == "RGB")

    # PNG -> JPG works in Pro, is refused in Free (engine-level)
    res = hc.convert_one(os.path.join(src_dir, "three.png"),
                         os.path.join(out, "three.jpg"))
    check("convert: png->jpg engine ok", res["status"] == "ok", res["note"])

    # output_path never overwrites
    p1 = hc.output_path(heic, out)
    check("naming: existing name gets suffix",
          p1.endswith("photo (1).jpg"), p1)
    open(os.path.join(out, "photo (1).jpg"), "wb").write(b"x")
    p2 = hc.output_path(heic, out)
    check("naming: second suffix", p2.endswith("photo (2).jpg"), p2)

    # ---- convert_batch: Free limit ---------------------------------
    batch = [make_heic(os.path.join(tmp, f"b{i}.heic")) for i in range(5)]
    results, summary = hc.convert_batch(batch, out, pro=False)
    check("batch free: 5 in, 5 results", len(results) == 5)
    check("batch free: 3 converted", summary["ok"] == 3, str(summary))
    check("batch free: 2 skipped", summary["skipped"] == 2, str(summary))
    check("batch free: skipped reason mentions limit",
          "Free limit" in results[3]["note"], results[3]["note"])
    check("batch free: skipped writes no file",
          not os.path.exists(os.path.join(out, "b3.jpg")))

    # Pro converts all 5
    out2 = os.path.join(tmp, "out2")
    results, summary = hc.convert_batch(batch, out2, pro=True)
    check("batch pro: 5 converted", summary["ok"] == 5, str(summary))
    check("batch pro: none skipped", summary["skipped"] == 0, str(summary))

    # Free batch with a PNG inside: PNG skipped as Pro-only, does
    # not consume one of the 3 free attempts
    mixed = batch[:2] + [os.path.join(src_dir, "three.png")] + batch[2:3]
    out3 = os.path.join(tmp, "out3")
    results, summary = hc.convert_batch(mixed, out3, pro=False)
    check("batch free: png skipped as Pro-only",
          results[2]["status"] == "skipped"
          and "Pro" in results[2]["note"], results[2]["note"])
    check("batch free: png does not eat a free slot",
          summary["ok"] == 3, str(summary))

    # batch summary text
    txt = hc.summary_text({"total": 5, "ok": 3, "failed": 0, "skipped": 2},
                          92, True, pro=False)
    check("summary: mentions free limit", "Free limit" in txt, txt)

    # format_bytes
    check("fmt: bytes", hc.format_bytes(512) == "512 B")
    check("fmt: KB", hc.format_bytes(2048) == "2.0 KB")
    check("fmt: MB", hc.format_bytes(3 * 1024 * 1024) == "3.0 MB")

    # ---- samples/ files (made by tests/make_samples.py) ------------
    sdir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "samples")
    for name in ("sample_a.heic", "sample_b.heic", "sample_c.heic",
                 "sample_d.heic", "sample_e.png", "deep16.png",
                 "corrupt.heic"):
        check(f"samples: {name} exists",
              os.path.exists(os.path.join(sdir, name)))
    if os.path.exists(os.path.join(sdir, "sample_a.heic")):
        res = hc.convert_one(os.path.join(sdir, "sample_a.heic"),
                             os.path.join(out, "sample_a.jpg"))
        check("samples: sample_a converts", res["status"] == "ok",
              res["note"])
        check("samples: sample_a EXIF kept",
              jpg_exif(os.path.join(out, "sample_a.jpg")).get(36867)
              == "2026:12:02 10:00:00")
        res = hc.convert_one(os.path.join(sdir, "corrupt.heic"),
                             os.path.join(out, "corrupt2.jpg"))
        check("samples: corrupt sample fails",
              res["status"] == "error", res["note"])

    print(f"\n{PASSED} passed, {len(FAILED)} failed")
    if FAILED:
        for f in FAILED:
            print("  FAILED:", f)
        sys.exit(1)
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
