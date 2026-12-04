#!/usr/bin/env python3
"""Generate unique per-app tile icons for the Microsoft Store MSIX packages.

Each app gets 3 PNGs in <app_dir>/Assets/:
  StoreLogo.png 50x50, Square150x150Logo.png 150x150, Square44x44Logo.png 44x44.
Design: distinct background colour per app + white bold initials.
This replaces the solid-gold placeholder build-msix.ps1 generates, which
failed Partner Center certification 10.1.1.11 ("tile icons include a
default image") for Show Notes QA and SRT Fixer on 03/12/2026.

Usage: python3 make_icons.py  (run from the TrienKhai_Vong11 folder)
"""
import os
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)  # TrienKhai_Vong11/
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# (app_dir, initials, background RGB) — 18 apps; the 2 already-published
# apps (06_PDFToolkit, 13_HeicConverter) are intentionally NOT listed.
APPS = [
    ("03_EtsyQADesktop", "E", (216, 84, 24)),
    ("04_PhotoSorter", "PS", (33, 136, 210)),
    ("05_ShowNotesQADesktop", "SN", (124, 77, 214)),
    ("07_SRTFixer", "CC", (0, 150, 136)),
    ("08_AmazonQA", "A", (194, 148, 0)),
    ("09_EbayQA", "EB", (211, 47, 47)),
    ("10_ImageResizer", "IR", (56, 142, 60)),
    ("11_VideoTrimmer", "VT", (136, 14, 79)),
    ("12_LoudnessFixer", "LF", (48, 63, 159)),
    ("14_CsvSplitter", "CS", (121, 85, 72)),
    ("15_ShopifyQA", "S", (151, 177, 36)),
    ("16_WindowPin", "WP", (96, 125, 139)),
    ("17_PdfFiller", "PF", (142, 36, 170)),
    ("18_InvoiceGen", "IG", (0, 96, 100)),
    ("19_EtsyCalc", "EC", (233, 30, 99)),
    ("20_YearEndTax", "TX", (27, 94, 32)),
    ("21_AmazonReturns", "AR", (122, 72, 0)),
    ("22_SellerToolkit", "ST", (38, 50, 56)),
]

SIZES = [
    ("StoreLogo.png", 50),
    ("Square150x150Logo.png", 150),
    ("Square44x44Logo.png", 44),
]


def draw_icon(text, bg, size):
    im = Image.new("RGB", (size, size), bg)
    d = ImageDraw.Draw(im)
    # Largest font that fits the initials with a margin.
    fs = int(size * 0.62)
    while fs > 8:
        font = ImageFont.truetype(FONT, fs)
        bbox = d.textbbox((0, 0), text, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if w <= size * 0.78 and h <= size * 0.72:
            break
        fs -= 2
    font = ImageFont.truetype(FONT, fs)
    bbox = d.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((size - w) / 2 - bbox[0], (size - h) / 2 - bbox[1]),
           text, font=font, fill=(255, 255, 255))
    return im


def main():
    for app_dir, initials, bg in APPS:
        out_dir = os.path.join(ROOT, app_dir, "Assets")
        os.makedirs(out_dir, exist_ok=True)
        for name, size in SIZES:
            draw_icon(initials, bg, size).save(os.path.join(out_dir, name))
        print(f"{app_dir}: {initials} on {bg}")


if __name__ == "__main__":
    main()
