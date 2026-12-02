#!/usr/bin/env python3
"""Amazon Listing QA Checker — engine (v1.0).

Checks an Amazon product listing against the rules in force in late
2026 and auto-fixes what can be fixed mechanically. Pure stdlib, no
network, no account. The GUI (app.py) calls these; the test suite
(test_desktop.py) exercises every check and fix against sample files.

Rule sources (verified 02/12/2026 — see BUILD_REPORT.md):
- Amazon's July 27, 2026 title update: non-media titles max 75
  characters; overall cap 200; new Item Highlights field max 125,
  title + highlights combined max 200.
- Amazon's January 2025 title policy: banned characters
  ! $ ? _ { } ^ ¬ ¦ (unless part of the brand name); no word more
  than twice in the title (prepositions, articles and conjunctions
  excepted; singular/plural count as the same word).
- Amazon's August 15, 2024 bullet rules: at least 3 bullets, each
  >10 and <255 characters; banned special characters, emojis, ASINs,
  placeholders, prohibited claims, guarantee language, company info.
- Backend search terms: under 250 UTF-8 bytes — over the limit the
  whole field is silently ignored by Amazon search.
- Description: 2,000 characters max (HTML tags count); no phone,
  email, URL, price or review language; HTML/JS banned except <br>.

Checks (A01-A30):
    A01 ERROR   Title over 75 characters (non-media)
    A02 ERROR   Title over 200 characters
    A03 ERROR   Title contains banned characters
    A04 ERROR   Title repeats a word more than twice
    A05 WARNING Title is mostly ALL CAPS
    A06 WARNING Title contains promotional or subjective terms
    A07 WARNING Title does not start with the brand name
    A08 WARNING Title uses spelled-out numbers instead of numerals
    A09 WARNING Title + Item Highlights combined over 200 characters
    A10 WARNING Item Highlights over 125 characters
    A11 ERROR   Fewer than 3 bullet points
    A12 ERROR   A bullet under 10 or over 255 characters
    A13 ERROR   Bullet contains banned characters or emoji
    A14 ERROR   Bullet contains prohibited claims
    A15 ERROR   Bullet contains guarantee/refund language
    A16 ERROR   Bullet contains an ASIN or placeholder text
    A17 ERROR   Bullet contains a URL, email or contact details
    A18 WARNING Bullets repeat each other
    A19 WARNING Bullet does not start with a capital letter
    A20 WARNING Bullet ends with a period
    A21 ERROR   Description over 2,000 characters
    A22 ERROR   Description contains a phone number, email, URL or price offer
    A23 ERROR   Description contains HTML or JavaScript (other than <br>)
    A24 WARNING Description is empty
    A25 ERROR   Backend search terms over 250 bytes
    A26 WARNING Search terms repeat words from the title or brand
    A27 WARNING Search terms contain stop words or commas
    A28 WARNING Search terms repeat a word within the field
    A29 WARNING Brand field over 50 characters
    A30 WARNING Brand field is empty

Free vs Pro (enforced in app.py, not here):
    Free: 10 core checks (A01-A10) + basic fix (remove banned
    characters from title and bullets, drop empty bullets).
    Pro ($9.99 one-time): all 30 checks + full auto-fix.
"""

import re

# ---------------------------------------------------------------------------
# QA check registry: (code, worst severity, short title)
# ---------------------------------------------------------------------------
ALL_CHECKS = [
    ("A01", "ERROR", "Title over 75 characters (non-media)"),
    ("A02", "ERROR", "Title over 200 characters"),
    ("A03", "ERROR", "Title contains banned characters"),
    ("A04", "ERROR", "Title repeats a word more than twice"),
    ("A05", "WARNING", "Title is mostly ALL CAPS"),
    ("A06", "WARNING", "Title contains promotional or subjective terms"),
    ("A07", "WARNING", "Title does not start with the brand name"),
    ("A08", "WARNING", "Title uses spelled-out numbers"),
    ("A09", "WARNING", "Title + Item Highlights over 200 characters"),
    ("A10", "WARNING", "Item Highlights over 125 characters"),
    ("A11", "ERROR", "Fewer than 3 bullet points"),
    ("A12", "ERROR", "A bullet under 10 or over 255 characters"),
    ("A13", "ERROR", "Bullet contains banned characters or emoji"),
    ("A14", "ERROR", "Bullet contains prohibited claims"),
    ("A15", "ERROR", "Bullet contains guarantee/refund language"),
    ("A16", "ERROR", "Bullet contains an ASIN or placeholder text"),
    ("A17", "ERROR", "Bullet contains a URL, email or contact details"),
    ("A18", "WARNING", "Bullets repeat each other"),
    ("A19", "WARNING", "Bullet does not start with a capital letter"),
    ("A20", "WARNING", "Bullet ends with a period"),
    ("A21", "ERROR", "Description over 2,000 characters"),
    ("A22", "ERROR", "Description contains phone, email, URL or price offer"),
    ("A23", "ERROR", "Description contains HTML or JavaScript"),
    ("A24", "WARNING", "Description is empty"),
    ("A25", "ERROR", "Backend search terms over 250 bytes"),
    ("A26", "WARNING", "Search terms repeat words from title or brand"),
    ("A27", "WARNING", "Search terms contain stop words or commas"),
    ("A28", "WARNING", "Search terms repeat a word within the field"),
    ("A29", "WARNING", "Brand field over 50 characters"),
    ("A30", "WARNING", "Brand field is empty"),
]

FREE_CHECKS = [f"A{i:02d}" for i in range(1, 11)]

# ---------------------------------------------------------------------------
# Rule constants (Amazon, late 2026)
# ---------------------------------------------------------------------------
TITLE_MAX = 75            # non-media titles, since 27/07/2026
TITLE_HARD_MAX = 200      # overall cap
HIGHLIGHTS_MAX = 125
TITLE_PLUS_HIGHLIGHTS_MAX = 200
BULLET_MIN = 10
BULLET_MAX = 255
BULLET_MIN_COUNT = 3
DESCRIPTION_MAX = 2000
SEARCH_TERMS_MAX_BYTES = 250
BRAND_MAX = 50

BANNED_TITLE_CHARS = set("!$?_{}^¬¦")
# Moderator-added / context-only characters, flagged as a warning-level
# subset inside A03's message only when they appear decoratively.
BANNED_BULLET_CHARS = set("™®€…†‡¢£¥©±~")
EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\u2700-\u27BF"
    r"\u2B00-\u2BFF\uFE0F\u200D✅❌☺☹]")
PROMO_TERMS = [
    "free shipping", "100% quality guarantee", "best seller",
    "best-seller", "hot item", "christmas", "valentine's day",
    "valentines day", "number 1", "#1 best", "top rated",
]
NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4",
                "five": "5", "six": "6", "seven": "7", "eight": "8",
                "nine": "9"}
# Words exempt from the title repetition count (prepositions, articles,
# conjunctions).
STOP_WORDS = {
    "a", "an", "the", "and", "or", "for", "of", "in", "on", "to",
    "with", "by", "at", "from", "as", "per", "via", "into", "over",
    "under", "is", "are",
}
SEARCH_STOP_WORDS = {"a", "an", "the", "for", "and", "or", "of", "to",
                     "in", "on", "with"}
PROHIBITED_CLAIMS = [
    "eco-friendly", "eco friendly", "environmentally friendly",
    "ecologically friendly", "anti-microbial", "antimicrobial",
    "anti-bacterial", "antibacterial", "made from bamboo",
    "contains bamboo", "made from soy", "contains soy",
]
GUARANTEE_PHRASES = [
    "full refund", "money back", "money-back", "unconditional guarantee",
    "if not satisfied", "send it back", "no limit guarantee",
    "satisfaction guaranteed", "100% refund",
]
PLACEHOLDERS = ["n/a", "not applicable", "tbd", "copy pending",
                "to be decided"]
ASIN_RE = re.compile(r"\bB0[A-Z0-9]{8}\b")
URL_RE = re.compile(r"(https?://|www\.|\b[\w.-]+\.(com|net|org|io|co)\b)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(\+\d{1,3}[-. ]?)?(\(\d{2,4}\)[-. ]?|\d{2,4}[-. ])"
                      r"\d{3,4}[-. ]\d{4}\b")
PRICE_OFFER_RE = re.compile(
    r"(\$\s?\d|£\s?\d|€\s?\d|\d+\s?(usd|eur|gbp)\b|free delivery|"
    r"free shipping|in stock|out of stock)", re.IGNORECASE)
HTML_RE = re.compile(
    r"<(?!br\s*/?>)[a-zA-Z][^>]*>|</[a-zA-Z][^>]*>|<script",
    re.IGNORECASE)
# Strip pattern used by the fixer: every remaining tag (closing tags
# included — the check regex above must catch them too).


# ---------------------------------------------------------------------------
# Listing model: dict with keys title, brand, highlights, bullets (list),
# description, search_terms, media (bool).
# ---------------------------------------------------------------------------
def blank_listing():
    return {"title": "", "brand": "", "highlights": "", "bullets": [],
            "description": "", "search_terms": "", "media": False}


def parse_listing(text):
    """Parse the plain-text listing format:
        Title: ...
        Brand: ...
        Item Highlights: ...
        Bullets:
        - ...
        Description:
        ...
        Search Terms: ...
        Media: yes|no
    Unknown lines inside the Description section are description text.
    """
    listing = blank_listing()
    section = None
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        low = line.lower()
        if low.startswith("title:"):
            listing["title"] = line[6:].strip()
            section = None
        elif low.startswith("brand:"):
            listing["brand"] = line[6:].strip()
            section = None
        elif low.startswith("item highlights:"):
            listing["highlights"] = line[16:].strip()
            section = None
        elif low.startswith("bullets:"):
            section = "bullets"
        elif low.startswith("description:"):
            rest = line[12:].strip()
            section = "description"
            if rest:
                listing["description"] = rest
        elif low.startswith("search terms:"):
            listing["search_terms"] = line[13:].strip()
            section = None
        elif low.startswith("media:"):
            listing["media"] = line[6:].strip().lower() in (
                "yes", "true", "1", "media")
            section = None
        elif section == "bullets":
            if line.startswith("- "):
                listing["bullets"].append(line[2:].strip())
            elif line.startswith("• "):
                listing["bullets"].append(line[2:].strip())
            elif line:
                listing["bullets"].append(line)
        elif section == "description":
            listing["description"] += ("\n" if listing["description"]
                                       else "") + raw.rstrip()
        # Lines outside any section are ignored.
    listing["description"] = listing["description"].strip()
    return listing


def render_listing(listing):
    """Render a listing back to the plain-text format."""
    out = [f"Title: {listing['title']}",
           f"Brand: {listing['brand']}",
           f"Item Highlights: {listing['highlights']}",
           "Bullets:"]
    for bullet in listing["bullets"]:
        out.append(f"- {bullet}")
    out.append("Description:")
    out.append(listing["description"])
    out.append(f"Search Terms: {listing['search_terms']}")
    out.append(f"Media: {'yes' if listing['media'] else 'no'}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Word helpers
# ---------------------------------------------------------------------------
def words_of(text):
    """Lowercase words (letters/digits), keeping hyphenated words split."""
    return re.findall(r"[a-z0-9]+", text.lower())


def singular_key(word):
    """Normalise singular/plural: 'bottles' and 'bottle' share a key.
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


# ---------------------------------------------------------------------------
# QA checks
# ---------------------------------------------------------------------------
def check_listing(listing):
    """Run the 30 QA checks. Returns a list of dicts
    {code, severity, title, status, messages}."""
    title = listing["title"]
    brand = listing["brand"]
    highlights = listing["highlights"]
    bullets = listing["bullets"]
    description = listing["description"]
    terms = listing["search_terms"]
    media = listing["media"]
    findings = {code: [] for code, _, _ in ALL_CHECKS}

    # --- Title ---------------------------------------------------------
    if not media and len(title) > TITLE_MAX:
        findings["A01"].append(
            f"Title is {len(title)} characters (max {TITLE_MAX} for "
            f"non-media categories since 27/07/2026).")
    if len(title) > TITLE_HARD_MAX:
        findings["A02"].append(
            f"Title is {len(title)} characters (hard cap "
            f"{TITLE_HARD_MAX}).")
    # Banned chars, except when they are part of the brand name.
    check_title = title
    if brand:
        check_title = title.replace(brand, "").replace(
            brand.lower(), "").replace(brand.title(), "")
    bad = sorted({ch for ch in check_title if ch in BANNED_TITLE_CHARS})
    if bad:
        findings["A03"].append(
            f"Banned character(s) in title: {' '.join(bad)} "
            f"(unless part of the brand name).")
    for key, (count, example) in title_word_counts(title, brand).items():
        if count > 2:
            findings["A04"].append(
                f"Word '{example}' appears {count} times in the title "
                f"(max 2; singular/plural count as one word).")
    letters = [ch for ch in title if ch.isalpha()]
    if letters:
        upper = sum(1 for ch in letters if ch.isupper())
        if upper / len(letters) > 0.8:
            findings["A05"].append(
                f"Title is {upper * 100 // len(letters)}% uppercase — "
                f"Amazon flags ALL CAPS titles.")
    low_title = title.lower()
    for term in PROMO_TERMS:
        if term in low_title:
            findings["A06"].append(
                f"Promotional/subjective term in title: '{term}'.")
    if brand and not low_title.startswith(brand.lower()):
        findings["A07"].append(
            "Title does not start with the brand name "
            f"('{brand}').")
    for word in words_of(title):
        if word in NUMBER_WORDS:
            findings["A08"].append(
                f"Title spells out '{word}' — Amazon asks for the "
                f"numeral '{NUMBER_WORDS[word]}'.")
            break
    if len(title) + len(highlights) > TITLE_PLUS_HIGHLIGHTS_MAX:
        findings["A09"].append(
            f"Title + Item Highlights is "
            f"{len(title) + len(highlights)} characters (max "
            f"{TITLE_PLUS_HIGHLIGHTS_MAX} combined).")
    if len(highlights) > HIGHLIGHTS_MAX:
        findings["A10"].append(
            f"Item Highlights is {len(highlights)} characters (max "
            f"{HIGHLIGHTS_MAX}).")

    # --- Bullets -------------------------------------------------------
    non_empty = [b for b in bullets if b.strip()]
    if len(non_empty) < BULLET_MIN_COUNT:
        findings["A11"].append(
            f"Only {len(non_empty)} bullet point(s) — Amazon requires "
            f"at least {BULLET_MIN_COUNT}.")
    for i, bullet in enumerate(bullets, 1):
        if not bullet.strip():
            continue
        n = len(bullet)
        if n < BULLET_MIN or n > BULLET_MAX:
            findings["A12"].append(
                f"Bullet {i} is {n} characters (must be more than "
                f"{BULLET_MIN} and fewer than {BULLET_MAX}).")
        bad_b = sorted({ch for ch in bullet
                        if ch in BANNED_BULLET_CHARS})
        if bad_b or EMOJI_RE.search(bullet):
            findings["A13"].append(
                f"Bullet {i} contains banned characters "
                f"({' '.join(bad_b)}) or an emoji.")
        low_b = bullet.lower()
        for claim in PROHIBITED_CLAIMS:
            if claim in low_b:
                findings["A14"].append(
                    f"Bullet {i} contains the prohibited claim "
                    f"'{claim}'.")
        for phrase in GUARANTEE_PHRASES:
            if phrase in low_b:
                findings["A15"].append(
                    f"Bullet {i} contains guarantee language: "
                    f"'{phrase}'.")
        if ASIN_RE.search(bullet) or any(p in low_b
                                         for p in PLACEHOLDERS):
            findings["A16"].append(
                f"Bullet {i} contains an ASIN or placeholder text.")
        if URL_RE.search(bullet) or EMAIL_RE.search(bullet):
            findings["A17"].append(
                f"Bullet {i} contains a URL, email or contact details.")
    seen = {}
    for i, bullet in enumerate(non_empty, 1):
        key = " ".join(words_of(bullet))
        if key in seen:
            findings["A18"].append(
                f"Bullet {i} repeats bullet {seen[key]}.")
        else:
            seen[key] = i
    for i, bullet in enumerate(bullets, 1):
        if not bullet.strip():
            continue
        if not bullet[0].isupper():
            findings["A19"].append(
                f"Bullet {i} does not start with a capital letter.")
        if bullet.rstrip().endswith("."):
            findings["A20"].append(
                f"Bullet {i} ends with a period — Amazon asks for "
                f"fragments without end punctuation.")

    # --- Description ---------------------------------------------------
    if len(description) > DESCRIPTION_MAX:
        findings["A21"].append(
            f"Description is {len(description)} characters (max "
            f"{DESCRIPTION_MAX}, HTML tags included).")
    if (PHONE_RE.search(description) or EMAIL_RE.search(description)
            or URL_RE.search(description)
            or PRICE_OFFER_RE.search(description)):
        findings["A22"].append(
            "Description contains a phone number, email, URL or "
            "price/delivery offer.")
    if HTML_RE.search(description):
        findings["A23"].append(
            "Description contains HTML or JavaScript — only <br> "
            "line breaks are allowed.")
    if not description.strip():
        findings["A24"].append("Description is empty — indexed space "
                                "left unused.")

    # --- Backend search terms ------------------------------------------
    term_bytes = len(terms.encode("utf-8"))
    if term_bytes >= SEARCH_TERMS_MAX_BYTES:
        findings["A25"].append(
            f"Search terms are {term_bytes} UTF-8 bytes (limit under "
            f"{SEARCH_TERMS_MAX_BYTES} — over the limit Amazon ignores "
            f"the whole field silently).")
    title_words = {singular_key(w) for w in words_of(title)}
    brand_words = {singular_key(w) for w in words_of(brand)}
    term_words = words_of(terms)
    for word in sorted(set(term_words)):
        key = singular_key(word)
        if key in title_words or key in brand_words:
            findings["A26"].append(
                f"Search term '{word}' already appears in the title "
                f"or brand — wasted bytes.")
    if any(w in SEARCH_STOP_WORDS for w in term_words) or "," in terms:
        findings["A27"].append(
            "Search terms contain stop words (a, the, for...) or "
            "commas — Amazon asks for space-separated terms only.")
    counts = {}
    for word in term_words:
        key = singular_key(word)
        counts[key] = counts.get(key, 0) + 1
    for key, count in counts.items():
        if count > 1:
            findings["A28"].append(
                f"Search term '{key}' is repeated {count} times in "
                f"the field.")

    # --- Brand ---------------------------------------------------------
    if len(brand) > BRAND_MAX:
        findings["A29"].append(
            f"Brand field is {len(brand)} characters (flat-file cap "
            f"around {BRAND_MAX}).")
    if not brand.strip():
        findings["A30"].append("Brand field is empty — brand must "
                                "match your Brand Registry record.")

    return _rows(findings)


def _rows(findings):
    rows = []
    for code, worst, title in ALL_CHECKS:
        hits = findings.get(code, [])
        if not hits:
            status = "PASS"
        elif worst == "ERROR":
            status = "FAIL"
        else:
            status = "WARN"
        rows.append({"code": code, "severity": worst, "title": title,
                     "status": status, "messages": hits})
    return rows


# ---------------------------------------------------------------------------
# Auto-fix
# ---------------------------------------------------------------------------
def fix_listing(listing, full=True):
    """Auto-fix a listing. full=True (Pro): every mechanical fix.
    full=False (Free): remove banned characters from the title and
    bullets, drop empty bullets only.
    Returns (fixed_listing, applied) where applied is a list of short
    human-readable descriptions. Checks that need human judgment
    (promotional terms, brand wording, missing bullets, empty
    description, brand field) are reported by check_listing, never
    guessed here.
    """
    fixed = {"title": listing["title"], "brand": listing["brand"],
             "highlights": listing["highlights"],
             "bullets": list(listing["bullets"]),
             "description": listing["description"],
             "search_terms": listing["search_terms"],
             "media": listing["media"]}
    applied = []

    # 1. Banned characters out of the title (both levels).
    new_title = "".join(ch for ch in fixed["title"]
                        if ch not in BANNED_TITLE_CHARS)
    if new_title != fixed["title"]:
        fixed["title"] = new_title
        applied.append("Removed banned characters from the title.")

    # 2. Drop empty bullets (both levels).
    before = len(fixed["bullets"])
    fixed["bullets"] = [b for b in fixed["bullets"] if b.strip()]
    if len(fixed["bullets"]) < before:
        applied.append(f"Removed {before - len(fixed['bullets'])} "
                       f"empty bullet(s).")

    if not full:
        return fixed, applied

    # 3. Title: de-caps ALL-CAPS words, replace spelled-out numbers,
    #    drop 3rd+ occurrences of a repeated word, trim to the limit.
    title = fixed["title"]
    words = title.split(" ")
    out_words = []
    seen_counts = {}
    brand_words = {singular_key(w) for w in words_of(fixed["brand"])}
    for word in words:
        core = re.sub(r"[^A-Za-z0-9]", "", word)
        low_core = core.lower()
        if low_core in NUMBER_WORDS:
            word = word.replace(core, NUMBER_WORDS[low_core])
            core = NUMBER_WORDS[low_core]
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
    if new_title != title:
        fixed["title"] = new_title
        applied.append("Fixed title repetition, number words and "
                       "ALL-CAPS words.")
    limit = TITLE_HARD_MAX if fixed["media"] else TITLE_MAX
    if len(fixed["title"]) > limit:
        fixed["title"] = _trim_to(fixed["title"], limit)
        applied.append(f"Trimmed the title to {limit} characters "
                       f"at a word boundary.")
    if len(fixed["title"]) + len(fixed["highlights"]) > \
            TITLE_PLUS_HIGHLIGHTS_MAX:
        fixed["highlights"] = _trim_to(
            fixed["highlights"],
            TITLE_PLUS_HIGHLIGHTS_MAX - len(fixed["title"]))
        applied.append("Trimmed Item Highlights so title + highlights "
                       "fits 200 characters.")
    if len(fixed["highlights"]) > HIGHLIGHTS_MAX:
        fixed["highlights"] = _trim_to(fixed["highlights"],
                                       HIGHLIGHTS_MAX)
        applied.append("Trimmed Item Highlights to 125 characters.")

    # 4. Bullets: strip banned chars/emoji, remove prohibited claims
    #    and guarantee phrases, strip URLs/emails, capitalise the
    #    first letter, drop the trailing period, trim over-long
    #    bullets, drop duplicates.
    new_bullets = []
    changed = 0
    for bullet in fixed["bullets"]:
        original = bullet
        bullet = "".join(ch for ch in bullet
                         if ch not in BANNED_BULLET_CHARS)
        bullet = EMOJI_RE.sub("", bullet)
        low = bullet.lower()
        for claim in PROHIBITED_CLAIMS:
            if claim in low:
                bullet = re.sub(re.escape(claim), "", bullet,
                                flags=re.IGNORECASE)
                low = bullet.lower()
        for phrase in GUARANTEE_PHRASES:
            if phrase in low:
                bullet = re.sub(re.escape(phrase), "", bullet,
                                flags=re.IGNORECASE)
                low = bullet.lower()
        bullet = URL_RE.sub("", bullet)
        bullet = EMAIL_RE.sub("", bullet)
        bullet = re.sub(r"\s{2,}", " ", bullet).strip()
        if bullet.strip().lower() in PLACEHOLDERS:
            # A bullet that is only a placeholder ("N/A", "TBD") is
            # dropped entirely — Amazon removes it anyway.
            changed += 1
            continue
        if len(bullet) > BULLET_MAX:
            bullet = _trim_to(bullet, BULLET_MAX)
        if bullet and not bullet[0].isupper():
            bullet = bullet[0].upper() + bullet[1:]
        if bullet.endswith("."):
            bullet = bullet.rstrip(".").rstrip()
        if bullet != original:
            changed += 1
        if bullet:
            new_bullets.append(bullet)
    seen = set()
    deduped = []
    dropped = 0
    for bullet in new_bullets:
        key = " ".join(words_of(bullet))
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        deduped.append(bullet)
    fixed["bullets"] = deduped
    if changed:
        applied.append(f"Cleaned {changed} bullet(s) (banned "
                       f"characters, claims, links, capitalisation).")
    if dropped:
        applied.append(f"Removed {dropped} duplicate bullet(s).")

    # 5. Description: strip HTML (keep <br> as a line break), strip
    #    phone/email/URL/price offers, trim to 2,000 characters.
    desc = fixed["description"]
    desc = re.sub(r"<br\s*/?>", "\n", desc, flags=re.IGNORECASE)
    desc = re.sub(r"</?[a-zA-Z][^>]*>", "", desc)
    desc = URL_RE.sub("", desc)
    desc = EMAIL_RE.sub("", desc)
    desc = PHONE_RE.sub("", desc)
    desc = re.sub(r"\s{2,}", " ", desc).strip()
    if desc != fixed["description"]:
        fixed["description"] = desc
        applied.append("Stripped HTML, links and contact details from "
                       "the description.")
    if len(fixed["description"]) > DESCRIPTION_MAX:
        fixed["description"] = _trim_to(fixed["description"],
                                        DESCRIPTION_MAX)
        applied.append("Trimmed the description to 2,000 characters.")

    # 6. Search terms: drop stop words and commas, drop words already
    #    in the title or brand, drop repeats, trim to under 250 bytes.
    terms = fixed["search_terms"].replace(",", " ")
    keep = []
    seen_t = set()
    title_words = {singular_key(w) for w in words_of(fixed["title"])}
    brand_words = {singular_key(w) for w in words_of(fixed["brand"])}
    for word in terms.split():
        key = singular_key(word.lower())
        if key in SEARCH_STOP_WORDS or key in title_words \
                or key in brand_words or key in seen_t:
            continue
        seen_t.add(key)
        keep.append(word.lower())
    new_terms = " ".join(keep)
    while len(new_terms.encode("utf-8")) >= SEARCH_TERMS_MAX_BYTES \
            and keep:
        keep.pop()
        new_terms = " ".join(keep)
    if new_terms != fixed["search_terms"]:
        fixed["search_terms"] = new_terms
        applied.append("Cleaned backend search terms (stop words, "
                       "repeats, title/brand words, byte limit).")

    # 7. Brand: trim to 50 characters.
    if len(fixed["brand"]) > BRAND_MAX:
        fixed["brand"] = fixed["brand"][:BRAND_MAX]
        applied.append("Trimmed the brand field to 50 characters.")

    return fixed, applied


def _trim_to(text, limit):
    """Trim text to `limit` characters at the last space before the
    limit (or hard-cut if there is no space)."""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut if cut else text[:limit]
