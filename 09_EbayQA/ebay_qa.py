#!/usr/bin/env python3
"""eBay Listing QA Checker — engine (v1.0).

Checks an eBay listing against the rules in force in late 2026 and
auto-fixes what can be fixed mechanically. Pure stdlib, no network,
no account. The GUI (app.py) calls these; the test suite
(test_desktop.py) exercises every check and fix against sample files.

Rule sources (verified 02/12/2026 — see BUILD_REPORT.md):
- ocdesignsonline.com/blog/2026/10/ebay-titles/ — title rules:
  max 80 characters; subtitle max 55 (paid); no question marks; no
  comparisons with other products; no unrelated brand names; no
  vehicle lists on parts (use the fitment tool); no special
  characters/filler; no all-caps words or asterisks/symbols between
  words; "for/fits/compatible with" only before the device it fits.
- easync.io/articles/optimize-ebay-listings-for-seo/ — title order
  (brand, model/product, type, key details, part/model number);
  item specifics drive filtered search; photos (up to 24 free,
  min 500 px longest side, 800-1600 px recommended, plain white/
  neutral background, no borders/text/logos/watermarks, no stock
  photos as main image for pre-owned items); description in short
  scannable lines; no contact info or off-eBay transaction attempts;
  Best Match factors (search-term match, popularity, price, listing
  quality, completeness, listing terms, seller track record).

Checks (E01-E30). A check's findings carry their own severity
(ERROR or WARNING) because E27 is ERROR for text/borders/logos/
watermarks in photos but only WARNING for a non-white background:
    E01 ERROR   Title over 80 characters
    E02 ERROR   Title empty
    E03 WARNING Title under 40 characters (wastes matching space)
    E04 ERROR   Title contains a question mark
    E05 WARNING Title is mostly ALL CAPS
    E06 ERROR   Title has decorative symbols (* ! ~ ^ |, stars,
                emojis, "L@@K"-style)
    E07 WARNING Title repeats a word more than twice
    E08 WARNING Title does not start with the brand name
    E09 ERROR   Title compares with another product
    E10 WARNING Title lists vehicle makes (belongs in fitment tool)
    E11 ERROR   Subtitle over 55 characters
    E12 WARNING Subtitle repeats more than 60% of the title's words
    E13 ERROR   No item specifics at all
    E14 WARNING Fewer than 4 item specifics filled
    E15 ERROR   A specific has an empty/placeholder value
    E16 ERROR   Brand specific missing while the Brand field is set
    E17 WARNING No product identifier (UPC/EAN/ISBN/MPN), none
                marked "Does not apply"
    E18 ERROR   Category empty
    E19 ERROR   Description empty
    E20 WARNING Description is one unbroken wall of text
                (under 3 line breaks and over 500 characters)
    E21 ERROR   Description contains a phone number, email or URL
    E22 ERROR   Description contains <script>, <iframe> or <form>
    E23 WARNING Description lists vehicle makes
    E24 ERROR   Zero photos
    E25 WARNING Fewer than 3 photos
    E26 ERROR   Photo longest side under 500 px
    E27 ERROR/WARNING Photos have text/borders/logos/watermarks
                (ERROR) or a non-white background (WARNING)
    E28 WARNING Return policy not set
    E29 WARNING Handling time not set
    E30 ERROR   Price missing or zero

Free vs Pro (enforced in app.py, not here):
    Free: 10 core checks (E01-E10) + basic fix (strip "?" and
    decorative symbols from the title, drop empty/placeholder
    specifics).
    Pro ($9.99 one-time): all 30 checks + full auto-fix + batch
    folder.
"""

import re

# ---------------------------------------------------------------------------
# QA check registry: (code, worst severity, short title)
# ---------------------------------------------------------------------------
ALL_CHECKS = [
    ("E01", "ERROR", "Title over 80 characters"),
    ("E02", "ERROR", "Title empty"),
    ("E03", "WARNING", "Title under 40 characters"),
    ("E04", "ERROR", "Title contains a question mark"),
    ("E05", "WARNING", "Title is mostly ALL CAPS"),
    ("E06", "ERROR", "Title has decorative symbols"),
    ("E07", "WARNING", "Title repeats a word more than twice"),
    ("E08", "WARNING", "Title does not start with the brand name"),
    ("E09", "ERROR", "Title compares with another product"),
    ("E10", "WARNING", "Title lists vehicle makes"),
    ("E11", "ERROR", "Subtitle over 55 characters"),
    ("E12", "WARNING", "Subtitle repeats the title's words"),
    ("E13", "ERROR", "No item specifics at all"),
    ("E14", "WARNING", "Fewer than 4 item specifics filled"),
    ("E15", "ERROR", "A specific has an empty/placeholder value"),
    ("E16", "ERROR", "Brand specific missing"),
    ("E17", "WARNING", "No product identifier"),
    ("E18", "ERROR", "Category empty"),
    ("E19", "ERROR", "Description empty"),
    ("E20", "WARNING", "Description is one unbroken wall of text"),
    ("E21", "ERROR", "Description contains phone, email or URL"),
    ("E22", "ERROR", "Description contains <script>, <iframe> or <form>"),
    ("E23", "WARNING", "Description lists vehicle makes"),
    ("E24", "ERROR", "Zero photos"),
    ("E25", "WARNING", "Fewer than 3 photos"),
    ("E26", "ERROR", "Photo longest side under 500 px"),
    ("E27", "ERROR", "Photos have text/borders or a non-white background"),
    ("E28", "WARNING", "Return policy not set"),
    ("E29", "WARNING", "Handling time not set"),
    ("E30", "ERROR", "Price missing or zero"),
]

FREE_CHECKS = [f"E{i:02d}" for i in range(1, 11)]

# ---------------------------------------------------------------------------
# Rule constants (eBay, late 2026)
# ---------------------------------------------------------------------------
TITLE_MAX = 80
TITLE_MIN = 40
SUBTITLE_MAX = 55
SPECIFICS_MIN = 4
DESCRIPTION_WALL_CHARS = 500
DESCRIPTION_WALL_BREAKS = 3
PHOTOS_MIN = 3
PHOTO_PX_MIN = 500
SUBTITLE_OVERLAP = 0.60

# Decorative symbols in a title (eBay: no special characters/filler,
# no asterisks/symbols between words). "@" is included: "L@@K"-style
# filler is flagged by E06.
DECORATIVE_CHARS = set("*!~^|@★☆")
EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\u2700-\u27BF"
    r"\u2B00-\u2BFF\uFE0F\u200D✅❌☺☹]")
COMPARISON_RES = [
    re.compile(r"\bbetter than\b", re.IGNORECASE),
    re.compile(r"\bcheaper than\b", re.IGNORECASE),
    re.compile(r"\bbeats\b", re.IGNORECASE),
    re.compile(r"\boutperforms\b", re.IGNORECASE),
    re.compile(r"\bvs\.?\b", re.IGNORECASE),
]
VEHICLE_MAKES = {
    "ford", "toyota", "honda", "chevrolet", "chevy", "bmw", "mercedes",
    "nissan", "hyundai", "kia", "jeep", "ram", "gmc", "volkswagen",
    "audi", "subaru", "mazda", "lexus",
}
# Words exempt from the title repetition count (prepositions, articles,
# conjunctions).
STOP_WORDS = {
    "a", "an", "the", "and", "or", "for", "of", "in", "on", "to",
    "with", "by", "at", "from", "as", "per", "via", "into", "over",
    "under", "is", "are",
}
# Product identifier keys (eBay item specifics). "Does not apply" is
# a legitimate value for these keys only.
IDENTIFIER_KEYS = {"upc", "ean", "isbn", "mpn"}
PLACEHOLDER_VALUES = {"", "n/a", "na", "tbd", "unknown", "-", "none",
                      "not applicable"}
URL_RE = re.compile(r"(https?://|www\.|\b[\w.-]+\.(com|net|org|io|co)\b)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(\+\d{1,3}[-. ]?)?(\(\d{2,4}\)[-. ]?|\d{2,4}[-. ])"
                      r"\d{3,4}[-. ]\d{4}\b")
# <script>/<iframe>/<form> elements, including their content — the
# content is code, not listing text, so the fixer removes the whole
# element rather than leaving e.g. "alert('x')" behind.
DANGEROUS_TAG_RE = re.compile(
    r"<(script|iframe|form)\b[^>]*>.*?</\1\s*>",
    re.IGNORECASE | re.DOTALL)


# ---------------------------------------------------------------------------
# Listing model: dict with keys title, subtitle, brand, category,
# specifics (list of (key, value) tuples), description, photos (int),
# photo_px (int), photo_bg_white (bool), photo_text (bool),
# returns_set (bool), handling_set (bool), price (str).
# ---------------------------------------------------------------------------
def blank_listing():
    return {"title": "", "subtitle": "", "brand": "", "category": "",
            "specifics": [], "description": "", "photos": 0,
            "photo_px": 0, "photo_bg_white": True, "photo_text": False,
            "returns_set": False, "handling_set": False, "price": ""}


def _truthy(value):
    return value.strip().lower() not in ("", "no", "none", "not set",
                                         "false", "0")


def parse_listing(text):
    """Parse the plain-text listing format:
        Title: ...
        Subtitle: ...
        Brand: ...
        Category: ...
        Item Specifics:
        Key: Value
        Description:
        ...
        Photos: 8
        Photo Longest Side: 1600
        Photo Background: white
        Photo Text: no
        Return Policy: 30-day returns
        Handling Time: 1 day
        Price: 89.99
    Unknown lines inside the Description section are description text.
    """
    listing = blank_listing()
    section = None
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        low = line.lower()
        # Headers that END the Item Specifics section are checked first:
        # a specific can itself be named "Brand:" (or "Title:"), so
        # those top-level headers must not win inside the section.
        if low.startswith("description:"):
            rest = line[12:].strip()
            section = "description"
            if rest:
                listing["description"] = rest
        elif low.startswith("photos:"):
            try:
                listing["photos"] = int(line[7:].strip())
            except ValueError:
                listing["photos"] = 0
            section = None
        elif low.startswith("photo longest side:"):
            raw_px = line[19:].strip().lower().rstrip("px").strip()
            try:
                listing["photo_px"] = int(raw_px)
            except ValueError:
                listing["photo_px"] = 0
            section = None
        elif low.startswith("photo background:"):
            bg = line[17:].strip().lower()
            listing["photo_bg_white"] = bg in ("white", "neutral",
                                               "white/neutral")
            section = None
        elif low.startswith("photo text:"):
            listing["photo_text"] = _truthy(line[11:].strip())
            section = None
        elif low.startswith("return policy:"):
            listing["returns_set"] = _truthy(line[14:].strip())
            section = None
        elif low.startswith("handling time:"):
            listing["handling_set"] = _truthy(line[14:].strip())
            section = None
        elif low.startswith("price:"):
            listing["price"] = line[6:].strip()
            section = None
        elif low.startswith("item specifics:"):
            section = "specifics"
        elif section == "specifics":
            if ":" in line:
                key, _, value = line.partition(":")
                listing["specifics"].append((key.strip(), value.strip()))
            elif line:
                listing["specifics"].append((line, ""))
        elif low.startswith("title:"):
            listing["title"] = line[6:].strip()
            section = None
        elif low.startswith("subtitle:"):
            listing["subtitle"] = line[9:].strip()
            section = None
        elif low.startswith("brand:"):
            listing["brand"] = line[6:].strip()
            section = None
        elif low.startswith("category:"):
            listing["category"] = line[9:].strip()
            section = None
        elif section == "description":
            listing["description"] += ("\n" if listing["description"]
                                       else "") + raw.rstrip()
        # Lines outside any section are ignored.
    listing["description"] = listing["description"].strip()
    return listing


def render_listing(listing):
    """Render a listing back to the plain-text format."""
    out = [f"Title: {listing['title']}",
           f"Subtitle: {listing['subtitle']}",
           f"Brand: {listing['brand']}",
           f"Category: {listing['category']}",
           "Item Specifics:"]
    for key, value in listing["specifics"]:
        out.append(f"{key}: {value}")
    out.append("Description:")
    out.append(listing["description"])
    out.append(f"Photos: {listing['photos']}")
    out.append(f"Photo Longest Side: {listing['photo_px']}")
    out.append("Photo Background: "
               f"{'white' if listing['photo_bg_white'] else 'other'}")
    out.append(f"Photo Text: {'yes' if listing['photo_text'] else 'no'}")
    out.append("Return Policy: "
               f"{'yes' if listing['returns_set'] else 'no'}")
    out.append("Handling Time: "
               f"{'yes' if listing['handling_set'] else 'no'}")
    out.append(f"Price: {listing['price']}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Word helpers
# ---------------------------------------------------------------------------
def words_of(text):
    """Lowercase words (letters/digits), keeping hyphenated words split."""
    return re.findall(r"[a-z0-9]+", text.lower())


def singular_key(word):
    """Normalise singular/plural: 'sneakers' and 'sneaker' share a key.
    Words ending in 'ss' (glass) and short words are left alone."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def title_word_counts(title, brand):
    """Count non-stop words in the title, excluding brand words
    (a brand word is not a duplicate of itself) and normalising
    singular/plural. Returns {key: (count, example)}."""
    brand_words = {singular_key(w) for w in words_of(brand)}
    counts = {}
    for word in words_of(title):
        key = singular_key(word)
        if key in STOP_WORDS or key in brand_words:
            continue
        if key not in counts:
            counts[key] = [0, word]
        counts[key][0] += 1
    return counts


def is_placeholder(key, value):
    """True when a specific's value is empty or a placeholder. The
    value 'Does not apply' is legitimate ONLY for product identifier
    keys (UPC/EAN/ISBN/MPN)."""
    value = value.strip().lower()
    if value in PLACEHOLDER_VALUES:
        return True
    if value == "does not apply":
        return key.strip().lower() not in IDENTIFIER_KEYS
    return False


def price_value(price):
    """Parse the price field to a float, or None when missing."""
    if price is None:
        return None
    cleaned = str(price).strip().replace("$", "").replace(",", "")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# QA checks
# ---------------------------------------------------------------------------
def check_listing(listing):
    """Run the 30 QA checks. Returns a list of dicts
    {code, severity, title, status, messages}. Each finding carries
    its own severity; a check's status is FAIL when any finding is
    ERROR, WARN when findings are WARNING-only, PASS otherwise."""
    title = listing["title"]
    subtitle = listing["subtitle"]
    brand = listing["brand"]
    category = listing["category"]
    specifics = listing["specifics"]
    description = listing["description"]
    findings = {code: [] for code, _, _ in ALL_CHECKS}

    def add(code, severity, message):
        findings[code].append((severity, message))

    # --- Title ---------------------------------------------------------
    if len(title) > TITLE_MAX:
        add("E01", "ERROR",
            f"Title is {len(title)} characters (max {TITLE_MAX}).")
    if not title.strip():
        add("E02", "ERROR", "Title is empty — eBay needs a title to "
                             "match search terms.")
    elif len(title) < TITLE_MIN:
        add("E03", "WARNING",
            f"Title is only {len(title)} characters — use most of the "
            f"{TITLE_MAX} characters with real search words.")
    if "?" in title:
        add("E04", "ERROR",
            "Title contains a question mark — eBay treats it as "
            "misleading.")
    letters = [ch for ch in title if ch.isalpha()]
    if letters:
        upper = sum(1 for ch in letters if ch.isupper())
        if upper / len(letters) > 0.8:
            add("E05", "WARNING",
                f"Title is {upper * 100 // len(letters)}% uppercase — "
                f"eBay can lower the ranking of all-caps words.")
    bad = sorted({ch for ch in title if ch in DECORATIVE_CHARS})
    if bad or EMOJI_RE.search(title):
        add("E06", "ERROR",
            f"Decorative symbol(s) in title: {' '.join(bad)}"
            f"{' or an emoji' if EMOJI_RE.search(title) else ''} — "
            f"eBay bans special characters and filler.")
    for key, (count, example) in title_word_counts(title, brand).items():
        if count > 2:
            add("E07", "WARNING",
                f"Word '{example}' appears {count} times in the title "
                f"(max 2; singular/plural count as one word).")
    if brand and not title.lower().startswith(brand.lower()):
        add("E08", "WARNING",
            "Title does not start with the brand name "
            f"('{brand}') — eBay's title order starts with the brand.")
    for pattern in COMPARISON_RES:
        if pattern.search(title):
            add("E09", "ERROR",
                "Title compares with another product "
                f"('{pattern.search(title).group(0)}') — eBay bans "
                f"comparisons.")
            break
    title_words = set(words_of(title))
    for make in sorted(title_words & VEHICLE_MAKES):
        add("E10", "WARNING",
            f"Title lists the vehicle make '{make}' — vehicle lists "
            f"belong in the fitment tool, not the title.")

    # --- Subtitle ------------------------------------------------------
    if len(subtitle) > SUBTITLE_MAX:
        add("E11", "ERROR",
            f"Subtitle is {len(subtitle)} characters (max "
            f"{SUBTITLE_MAX} — and it is a paid feature).")
    sub_words = set(words_of(subtitle))
    if sub_words:
        shared = sub_words & set(words_of(title))
        if len(shared) / len(sub_words) > SUBTITLE_OVERLAP:
            add("E12", "WARNING",
                f"Subtitle repeats {len(shared)} of its "
                f"{len(sub_words)} words from the title "
                f"({len(shared) * 100 // len(sub_words)}%) — the paid "
                f"55 characters are wasted on words already in the "
                f"title.")

    # --- Item specifics --------------------------------------------------
    if not specifics:
        add("E13", "ERROR",
            "No item specifics at all — filtered search only shows "
            "listings whose matching specific is filled.")
    filled = 0
    for key, value in specifics:
        if is_placeholder(key, value):
            add("E15", "ERROR",
                f"Specific '{key}' has an empty/placeholder value "
                f"('{value}').")
        else:
            filled += 1
    if specifics and filled < SPECIFICS_MIN:
        add("E14", "WARNING",
            f"Only {filled} item specific(s) filled — fill every "
            f"required and recommended field for the category "
            f"(at least {SPECIFICS_MIN}).")
    if brand:
        keys = {key.strip().lower() for key, _ in specifics}
        if "brand" not in keys:
            add("E16", "ERROR",
                "Brand specific is missing while the Brand field is "
                f"set to '{brand}'.")
    id_keys = [(key, value) for key, value in specifics
               if key.strip().lower() in IDENTIFIER_KEYS]
    has_identifier = any(
        not is_placeholder(key, value) for key, value in id_keys)
    marked_dna = any(value.strip().lower() == "does not apply"
                     for _, value in id_keys)
    if not has_identifier and not marked_dna:
        add("E17", "WARNING",
            "No product identifier (UPC/EAN/ISBN/MPN) and none marked "
            "'Does not apply' — add the identifier or mark it "
            "'Does not apply' when the item has none.")
    if not category.strip():
        add("E18", "ERROR",
            "Category is empty — pick the most specific category for "
            "the item.")

    # --- Description -----------------------------------------------------
    if not description.strip():
        add("E19", "ERROR", "Description is empty — buyers need the "
                             "key facts (what it is, what's included, "
                             "size, compatibility, condition).")
    elif (description.count("\n") < DESCRIPTION_WALL_BREAKS
          and len(description) > DESCRIPTION_WALL_CHARS):
        add("E20", "WARNING",
            f"Description is one unbroken wall of text "
            f"({len(description)} characters, "
            f"{description.count(chr(10))} line breaks) — split it "
            f"into short scannable lines.")
    if (PHONE_RE.search(description) or EMAIL_RE.search(description)
            or URL_RE.search(description)):
        add("E21", "ERROR",
            "Description contains a phone number, email or URL — "
            "contact info and off-eBay transactions are prohibited.")
    if DANGEROUS_TAG_RE.search(description) or re.search(
            r"<(script|iframe|form)\b", description, re.IGNORECASE):
        add("E22", "ERROR",
            "Description contains a <script>, <iframe> or <form> "
            "element — not allowed in an eBay description.")
    desc_words = set(words_of(description))
    for make in sorted(desc_words & VEHICLE_MAKES):
        add("E23", "WARNING",
            f"Description lists the vehicle make '{make}' — "
            f"compatibility typed in the description may not surface "
            f"in search; use the fitment tool.")

    # --- Photos ----------------------------------------------------------
    photos = listing["photos"]
    if photos == 0:
        add("E24", "ERROR",
            "Zero photos — a listing with no photo barely sells.")
    elif photos < PHOTOS_MIN:
        add("E25", "WARNING",
            f"Only {photos} photo(s) — eBay allows up to 24 free; "
            f"show the item from several angles.")
    if photos > 0 and listing["photo_px"] < PHOTO_PX_MIN:
        add("E26", "ERROR",
            f"Photo longest side is {listing['photo_px']} px (minimum "
            f"{PHOTO_PX_MIN} px; 800-1600 px recommended).")
    if photos > 0:
        if listing["photo_text"]:
            add("E27", "ERROR",
                "Photos have added text, borders, logos or watermarks "
                "— eBay bans them on listing photos.")
        if not listing["photo_bg_white"]:
            add("E27", "WARNING",
                "Photo background is not plain white/neutral — eBay "
                "asks for an uncluttered white or neutral background.")

    # --- Listing terms + price -------------------------------------------
    if not listing["returns_set"]:
        add("E28", "WARNING",
            "Return policy is not set — Best Match weighs listing "
            "terms, including the return policy.")
    if not listing["handling_set"]:
        add("E29", "WARNING",
            "Handling time is not set — Best Match weighs listing "
            "terms, including handling time.")
    value = price_value(listing["price"])
    if value is None or value <= 0:
        add("E30", "ERROR",
            "Price is missing or zero — a listing needs a price.")

    return _rows(findings)


def _rows(findings):
    rows = []
    for code, worst, title in ALL_CHECKS:
        hits = findings.get(code, [])
        if not hits:
            status = "PASS"
            severity = worst
        elif any(sev == "ERROR" for sev, _ in hits):
            status = "FAIL"
            severity = "ERROR"
        else:
            status = "WARN"
            severity = "WARNING"
        rows.append({"code": code, "severity": severity, "title": title,
                     "status": status,
                     "messages": [msg for _, msg in hits]})
    return rows


# ---------------------------------------------------------------------------
# Auto-fix
# ---------------------------------------------------------------------------
def fix_listing(listing, full=True):
    """Auto-fix a listing. full=True (Pro): every mechanical fix.
    full=False (Free): strip "?" and decorative symbols from the
    title, drop empty/placeholder specifics only.
    Returns (fixed_listing, applied) where applied is a list of short
    human-readable descriptions. Checks that need human judgment
    (short title, brand order, vehicle makes, subtitle overlap,
    missing specifics, identifiers, empty description/category,
    photos, return policy, handling time, price) are reported by
    check_listing, never guessed here.
    """
    fixed = {"title": listing["title"], "subtitle": listing["subtitle"],
             "brand": listing["brand"], "category": listing["category"],
             "specifics": list(listing["specifics"]),
             "description": listing["description"],
             "photos": listing["photos"], "photo_px": listing["photo_px"],
             "photo_bg_white": listing["photo_bg_white"],
             "photo_text": listing["photo_text"],
             "returns_set": listing["returns_set"],
             "handling_set": listing["handling_set"],
             "price": listing["price"]}
    applied = []

    # 1. Title: strip "?" and decorative symbols (both levels).
    new_title = "".join(ch for ch in fixed["title"]
                        if ch != "?" and ch not in DECORATIVE_CHARS)
    new_title = EMOJI_RE.sub("", new_title)
    new_title = re.sub(r"\s{2,}", " ", new_title).strip()
    if new_title != fixed["title"]:
        fixed["title"] = new_title
        applied.append("Removed '?' and decorative symbols from the "
                       "title.")

    # 2. Drop empty/placeholder specifics (both levels). "Does not
    #    apply" is kept for identifier keys (UPC/EAN/ISBN/MPN).
    before = len(fixed["specifics"])
    fixed["specifics"] = [(k, v) for k, v in fixed["specifics"]
                          if not is_placeholder(k, v)]
    if len(fixed["specifics"]) < before:
        applied.append(f"Removed {before - len(fixed['specifics'])} "
                       f"empty/placeholder item specific(s).")

    if not full:
        return fixed, applied

    # 3. Title: de-caps ALL-CAPS words, drop 3rd+ occurrences of a
    #    repeated word, remove comparison phrases, trim to 80.
    title = fixed["title"]
    words = title.split(" ")
    out_words = []
    seen_counts = {}
    brand_words = {singular_key(w) for w in words_of(fixed["brand"])}
    for word in words:
        core = re.sub(r"[^A-Za-z0-9]", "", word)
        low_core = core.lower()
        if core.isalpha() and core.isupper() and len(core) > 1:
            word = word.replace(core, core.capitalize())
            core = core.capitalize()
        key = singular_key(low_core)
        if key and key not in STOP_WORDS and key not in brand_words:
            seen_counts[key] = seen_counts.get(key, 0) + 1
            if seen_counts[key] > 2:
                continue
        out_words.append(word)
    new_title = " ".join(out_words)
    for pattern in COMPARISON_RES:
        new_title = pattern.sub("", new_title)
    new_title = re.sub(r"\s{2,}", " ", new_title).strip()
    if new_title != title:
        fixed["title"] = new_title
        applied.append("Fixed title repetition, comparison phrases and "
                       "ALL-CAPS words.")
    if len(fixed["title"]) > TITLE_MAX:
        fixed["title"] = _trim_to(fixed["title"], TITLE_MAX)
        applied.append(f"Trimmed the title to {TITLE_MAX} characters "
                       f"at a word boundary.")

    # 4. Subtitle: trim to 55 at a word boundary.
    if len(fixed["subtitle"]) > SUBTITLE_MAX:
        fixed["subtitle"] = _trim_to(fixed["subtitle"], SUBTITLE_MAX)
        applied.append(f"Trimmed the subtitle to {SUBTITLE_MAX} "
                       f"characters at a word boundary.")

    # 5. Add the Brand specific from the Brand field when missing.
    if fixed["brand"]:
        keys = {key.strip().lower()
                for key, _ in fixed["specifics"]}
        if "brand" not in keys:
            fixed["specifics"].insert(0, ("Brand", fixed["brand"]))
            applied.append("Added the Brand item specific from the "
                           "Brand field.")

    # 6. Description: strip <script>/<iframe>/<form> elements
    #    (content included), strip phone/email/URL, then split long
    #    text into one sentence per line.
    desc = fixed["description"]
    desc = DANGEROUS_TAG_RE.sub("", desc)
    desc = re.sub(r"<(script|iframe|form)\b[^>]*>", "", desc,
                  flags=re.IGNORECASE)
    desc = URL_RE.sub("", desc)
    desc = EMAIL_RE.sub("", desc)
    desc = PHONE_RE.sub("", desc)
    desc = re.sub(r"\s{2,}", " ", desc).strip()
    if desc != fixed["description"]:
        fixed["description"] = desc
        applied.append("Stripped dangerous tags, links and contact "
                       "details from the description.")
    if (fixed["description"].count("\n") < DESCRIPTION_WALL_BREAKS
            and len(fixed["description"]) > DESCRIPTION_WALL_CHARS):
        fixed["description"] = re.sub(
            r"(?<=[.!?])\s+", "\n", fixed["description"])
        applied.append("Split the description into one sentence per "
                       "line.")

    return fixed, applied


def _trim_to(text, limit):
    """Trim text to `limit` characters at the last space before the
    limit (or hard-cut if there is no space)."""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut if cut else text[:limit]
