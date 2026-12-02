#!/usr/bin/env python3
"""Generate sample images for Marketplace Image Resizer tests.

Run from the 10_ImageResizer folder:
    python3 tests/make_samples.py
Writes into samples/:
- sample_good.png  2400x1800, white bg, big product shape (~88%
  coverage), RGB, no EXIF — passes every check.
- sample_bad.png   400x300 RGBA, transparent bg, tiny product
  (~12% coverage) — fires R01, R02, R04, R05.
- sample_noisy.jpg 2000x2000 random noise, JPEG q95 — over 1 MB,
  forces the Etsy <1 MB quality step-down.
- sample_exif.jpg  1200x900 JPEG with EXIF tags (orientation 1) —
  tests EXIF keep vs strip.
- sample_rotated.jpg 1200x900 JPEG with EXIF orientation 6 —
  tests that EXIF orientation is applied (900x1200 after transpose).
"""

import os
import random

from PIL import Image, ImageDraw

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def make_good(path):
    img = Image.new("RGB", (2400, 1800), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Big product box: 3% -> 97% of each side ~ 88% coverage.
    draw.rounded_rectangle([72, 54, 2328, 1746], radius=60,
                           fill=(38, 92, 164))
    # Label + logo details on the box. Labels use near-white blue
    # (not pure white) so the coverage heuristic still counts the
    # whole box as product.
    draw.rectangle([300, 300, 2100, 620], fill=(225, 232, 245))
    draw.ellipse([1050, 800, 1350, 1100], fill=(255, 205, 40))
    draw.rectangle([300, 1250, 2100, 1420], fill=(225, 232, 245))
    img.save(path, format="PNG")
    print(f"Wrote {path}")


def make_bad(path):
    img = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Tiny product: a small red circle in the middle (~12% coverage).
    draw.ellipse([160, 110, 240, 190], fill=(200, 30, 30, 255))
    img.save(path, format="PNG")
    print(f"Wrote {path}")


def make_noisy(path):
    random.seed(20261202)
    raw = random.randbytes(2000 * 2000 * 3)
    img = Image.frombytes("RGB", (2000, 2000), raw)
    img.save(path, format="JPEG", quality=95)
    print(f"Wrote {path}")


def make_exif(path, orientation):
    img = Image.new("RGB", (1200, 900), (240, 240, 240))
    draw = ImageDraw.Draw(img)
    draw.rectangle([100, 100, 1100, 800], fill=(60, 140, 80))
    exif = Image.Exif()
    exif[271] = "TestCam"          # Make
    exif[272] = "TC-100"           # Model
    exif[306] = "2026:12:02 10:00:00"  # DateTime
    exif[274] = orientation        # Orientation
    img.save(path, format="JPEG", quality=92,
             exif=exif.tobytes())
    print(f"Wrote {path}")


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    make_good(os.path.join(SAMPLES_DIR, "sample_good.png"))
    make_bad(os.path.join(SAMPLES_DIR, "sample_bad.png"))
    make_noisy(os.path.join(SAMPLES_DIR, "sample_noisy.jpg"))
    make_exif(os.path.join(SAMPLES_DIR, "sample_exif.jpg"), 1)
    make_exif(os.path.join(SAMPLES_DIR, "sample_rotated.jpg"), 6)


if __name__ == "__main__":
    main()
