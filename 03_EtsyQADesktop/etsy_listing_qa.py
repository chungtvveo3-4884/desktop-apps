#!/usr/bin/env python3
"""Etsy Listing QA Checker — sample v1.1.0 (offline, stdlib only).

Checks a plain-text Etsy listing file against the rules Etsy actually
enforces or documents: title length (max 140 characters), the 13-tag
limit with 20 characters per tag, price/quantity sanity, and description
hygiene (placeholders, external links, missing shipping info).

v1.1.0: the listing format also accepts an optional
"Real photo: <filename>" line naming the unedited photo of the actual
item. The CLI engine only recognises the line (it does not read image
files); the Desktop Edition uses it for its photo checks (E31-E34).

Usage:
    python3 etsy_listing_qa.py listing.txt [--report report.txt]

Input format (plain text):
    Title: <listing title>
    Tags: tag one, tag two, tag three
    Price: 24.99 USD
    Quantity: 10
    Category: Home & Living > Candles
    Materials: soy wax, cotton wick
    Photos: 8
    Real photo: IMG_1234.jpg
    Description:
    <free text, as many lines as you like>

Field lines may appear in any order except Description:, which starts
the free-text body. Photos: is optional (photo count from the listing).

Exit code: 0 = no errors (warnings allowed), 1 = at least one error.
Limitations (v1, stated honestly): runs fully offline — it does NOT
look up Etsy's live category tree, does NOT check keyword search
volume or competition, and does NOT verify trademark ownership. It
checks the text you paste, nothing more. English-focused wording; the
checks themselves work on any language text.
"""

import argparse
import re
import sys
from collections import Counter

TITLE_MAX = 140          # Etsy hard limit for listing titles
TITLE_MIN_PRACTICAL = 20  # below this, titles rarely rank well (advice)
TAG_MAX_COUNT = 13       # Etsy hard limit
TAG_MAX_CHARS = 20       # Etsy hard limit per tag
DESC_MIN_WORDS = 50      # practical floor (advice, not an Etsy rule)
PHOTOS_PRACTICAL = 5     # Etsy allows 10; below 5 listings convert poorly

FIELDS = ("title", "tags", "price", "quantity", "category",
          "materials", "photos", "realphoto")
FIELD_RE = re.compile(r"^(Title|Tags|Price|Quantity|Category|Materials"
                      r"|Photos|Real\s*photo)\s*:\s*(.*)$", re.IGNORECASE)
DESC_RE = re.compile(r"^Description\s*:\s*(.*)$", re.IGNORECASE)
URL_RE = re.compile(r"https?://[^\s\)\]\}<>\"'']+|www\.[^\s\)\]\}<>\"'']+")
PLACEHOLDER_RE = re.compile(
    r"lorem ipsum|\[(insert[^\]]*|link|todo|tbd)\]|\bTBD\b|\bTODO\b",
    re.IGNORECASE)
PRICE_RE = re.compile(
    r"^\$?\s*(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d+))?\s*([A-Z]{3})?$")
INT_RE = re.compile(r"^\d+$")
WORD_RE = re.compile(r"[A-Za-z0-9']+")
STOPWORDS = {"the", "a", "an", "and", "or", "of", "for", "with", "in",
             "on", "to", "by", "is", "are", "it", "this", "that"}


def check(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    findings = []  # (severity, code, line_no, message)

    def add(sev, code, line_no, msg):
        findings.append((sev, code, line_no, msg))

    fields = {}       # name -> (line_no, value)
    desc_lines = []   # (line_no, text)
    in_desc = False
    for i, line in enumerate(lines, start=1):
        if DESC_RE.match(line):
            in_desc = True
            rest = DESC_RE.match(line).group(1).strip()
            if rest:
                desc_lines.append((i, rest))
            continue
        if in_desc:
            desc_lines.append((i, line))
            continue
        m = FIELD_RE.match(line)
        if m:
            # "Real photo" normalises to "realphoto" (spaces removed).
            name = m.group(1).lower().replace(" ", "")
            if name in fields:
                add("WARNING", "F01", i,
                    f"Duplicate '{m.group(1)}:' line — only the first "
                    f"one (line {fields[name][0]}) is used.")
            else:
                fields[name] = (i, m.group(2).strip())
        elif line.strip():
            add("INFO", "F02", i,
                "Unrecognised line before Description: — ignored. "
                "Use Title:/Tags:/Price:/Quantity:/Category:/"
                "Materials:/Photos:/Real photo: lines.")

    # ---- Title checks ----
    if "title" not in fields:
        add("ERROR", "E01", 0,
            "No 'Title:' line — every listing needs a title.")
    else:
        tline, title = fields["title"]
        if not title:
            add("ERROR", "E01", tline, "Title is empty.")
        else:
            if len(title) > TITLE_MAX:
                add("ERROR", "E02", tline,
                    f"Title is {len(title)} characters — Etsy caps "
                    f"titles at {TITLE_MAX}; extra text is cut off.")
            elif len(title) < TITLE_MIN_PRACTICAL:
                add("WARNING", "E03", tline,
                    f"Title is only {len(title)} characters — very "
                    "short titles give search and buyers too little "
                    "to work with.")
            words = [w.lower() for w in WORD_RE.findall(title)
                     if w.lower() not in STOPWORDS]
            repeated = {w: c for w, c in Counter(words).items() if c > 1}
            if repeated:
                add("WARNING", "E04", tline,
                    "Word(s) repeated in the title ("
                    + ", ".join(sorted(repeated))
                    + ") — Etsy advises against repeating words; it "
                    "wastes characters that could carry new keywords.")
            letters = [c for c in title if c.isalpha()]
            if len(letters) >= 8 and all(c.isupper() for c in letters):
                add("WARNING", "E05", tline,
                    "Title is in ALL CAPS — hard to read in search "
                    "results and looks like a shop closing down.")
            if "!" in title or title.count("|") > 2:
                add("WARNING", "E06", tline,
                    "Title leans on symbols (exclamation marks or "
                    "many '|') — they eat the 140 characters that "
                    "keywords could use, and read as spammy.")

    # ---- Tag checks ----
    if "tags" not in fields:
        add("WARNING", "T05", 0,
            "No 'Tags:' line — listings without tags lose most of "
            "their search exposure (Etsy allows up to 13).")
    else:
        tagline, tagvalue = fields["tags"]
        raw = tagvalue.split(",")
        tags = [t.strip() for t in raw]
        if any(t == "" for t in tags):
            add("WARNING", "T04", tagline,
                "Empty tag found (check for a trailing or double "
                "comma) — Etsy ignores empty slots.")
        tags = [t for t in tags if t]
        if len(tags) > TAG_MAX_COUNT:
            add("ERROR", "T01", tagline,
                f"{len(tags)} tags — Etsy allows at most "
                f"{TAG_MAX_COUNT}; the extras are dropped.")
        for t in tags:
            if len(t) > TAG_MAX_CHARS:
                add("ERROR", "T02", tagline,
                    f"Tag '{t}' is {len(t)} characters — Etsy caps "
                    f"each tag at {TAG_MAX_CHARS}, so it will not "
                    "save as written.")
        seen = {}
        for t in tags:
            key = t.lower()
            if key in seen:
                add("WARNING", "T03", tagline,
                    f"Duplicate tag '{t}' — duplicates waste a tag "
                    "slot that could carry a different search phrase.")
            else:
                seen[key] = t
        if len(tags) < TAG_MAX_COUNT:
            add("WARNING", "T06", tagline,
                f"Only {len(tags)} of {TAG_MAX_COUNT} tag slots used "
                "— each unused slot is a search phrase you are not "
                "showing up for.")

    # ---- Price checks ----
    if "price" not in fields:
        add("ERROR", "P01", 0,
            "No 'Price:' line — a listing cannot go live without one.")
    else:
        pline, price = fields["price"]
        m = PRICE_RE.match(price)
        if not m:
            add("ERROR", "P02", pline,
                f"Price '{price}' is not a recognisable amount "
                "(examples: 24.99 USD, $24.99).")
        else:
            whole = m.group(1).replace(",", "")
            cents = m.group(2) or ""
            if float(whole + ("." + cents if cents else "")) <= 0:
                add("ERROR", "P02", pline,
                    f"Price '{price}' is zero or negative.")
            if len(cents) > 2:
                add("WARNING", "P03", pline,
                    f"Price has {len(cents)} decimal places — Etsy "
                    "stores prices to 2 decimals, so this will round.")
            if not m.group(3):
                add("INFO", "P04", pline,
                    "No currency code (USD/EUR/GBP...) on the price "
                    "— assumed to match the shop currency.")

    # ---- Quantity checks ----
    if "quantity" not in fields:
        add("ERROR", "Q01", 0,
            "No 'Quantity:' line — Etsy needs a stock count.")
    else:
        qline, qty = fields["quantity"]
        if not INT_RE.match(qty) or int(qty) <= 0:
            add("ERROR", "Q02", qline,
                f"Quantity '{qty}' is not a positive whole number.")

    # ---- Category / materials ----
    if "category" not in fields or not fields["category"][1]:
        add("WARNING", "C01", 0,
            "No 'Category:' line — listings without a category are "
            "harder for buyers to filter to.")
    if "materials" not in fields or not fields["materials"][1]:
        add("INFO", "M01", 0,
            "No 'Materials:' line — handmade buyers filter by "
            "material, so this costs you some search traffic.")

    # ---- Photo count (optional field) ----
    if "photos" in fields:
        hline, ph = fields["photos"]
        if not INT_RE.match(ph):
            add("ERROR", "H02", hline,
                f"Photos value '{ph}' is not a whole number.")
        elif int(ph) == 0:
            add("ERROR", "H01", hline,
                "Photos: 0 — a listing with no photos cannot sell; "
                "Etsy requires at least one.")
        elif int(ph) < PHOTOS_PRACTICAL:
            add("WARNING", "H03", hline,
                f"Only {int(ph)} photo(s) — Etsy allows 10, and "
                "listings with 5+ photos convert noticeably better.")
    else:
        add("INFO", "H04", 0,
            "No 'Photos:' line — photo count not checked. Add "
            "'Photos: N' to include it.")

    # ---- Description checks ----
    desc_text = "\n".join(t for _, t in desc_lines)
    if not desc_text.strip():
        add("ERROR", "D01", 0,
            "No description text after 'Description:'.")
    else:
        words = len(desc_text.split())
        if words < DESC_MIN_WORDS:
            add("WARNING", "D02", desc_lines[0][0],
                f"Description is only {words} words — under "
                f"{DESC_MIN_WORDS} words usually means missing "
                "details buyers need (size, care, shipping).")
        for ln, text in desc_lines:
            if PLACEHOLDER_RE.search(text):
                add("WARNING", "D03", ln,
                    "Placeholder text found (lorem ipsum / [insert] / "
                    "TBD / TODO) — replace it before publishing.")
            for url in URL_RE.findall(text):
                add("WARNING", "D04", ln,
                    f"External link '{url}' in the description — "
                    "Etsy forbids links to other selling platforms "
                    "and discourages off-site links in general.")
        low = desc_text.lower()
        if not any(k in low for k in ("ship", "deliver", "postage",
                                      "dispatch", "return", "refund",
                                      "exchange")):
            add("WARNING", "D05", desc_lines[0][0],
                "Description never mentions shipping or returns — "
                "buyers (and Etsy's own guidance) expect both to be "
                "stated before checkout.")

    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Etsy Listing QA Checker")
    ap.add_argument("listing", help="plain-text listing file")
    ap.add_argument("--report", help="also write the report to this file")
    args = ap.parse_args(argv)

    try:
        findings = check(args.listing)
    except FileNotFoundError:
        print(f"File not found: {args.listing}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"Not a readable text file: {args.listing}", file=sys.stderr)
        return 2

    errors = sum(1 for f in findings if f[0] == "ERROR")
    warnings = sum(1 for f in findings if f[0] == "WARNING")
    infos = sum(1 for f in findings if f[0] == "INFO")

    out = [f"Etsy Listing QA — {args.listing}",
           f"Checks: {errors} error(s), {warnings} warning(s), "
           f"{infos} info note(s)"]
    if not findings:
        out.append("CLEAN — no problems found.")
    for sev, code, line_no, msg in findings:
        loc = f"line {line_no}" if line_no else "whole file"
        out.append(f"[{sev}] {code} ({loc}): {msg}")
    out.append("Result: " + ("FAIL — errors found, fix before publishing."
                             if errors else
                             "PASS — no errors (warnings are advisory)."))
    text = "\n".join(out) + "\n"
    print(text, end="")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(text)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
