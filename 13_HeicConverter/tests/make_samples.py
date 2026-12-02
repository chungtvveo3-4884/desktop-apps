#!/usr/bin/env python3
"""Generate sample photos for HEIC to JPG Converter tests and
Store screenshots.

Run from the 13_HeicConverter folder:
    python3 tests/make_samples.py
Writes into samples/:
- sample_a.heic (800x600, with EXIF: iPhone 15, DateTimeOriginal)
- sample_b.heic (640x480, with EXIF)
- sample_c.heic (1024x768, no EXIF)
- sample_d.heic (400x300, with EXIF)
- sample_e.png (500x400, for the Pro PNG -> JPG demo)
- deep16.png  (64x64, 16-bit greyscale, for the bit-depth note)
- corrupt.heic (garbage bytes, must fail cleanly)

Images are synthetic gradients drawn with Pillow — no real photos
are bundled, and no photo is fetched from the web.
"""

import os

from PIL import Image
import pillow_heif

pillow_heif.register_heif_opener()

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def gradient(size, base):
    img = Image.new("RGB", size, base)
    px = img.load()
    w, h = size
    for x in range(0, w, 8):
        for y in range(0, h, 8):
            px[x, y] = ((base[0] + x) % 256, (base[1] + y) % 256,
                        (base[2] + x + y) % 256)
    return img


def exif_iphone():
    exif = Image.Exif()
    exif[271] = "Apple"
    exif[272] = "iPhone 15"
    exif[306] = "2026:12:02 10:00:00"
    exif[36867] = "2026:12:02 10:00:00"  # DateTimeOriginal
    return exif


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)

    specs = [
        ("sample_a.heic", (800, 600), (200, 40, 60), True),
        ("sample_b.heic", (640, 480), (40, 120, 200), True),
        ("sample_c.heic", (1024, 768), (60, 180, 80), False),
        ("sample_d.heic", (400, 300), (180, 140, 40), True),
    ]
    for name, size, base, with_exif in specs:
        img = gradient(size, base)
        path = os.path.join(SAMPLES_DIR, name)
        kwargs = {"format": "HEIF", "quality": 90}
        if with_exif:
            kwargs["exif"] = exif_iphone()
        img.save(path, **kwargs)
        print(f"Wrote {path} ({os.path.getsize(path)} bytes)")

    png = gradient((500, 400), (90, 90, 200))
    ppath = os.path.join(SAMPLES_DIR, "sample_e.png")
    png.save(ppath, "PNG")
    print(f"Wrote {ppath} ({os.path.getsize(ppath)} bytes)")

    deep = Image.new("I;16", (64, 64))
    dpath = os.path.join(SAMPLES_DIR, "deep16.png")
    deep.save(dpath, "PNG")
    print(f"Wrote {dpath} ({os.path.getsize(dpath)} bytes)")

    cpath = os.path.join(SAMPLES_DIR, "corrupt.heic")
    with open(cpath, "wb") as fh:
        fh.write(b"this is not a HEIC file at all, just garbage bytes")
    print(f"Wrote {cpath} ({os.path.getsize(cpath)} bytes)")


if __name__ == "__main__":
    main()
