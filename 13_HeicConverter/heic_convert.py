#!/usr/bin/env python3
"""HEIC to JPG Converter — conversion engine (v1.0).

Converts HEIC/HEIF photos (and, in Pro, PNG/TIFF) to JPEG using
Pillow + pillow-heif. Fully offline; files never leave the computer.

Free: 3 images per run, HEIC/HEIF only, EXIF always kept.
Pro ($9.99 one-time, offline licence key): batch a whole folder,
keep or strip EXIF, PNG/TIFF -> JPG as well.

Licence key format: HEIC2JPG- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): HEIC2JPG-00000000.

Honest limits (also shown in the GUI):
- No JPG -> HEIC conversion (one way only).
- A 10-bit/16-bit HEIC source is converted to 8-bit JPEG, so its
  colour range can narrow. The app notes this per file; it does not
  pretend the output keeps the full range.
- Conversion only — the app never edits image content (no crop,
  resize, filter or colour change).
"""

import os
import re

from PIL import Image, ImageOps
import pillow_heif

pillow_heif.register_heif_opener()

APP_NAME = "HEIC to JPG Converter"
APP_VERSION = "1.0.0"
KEY_PREFIX = "HEIC2JPG-"
KEY_RE = re.compile(r"^HEIC2JPG-[0-9A-F]{8}$")

FREE_LIMIT = 3
QUALITY_OPTIONS = (85, 92, 95)
DEFAULT_QUALITY = 92

HEIC_EXTS = {".heic", ".heif"}
PRO_EXTS = {".png", ".tif", ".tiff"}
ALL_EXTS = HEIC_EXTS | PRO_EXTS

# Modes that JPEG cannot store directly and must be converted to RGB.
DEEP_MODES = {"I;16", "I;16B", "I;16L", "I", "F"}


def validate_key(key):
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


def is_supported_file(path, pro=False):
    """True if this file is a convertible source for the given tier."""
    ext = os.path.splitext(path)[1].lower()
    if ext in HEIC_EXTS:
        return True
    return pro and ext in PRO_EXTS


def collect_inputs(paths, pro=False):
    """Expand files/dirs into (convertible, skipped) path lists.

    Directories are walked recursively. Files with an unsupported
    extension are reported in `skipped` with a reason, never
    silently dropped.
    """
    files, skipped = [], []
    for path in paths:
        if os.path.isdir(path):
            for root, _dirs, names in os.walk(path):
                for name in sorted(names):
                    full = os.path.join(root, name)
                    if is_supported_file(full, pro):
                        files.append(full)
                    else:
                        skipped.append((full, "unsupported file type"))
        elif os.path.isfile(path):
            if is_supported_file(path, pro):
                files.append(path)
            else:
                skipped.append((path, "unsupported file type"))
        else:
            skipped.append((path, "file not found"))
    return files, skipped


def output_path(src, out_dir):
    """JPG destination for a source file; never overwrites: adds
    ' (1)', ' (2)', ... when the name is taken."""
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = os.path.join(out_dir, stem + ".jpg")
    if not os.path.exists(dst):
        return dst
    n = 1
    while True:
        dst = os.path.join(out_dir, f"{stem} ({n}).jpg")
        if not os.path.exists(dst):
            return dst
        n += 1


def convert_one(src, dst, quality=DEFAULT_QUALITY, keep_exif=True):
    """Convert one image to JPEG.

    Returns a result dict: status 'ok'/'error', dst, sizes, note.
    """
    result = {"src": src, "dst": dst, "status": "error",
              "note": "", "src_bytes": 0, "dst_bytes": 0}
    try:
        result["src_bytes"] = os.path.getsize(src)
    except OSError as exc:
        result["note"] = f"Cannot read file: {exc.strerror or exc}"
        return result
    try:
        with Image.open(src) as im:
            im.load()
            src_mode = im.mode
            # Honour the orientation tag, so the JPG is upright.
            im = ImageOps.exif_transpose(im)
            exif_bytes = None
            if keep_exif:
                exif = im.getexif()
                if exif:
                    exif_bytes = exif.tobytes()
            if src_mode in DEEP_MODES:
                im = im.convert("RGB")
                result["note"] = ("10/16-bit source -> 8-bit JPG; "
                                  "colour range may narrow.")
            elif im.mode in ("RGBA", "LA", "PA", "P", "CMYK", "I"):
                im = im.convert("RGB")
                if im.mode != src_mode and not result["note"]:
                    result["note"] = (f"Converted from {src_mode} "
                                      "to RGB for JPEG.")
            save_kwargs = {"format": "JPEG", "quality": quality}
            if exif_bytes:
                save_kwargs["exif"] = exif_bytes
            os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
            im.save(dst, **save_kwargs)
        result["dst_bytes"] = os.path.getsize(dst)
        result["status"] = "ok"
        if not result["note"]:
            result["note"] = ("EXIF kept" if keep_exif
                              else "EXIF removed")
    except Exception as exc:  # corrupt file, unknown format, disk error
        # Never leak the full local path in the message Pillow raises.
        msg = str(exc).replace(src, os.path.basename(src))
        result["note"] = f"Failed: {type(exc).__name__}: {msg}"
    return result


def convert_batch(items, out_dir, quality=DEFAULT_QUALITY,
                  keep_exif=True, pro=False):
    """Convert a list of source paths.

    Free tier: only the first FREE_LIMIT items are attempted; the
    rest are reported as skipped with the limit reason. Pro has no
    limit. Returns (results, summary) where each result has the
    convert_one shape plus a 'skipped' status where applicable.
    """
    results = []
    attempted = 0
    for src in items:
        ext = os.path.splitext(src)[1].lower()
        if not pro and ext in PRO_EXTS:
            # Defensive: the GUI filters these already, but the
            # engine must never convert a Pro-only format for free.
            results.append({"src": src, "dst": "", "status": "skipped",
                            "note": ("PNG/TIFF to JPG needs Pro."),
                            "src_bytes": 0, "dst_bytes": 0})
            continue
        if not pro and attempted >= FREE_LIMIT:
            results.append({"src": src, "dst": "", "status": "skipped",
                            "note": ("Free limit: 3 images per run. "
                                     "Upgrade to Pro for batch folders."),
                            "src_bytes": 0, "dst_bytes": 0})
            continue
        attempted += 1
        dst = output_path(src, out_dir)
        results.append(convert_one(src, dst, quality, keep_exif))
    summary = {
        "total": len(items),
        "ok": sum(1 for r in results if r["status"] == "ok"),
        "failed": sum(1 for r in results if r["status"] == "error"),
        "skipped": sum(1 for r in results if r["status"] == "skipped"),
    }
    return results, summary


def format_bytes(n):
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


def summary_text(summary, quality, keep_exif, pro):
    scope = "Pro" if pro else "Free"
    text = (f"{scope}: converted {summary['ok']} of {summary['total']} "
            f"files (quality {quality}, "
            f"{'EXIF kept' if keep_exif else 'EXIF removed'}).")
    if summary["failed"]:
        text += f" {summary['failed']} failed."
    if summary["skipped"]:
        text += (f" {summary['skipped']} skipped — Free limit is "
                 "3 images per run; upgrade to Pro for batch folders.")
    return text
