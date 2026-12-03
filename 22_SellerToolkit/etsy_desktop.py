#!/usr/bin/env python3
"""Etsy Listing QA — desktop check runner (copied verbatim from
03_EtsyQADesktop/app.py, logic unchanged).

This module is the check-running half of the Etsy Listing QA Checker
desktop app: it wraps the stdlib engine (etsy_listing_qa.py, 31 checks)
and adds the 5 desktop-only checks (X01-X05: image size, tag-in-title,
risky words, link liveness, image count) for a total of 36 checks.

Free tier: the 10 core hard-rule checks (FREE_CODES). Pro: all 36.

The only network call is the optional link-liveness check (X04, Pro
only): a HEAD request per URL in the description, 5-second timeout.
Offline, links are reported as "could not check" (warning), never as
failures.

Copied into Seller Toolkit 22_SellerToolkit/ unchanged except for this
docstring; the GUI that used to live in app.py is not part of it.
"""

import os
import re
import sys
import tempfile
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import etsy_listing_qa as engine  # noqa: E402

try:
    from PIL import Image as _PILImage
except Exception:  # Pillow optional: image checks degrade gracefully
    _PILImage = None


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
ALL_CHECK_INFO = dict(ENGINE_CHECK_INFO + DESKTOP_CHECK_INFO)

# Free tier = the 10 hard-rule (error-level) checks. Everything else is Pro.
FREE_CODES = ["E01", "E02", "T01", "T02", "P01", "P02", "Q01", "Q02",
              "H01", "D01"]
FREE_COUNT = len(FREE_CODES)          # 10
TOTAL_COUNT = len(ENGINE_CHECK_INFO) + len(DESKTOP_CHECK_INFO)  # 36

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
        if m and m.group(1).lower() not in fields:
            fields[m.group(1).lower()] = m.group(2).strip()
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


# ---- main check runner ----------------------------------------------------

def run_checks(text, images=None, pro=False):
    """Run the checks on listing text. Returns a list of rows:
    {"code", "label", "status", "message"} in display order.
    Status is PASS / WARN / FAIL / INFO. Score counts PASS and INFO
    as passed; WARN and FAIL are not passed."""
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
    return rows


def score(rows):
    """(passed, total, errors, warnings) — PASS and INFO count as passed."""
    total = len(rows)
    errors = sum(1 for r in rows if r["status"] == "FAIL")
    warnings = sum(1 for r in rows if r["status"] == "WARN")
    passed = total - errors - warnings
    return passed, total, errors, warnings


