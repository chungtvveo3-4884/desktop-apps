#!/usr/bin/env python3
"""Shopify Product QA Checker — engine (v1.0).

Checks a Shopify products_export CSV file against the rules in force
in late 2026 and auto-fixes what can be fixed mechanically. Pure
stdlib, no network, no Shopify API, no account. The GUI (app.py)
calls these; the test suite (test_desktop.py) exercises every check
and fix against sample files.

Rule sources (verified 02/12/2026 — see BUILD_REPORT.md):
- Shopify Help Center "Using CSV files to import and export
  products": the only required column for new products is Title;
  adding variants or updating also requires the URL handle. A valid
  handle contains letters, dashes and numbers, no spaces. The file
  must be comma-separated CSV. The first row of a product carries
  Title / Description / Vendor / Tags; later rows of the same
  product carry the handle and leave those columns blank.
- Shopify Help Center "Creating and using tags": at most 250 tags
  per product, each tag at most 255 characters (unlimited only on
  Shopify Plus).
- Shopify import limits (documented by Matrixify from live import
  behaviour): a product Title longer than 255 characters fails the
  row on import; a Handle longer than 255 characters is truncated.
- Google search display (SEO best practice, not a Shopify rule):
  page titles truncate around 60-70 characters, meta descriptions
  around 155-160 characters. The checks use 70 / 160 as the
  thresholds and say so in their messages.
- Everything else (empty Vendor/Type/Tags, empty or duplicated SKU,
  barcode format, invalid image URL, option value without an option
  name, invalid Status) is Shopify CSV format / SEO best practice,
  marked as such in BUILD_REPORT.md.

What this engine does NOT do (honest limits, also stated in the GUI
and the Store listing):
- It checks a CSV export file only. It does NOT connect to the
  Shopify API, does NOT check the live storefront or theme, and
  does NOT download or inspect the actual images (only their URLs).
- It never invents a title, price, SKU, image or description. The
  one exception is a missing Handle: Shopify itself auto-generates
  a handle from the Title on import, so the fixer does the same
  mechanically (slug of the Title) and says so in its report.
- It cannot verify that a barcode is a real registered GTIN, only
  that its shape is a valid EAN-8 / UPC-A / EAN-13 / GTIN-14.

Checks (S01-S35):
    S01 ERROR   Required columns (Title and/or Handle) missing
    S02 ERROR   Duplicate column headers
    S03 ERROR   File is not comma-delimited
    S04 ERROR   No data rows
    S05 ERROR   Product Title empty
    S06 WARNING Product Title over 70 characters (SEO display)
    S07 ERROR   Product Title over 255 characters (import fails)
    S08 ERROR   Product row with no Handle
    S09 ERROR   Handle is not a valid slug (or over 255 chars)
    S10 ERROR   Same Handle used with different Titles
    S11 WARNING Body (HTML) empty, very short (<50 chars of text)
              or very long (>5000 chars)
    S12 WARNING Body (HTML) has broken / unclosed HTML tags
    S13 ERROR   Body (HTML) contains <script>/<iframe>/<form>
    S14 WARNING SEO Title empty
    S15 WARNING SEO Title over 70 characters
    S16 WARNING SEO Description empty
    S17 WARNING SEO Description over 160 characters
    S18 WARNING Vendor empty
    S19 WARNING Type empty
    S20 WARNING Tags empty
    S21 ERROR   More than 250 tags on a product
    S22 ERROR   Variant Price empty
    S23 ERROR   Variant Price negative or not a number
    S24 ERROR   Compare-at price <= Variant Price
    S25 WARNING Variant SKU empty
    S26 WARNING Variant SKU duplicated
    S27 WARNING Variant Barcode not 8/12/13/14 digits
    S28 ERROR   Variant Inventory Qty negative or not a number
    S29 WARNING Product has no Image Src at all
    S30 ERROR   Image Src is not a valid http(s) URL
    S31 WARNING Same Image Src used by 2+ different products
    S32 WARNING Image present but Image Alt Text empty
    S33 ERROR   Variant option value without an option name
    S34 ERROR   Status invalid (not Active/Draft/Archived)
    S35 WARNING Same Title used by 2+ different products

Free vs Pro (enforced in app.py, not here):
    Free: 10 core checks (S01-S10) + basic fix (trim whitespace,
    drop fully-empty rows, normalise Handle slugs, drop duplicate
    header columns).
    Pro ($9.99 one-time): all 35 checks + full auto-fix + batch
    folder.
"""

import csv
import io
import re

# ---------------------------------------------------------------------------
# QA check registry: (code, worst severity, short title)
# ---------------------------------------------------------------------------
ALL_CHECKS = [
    ("S01", "ERROR", "Required columns (Title / Handle) missing"),
    ("S02", "ERROR", "Duplicate column headers"),
    ("S03", "ERROR", "File is not comma-delimited"),
    ("S04", "ERROR", "No data rows"),
    ("S05", "ERROR", "Product Title empty"),
    ("S06", "WARNING", "Product Title over 70 characters"),
    ("S07", "ERROR", "Product Title over 255 characters"),
    ("S08", "ERROR", "Product row with no Handle"),
    ("S09", "ERROR", "Handle is not a valid slug"),
    ("S10", "ERROR", "Same Handle with different Titles"),
    ("S11", "WARNING", "Body (HTML) empty, very short or very long"),
    ("S12", "WARNING", "Body (HTML) has broken HTML tags"),
    ("S13", "ERROR", "Body (HTML) contains script / iframe / form"),
    ("S14", "WARNING", "SEO Title empty"),
    ("S15", "WARNING", "SEO Title over 70 characters"),
    ("S16", "WARNING", "SEO Description empty"),
    ("S17", "WARNING", "SEO Description over 160 characters"),
    ("S18", "WARNING", "Vendor empty"),
    ("S19", "WARNING", "Type empty"),
    ("S20", "WARNING", "Tags empty"),
    ("S21", "ERROR", "More than 250 tags on a product"),
    ("S22", "ERROR", "Variant Price empty"),
    ("S23", "ERROR", "Variant Price negative or not a number"),
    ("S24", "ERROR", "Compare-at price <= Variant Price"),
    ("S25", "WARNING", "Variant SKU empty"),
    ("S26", "WARNING", "Variant SKU duplicated"),
    ("S27", "WARNING", "Variant Barcode not 8/12/13/14 digits"),
    ("S28", "ERROR", "Variant Inventory Qty negative or not a number"),
    ("S29", "WARNING", "Product has no Image Src at all"),
    ("S30", "ERROR", "Image Src is not a valid http(s) URL"),
    ("S31", "WARNING", "Same Image Src used by 2+ products"),
    ("S32", "WARNING", "Image present but Image Alt Text empty"),
    ("S33", "ERROR", "Variant option value without an option name"),
    ("S34", "ERROR", "Status invalid"),
    ("S35", "WARNING", "Same Title used by 2+ different products"),
]

FREE_CHECKS = [f"S{i:02d}" for i in range(1, 11)]

# ---------------------------------------------------------------------------
# Rule constants (Shopify, late 2026)
# ---------------------------------------------------------------------------
TITLE_SEO_MAX = 70       # Google display truncation (best practice)
TITLE_MAX = 255          # Shopify product title limit (import fails)
HANDLE_MAX = 255         # Shopify handle limit (truncated on import)
HANDLE_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SEO_TITLE_MAX = 70       # Google display truncation (best practice)
SEO_DESC_MAX = 160       # Google snippet length (best practice)
TAGS_MAX = 250           # Shopify Help Center: 250 tags per product
TAG_MAX = 255            # Shopify Help Center: 255 chars per tag
BODY_MIN_TEXT = 50       # best practice: description under 50 chars
                         # of text is too thin to rank or sell
BODY_MAX = 5000          # best practice: very long descriptions are
                         # rarely read in full
BARCODE_LENGTHS = {8, 12, 13, 14}   # EAN-8 / UPC-A / EAN-13 / GTIN-14
VALID_STATUS = {"active", "draft", "archived"}

VOID_TAGS = {"br", "hr", "img", "input", "meta", "link", "area",
             "base", "col", "embed", "source", "track", "wbr"}
ACTIVE_TAGS = {"script", "iframe", "form", "object", "embed"}
TAG_RE = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)[^>]*?(/?)>")
ACTIVE_RE = re.compile(r"<(script|iframe|form|object|embed)\b",
                       re.IGNORECASE)
URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)

# Canonical column names -> accepted header spellings (case-insensitive).
COLUMN_ALIASES = {
    "handle": ["handle", "url handle"],
    "title": ["title"],
    "body": ["body (html)", "description", "body"],
    "vendor": ["vendor"],
    "type": ["type"],
    "tags": ["tags"],
    "published": ["published"],
    "status": ["status"],
    "option1_name": ["option1 name"],
    "option1_value": ["option1 value"],
    "option2_name": ["option2 name"],
    "option2_value": ["option2 value"],
    "option3_name": ["option3 name"],
    "option3_value": ["option3 value"],
    "sku": ["variant sku"],
    "qty": ["variant inventory qty"],
    "price": ["variant price"],
    "compare": ["variant compare at price"],
    "barcode": ["variant barcode"],
    "image_src": ["image src"],
    "image_alt": ["image alt text"],
    "seo_title": ["seo title"],
    "seo_desc": ["seo description"],
}


def norm_header(name):
    return name.strip().casefold()


# ---------------------------------------------------------------------------
# Encoding / delimiter (reused pattern from the CSV Splitter engine)
# ---------------------------------------------------------------------------
def decode_bytes(data):
    """Return (text, encoding_name, had_bom)."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8"), "utf-8-sig", True
    try:
        return data.decode("utf-8"), "utf-8", False
    except UnicodeDecodeError:
        return data.decode("cp1252"), "windows-1252", False


def detect_delimiter(text):
    """Detect , ; tab or | from the first lines."""
    sample = "\n".join(text.splitlines()[:5])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        if dialect.delimiter in ",;\t|":
            return dialect.delimiter
    except csv.Error:
        pass
    header = text.splitlines()[0] if text.splitlines() else ""
    best, best_count = ",", 0
    for cand in (",", ";", "\t", "|"):
        count = header.count(cand)
        if count > best_count:
            best, best_count = cand, count
    return best


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
def parse_csv_bytes(data):
    """Parse raw CSV bytes into a model dict.

    Returns {"header", "rows", "products", "delimiter", "encoding",
    "had_bom", "errors", "dup_headers", "col_index", "blank_rows"}.
    rows: list of dicts keyed by canonical column name, plus "_row"
    (the 1-based file line number). "raw_rows": the matching raw
    cell lists (non-blank data rows, in the same order as "rows"),
    kept so the fixer can preserve unknown columns. products: list of
    {"handle", "title", "rows", "first_row"} grouped by Handle; a
    row with an empty Handle and a non-empty Title is an orphan
    product row (its own group, handle None); a row with an empty
    Handle and an empty Title belongs to the product above it.
    Fully-empty rows are skipped (counted in "blank_rows").
    Raises ValueError on an empty file.
    """
    text, encoding, had_bom = decode_bytes(data)
    if not text.strip():
        raise ValueError("The file is empty.")
    delimiter = detect_delimiter(text)
    parsed = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    parsed = [r for r in parsed if r != []]
    if not parsed:
        raise ValueError("The file is empty.")
    header = [c.strip() for c in parsed[0]]

    # Map canonical column -> header index (first match wins).
    col_index = {}
    for canon, aliases in COLUMN_ALIASES.items():
        for i, cell in enumerate(header):
            if norm_header(cell) in aliases:
                col_index[canon] = i
                break
    # Duplicate headers (case-insensitive, non-empty names).
    normed = [norm_header(c) for c in header]
    dup_headers = sorted({c for c in set(normed)
                          if normed.count(c) > 1 and c})

    rows = []
    raw_rows = []
    blank_rows = 0
    for idx, raw in enumerate(parsed[1:]):
        if not any(c.strip() for c in raw):
            blank_rows += 1
            continue
        raw_rows.append(list(raw))
        row = {"_row": idx + 2}   # file line number (header is line 1)
        for canon, i in col_index.items():
            row[canon] = raw[i].strip() if i < len(raw) else ""
        for canon in COLUMN_ALIASES:
            row.setdefault(canon, "")
        rows.append(row)

    # Group rows into products.
    products = []
    current = None
    for row in rows:
        handle = row["handle"]
        title = row["title"]
        if handle:
            current = {"handle": handle, "title": title,
                       "rows": [row], "first_row": row["_row"]}
            products.append(current)
        elif title:
            # Product row with no handle: orphan, its own group.
            current = {"handle": None, "title": title,
                       "rows": [row], "first_row": row["_row"],
                       "orphan": True}
            products.append(current)
        elif current is not None:
            current["rows"].append(row)
        else:
            # Variant row with no product above it: orphan group.
            current = {"handle": None, "title": "",
                       "rows": [row], "first_row": row["_row"],
                       "orphan": True}
            products.append(current)

    return {"header": header, "rows": rows, "raw_rows": raw_rows,
            "products": products,
            "delimiter": delimiter, "encoding": encoding,
            "had_bom": had_bom, "dup_headers": dup_headers,
            "col_index": col_index, "blank_rows": blank_rows}


# ---------------------------------------------------------------------------
# Number / HTML helpers
# ---------------------------------------------------------------------------
def parse_number(value):
    """Parse a price/quantity cell. Returns float/int or None."""
    if value is None:
        return None
    text = value.strip().replace("$", "").replace("€", "").replace(
        "£", "").replace(",", "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def broken_html_tags(html):
    """Return a list of problems found in an HTML fragment: unclosed
    opening tags and closing tags with no opener. Void elements and
    self-closing tags are ignored."""
    stack = []
    problems = []
    for match in TAG_RE.finditer(html):
        closing, name, self_close = (match.group(1), match.group(2)
                                     .lower(), match.group(3))
        if name in VOID_TAGS or self_close == "/":
            continue
        if closing:
            if stack and stack[-1] == name:
                stack.pop()
            elif name in stack:
                while stack and stack[-1] != name:
                    problems.append(f"unclosed <{stack.pop()}>")
                stack.pop()
            else:
                problems.append(f"closing </{name}> with no opener")
        else:
            stack.append(name)
    for name in reversed(stack):
        problems.append(f"unclosed <{name}>")
    return problems


def slugify(text):
    """Mechanical handle slug: lowercase, spaces/underscores to
    hyphens, drop other invalid characters, collapse hyphens."""
    slug = text.strip().lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"[^a-z0-9-]", "", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug


# ---------------------------------------------------------------------------
# QA checks
# ---------------------------------------------------------------------------
def check_file(model):
    """Run the 35 QA checks on a parsed model. Returns a list of
    dicts {code, severity, title, status, messages}."""
    findings = {code: [] for code, _, _ in ALL_CHECKS}
    header = model["header"]
    rows = model["rows"]
    products = model["products"]
    col_index = model["col_index"]

    def add(code, message):
        findings[code].append(message)

    # --- File structure ------------------------------------------------
    if "title" not in col_index or "handle" not in col_index:
        missing = [c for c in ("Title", "Handle")
                   if c.lower() not in col_index]
        add("S01", "Missing required column(s): %s — Shopify needs "
                   "Title (new products) and Handle (variants and "
                   "updates)." % ", ".join(missing))
    if model["dup_headers"]:
        add("S02", "Duplicate column header(s): %s — only the first "
                   "copy is read; the rest is ignored."
                   % ", ".join(model["dup_headers"]))
    if model["delimiter"] != ",":
        name = {";": "semicolon", "\t": "tab (TSV)",
                "|": "pipe"}.get(model["delimiter"],
                                 repr(model["delimiter"]))
        add("S03", "File is %s-delimited — Shopify import expects "
                   "comma-separated CSV; a %s file will import "
                   "wrong." % (name, name))
    if not rows:
        add("S04", "The file has a header but no data rows.")

    # --- Per product ---------------------------------------------------
    seen_titles = {}    # title (casefold) -> handle
    seen_handles = {}   # handle (casefold) -> first title
    seen_skus = {}      # sku -> (handle, row)
    seen_images = {}    # image url -> handle
    for product in products:
        first = product["rows"][0]
        handle = product["handle"]
        title = product["title"]
        label = f"handle '{handle}'" if handle else \
            f"row {first['_row']} (no handle)"

        # S05/S06/S07 — Title
        if not title:
            add("S05", f"{label}: Title is empty — Shopify "
                       f"requires a Title for every product.")
        else:
            if len(title) > TITLE_SEO_MAX:
                add("S06", f"{label}: Title is {len(title)} "
                           f"characters — Google truncates titles "
                           f"around 60-70 characters in search "
                           f"results.")
            if len(title) > TITLE_MAX:
                add("S07", f"{label}: Title is {len(title)} "
                           f"characters (Shopify limit {TITLE_MAX} "
                           f"— a longer Title fails the row on "
                           f"import).")
            key = title.casefold()
            if key in seen_titles and seen_titles[key] != \
                    (handle or "").casefold():
                add("S35", f"{label}: Title '{title}' is also used "
                           f"by handle '{seen_titles[key]}' — two "
                           f"different products sharing one Title "
                           f"compete in search.")
            else:
                seen_titles.setdefault(key, handle or "")

        # S08/S09 — Handle
        if not handle:
            if product.get("orphan"):
                add("S08", f"Row {first['_row']}: product row with "
                           f"no Handle — Shopify auto-generates one "
                           f"for a new single product, but without "
                           f"a Handle you cannot add variants or "
                           f"update this product later.")
        else:
            if not HANDLE_RE.match(handle) or len(handle) > HANDLE_MAX:
                add("S09", f"{label}: Handle '{handle}' is not a "
                           f"valid slug — handles use lowercase "
                           f"letters, numbers and hyphens only, no "
                           f"spaces, max {HANDLE_MAX} characters.")
            hkey = handle.casefold()
            if hkey in seen_handles and seen_handles[hkey] != title:
                add("S10", f"{label}: Handle '{handle}' is also "
                           f"used with Title '{seen_handles[hkey]}' "
                           f"— CSV rows sharing one Handle are "
                           f"variants of ONE product, so different "
                           f"Titles under one Handle corrupt the "
                           f"import.")
            else:
                seen_handles.setdefault(hkey, title)

        # S11/S12/S13 — Body (HTML)
        body = first.get("body", "")
        if not body.strip():
            add("S11", f"{label}: Body (HTML) description is empty "
                       f"— an empty description is thin content "
                       f"for search.")
        else:
            text_len = len(re.sub(r"<[^>]*>", "", body).strip())
            if text_len < BODY_MIN_TEXT:
                add("S11", f"{label}: Body (HTML) has only "
                           f"{text_len} characters of text — too "
                           f"short to rank or to sell the product.")
            if len(body) > BODY_MAX:
                add("S11", f"{label}: Body (HTML) is {len(body)} "
                           f"characters — very long descriptions "
                           f"are rarely read in full.")
            problems = broken_html_tags(body)
            if problems:
                add("S12", f"{label}: Body (HTML) has broken HTML "
                           f"({'; '.join(problems[:3])}"
                           f"{' (+%d more)' % (len(problems) - 3) if len(problems) > 3 else ''}).")
            if ACTIVE_RE.search(body):
                add("S13", f"{label}: Body (HTML) contains "
                           f"<script>, <iframe>, <form>, <object> "
                           f"or <embed> — Shopify strips active "
                           f"content on import.")

        # S14-S17 — SEO Title / Description
        seo_title = first.get("seo_title", "")
        if "seo_title" in col_index:
            if not seo_title.strip():
                add("S14", f"{label}: SEO Title is empty — search "
                           f"results fall back to the product "
                           f"Title.")
            elif len(seo_title) > SEO_TITLE_MAX:
                add("S15", f"{label}: SEO Title is "
                           f"{len(seo_title)} characters — Google "
                           f"truncates titles around 60-70 "
                           f"characters.")
        seo_desc = first.get("seo_desc", "")
        if "seo_desc" in col_index:
            if not seo_desc.strip():
                add("S16", f"{label}: SEO Description is empty — "
                           f"Google shows an auto-generated "
                           f"snippet instead.")
            elif len(seo_desc) > SEO_DESC_MAX:
                add("S17", f"{label}: SEO Description is "
                           f"{len(seo_desc)} characters (Google "
                           f"shows about {SEO_DESC_MAX}).")

        # S18/S19/S20/S21 — Vendor / Type / Tags
        if not first.get("vendor", "").strip():
            add("S18", f"{label}: Vendor is empty.")
        if not first.get("type", "").strip():
            add("S19", f"{label}: Type is empty — Type drives "
                       f"collections and filters.")
        tags_raw = first.get("tags", "")
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
        if not tags:
            add("S20", f"{label}: Tags are empty — tags power "
                       f"on-site search and collection filters.")
        elif len(tags) > TAGS_MAX:
            add("S21", f"{label}: {len(tags)} tags (Shopify limit "
                       f"{TAGS_MAX} per product).")

        # S29 — no image at all
        if not any(r.get("image_src", "").strip()
                   for r in product["rows"]):
            add("S29", f"{label}: no Image Src on any row — a "
                       f"product without an image barely sells.")

        # --- Per variant row ------------------------------------------
        for row in product["rows"]:
            rlabel = f"row {row['_row']} ({label})"
            # S22/S23/S24 — Price
            price_raw = row.get("price", "")
            price = parse_number(price_raw)
            if not price_raw.strip():
                add("S22", f"{rlabel}: Variant Price is empty — "
                           f"Shopify lists the variant at $0.00.")
            elif price is None or price < 0:
                add("S23", f"{rlabel}: Variant Price '{price_raw}' "
                           f"is not a valid non-negative number.")
            compare_raw = row.get("compare", "")
            compare = parse_number(compare_raw)
            if compare_raw.strip():
                if compare is None:
                    add("S24", f"{rlabel}: Variant Compare At Price "
                               f"'{compare_raw}' is not a number.")
                elif price is not None and price > 0 \
                        and compare <= price:
                    add("S24", f"{rlabel}: Compare-at price "
                               f"{compare_raw} is not higher than "
                               f"the price {price_raw} — no sale "
                               f"is shown.")
            # S25/S26 — SKU
            sku = row.get("sku", "").strip()
            if not sku:
                add("S25", f"{rlabel}: Variant SKU is empty — "
                           f"without a SKU you cannot track stock "
                           f"reliably.")
            else:
                if sku in seen_skus:
                    other_handle, other_row = seen_skus[sku]
                    add("S26", f"{rlabel}: Variant SKU '{sku}' is "
                               f"also used on row {other_row} "
                               f"(handle '{other_handle}') — "
                               f"duplicate SKUs confuse inventory.")
                else:
                    seen_skus[sku] = (handle or "", row["_row"])
            # S27 — Barcode
            barcode = row.get("barcode", "").strip()
            if barcode:
                digits = re.sub(r"[\s-]", "", barcode)
                if not digits.isdigit() \
                        or len(digits) not in BARCODE_LENGTHS:
                    add("S27", f"{rlabel}: Variant Barcode "
                               f"'{barcode}' is not 8, 12, 13 or 14 "
                               f"digits (EAN-8 / UPC-A / EAN-13 / "
                               f"GTIN-14).")
            # S28 — Inventory Qty
            qty_raw = row.get("qty", "")
            if qty_raw.strip():
                qty = parse_number(qty_raw)
                if qty is None or qty < 0 or qty != int(qty):
                    add("S28", f"{rlabel}: Variant Inventory Qty "
                               f"'{qty_raw}' is not a valid "
                               f"non-negative whole number.")
            # S30/S32 — Image URL / Alt Text
            img = row.get("image_src", "").strip()
            if img:
                if not URL_RE.match(img):
                    add("S30", f"{rlabel}: Image Src '{img}' is "
                               f"not a valid http(s) URL.")
                else:
                    hkey = (handle or "").casefold()
                    if img in seen_images \
                            and seen_images[img] != hkey:
                        add("S31", f"{rlabel}: Image Src is also "
                                   f"used by handle "
                                   f"'{seen_images[img]}' — the "
                                   f"same photo on two products.")
                    else:
                        seen_images.setdefault(img, handle or "")
                if not row.get("image_alt", "").strip():
                    add("S32", f"{rlabel}: Image has no Alt Text — "
                               f"alt text helps search and "
                               f"accessibility.")
            # S33 — option value without an option name
            for n in (1, 2, 3):
                name = row.get(f"option{n}_name", "").strip()
                value = row.get(f"option{n}_value", "").strip()
                if value and not name:
                    add("S33", f"{rlabel}: Option{n} Value "
                               f"'{value}' has no Option{n} Name — "
                               f"a variant option needs a name.")
        # S34 — Status (product level, first row)
        if "status" in col_index:
            status = first.get("status", "").strip().lower()
            if status and status not in VALID_STATUS:
                add("S34", f"{label}: Status '{first['status']}' is "
                           f"not Active, Draft or Archived.")
        elif "published" in col_index:
            pub = first.get("published", "").strip().lower()
            if pub and pub not in ("true", "false"):
                add("S34", f"{label}: Published '{first['published']}' "
                           f"is not TRUE or FALSE.")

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
def fix_file(model, full=True):
    """Auto-fix a parsed model. full=True (Pro): every mechanical
    fix. full=False (Free): trim whitespace, drop fully-empty rows,
    normalise Handle slugs, drop duplicate header columns only.
    Returns (header, rows, applied) where rows are lists of cell
    strings in header order and applied is a list of short
    human-readable descriptions. Checks that need human judgment
    (missing title/price/SKU/image, compare-at price, invalid
    status, duplicate SKU, broken barcode) are reported by
    check_file, never guessed here.
    """
    applied = []
    header = list(model["header"])
    width = len(header)

    # 1. Drop duplicate header columns (keep the first copy).
    seen = {}
    drop_idx = set()
    for i, cell in enumerate(header):
        key = norm_header(cell)
        if key and key in seen:
            drop_idx.add(i)
        else:
            seen[key] = i
    keep_idx = [i for i in range(width) if i not in drop_idx]
    if drop_idx:
        header = [header[i] for i in keep_idx]
        applied.append(f"Dropped {len(drop_idx)} duplicate header "
                       f"column(s).")

    # Rebuild rows from the raw cells (unknown columns preserved),
    # padded to the header width.
    out_rows = []
    for raw in model["raw_rows"]:
        cells = [raw[i].strip() if i < len(raw) else ""
                 for i in keep_idx]
        out_rows.append(cells)
    if model["blank_rows"]:
        applied.append(f"Dropped {model['blank_rows']} fully-empty "
                       f"row(s).")

    # Index of canonical columns in the new header.
    def col(canon):
        for i, name in enumerate(header):
            if norm_header(name) in COLUMN_ALIASES.get(canon, []):
                return i
        return None

    idx = {c: col(c) for c in COLUMN_ALIASES}
    # 2. Trim whitespace in every cell (both levels).
    trimmed = 0
    for cells in out_rows:
        for i, cell in enumerate(cells):
            new = re.sub(r"\s+", " ", cell).strip()
            if new != cell:
                cells[i] = new
                trimmed += 1
    if trimmed:
        applied.append(f"Trimmed whitespace in {trimmed} cell(s).")

    # 3. Normalise Handle slugs (both levels).
    hi = idx["handle"]
    fixed_handles = 0
    if hi is not None:
        for cells in out_rows:
            handle = cells[hi]
            if handle:
                new = slugify(handle)
                if new and new != handle:
                    cells[hi] = new
                    fixed_handles += 1
    if fixed_handles:
        applied.append(f"Normalised {fixed_handles} Handle(s) to "
                       f"lowercase slug form.")

    if not full:
        return header, out_rows, applied

    # 4. Drop orphan variant rows (no Handle, no Title, no product
    #    above) — they cannot be imported at all.
    dropped_orphans = 0
    kept = []
    current_has_handle = False
    for cells in out_rows:
        handle = cells[hi] if hi is not None else ""
        title = cells[idx["title"]] if idx["title"] is not None else ""
        if handle:
            current_has_handle = True
            kept.append(cells)
        elif title:
            kept.append(cells)   # orphan product row: handle fixed
            current_has_handle = True  # in step 5 below
        elif current_has_handle:
            kept.append(cells)
        else:
            dropped_orphans += 1
    if dropped_orphans:
        out_rows = kept
        applied.append(f"Dropped {dropped_orphans} orphan row(s) "
                       f"with no Handle and no product above.")

    # 5. Generate a missing Handle from the Title (Shopify does the
    #    same on import for new products).
    generated = 0
    if hi is not None and idx["title"] is not None:
        for cells in out_rows:
            if not cells[hi] and cells[idx["title"]]:
                slug = slugify(cells[idx["title"]])
                if slug:
                    cells[hi] = slug
                    generated += 1
    if generated:
        applied.append(f"Generated {generated} missing Handle(s) "
                       f"from the Title (Shopify does the same on "
                       f"import).")

    # 6. Title trim to 255, SEO Title to 70, SEO Description to 160.
    def trim_cells(canon, limit, label):
        i = idx[canon]
        count = 0
        if i is None:
            return 0
        for cells in out_rows:
            if len(cells[i]) > limit:
                cells[i] = _trim_to(cells[i], limit)
                count += 1
        if count:
            applied.append(f"Trimmed {count} {label} to {limit} "
                           f"characters at a word boundary.")
        return count

    trim_cells("title", TITLE_MAX, "Title(s)")
    trim_cells("seo_title", SEO_TITLE_MAX, "SEO Title(s)")
    trim_cells("seo_desc", SEO_DESC_MAX, "SEO Description(s)")

    # 7. Tags: dedupe (case-insensitive, keep first) and cap at 250.
    ti = idx["tags"]
    if ti is not None:
        changed = 0
        for cells in out_rows:
            tags = [t.strip() for t in cells[ti].split(",")
                    if t.strip()]
            if not tags:
                continue
            seen_t, kept_t = set(), []
            for tag in tags:
                if tag.casefold() not in seen_t:
                    seen_t.add(tag.casefold())
                    kept_t.append(tag)
            if len(kept_t) > TAGS_MAX:
                kept_t = kept_t[:TAGS_MAX]
            new = ", ".join(kept_t)
            if new != cells[ti]:
                cells[ti] = new
                changed += 1
        if changed:
            applied.append(f"Cleaned Tags on {changed} product(s) "
                           f"(duplicates removed, capped at "
                           f"{TAGS_MAX}).")

    # 8. Body (HTML): strip active elements entirely, drop unmatched
    #    tags, keep matched markup.
    bi = idx["body"]
    if bi is not None:
        changed = 0
        for cells in out_rows:
            new = _clean_body_html(cells[bi])
            if new != cells[bi]:
                cells[bi] = new
                changed += 1
        if changed:
            applied.append(f"Cleaned Body (HTML) on {changed} "
                           f"product(s) (active elements and "
                           f"broken tags removed).")

    return header, out_rows, applied


def _clean_body_html(html):
    """Remove <script>/<iframe>/<object>/<embed> blocks entirely
    (tags + content), strip <form> tags but keep their text, then
    drop any tag left unmatched (lone closers, unclosed openers)."""
    if not html:
        return html
    for tag in ("script", "iframe", "object", "embed", "style"):
        html = re.sub(r"<%s\b[^>]*>.*?</%s\s*>" % (tag, tag), "",
                      html, flags=re.IGNORECASE | re.DOTALL)
        html = re.sub(r"<%s\b[^>]*/>" % tag, "", html,
                      flags=re.IGNORECASE)
    html = re.sub(r"</?form\b[^>]*>", "", html, flags=re.IGNORECASE)
    # Drop unmatched tags: walk the tags, keep only matched pairs.
    spans = [(m.start(), m.end(), m.group(1), m.group(2).lower(),
              m.group(3)) for m in TAG_RE.finditer(html)]
    stack = []   # (span index, name)
    keep = set(range(len(spans)))
    for i, (start, end, closing, name, self_close) in enumerate(spans):
        if name in VOID_TAGS or self_close == "/":
            continue
        if closing:
            if stack and stack[-1][1] == name:
                stack.pop()
            elif any(n == name for _, n in stack):
                # Close over the unclosed tags in between: drop them.
                while stack and stack[-1][1] != name:
                    keep.discard(stack.pop()[0])
                stack.pop()
            else:
                keep.discard(i)
        else:
            stack.append((i, name))
    for i, _name in stack:
        keep.discard(i)
    out = []
    pos = 0
    for i, (start, end, _c, _n, _s) in enumerate(spans):
        if i in keep:
            out.append(html[pos:end])
        else:
            out.append(html[pos:start])
        pos = end
    out.append(html[pos:])
    return "".join(out)


def _trim_to(text, limit):
    """Trim text to `limit` characters at the last space before the
    limit (or hard-cut if there is no space)."""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut if cut else text[:limit]


def render_csv(header, rows):
    """Render header + rows back to CSV text (comma-separated,
    UTF-8, minimal quoting)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue()
