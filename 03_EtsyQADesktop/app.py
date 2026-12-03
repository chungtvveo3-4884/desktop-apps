#!/usr/bin/env python3
"""Etsy Listing QA Checker — Desktop Edition (v1.1.0).

A Windows desktop GUI around the verified offline engine
(etsy_listing_qa.py, 31 checks, Python stdlib only).

What it does:
  * Paste a listing (or import a .txt/.csv file), press "Check Listing".
  * Every check is shown as one row: PASS / WARN / FAIL / INFO.
  * Free tier: the 10 core hard-rule checks (title/tag/price/quantity/
    photos/description presence and limits). Pro ($9.99 one-time):
    all 40 checks — the other 21 engine checks plus 5 desktop-only
    checks (image size, title/tag duplicates, risky words, link
    liveness, image count) plus 4 photo-compliance checks (E31-E34:
    original EXIF / real photo, AI-generator metadata, Etsy minimum
    635 px, 1 MB upload warning).
  * Licence is an offline key file (licence.txt next to the app).
    No server, no account, no API. Keys are issued manually after
    purchase on Payhip.

The only network call the app ever makes is the optional link-liveness
check (X04, Pro only): a HEAD request per URL in the description,
5-second timeout. If the machine is offline, links are reported as
"could not check" (warning), never as failures.

Photo checks (E31-E34) only read image metadata and dimensions —
they never edit, recompress or upscale an image, and they never
invent EXIF data. They also cannot prove a photo is AI-generated:
metadata is only a signal, and a stripped photo may still be real
while an AI image may carry fake metadata. See README.md.

Run:
    python app.py            (needs Python 3.8+; tkinter is stdlib)
Build a Windows .exe with PyInstaller, then package MSIX — see README.md.
"""

import csv
import io
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request

# The engine is imported as a module; its check logic is used untouched.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import etsy_listing_qa as engine  # noqa: E402

try:
    from PIL import Image as _PILImage
except Exception:  # Pillow optional: image checks degrade gracefully
    _PILImage = None

APP_TITLE = "Etsy Listing QA Checker"
VERSION = "1.1.0"
PRO_PRICE = "$9.99"

# ---------------------------------------------------------------- licence

LICENCE_FILE = "licence.txt"
LICENCE_RE = re.compile(r"^ETSYPRO-([0-9A-F]{8})$")


def validate_licence(key):
    """A key is valid when it looks like ETSYPRO-XXXXXXXX (8 hex chars)
    and the sum of the hex digit values is a multiple of 16.

    This is a simple offline check by design — there is no server.
    Real keys are issued manually after purchase; the check only stops
    casual sharing of a random string, it is not DRM.
    """
    if not key:
        return False
    m = LICENCE_RE.match(key.strip().upper())
    if not m:
        return False
    return sum(int(c, 16) for c in m.group(1)) % 16 == 0


def licence_dir():
    if getattr(sys, "frozen", False):  # PyInstaller .exe
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def find_licence(base_dir=None):
    """Return the licence key string from licence.txt, or None."""
    path = os.path.join(base_dir or licence_dir(), LICENCE_FILE)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return None


def is_pro(base_dir=None):
    return validate_licence(find_licence(base_dir))


# ---------------------------------------------------------------- checks

# (code, short label) — order is the display order in the results table.
ENGINE_CHECK_INFO = [
    ("E01", "Title present and not empty"),
    ("E02", "Title within 140 characters (Etsy hard limit)"),
    ("E03", "Title at least 20 characters"),
    ("E04", "No repeated words in title"),
    ("E05", "Title not in ALL CAPS"),
    ("E06", "Title not overloaded with symbols"),
    ("T01", "At most 13 tags (Etsy hard limit)"),
    ("T02", "Each tag within 20 characters (Etsy hard limit)"),
    ("T03", "No duplicate tags"),
    ("T04", "No empty tags"),
    ("T05", "Tags line present"),
    ("T06", "All 13 tag slots used"),
    ("P01", "Price line present"),
    ("P02", "Price is a recognisable amount above zero"),
    ("P03", "Price has at most 2 decimal places"),
    ("P04", "Price states a currency code"),
    ("Q01", "Quantity line present"),
    ("Q02", "Quantity is a positive whole number"),
    ("C01", "Category line present"),
    ("M01", "Materials line present"),
    ("H01", "At least one photo (Photos > 0)"),
    ("H02", "Photos value is a whole number"),
    ("H03", "At least 5 photos"),
    ("H04", "Photos line present"),
    ("D01", "Description text present"),
    ("D02", "Description at least 50 words"),
    ("D03", "No placeholder text (lorem ipsum / TBD / TODO)"),
    ("D04", "No external links in description"),
    ("D05", "Description mentions shipping or returns"),
    ("F01", "No duplicate field lines"),
    ("F02", "No unrecognised lines before Description"),
]
DESKTOP_CHECK_INFO = [
    ("X01", "Listing image size and dimensions (min 2000 px, max 10 MB)"),
    ("X02", "No tag phrase repeated verbatim in the title"),
    ("X03", "No risky claim words (cure / guaranteed / FDA ...)"),
    ("X04", "Links in description respond (HEAD request)"),
    ("X05", "Image files added match the Photos: count"),
]
# Photo-compliance checks (v1.1.0, Pro only). Etsy (Oct 2026) requires
# at least one unedited photo of the actual item on a real background,
# and flags AI-looking images in the listing form. These checks read
# metadata/dimensions only — they never prove a photo is AI-generated.
PHOTO_CHECK_INFO = [
    ("E31", "At least one real photo (original camera EXIF)"),
    ("E32", "No photo stripped of EXIF or naming an AI generator"),
    ("E33", "Every photo at least 635 px (Etsy minimum)"),
    ("E34", "No photo over 1 MB (Etsy upload warning)"),
]
ALL_CHECK_INFO = dict(ENGINE_CHECK_INFO + DESKTOP_CHECK_INFO
                      + PHOTO_CHECK_INFO)

# Free tier = the 10 hard-rule (error-level) checks. Everything else is Pro.
FREE_CODES = ["E01", "E02", "T01", "T02", "P01", "P02", "Q01", "Q02",
              "H01", "D01"]
FREE_COUNT = len(FREE_CODES)          # 10
TOTAL_COUNT = (len(ENGINE_CHECK_INFO) + len(DESKTOP_CHECK_INFO)
               + len(PHOTO_CHECK_INFO))  # 40

_SEV_RANK = {"INFO": 1, "WARNING": 2, "ERROR": 3}
_SEV_STATUS = {"ERROR": "FAIL", "WARNING": "WARN", "INFO": "INFO"}


def _parse_listing(text):
    """Split listing text into fields and description lines, using the
    engine's own patterns so parsing stays identical to the CLI tool."""
    fields = {}
    desc_lines = []
    in_desc = False
    for line in text.splitlines():
        m = engine.DESC_RE.match(line)
        if m:
            in_desc = True
            if m.group(1).strip():
                desc_lines.append(m.group(1).strip())
            continue
        if in_desc:
            desc_lines.append(line)
            continue
        m = engine.FIELD_RE.match(line)
        if m and m.group(1).lower().replace(" ", "") not in fields:
            # "Real photo" normalises to "realphoto" (spaces removed).
            fields[m.group(1).lower().replace(" ", "")] = \
                m.group(2).strip()
    return fields, "\n".join(desc_lines)


# ---- desktop-only checks (Pro) -------------------------------------------

# Words/phrases that commonly trigger Etsy's prohibited-items or
# misleading-claims review. This is a warning list, not a legal ruling:
# a hit means "check Etsy's policy before publishing", never a fail.
RISKY_WORDS = [
    "cure", "cures", "cure-all", "fda approved", "fda",
    "guaranteed", "guarantee", "heals", "healing", "treats",
    "treatment", "medical grade", "clinically proven",
    "100% authentic", "genuine rolex", "genuine louis vuitton",
]

ETSY_IMAGE_MIN_PX = 2000   # Etsy recommends at least 2000 px wide
ETSY_IMAGE_MAX_BYTES = 10 * 1024 * 1024  # Etsy caps images at 10 MB


def _check_x01(images):
    """Image file size and dimensions (Pillow if available)."""
    if not images:
        return ("INFO", "No listing images added — add images to check "
                "their size and dimensions (optional).")
    if _PILImage is None:
        return ("WARN", "Pillow is not installed, so image dimensions "
                "were not checked. Install Pillow to enable this check.")
    notes, worst = [], "PASS"
    for path in images:
        name = os.path.basename(path)
        try:
            size = os.path.getsize(path)
            with _PILImage.open(path) as im:
                w, h = im.size
        except Exception:
            notes.append(f"{name}: could not open this image file.")
            worst = "WARN"
            continue
        if size > ETSY_IMAGE_MAX_BYTES:
            notes.append(f"{name}: {size / 1048576:.1f} MB — over Etsy's "
                         "10 MB per-image limit.")
            worst = "FAIL"
        elif w < ETSY_IMAGE_MIN_PX or h < ETSY_IMAGE_MIN_PX:
            notes.append(f"{name}: {w}x{h} px — Etsy recommends at "
                         "least 2000 px on each side for zoom.")
            worst = "WARN" if worst == "PASS" else worst
        else:
            notes.append(f"{name}: {w}x{h} px, {size / 1024:.0f} KB — OK.")
    return (worst, " ".join(notes))


def _check_x02(fields):
    """A tag phrase that already appears verbatim in the title wastes
    a tag slot that could carry a different search phrase."""
    title = fields.get("title", "")
    tags_raw = fields.get("tags", "")
    if not title or not tags_raw:
        return ("INFO", "Needs a Title: and a Tags: line to compare.")
    low_title = title.lower()
    dups = [t.strip() for t in tags_raw.split(",")
            if t.strip() and t.strip().lower() in low_title]
    if dups:
        return ("WARN", "Tag phrase(s) already in the title (wasted "
                "slot): " + ", ".join(f"'{d}'" for d in dups) + ".")
    return ("PASS", "No tag phrase repeats the title.")


def _check_x03(fields, desc_text):
    hay = (fields.get("title", "") + "\n" + desc_text).lower()
    hits = []
    for word in RISKY_WORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", hay):
            hits.append(word)
    if hits:
        return ("WARN", "Risky claim word(s) found: "
                + ", ".join(hits) + " — Etsy restricts health/medical "
                "claims and 'guaranteed' promises; check Etsy's "
                "prohibited-items policy before publishing.")
    return ("PASS", "No risky claim words found.")


def _head_status(url):
    """HEAD request, 5 s timeout. Returns HTTP status, or None when the
    request could not be made at all (offline, DNS, timeout)."""
    if url.startswith("www."):
        url = "https://" + url
    req = urllib.request.Request(
        url, method="HEAD",
        headers={"User-Agent": "EtsyListingQAChecker/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


def _check_x04(desc_text):
    urls = engine.URL_RE.findall(desc_text)
    if not urls:
        return ("INFO", "No links in the description to check.")
    notes, worst = [], "PASS"
    for url in dict.fromkeys(urls):  # de-duplicated, order kept
        status = _head_status(url)
        if status is None:
            notes.append(f"{url}: could not check (offline or "
                         "unreachable) — verify by hand.")
            worst = "WARN"
        elif status == 405:
            notes.append(f"{url}: server does not answer HEAD requests "
                         "(HTTP 405) — could not verify.")
            worst = "WARN" if worst == "PASS" else worst
        elif 200 <= status < 400:
            notes.append(f"{url}: responds (HTTP {status}).")
        else:
            notes.append(f"{url}: HTTP {status} — this link may be dead.")
            worst = "WARN"
    return (worst, " ".join(notes))


def _check_x05(fields, images):
    if not images:
        return ("INFO", "No listing images added — add images to compare "
                "with the Photos: count (optional).")
    if "photos" not in fields:
        return ("INFO", f"{len(images)} image file(s) added, but there "
                "is no Photos: line to compare against.")
    try:
        stated = int(fields["photos"])
    except ValueError:
        return ("INFO", "Photos: value is not a number — see check H02.")
    if len(images) != stated:
        return ("WARN", f"You added {len(images)} image file(s) but "
                f"Photos: says {stated} — make the count match.")
    return ("PASS", f"Image files added ({len(images)}) match Photos: "
            f"{stated}.")


def _desktop_checks(fields, desc_text, images):
    return {
        "X01": _check_x01(images),
        "X02": _check_x02(fields),
        "X03": _check_x03(fields, desc_text),
        "X04": _check_x04(desc_text),
        "X05": _check_x05(fields, images),
    }


# ---- photo-compliance checks (v1.1.0, Pro) -------------------------------
#
# Etsy (listing rules updated Oct 2026) requires at least one unedited
# photo of the actual item, and flags AI-looking images in the listing
# form. These checks only read what the files already contain — EXIF /
# text metadata, pixel dimensions, file size. They never edit an image,
# never invent EXIF, never upscale. And they cannot prove a photo is
# AI-generated: metadata is only a signal (a real photo often loses
# its EXIF on export, and an AI image can carry faked metadata).
# Every message says so where it matters.

ETSY_PHOTO_MIN_PX = 635    # Etsy minimum image size (shortest side)
ETSY_PHOTO_REC_PX = 2000   # Etsy recommends 2000 px or more
ETSY_PHOTO_WARN_BYTES = 1 * 1024 * 1024  # Etsy warns files over 1 MB
# EXIF tags that show a photo came from a camera, unedited.
EXIF_ORIGINAL_TAGS = (271, 272, 306, 36867)  # Make, Model, DateTime,
# DateTimeOriginal. Tags that only name software are NOT original EXIF.
EXIF_TEXT_TAGS = (270, 271, 272, 305, 315)  # ImageDescription, Make,
# Model, Software, Artist — searched for AI-generator markers.

AI_GENERATOR_PATTERNS = [
    (re.compile(r"midjourney", re.I), "Midjourney"),
    (re.compile(r"dall[ \-·]?e", re.I), "DALL-E"),
    (re.compile(r"stable diffusion", re.I), "Stable Diffusion"),
    (re.compile(r"firefly", re.I), "Adobe Firefly"),
    (re.compile(r"leonardo", re.I), "Leonardo"),
    (re.compile(r"ideogram", re.I), "Ideogram"),
    (re.compile(r"dreamstudio", re.I), "DreamStudio"),
    (re.compile(r"nightcaf[eé]", re.I), "NightCafe"),
    (re.compile(r"playground", re.I), "Playground"),
    (re.compile(r"openai", re.I), "OpenAI"),
    (re.compile(r"chatgpt", re.I), "ChatGPT"),
    (re.compile(r"bing image creator|image creator", re.I),
     "Bing Image Creator"),
    (re.compile(r"ai[\- ]generated|generated with ai", re.I),
     "AI-generated"),
    (re.compile(r"\bimagen\b", re.I), "Imagen"),
    (re.compile(r"\bflux\b", re.I), "Flux"),
    (re.compile(r"\bgrok\b", re.I), "Grok"),
    (re.compile(r"recraft", re.I), "Recraft"),
    (re.compile(r"\bkrea\b", re.I), "Krea"),
]

HONEST_PHOTO_NOTE = ("Metadata is only a signal, not proof: a real "
                     "photo often loses its EXIF on export, and an AI "
                     "image can carry faked metadata. This check cannot "
                     "prove a photo is AI-generated.")


def _read_photo(path):
    """Read one image file's facts. Never raises. Returns a dict:
    ok, width, height, size_bytes, has_exif, has_original_exif,
    generator_hits (list of names), error (message or None)."""
    info = {"ok": False, "width": None, "height": None, "size_bytes": None,
            "has_exif": False, "has_original_exif": False,
            "generator_hits": [], "error": None}
    try:
        info["size_bytes"] = os.path.getsize(path)
    except OSError as exc:
        info["error"] = f"could not read this file ({exc})"
        return info
    if _PILImage is None:
        info["error"] = "Pillow is not installed"
        return info
    try:
        with _PILImage.open(path) as im:
            info["width"], info["height"] = im.size
            texts = []
            try:
                exif = im.getexif()
            except Exception:  # noqa: BLE001 - unreadable EXIF = no EXIF
                exif = {}
            if exif:
                info["has_exif"] = True
                for tag in EXIF_ORIGINAL_TAGS:
                    value = exif.get(tag)
                    if value is not None and str(value).strip():
                        info["has_original_exif"] = True
                        break
                for tag in EXIF_TEXT_TAGS:
                    value = exif.get(tag)
                    if value is not None and str(value).strip():
                        texts.append(str(value))
            try:
                for value in (getattr(im, "info", {}) or {}).values():
                    if isinstance(value, str) and value.strip():
                        texts.append(value)
            except Exception:  # noqa: BLE001 - info dict is best-effort
                pass
            if texts:
                info["has_exif"] = True
            for pattern, label in AI_GENERATOR_PATTERNS:
                if any(pattern.search(t) for t in texts):
                    info["generator_hits"].append(label)
    except Exception as exc:  # noqa: BLE001 - unreadable file, not a crash
        info["error"] = f"could not open this image file ({exc})"
        return info
    info["ok"] = True
    return info


def _check_e31(images, real_photo):
    """At least one real photo: a photo that still carries original
    camera EXIF. The seller may flag one image as the real photo
    (filename via the 'Real photo:' listing line or the GUI field);
    the flagged photo is then verified against EXIF + E33 + E34."""
    if not images:
        return ("INFO", "No listing images added — add images to check "
                "for an unedited real photo (optional).")
    if _PILImage is None:
        return ("WARN", "Pillow is not installed, so photo EXIF was "
                "not checked. Install Pillow to enable this check.")
    if real_photo:
        target = None
        want = os.path.basename(real_photo).lower()
        for path in images:
            if os.path.basename(path).lower() == want:
                target = path
                break
        if target is None:
            return ("WARN", f"Real photo '{real_photo}' was flagged but "
                    "that file was not added — add it to verify it.")
        name = os.path.basename(target)
        info = _read_photo(target)
        if not info["ok"]:
            return ("WARN", f"Real photo '{name}': {info['error']}.")
        if (info["width"] is not None
                and min(info["width"], info["height"])
                < ETSY_PHOTO_MIN_PX):
            return ("FAIL", f"Real photo '{name}' is "
                    f"{info['width']}x{info['height']} px — below "
                    f"Etsy's {ETSY_PHOTO_MIN_PX} px minimum. Pick a "
                    "larger unedited photo of the actual item.")
        if not info["has_original_exif"]:
            return ("WARN", f"Real photo '{name}' carries no original "
                    "camera EXIF — Etsy wants at least one unedited "
                    "photo of the actual item, and a photo with no "
                    "EXIF cannot show it is unedited. "
                    + HONEST_PHOTO_NOTE)
        if (info["size_bytes"] is not None
                and info["size_bytes"] > ETSY_PHOTO_WARN_BYTES):
            return ("WARN", f"Real photo '{name}' is over 1 MB "
                    f"({info['size_bytes'] / 1048576:.1f} MB) — Etsy "
                    "warns files over 1 MB may not finish uploading. "
                    "Use a smaller export of the same photo.")
        return ("PASS", f"Real photo '{name}' confirmed: original "
                f"camera EXIF, {info['width']}x{info['height']} px, "
                f"{info['size_bytes'] / 1024:.0f} KB.")
    with_exif = []
    for path in images:
        info = _read_photo(path)
        if info["ok"] and info["has_original_exif"]:
            with_exif.append(os.path.basename(path))
    if with_exif:
        return ("PASS", "Photo(s) still carrying original camera EXIF "
                "(a sign of an unedited real photo): "
                + ", ".join(with_exif) + ".")
    return ("WARN", "No photo still carries original camera EXIF — "
            "Etsy requires at least one unedited photo of the actual "
            "item. Export one photo straight from the camera/phone "
            "without editing or re-saving it. " + HONEST_PHOTO_NOTE)


def _check_e32(images):
    """Per photo: stripped of all EXIF/metadata, or metadata naming an
    AI generator. Both are warnings, never failures — metadata alone
    cannot prove a photo is AI-generated."""
    if not images:
        return ("INFO", "No listing images added — add images to check "
                "their metadata (optional).")
    if _PILImage is None:
        return ("WARN", "Pillow is not installed, so photo metadata "
                "was not checked. Install Pillow to enable this check.")
    notes, worst = [], "PASS"
    for path in images:
        name = os.path.basename(path)
        info = _read_photo(path)
        if not info["ok"]:
            notes.append(f"{name}: {info['error']}.")
            worst = "WARN"
        elif info["generator_hits"]:
            notes.append(f"{name}: metadata names "
                         + ", ".join(info["generator_hits"])
                         + " — Etsy flags AI-looking images in the "
                         "listing form, so check this photo before "
                         "publishing.")
            worst = "WARN"
        elif not info["has_exif"]:
            notes.append(f"{name}: no EXIF/metadata at all — the file "
                         "was stripped or exported without it, so "
                         "nothing in the file shows it is unedited.")
            worst = "WARN"
        else:
            notes.append(f"{name}: metadata present, no AI-generator "
                         "marker found.")
    return (worst, " ".join(notes) + " " + HONEST_PHOTO_NOTE)


def _check_e33(images):
    """Every photo at least 635 px on its shortest side (Etsy minimum);
    under 2000 px is a warning (Etsy recommends 2000 px or more)."""
    if not images:
        return ("INFO", "No listing images added — add images to check "
                "their size against Etsy's 635 px minimum (optional).")
    if _PILImage is None:
        return ("WARN", "Pillow is not installed, so image dimensions "
                "were not checked. Install Pillow to enable this check.")
    notes, worst = [], "PASS"
    for path in images:
        name = os.path.basename(path)
        info = _read_photo(path)
        if not info["ok"]:
            notes.append(f"{name}: {info['error']}.")
            worst = "WARN" if worst == "PASS" else worst
            continue
        side = min(info["width"], info["height"])
        if side < ETSY_PHOTO_MIN_PX:
            notes.append(f"{name}: {info['width']}x{info['height']} px "
                         f"— below Etsy's {ETSY_PHOTO_MIN_PX} px "
                         "minimum; Etsy may reject it.")
            worst = "FAIL"
        elif side < ETSY_PHOTO_REC_PX:
            notes.append(f"{name}: {info['width']}x{info['height']} px "
                         f"— under the {ETSY_PHOTO_REC_PX} px Etsy "
                         "recommends for zoom.")
            worst = "WARN" if worst != "FAIL" else worst
        else:
            notes.append(f"{name}: {info['width']}x{info['height']} px "
                         "— OK.")
    return (worst, " ".join(notes))


def _check_e34(images):
    """No photo over 1 MB — Etsy warns files over 1 MB may not finish
    uploading. No Pillow needed: this check only reads file sizes."""
    if not images:
        return ("INFO", "No listing images added — add images to check "
                "their file size against Etsy's 1 MB warning "
                "(optional).")
    notes, worst = [], "PASS"
    for path in images:
        name = os.path.basename(path)
        try:
            size = os.path.getsize(path)
        except OSError as exc:
            notes.append(f"{name}: could not read this file ({exc}).")
            worst = "WARN"
            continue
        if size > ETSY_PHOTO_WARN_BYTES:
            notes.append(f"{name}: {size / 1048576:.2f} MB — over 1 MB; "
                         "Etsy warns large files may not finish "
                         "uploading. Export a smaller JPEG.")
            worst = "WARN"
        else:
            notes.append(f"{name}: {size / 1024:.0f} KB — OK.")
    return (worst, " ".join(notes))


def _photo_checks(images, real_photo):
    return {
        "E31": _check_e31(images, real_photo),
        "E32": _check_e32(images),
        "E33": _check_e33(images),
        "E34": _check_e34(images),
    }


# ---- main check runner ----------------------------------------------------

def run_checks(text, images=None, pro=False, real_photo=None):
    """Run the checks on listing text. Returns a list of rows:
    {"code", "label", "status", "message"} in display order.
    Status is PASS / WARN / FAIL / INFO. Score counts PASS and INFO
    as passed; WARN and FAIL are not passed.
    real_photo: filename of the seller-flagged real photo (or None).
    It may also come from a "Real photo:" line in the listing text;
    the explicit argument wins."""
    images = images or []
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                     encoding="utf-8") as tmp:
        tmp.write(text)
        tmp_path = tmp.name
    try:
        findings = engine.check(tmp_path)
    finally:
        os.unlink(tmp_path)

    worst = {}   # code -> (rank, status, [messages])
    for sev, code, line_no, msg in findings:
        rank = _SEV_RANK[sev]
        if code not in worst or rank > worst[code][0]:
            worst[code] = (rank, _SEV_STATUS[sev], [])
        worst[code][2].append(
            f"(line {line_no}) {msg}" if line_no else msg)

    codes = FREE_CODES if not pro else [c for c, _ in ENGINE_CHECK_INFO]
    rows = []
    for code in codes:
        if code in worst:
            _, status, msgs = worst[code]
            rows.append({"code": code, "label": ALL_CHECK_INFO[code],
                         "status": status, "message": " ".join(msgs)})
        else:
            rows.append({"code": code, "label": ALL_CHECK_INFO[code],
                         "status": "PASS",
                         "message": "No problem found."})
    if pro:
        fields, desc_text = _parse_listing(text)
        for code, _label in DESKTOP_CHECK_INFO:
            status, message = _desktop_checks(fields, desc_text, images)[code]
            rows.append({"code": code, "label": ALL_CHECK_INFO[code],
                         "status": status, "message": message})
        flag = (real_photo.strip() if real_photo else None) \
            or fields.get("realphoto") or None
        for code, _label in PHOTO_CHECK_INFO:
            status, message = _photo_checks(images, flag)[code]
            rows.append({"code": code, "label": ALL_CHECK_INFO[code],
                         "status": status, "message": message})
    return rows


def score(rows):
    """(passed, total, errors, warnings) — PASS and INFO count as passed."""
    total = len(rows)
    errors = sum(1 for r in rows if r["status"] == "FAIL")
    warnings = sum(1 for r in rows if r["status"] == "WARN")
    passed = total - errors - warnings
    return passed, total, errors, warnings


# ---- input helpers ---------------------------------------------------------

def csv_to_text(path):
    """Convert a .csv listing file to the plain-text listing format.
    Expects a header with some of Title/Tags/Price/Quantity/Category/
    Materials/Photos/Description; otherwise returns the raw text."""
    with open(path, encoding="utf-8-sig") as f:
        raw = f.read()
    try:
        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(raw[:4096])
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(raw), dialect=dialect)
    if not reader.fieldnames:
        return raw
    norm_names = [(h or "").strip().lower() for h in reader.fieldnames]
    known = {"title", "tags", "price", "quantity", "category",
             "materials", "photos", "description"}
    if not any(n in known for n in norm_names):
        return raw
    rows = list(reader)
    if not rows:
        return raw
    row = {((k or "").strip().lower()): (v or "") for k, v in rows[0].items()}
    lines = []
    for key, label in [("title", "Title"), ("tags", "Tags"),
                       ("price", "Price"), ("quantity", "Quantity"),
                       ("category", "Category"),
                       ("materials", "Materials"),
                       ("photos", "Photos")]:
        if row.get(key, "").strip():
            lines.append(f"{label}: {row[key].strip()}")
    lines.append("Description:")
    lines.append(row.get("description", ""))
    return "\n".join(lines)


def load_file_text(path):
    if path.lower().endswith(".csv"):
        return csv_to_text(path)
    with open(path, encoding="utf-8") as f:
        return f.read()


def sample_path(name):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


# ---- report export ----------------------------------------------------------

def build_text_report(title, rows, pro):
    passed, total, errors, warnings = score(rows)
    lines = [f"Etsy Listing QA Checker — Desktop Edition v{VERSION}",
             f"Tier: {'Pro' if pro else 'Free'} "
             f"({total} checks: {passed} passed, {errors} error(s), "
             f"{warnings} warning(s))",
             ""]
    for r in rows:
        lines.append(f"[{r['status']}] {r['code']} — {r['label']}: "
                     f"{r['message']}")
    lines.append("")
    lines.append("Result: " + ("FAIL — errors found, fix before publishing."
                               if errors else
                               "PASS — no errors (warnings are advisory)."))
    return "\n".join(lines) + "\n"


def build_html_report(rows, pro):
    passed, total, errors, warnings = score(rows)
    colour = {"PASS": "#1a7f37", "INFO": "#57606a",
              "WARN": "#9a6700", "FAIL": "#cf222e"}
    parts = ["<!DOCTYPE html><html><head><meta charset='utf-8'>"
             "<title>Etsy Listing QA Report</title><style>"
             "body{font-family:Arial,sans-serif;margin:24px;color:#222}"
             "table{border-collapse:collapse;width:100%}"
             "th,td{border:1px solid #ccc;padding:6px 8px;text-align:left}"
             "th{background:#f0f0f0}</style></head><body>",
             f"<h1>Etsy Listing QA Report</h1><p>Tier: "
             f"{'Pro' if pro else 'Free'} — {passed}/{total} checks passed, "
             f"{errors} error(s), {warnings} warning(s).</p>",
             "<table><tr><th>Status</th><th>Code</th><th>Check</th>"
             "<th>Detail</th></tr>"]
    for r in rows:
        parts.append(
            f"<tr><td style='color:{colour[r['status']]}'><b>{r['status']}"
            f"</b></td><td>{r['code']}</td><td>{r['label']}</td>"
            f"<td>{r['message']}</td></tr>")
    parts.append("</table><p>Generated by Etsy Listing QA Checker "
                 f"Desktop Edition v{VERSION}.</p></body></html>")
    return "\n".join(parts)


# ---- GUI (only built inside main(), so importing this module is safe) -----

def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    pro = is_pro()
    state = {"pro": pro, "rows": [], "images": []}

    root = tk.Tk()
    root.title(f"{APP_TITLE} v{VERSION}")
    root.geometry("1020x760")

    # -- top bar ------------------------------------------------------------
    top = ttk.Frame(root, padding=8)
    top.pack(fill="x")
    ttk.Label(top, text=APP_TITLE,
              font=("TkDefaultFont", 14, "bold")).pack(side="left")
    tier_var = tk.StringVar(value="Pro — all 40 checks"
                            if pro else "Free — 10 core checks")
    ttk.Label(top, textvariable=tier_var).pack(side="left", padx=12)

    def refresh_tier():
        state["pro"] = is_pro()
        tier_var.set("Pro — all 40 checks" if state["pro"]
                     else "Free — 10 core checks")

    def buy_pro():
        messagebox.showinfo(
            "Upgrade to Pro — $9.99 one-time",
            "Pro unlocks all 40 checks (21 more listing checks + "
            "5 desktop checks: image size, title/tag duplicates, "
            "risky words, link liveness, image count — plus 4 photo "
            "checks: original EXIF / real photo, AI-generator "
            "metadata, Etsy 635 px minimum, 1 MB upload warning).\n\n"
            "Buy Pro for $9.99 (one-time, no subscription) on Payhip "
            "(BlueTran shop — search 'Etsy Listing QA Checker "
            "Desktop Edition'). After purchase you receive a licence "
            "key by email. Paste it with 'Enter licence key' — no "
            "account, no server, the key is checked offline on "
            "this computer only.")

    def enter_licence():
        key = simpledialog.askstring(
            "Enter licence key",
            "Paste your Pro licence key (format ETSYPRO-XXXXXXXX):")
        if key is None:
            return
        if validate_licence(key):
            with open(os.path.join(licence_dir(), LICENCE_FILE), "w",
                      encoding="utf-8") as f:
                f.write(key.strip().upper() + "\n")
            refresh_tier()
            messagebox.showinfo("Licence accepted",
                                "Pro unlocked — all 40 checks are now "
                                "available. Run 'Check Listing' again.")
        else:
            messagebox.showerror(
                "Invalid key",
                "That key does not look like a valid Pro licence key.\n"
                "It must be ETSYPRO- followed by 8 hex characters "
                "(0-9, A-F). Check for typos and try again.")

    ttk.Button(top, text=f"Buy Pro — {PRO_PRICE}",
               command=buy_pro).pack(side="right", padx=4)
    ttk.Button(top, text="Enter licence key",
               command=enter_licence).pack(side="right", padx=4)

    # -- input ---------------------------------------------------------------
    ttk.Label(root, text="Listing text — paste below, or import a file:",
              padding=(8, 0)).pack(anchor="w")
    text_frame = ttk.Frame(root, padding=8)
    text_frame.pack(fill="both", expand=True)
    text_box = tk.Text(text_frame, wrap="word", height=12)
    text_box.pack(side="left", fill="both", expand=True)
    scroll = ttk.Scrollbar(text_frame, command=text_box.yview)
    scroll.pack(side="right", fill="y")
    text_box.configure(yscrollcommand=scroll.set)

    btns = ttk.Frame(root, padding=(8, 0))
    btns.pack(fill="x")
    images_var = tk.StringVar(value="No listing images added (optional).")

    def do_import():
        path = filedialog.askopenfilename(
            title="Import listing file",
            filetypes=[("Text/CSV", "*.txt *.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            text_box.delete("1.0", "end")
            text_box.insert("1.0", load_file_text(path))
            status_var.set(f"Imported {os.path.basename(path)}.")
        except Exception as exc:  # noqa: BLE001 - show any read error
            messagebox.showerror("Could not read file", str(exc))

    def load_sample(name, label):
        try:
            with open(sample_path(name), encoding="utf-8") as f:
                text_box.delete("1.0", "end")
                text_box.insert("1.0", f.read())
            status_var.set(f"Loaded {label} sample.")
        except FileNotFoundError:
            messagebox.showerror("Sample not found",
                                 f"Could not find {name} next to app.py.")

    def add_images():
        paths = filedialog.askopenfilenames(
            title="Add listing images",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.webp *.gif"),
                       ("All files", "*.*")])
        if paths:
            state["images"] = list(paths)
            images_var.set(f"{len(paths)} image file(s) added: "
                           + ", ".join(os.path.basename(p) for p in paths))

    def clear_all():
        text_box.delete("1.0", "end")
        state["images"] = []
        state["rows"] = []
        images_var.set("No listing images added (optional).")
        for item in tree.get_children():
            tree.delete(item)
        score_var.set("No check run yet.")
        progress["value"] = 0
        status_var.set("Cleared.")

    ttk.Button(btns, text="Import .txt / .csv",
               command=do_import).pack(side="left", padx=2)
    ttk.Button(btns, text="Load Sample (good)",
               command=lambda: load_sample("sample_good.txt",
                                           "good")).pack(side="left", padx=2)
    ttk.Button(btns, text="Load Sample (bad)",
               command=lambda: load_sample("sample_bad.txt",
                                           "bad")).pack(side="left", padx=2)
    ttk.Button(btns, text="Add Images...",
               command=add_images).pack(side="left", padx=2)
    ttk.Button(btns, text="Clear",
               command=clear_all).pack(side="left", padx=2)
    ttk.Label(root, textvariable=images_var,
              padding=(8, 0)).pack(anchor="w")
    real_frame = ttk.Frame(root, padding=(8, 0))
    real_frame.pack(fill="x")
    ttk.Label(real_frame,
              text="Real photo (optional):").pack(side="left")
    real_entry = ttk.Entry(real_frame, width=28)
    real_entry.pack(side="left", padx=4)
    ttk.Label(real_frame,
              text="Filename of the unedited photo of the actual item "
              "(e.g. IMG_1234.jpg).").pack(side="left")
    ttk.Label(root,
              text="Photo checks (E31–E34, Pro) only advise in words — "
              "the app never edits your images, never invents EXIF, "
              "and never upscales.",
              padding=(8, 0)).pack(anchor="w")

    # -- check button + score ------------------------------------------------
    check_frame = ttk.Frame(root, padding=8)
    check_frame.pack(fill="x")
    score_var = tk.StringVar(value="No check run yet.")
    progress = ttk.Progressbar(check_frame, length=300, maximum=100)

    def do_check():
        text = text_box.get("1.0", "end")
        if not text.strip():
            messagebox.showwarning("Nothing to check",
                                   "Paste a listing or import a file first.")
            return
        try:
            rows = run_checks(text, images=state["images"],
                              pro=state["pro"],
                              real_photo=real_entry.get().strip() or None)
        except Exception as exc:  # noqa: BLE001 - engine errors surface here
            messagebox.showerror("Check failed", str(exc))
            return
        state["rows"] = rows
        for item in tree.get_children():
            tree.delete(item)
        for r in rows:
            tree.insert("", "end", values=(r["status"], r["code"],
                                           f"{r['label']}: {r['message']}"))
        passed, total, errors, warnings = score(rows)
        score_var.set(f"Score: {passed}/{total} passed · {errors} "
                      f"error(s) · {warnings} warning(s)")
        progress["value"] = (100.0 * passed / total) if total else 0
        status_var.set("Check finished. "
                       + ("Fix the errors before publishing."
                          if errors else "No errors — safe to publish."))

    ttk.Button(check_frame, text="Check Listing",
               command=do_check).pack(side="left", padx=2)
    ttk.Label(check_frame, textvariable=score_var).pack(side="left", padx=10)
    progress.pack(side="left", padx=6)

    # -- results table ---------------------------------------------------------
    ttk.Label(root, text="Results — one row per check:",
              padding=(8, 0)).pack(anchor="w")
    table_frame = ttk.Frame(root, padding=8)
    table_frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(table_frame, columns=("status", "code", "detail"),
                        show="headings", height=12)
    tree.heading("status", text="Status")
    tree.heading("code", text="Code")
    tree.heading("detail", text="Check and detail")
    tree.column("status", width=70, anchor="center")
    tree.column("code", width=60, anchor="center")
    tree.column("detail", width=820)
    tree.pack(side="left", fill="both", expand=True)
    tscroll = ttk.Scrollbar(table_frame, command=tree.yview)
    tscroll.pack(side="right", fill="y")
    tree.configure(yscrollcommand=tscroll.set)

    # -- export ---------------------------------------------------------------
    export_frame = ttk.Frame(root, padding=8)
    export_frame.pack(fill="x")

    def export(kind):
        if not state["rows"]:
            messagebox.showwarning("Nothing to export",
                                   "Run 'Check Listing' first.")
            return
        ext = ".html" if kind == "html" else ".txt"
        path = filedialog.asksaveasfilename(
            title=f"Export report ({kind.upper()})",
            defaultextension=ext,
            filetypes=[(f"{kind.upper()} report", f"*{ext}")])
        if not path:
            return
        content = (build_html_report(state["rows"], state["pro"])
                   if kind == "html"
                   else build_text_report("", state["rows"], state["pro"]))
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        status_var.set(f"Report saved: {os.path.basename(path)}.")

    ttk.Button(export_frame, text="Export Report (HTML)",
               command=lambda: export("html")).pack(side="left", padx=2)
    ttk.Button(export_frame, text="Export Report (TXT)",
               command=lambda: export("txt")).pack(side="left", padx=2)
    if not state["pro"]:
        ttk.Label(export_frame,
                  text="Free tier: 10 core checks. Pro unlocks all 40.",
                  padding=(12, 0)).pack(side="left")

    status_var = tk.StringVar(value="Ready.")
    ttk.Label(root, textvariable=status_var, relief="sunken",
              padding=4).pack(fill="x", side="bottom")

    # -- screenshot demo mode (for Store screenshots; not part of normal use)
    # Usage: python app.py --screenshot out.png [sample] [image ...]
    # Extra args after the sample are listing image paths to add, so the
    # photo checks (E31-E34) have something to show. Needs mss
    # (pip install mss) and an X server (e.g. Xvfb on Linux).
    if "--screenshot" in sys.argv:
        _idx = sys.argv.index("--screenshot")
        _out = sys.argv[_idx + 1]
        _sample = (sys.argv[_idx + 2] if len(sys.argv) > _idx + 2
                   else "sample_good.txt")
        _demo_images = [p for p in sys.argv[_idx + 3:]
                        if os.path.isfile(p)]
        root.geometry("1280x800")

        def _demo():
            load_sample(_sample, _sample)
            if _demo_images:
                state["images"] = _demo_images
                images_var.set(
                    f"{len(_demo_images)} image file(s) added: "
                    + ", ".join(os.path.basename(p)
                                for p in _demo_images))
            do_check()
            # Scroll the results table to the last row so the newest
            # checks (E31-E34, at the end of the list) are visible in
            # the screenshot. Harmless for short (10-row) free tables.
            _kids = tree.get_children()
            if _kids:
                tree.see(_kids[-1])
            root.after(600, _grab)

        def _grab():
            root.update_idletasks()
            root.update()
            import mss
            import mss.tools
            with mss.mss() as _s:
                _img = _s.grab({"top": root.winfo_rooty(),
                                "left": root.winfo_rootx(),
                                "width": root.winfo_width(),
                                "height": root.winfo_height()})
                mss.tools.to_png(_img.rgb, _img.size, output=_out)
            print(f"Screenshot saved: {_out}")
            root.destroy()

        root.after(400, _demo)

    root.mainloop()


if __name__ == "__main__":
    main()
