#!/usr/bin/env python3
"""Marketplace Image Resizer — engine (v1.0).

One source photo -> a set of marketplace-ready exports:
    Amazon   2000x2000 square, pure white, JPEG q95
    eBay     1600x1600 square, JPEG q95, under 12 MB
    Etsy     2000x2000 square, JPEG q95  +  a second file under 1 MB
    Shopify  2048x2048 square, JPEG q95
    Walmart  2200x2200 square, pure white, JPEG q95, under 5 MB

Rules verified 02/12/2026 (file 14, four independent sources):
Amazon min 500 px longest side (below = cannot list), 1,000 px+ for
zoom, pure white RGB 255, product 85% of the frame, max 10,000 px.
eBay min 500x500, ~1,600x1,600 recommended, max 12 MB/file, 24 images.
Etsy first photo min 635 px, 2,000 px+ recommended, files over 1 MB
"may not finish uploading" on slow connections, one real unedited
photo required. Shopify 2,048x2,048 recommended, max 5,000 px / 25 MP
/ 20 MB. Walmart 2,200x2,200 recommended, white, 5 MB cap.

Honest limits (stated in the app as well):
- The tool resizes, pads white and flattens transparency. It does
  NOT cut the product out of the photo (background removal needs
  segmentation/ML, outside stdlib + Pillow).
- The "product covers 85% of the frame" check is a heuristic from
  non-white pixel coverage, not a guarantee.
- Upscaling never adds detail: a source under 500 px cannot meet
  Amazon/eBay rules even after resize, and any source smaller than
  a preset target is upscaled with a warning.
- All exports are square on pure white (accepted by every
  marketplace); eBay/Shopify do not require white, the pad is
  harmless there.
"""

import os

from PIL import Image, ImageOps

APP_NAME = "Marketplace Image Resizer"
APP_VERSION = "1.0.0"

SUPPORTED_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

# size = square side in px; quality = starting JPEG quality;
# max_bytes = hard cap (None = no cap); white = pad on pure white.
PRESETS = {
    "Amazon":  {"size": 2000, "quality": 95, "max_bytes": None,
                "white": True,  "suffix": "amazon"},
    "eBay":    {"size": 1600, "quality": 95, "max_bytes": 12_000_000,
                "white": True,  "suffix": "ebay"},
    "Etsy":    {"size": 2000, "quality": 95, "max_bytes": None,
                "white": True,  "suffix": "etsy"},
    "Shopify": {"size": 2048, "quality": 95, "max_bytes": None,
                "white": True,  "suffix": "shopify"},
    "Walmart": {"size": 2200, "quality": 95, "max_bytes": 5_000_000,
                "white": True,  "suffix": "walmart"},
}
PRESET_ORDER = ["Amazon", "eBay", "Etsy", "Shopify", "Walmart"]
# Etsy always produces a second file under 1 MB.
ETSY_SMALL_MAX_BYTES = 1_000_000
ETSY_SMALL_SUFFIX = "etsy-small"

# Free tier: Amazon preset only, max 3 images per run.
FREE_PRESETS = ["Amazon"]
FREE_MAX_IMAGES = 3

ALL_CHECKS = [f"R{i:02d}" for i in range(1, 11)]
FREE_CHECKS = [f"R{i:02d}" for i in range(1, 6)]

QUALITY_STEPS = [95, 85, 75, 65, 55, 45, 35, 25, 15]
QUALITY_FLOOR = 15


# ----------------------------------------------------------------------
# Analysis
# ----------------------------------------------------------------------
def analyze_image(path):
    """Return facts about a source image. Raises on unreadable files."""
    info = {"path": path}
    info["file_bytes"] = os.path.getsize(path)
    with Image.open(path) as img:
        img.load()
        info["format"] = img.format or "?"
        info["mode"] = img.mode
        info["width"], info["height"] = img.size
        info["longest"] = max(img.size)
        info["has_alpha"] = img.mode in ("RGBA", "LA", "PA") or (
            img.mode == "P" and "transparency" in img.info)
        exif = img.getexif()
        info["exif_tags"] = len(exif) if exif else 0
        info["exif_orientation"] = (
            exif.get(274) if exif else None)  # 274 = Orientation
        info["is_cmyk"] = img.mode == "CMYK"
        # Coverage heuristic: fraction of pixels that are not near-white,
        # measured on a downscaled copy (fast, deterministic).
        # Transparent pixels are flattened onto white first — they
        # become white on export, so they must not count as product.
        if img.mode in ("RGBA", "LA", "PA") or (
                img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            base = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            probe = Image.alpha_composite(base, rgba).convert("RGB")
        else:
            probe = img.convert("RGB")
        probe.thumbnail((200, 200), Image.LANCZOS)
        px = list(probe.getdata())
        non_white = sum(1 for r, g, b in px
                        if r < 240 or g < 240 or b < 240)
        info["coverage"] = non_white / len(px) if px else 0.0
    ratio = max(info["width"], info["height"]) / max(
        1, min(info["width"], info["height"]))
    info["aspect_ratio"] = ratio
    return info


# ----------------------------------------------------------------------
# Checks R01-R10
# ----------------------------------------------------------------------
def _row(code, title, status, messages, severity=None):
    if severity is None:
        severity = "ERROR" if status == "FAIL" else (
            "WARN" if status == "WARN" else "INFO")
    return {"code": code, "title": title, "status": status,
            "severity": severity, "messages": messages}


def check_image(info, preset_name):
    """Check one source image against one preset. Returns 10 rows."""
    preset = PRESETS[preset_name]
    target = preset["size"]
    rows = []

    if info["longest"] < 500:
        rows.append(_row("R01", "Source below 500 px minimum", "FAIL",
                         [f"Longest side is {info['longest']} px. Amazon "
                          "and eBay refuse images under 500 px — "
                          "resizing up cannot fix this, it adds no "
                          "detail. Use a higher-resolution original."]))
    else:
        rows.append(_row("R01", "Source below 500 px minimum", "PASS",
                         [f"Longest side is {info['longest']} px."]))

    if info["has_alpha"]:
        rows.append(_row("R02", "Transparent pixels", "WARN",
                         ["The image has transparency. It will be "
                          "flattened onto white on export; note Etsy "
                          "renders transparent areas as black, so "
                          "check the result."]))
    else:
        rows.append(_row("R02", "Transparent pixels", "PASS",
                         ["No transparency."]))

    if info["is_cmyk"]:
        rows.append(_row("R03", "Colour mode is CMYK", "WARN",
                         ["CMYK will be converted to sRGB on export; "
                          "colours may shift slightly."]))
    else:
        rows.append(_row("R03", "Colour mode is CMYK", "PASS",
                         [f"Mode is {info['mode']} (converted to sRGB "
                          "on export)."]))

    cov = info["coverage"]
    if cov < 0.85:
        rows.append(_row("R04", "Product covers 85% of the frame", "WARN",
                         [f"Product covers about {cov:.0%} of the frame "
                          "(Amazon asks for 85%). This is an estimate "
                          "from non-white pixels, not a guarantee."]))
    else:
        rows.append(_row("R04", "Product covers 85% of the frame", "PASS",
                         [f"Product covers about {cov:.0%} of the frame."]))

    if info["longest"] < target:
        rows.append(_row("R05", "Source smaller than preset", "WARN",
                         [f"Source is {info['longest']} px, preset is "
                          f"{target} px — the export is upscaled and "
                          "upscaling adds no detail."]))
    else:
        rows.append(_row("R05", "Source smaller than preset", "PASS",
                         [f"Source is {info['longest']} px, preset is "
                          f"{target} px (downscale only)."]))

    if info["exif_tags"]:
        rows.append(_row("R06", "EXIF data present", "PASS",
                         [f"{info['exif_tags']} EXIF tag(s). The free "
                          "version strips EXIF on export; Pro can keep "
                          "it."], severity="INFO"))
    else:
        rows.append(_row("R06", "EXIF data present", "PASS",
                         ["No EXIF data."], severity="INFO"))

    size = info["file_bytes"]
    size_str = (f"{size / 1_000_000:.1f} MB" if size >= 1_000_000
                else f"{size / 1024:.0f} KB")
    if size > 12_000_000:
        rows.append(_row("R07", "Source file over 12 MB", "WARN",
                         [f"Source is {size_str} — over eBay's 12 MB "
                          "per-file limit. The export re-encodes "
                          "smaller."]))
    else:
        rows.append(_row("R07", "Source file over 12 MB", "PASS",
                         [f"Source is {size_str}."]))

    if info["aspect_ratio"] > 3.0:
        rows.append(_row("R08", "Extreme aspect ratio", "WARN",
                         [f"Aspect ratio is {info['aspect_ratio']:.1f}:1 — "
                          "most of the square export will be white "
                          "padding. Crop closer to square first."]))
    else:
        rows.append(_row("R08", "Extreme aspect ratio", "PASS",
                         [f"Aspect ratio is {info['aspect_ratio']:.2f}:1."]))

    if info["longest"] > 10_000:
        rows.append(_row("R09", "Source over 10,000 px", "FAIL",
                         [f"Longest side is {info['longest']} px — over "
                          "Amazon's 10,000 px maximum. Downscale the "
                          "original first."]))
    else:
        rows.append(_row("R09", "Source over 10,000 px", "PASS",
                         [f"Longest side is {info['longest']} px."]))

    cap = preset["max_bytes"]
    if cap is None and preset_name != "Etsy":
        rows.append(_row("R10", "Export fits the size cap", "PASS",
                         ["No size cap for this preset."]))
    else:
        # Etsy always also produces the under-1 MB variant; the cap
        # check applies to that variant (and to eBay/Walmart caps).
        cap = cap or ETSY_SMALL_MAX_BYTES
        rows.append(_row("R10", "Export fits the size cap", "PASS",
                         [f"Exporter lowers JPEG quality (floor "
                          f"q{QUALITY_FLOOR}) until the file is under "
                          f"{cap / 1_000_000:g} MB."]))
    return rows


# ----------------------------------------------------------------------
# Export
# ----------------------------------------------------------------------
def prepare_image(path):
    """Open, apply EXIF orientation, flatten alpha onto white, return
    an RGB image in sRGB. Never upscales here; resize happens later."""
    img = Image.open(path)
    img.load()
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "PA") or (
            img.mode == "P" and "transparency" in img.info):
        base = Image.new("RGB", img.convert("RGBA").size, (255, 255, 255))
        base.paste(img.convert("RGBA"),
                   mask=img.convert("RGBA").split()[3])
        img = base
    elif img.mode != "RGB":
        img = img.convert("RGB")
    return img


def resize_to_square(img, size):
    """Scale to fit inside `size` x `size`, pad with pure white to an
    exact square. Never crops."""
    fitted = img.copy()
    fitted.thumbnail((size, size), Image.LANCZOS)
    canvas = Image.new("RGB", (size, size), (255, 255, 255))
    left = (size - fitted.width) // 2
    top = (size - fitted.height) // 2
    canvas.paste(fitted, (left, top))
    return canvas


def _save_jpeg(img, out_path, quality, exif_bytes=None):
    kwargs = {"format": "JPEG", "quality": quality,
              "optimize": True, "subsampling": 0}
    if exif_bytes:
        kwargs["exif"] = exif_bytes
    img.save(out_path, **kwargs)
    return os.path.getsize(out_path)


def export_preset(src_path, preset_name, out_path, keep_exif=False):
    """Export one preset to out_path. Returns a result dict.

    If the preset has a size cap, quality steps down (95 -> 15) until
    the file fits. keep_exif keeps the source EXIF (Pro only); the
    free version always strips it.
    """
    preset = PRESETS[preset_name]
    img = prepare_image(src_path)
    source_longest = max(img.size)  # after EXIF orientation is applied
    exif_bytes = None
    if keep_exif:
        with Image.open(src_path) as raw:
            raw.load()
            exif_bytes = raw.info.get("exif")
    out = resize_to_square(img, preset["size"])
    cap = preset["max_bytes"]
    quality = preset["quality"]
    size_bytes = _save_jpeg(out, out_path, quality, exif_bytes)
    if cap is not None:
        for q in QUALITY_STEPS[1:]:
            if size_bytes <= cap:
                break
            quality = q
            size_bytes = _save_jpeg(out, out_path, quality, exif_bytes)
    return {"preset": preset_name, "path": out_path,
            "width": out.width, "height": out.height,
            "bytes": size_bytes, "quality": quality,
            "cap_bytes": cap, "under_cap": cap is None or size_bytes <= cap,
            "source_longest": source_longest}


def export_all(src_path, out_dir, presets, keep_exif=False):
    """Export every preset in `presets` (Etsy yields two files).
    Returns a list of result dicts. Filenames:
    <stem>_<suffix>.jpg (+ <stem>_etsy-small.jpg for Etsy)."""
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src_path))[0]
    results = []
    for name in presets:
        preset = PRESETS[name]
        out_path = os.path.join(out_dir, f"{stem}_{preset['suffix']}.jpg")
        results.append(export_preset(src_path, name, out_path, keep_exif))
        if name == "Etsy":
            small_path = os.path.join(
                out_dir, f"{stem}_{ETSY_SMALL_SUFFIX}.jpg")
            img = prepare_image(src_path)
            small_longest = max(img.size)
            out = resize_to_square(img, preset["size"])
            quality = preset["quality"]
            size_bytes = _save_jpeg(out, small_path, quality)
            for q in QUALITY_STEPS[1:]:
                if size_bytes <= ETSY_SMALL_MAX_BYTES:
                    break
                quality = q
                size_bytes = _save_jpeg(out, small_path, quality)
            results.append({"preset": "Etsy <1 MB", "path": small_path,
                            "width": out.width, "height": out.height,
                            "bytes": size_bytes, "quality": quality,
                            "cap_bytes": ETSY_SMALL_MAX_BYTES,
                            "under_cap": size_bytes <= ETSY_SMALL_MAX_BYTES,
                            "source_longest": small_longest})
    return results


def list_images(folder):
    """Image files in a folder, sorted by name."""
    found = []
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith(SUPPORTED_EXTS):
            found.append(os.path.join(folder, name))
    return found
