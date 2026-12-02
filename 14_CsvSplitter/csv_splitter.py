#!/usr/bin/env python3
"""CSV Splitter & Cleaner — engine (v1.0).

Splits large seller product CSVs into import-sized chunks and cleans
the structure: encoding/BOM repair, mojibake repair, whitespace
normalisation, empty-row/empty-column removal, duplicate removal by
SKU, and required-column checks per marketplace preset.

Standard library only (csv, io, os, re). No network, no account.

What this engine does NOT do (honest limits, also stated in the GUI
and the Store listing):
- It reads CSV and TSV only. It does NOT read Excel (.xlsx) files.
- It never changes the *content* of a cell (prices, descriptions,
  titles stay exactly as typed, apart from whitespace and mojibake
  repair). It never invents a missing value, a missing column, or a
  missing SKU — those stay flagged for a human to fill in.
- The per-preset chunk sizes (Shopify 1,000 / Etsy 250 / Amazon
  1,000 / Generic 1,000 rows) are app presets chosen for safe
  imports, NOT official platform limits — Shopify and Etsy do not
  publish a hard row cap. The Free chunk size is fixed at 250 rows.
"""

import csv
import io
import os
import re

# ----------------------------------------------------------------------
# Presets: required columns (case-insensitive match) + chunk size.
# ----------------------------------------------------------------------
PRESETS = {
    "Generic": {"required": [], "chunk": 1000},
    "Shopify": {"required": ["Title", "Vendor", "Type"], "chunk": 1000},
    "Etsy": {"required": ["title", "price", "quantity"], "chunk": 250},
    "Amazon": {"required": ["SKU", "Title", "Price"], "chunk": 1000},
}
FREE_PRESETS = ["Generic"]
FREE_MAX_ROWS = 500
FREE_CHUNK = 250

# Checks shown in the Free version; Pro shows all 12.
FREE_CHECKS = ["C01", "C02", "C03", "C04", "C05", "C06"]
ALL_CHECKS = ["C%02d" % n for n in range(1, 13)]

KEY_PREFIX = "CSVSPLIT-"
KEY_RE = re.compile(r"^CSVSPLIT-[0-9A-F]{8}$")

SKU_NAMES = {"sku", "variant sku", "sku code", "product sku",
             "item sku", "seller sku"}


def validate_key(key):
    """Pro licence key: CSVSPLIT- + 8 hex, digit-sum mod 16 == 0."""
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


# ----------------------------------------------------------------------
# Encoding
# ----------------------------------------------------------------------
def decode_bytes(data):
    """Return (text, encoding_name, had_bom).

    UTF-8 with BOM is decoded and the BOM is reported; plain UTF-8
    next; anything else falls back to Windows-1252 (the encoding
    Excel historically writes for seller exports).
    """
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8"), "utf-8-sig", True
    try:
        return data.decode("utf-8"), "utf-8", False
    except UnicodeDecodeError:
        return data.decode("cp1252"), "windows-1252", False


_MOJIBAKE_MARKERS = ("Ã", "Â")


def repair_mojibake(text):
    """Undo one layer of UTF-8-read-as-Windows-1252 mojibake.

    Only attempted when the text contains the classic markers and
    only accepted when the round-trip succeeds and changes the text.
    Legitimate text is untouched: e.g. "café" (cp1252 é) fails the
    UTF-8 decode step, and French "Âge" fails it too.
    """
    if not any(m in text for m in _MOJIBAKE_MARKERS):
        return text
    try:
        fixed = text.encode("cp1252").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text
    if fixed == text or "\ufffd" in fixed:
        return text
    return fixed


# ----------------------------------------------------------------------
# Parsing
# ----------------------------------------------------------------------
def detect_delimiter(text):
    """Detect , ; tab or | from the first lines.

    csv.Sniffer first; if it fails or guesses outside the known set,
    fall back to counting delimiter candidates in the header line.
    """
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


def parse_text(text, delimiter):
    """Parse CSV/TSV text into a list of rows (lists of strings)."""
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    return [list(row) for row in reader]


def norm_header(name):
    return name.strip().casefold()


def find_column(header, wanted):
    """Index of a header cell matching `wanted` (case-insensitive),
    or None."""
    target = norm_header(wanted)
    for i, cell in enumerate(header):
        if norm_header(cell) == target:
            return i
    return None


def find_sku_column(header, key_column=None):
    """Index of the SKU/key column, or None.

    `key_column` is a user-supplied header name; "auto" (or None)
    means auto-detect from the known SKU header names.
    """
    if key_column and key_column.strip().lower() != "auto":
        return find_column(header, key_column)
    for i, cell in enumerate(header):
        if norm_header(cell) in SKU_NAMES:
            return i
    return None


# ----------------------------------------------------------------------
# Cleaning
# ----------------------------------------------------------------------
def _clean_cell(cell):
    # Repair mojibake FIRST: the broken sequence contains a
    # non-breaking space (U+00A0, part of "à" misread as "Ã "),
    # and collapsing whitespace first would destroy the pattern.
    cell = repair_mojibake(cell)
    cell = cell.strip()
    cell = re.sub(r"\s+", " ", cell)
    return cell


def clean_rows(rows, dedupe=True, key_column=None):
    """Clean parsed rows. Returns (cleaned_rows, stats).

    Steps: drop fully-empty rows; normalise the header (strip,
    collapse spaces, rename empty/duplicate headers); pad or
    truncate every data row to the header width; strip and collapse
    whitespace in every cell; repair mojibake; drop columns that
    are entirely empty (empty header AND all values empty); remove
    duplicate rows by SKU (keep first) or, with no SKU column, by
    whole-row equality. Rows with an empty SKU are never treated
    as duplicates of each other.
    """
    stats = {"empty_rows_removed": 0, "empty_cols_removed": 0,
             "duplicates_removed": 0, "mojibake_fixed": 0,
             "short_rows_padded": 0, "long_rows_trimmed": 0}
    if not rows:
        return [], stats

    data = [row for row in rows if any(c.strip() for c in row)]
    stats["empty_rows_removed"] = len(rows) - len(data)
    if not data:
        return [], stats

    raw_header = data[0]
    header = [_clean_cell(c) for c in raw_header]
    # Rename empty and duplicate headers mechanically.
    seen = {}
    for i, name in enumerate(header):
        if not name:
            header[i] = "Column_%d" % (i + 1)
            name = header[i]
        key = norm_header(name)
        if key in seen:
            header[i] = "%s_2" % name
            key = norm_header(header[i])
        seen[key] = i
    width = len(header)

    cleaned = [header]
    for row in data[1:]:
        if len(row) < width:
            row = row + [""] * (width - len(row))
            stats["short_rows_padded"] += 1
        elif len(row) > width:
            row = row[:width]
            stats["long_rows_trimmed"] += 1
        fixed = []
        for cell in row:
            new = _clean_cell(cell)
            if repair_mojibake(cell) != cell:
                stats["mojibake_fixed"] += 1
            fixed.append(new)
        cleaned.append(fixed)

    # Drop columns that are entirely empty (header was empty AND
    # every value is empty). A named column is kept even if all its
    # values are empty — the seller may need to fill it in.
    keep = []
    for i in range(width):
        col_empty = all(not r[i] for r in cleaned[1:])
        if col_empty and raw_header[i].strip() == "":
            continue
        keep.append(i)
    if len(keep) < width:
        stats["empty_cols_removed"] = width - len(keep)
        cleaned = [[r[i] for i in keep] for r in cleaned]

    if dedupe:
        sku_idx = find_sku_column(cleaned[0], key_column)
        seen_keys = set()
        out = [cleaned[0]]
        for row in cleaned[1:]:
            if sku_idx is not None:
                key = row[sku_idx]
                if not key:
                    out.append(row)
                    continue
            else:
                key = "\x00".join(row)
            if key in seen_keys:
                stats["duplicates_removed"] += 1
                continue
            seen_keys.add(key)
            out.append(row)
        cleaned = out

    return cleaned, stats


# ----------------------------------------------------------------------
# Checks (C01-C12). Each row: code, severity, title, status, messages.
# ----------------------------------------------------------------------
def _row(code, severity, title, status, messages):
    return {"code": code, "severity": severity, "title": title,
            "status": status, "messages": messages}


def analyze_bytes(data, preset_name="Generic", pro=False,
                  chunks_written=None, chunk_size=None):
    """Analyse raw file bytes. Returns a report dict.

    Raises ValueError on an empty file. `chunks_written` (int or
    None) is used when re-checking already-split data: C09 then
    reports the split instead of warning. `chunk_size` overrides
    the preset chunk size (used when the user picked a custom
    size, so C09 describes the split that will actually happen).
    """
    if preset_name not in PRESETS:
        preset_name = "Generic"
    preset = PRESETS[preset_name]
    if chunk_size is None:
        chunk_size = preset["chunk"] if pro else FREE_CHUNK

    text, encoding, had_bom = decode_bytes(data)
    if not text.strip():
        raise ValueError("The file is empty.")
    delimiter = detect_delimiter(text)
    rows = parse_text(text, delimiter)
    rows = [r for r in rows if r != []]
    if not rows:
        raise ValueError("The file is empty.")
    header = rows[0]
    data_rows = rows[1:]

    # Raw measurements used by several checks.
    empty_rows = sum(1 for r in data_rows
                     if not any(c.strip() for c in r))
    mojibake_cells = 0
    ws_cells = 0
    for r in rows:
        for cell in r:
            if repair_mojibake(cell) != cell:
                mojibake_cells += 1
            if cell != cell.strip() or re.search(r"\s{2,}", cell):
                ws_cells += 1
    normed = [norm_header(c) for c in header]
    dup_headers = [c for c in set(normed)
                   if normed.count(c) > 1 and c]
    empty_headers = sum(1 for c in header if not c.strip())
    bad_width = sum(1 for r in data_rows if len(r) != len(header))
    sku_idx = find_sku_column(header)
    seen_keys, dupes = set(), 0
    for r in data_rows:
        if sku_idx is not None:
            key = r[sku_idx].strip() if sku_idx < len(r) else ""
            if not key:
                continue
        else:
            key = "\x00".join(c.strip() for c in r)
        if key in seen_keys:
            dupes += 1
        else:
            seen_keys.add(key)
    missing_cols = [c for c in preset["required"]
                    if find_column(header, c) is None]
    missing_values = 0
    for req in preset["required"]:
        idx = find_column(header, req)
        if idx is None:
            continue
        for r in data_rows:
            if idx >= len(r) or not r[idx].strip():
                missing_values += 1
    empty_cols = 0
    for i, h in enumerate(header):
        if h.strip() == "" and all(
                (i >= len(r) or not r[i].strip()) for r in data_rows):
            empty_cols += 1
    rows_in = len(data_rows)

    checks = []
    # C01 — encoding
    if encoding == "utf-8" and not had_bom:
        checks.append(_row("C01", "INFO", "File encoding", "PASS",
                           ["UTF-8, no BOM."]))
    elif had_bom:
        checks.append(_row("C01", "WARN", "File encoding", "WARN",
                           ["UTF-8 with BOM — the BOM will be "
                            "removed."]))
    else:
        checks.append(_row("C01", "WARN", "File encoding", "WARN",
                           ["File is %s, not UTF-8 — it will be "
                            "re-encoded as UTF-8." % encoding]))
    # C02 — mojibake
    if mojibake_cells:
        checks.append(_row("C02", "WARN", "Mojibake (broken accents)",
                           "WARN",
                           ["%d cell(s) look like UTF-8 read as "
                            "Windows-1252 (e.g. 'CÃ ' for 'Cà') — "
                            "they will be repaired."
                            % mojibake_cells]))
    else:
        checks.append(_row("C02", "INFO", "Mojibake (broken accents)",
                           "PASS", ["No broken accents found."]))
    # C03 — duplicates
    if dupes:
        checks.append(_row("C03", "ERROR", "Duplicate rows", "FAIL",
                           ["%d duplicate row(s) by SKU "
                            "(first copy kept)." % dupes
                            if sku_idx is not None else
                            "%d exact duplicate row(s)." % dupes]))
    else:
        checks.append(_row("C03", "INFO", "Duplicate rows", "PASS",
                           ["No duplicates."]))
    # C04 — required columns
    if missing_cols:
        checks.append(_row("C04", "ERROR", "Required columns (%s)"
                           % preset_name, "FAIL",
                           ["Missing column(s): %s — the app never "
                            "invents a column; add it yourself."
                            % ", ".join(missing_cols)]))
    else:
        checks.append(_row("C04", "INFO", "Required columns (%s)"
                           % preset_name, "PASS",
                           ["All required columns present."]))
    # C05 — empty rows
    if empty_rows:
        checks.append(_row("C05", "WARN", "Empty rows", "WARN",
                           ["%d fully-empty row(s) — they will be "
                            "dropped." % empty_rows]))
    else:
        checks.append(_row("C05", "INFO", "Empty rows", "PASS",
                           ["No empty rows."]))
    # C06 — empty columns
    if empty_cols:
        checks.append(_row("C06", "WARN", "Empty columns", "WARN",
                           ["%d column(s) with an empty header and "
                            "no values — they will be dropped."
                            % empty_cols]))
    else:
        checks.append(_row("C06", "INFO", "Empty columns", "PASS",
                           ["No empty columns."]))
    # C07 — whitespace
    if ws_cells:
        checks.append(_row("C07", "WARN", "Extra whitespace", "WARN",
                           ["%d cell(s) with leading/trailing or "
                            "double spaces — they will be trimmed."
                            % ws_cells]))
    else:
        checks.append(_row("C07", "INFO", "Extra whitespace", "PASS",
                           ["Whitespace is clean."]))
    # C08 — header problems
    problems = []
    if dup_headers:
        problems.append("duplicate header(s): %s"
                        % ", ".join(sorted(dup_headers)))
    if empty_headers:
        problems.append("%d empty header cell(s)" % empty_headers)
    if problems:
        checks.append(_row("C08", "WARN", "Header problems", "WARN",
                           ["; ".join(problems) +
                            " — duplicates will be renamed, empty "
                            "ones become Column_N."]))
    else:
        checks.append(_row("C08", "INFO", "Header problems", "PASS",
                           ["Headers are unique and named."]))
    # C09 — needs splitting
    if chunks_written is not None:
        checks.append(_row("C09", "INFO", "Split into chunks", "PASS",
                           ["Split into %d file(s) of at most %d "
                            "rows." % (chunks_written, chunk_size)]))
    elif rows_in > chunk_size:
        n = -(-rows_in // chunk_size)
        checks.append(_row("C09", "WARN", "File needs splitting",
                           "WARN",
                           ["%d rows exceed the %d-row chunk size "
                            "(%s preset) — will split into %d "
                            "files." % (rows_in, chunk_size,
                                        preset_name, n)]))
    else:
        checks.append(_row("C09", "INFO", "File needs splitting",
                           "PASS",
                           ["%d rows fit in one %d-row chunk."
                            % (rows_in, chunk_size)]))
    # C10 — missing values in required columns
    if missing_values:
        checks.append(_row("C10", "WARN",
                           "Missing values in required columns",
                           "WARN",
                           ["%d empty cell(s) in required column(s) "
                            "— the app never invents a value; fill "
                            "them in yourself." % missing_values]))
    else:
        checks.append(_row("C10", "INFO",
                           "Missing values in required columns",
                           "PASS", ["Required columns are filled."]))
    # C11 — inconsistent column count
    if bad_width:
        checks.append(_row("C11", "ERROR", "Inconsistent row width",
                           "FAIL",
                           ["%d row(s) do not have %d fields — "
                            "short rows will be padded, long rows "
                            "trimmed." % (bad_width, len(header))]))
    else:
        checks.append(_row("C11", "INFO", "Inconsistent row width",
                           "PASS", ["Every row has %d fields."
                                    % len(header)]))
    # C12 — delimiter
    if delimiter == ",":
        checks.append(_row("C12", "INFO", "Delimiter", "PASS",
                           ["Comma-separated."]))
    else:
        name = {";": "semicolon", "\t": "tab (TSV)",
                "|": "pipe"}.get(delimiter, repr(delimiter))
        checks.append(_row("C12", "INFO", "Delimiter", "INFO",
                           ["%s-delimited file — read as CSV; "
                            "output is always comma-separated."
                            % name.capitalize()]))

    return {"encoding": encoding, "had_bom": had_bom,
            "delimiter": delimiter, "rows": rows, "header": header,
            "rows_in": rows_in, "checks": checks,
            "preset": preset_name, "chunk_size": chunk_size}


# ----------------------------------------------------------------------
# Full pipeline: analyse -> clean -> split to files.
# ----------------------------------------------------------------------
def split_rows(rows, chunk_size, out_dir, base_name):
    """Write data rows (header + rows) into chunk files.

    Returns the list of written file paths. 0 data rows -> [].
    """
    os.makedirs(out_dir, exist_ok=True)
    header, data = rows[0], rows[1:]
    if not data:
        return []
    paths = []
    total = -(-len(data) // chunk_size)
    for i in range(total):
        part = data[i * chunk_size:(i + 1) * chunk_size]
        name = "%s_part%d.csv" % (base_name, i + 1)
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(header)
            writer.writerows(part)
        paths.append(path)
    return paths


def process_bytes(data, preset_name="Generic", pro=False,
                  key_column=None, chunk_size=None, out_dir=None,
                  base_name="output"):
    """Run the whole job. Returns (result, error).

    `error` is a string when the Free limits block the job, else
    None. `result` holds counts, chunk paths, checks (re-run on the
    cleaned data, with the split recorded) and the report text.
    """
    report = analyze_bytes(data, preset_name, pro,
                           chunk_size=chunk_size)
    if not pro and report["rows_in"] > FREE_MAX_ROWS:
        return None, ("Free version handles up to %d rows per file "
                      "(this file has %d). Upgrade to Pro for "
                      "unlimited rows and batch folders."
                      % (FREE_MAX_ROWS, report["rows_in"]))
    if not pro and preset_name not in FREE_PRESETS:
        return None, ("The %s preset is Pro-only. Free uses the "
                      "Generic preset." % preset_name)
    size = chunk_size or report["chunk_size"]
    cleaned, stats = clean_rows(report["rows"], dedupe=pro,
                                key_column=key_column)
    paths = []
    if out_dir:
        paths = split_rows(cleaned, size, out_dir, base_name)
    cleaned_report = analyze_bytes(
        ("\n".join(",".join(_csv_escape(c) for c in r)
                   for r in cleaned)).encode("utf-8"),
        preset_name, pro, chunk_size=size,
        chunks_written=len(paths) if paths else None)
    result = {"rows_in": report["rows_in"],
              "rows_out": len(cleaned) - 1,
              "encoding": report["encoding"],
              "delimiter": report["delimiter"],
              "preset": preset_name, "chunk_size": size,
              "chunks": paths, "stats": stats,
              "checks": cleaned_report["checks"],
              "raw_checks": report["checks"]}
    return result, None


def _csv_escape(cell):
    if any(ch in cell for ch in (",", '"', "\n")):
        return '"%s"' % cell.replace('"', '""')
    return cell


def render_report(result):
    """Plain-text job report (saved next to the chunk files)."""
    s = result["stats"]
    lines = ["CSV Splitter & Cleaner — job report",
             "Preset: %s (chunk size %d rows)"
             % (result["preset"], result["chunk_size"]),
             "Source encoding: %s; delimiter: %s"
             % (result["encoding"],
                {"\t": "tab", ";": "semicolon", ",": "comma",
                 "|": "pipe"}.get(result["delimiter"],
                                   repr(result["delimiter"]))),
             "Rows in: %d; rows out: %d"
             % (result["rows_in"], result["rows_out"]),
             "Empty rows removed: %d" % s["empty_rows_removed"],
             "Empty columns removed: %d" % s["empty_cols_removed"],
             "Duplicate rows removed: %d" % s["duplicates_removed"],
             "Mojibake cells repaired: %d" % s["mojibake_fixed"],
             "Short rows padded: %d" % s["short_rows_padded"],
             "Long rows trimmed: %d" % s["long_rows_trimmed"],
             "Chunk files written: %d" % len(result["chunks"])]
    for path in result["chunks"]:
        lines.append("  - %s" % os.path.basename(path))
    lines.append("")
    lines.append("Checks after cleaning:")
    for row in result["checks"]:
        lines.append("  %s [%s] %s: %s" %
                     (row["code"], row["severity"], row["title"],
                      row["status"]))
        for msg in row["messages"]:
            lines.append("      %s" % msg)
    lines.append("")
    lines.append("Honest limits: CSV/TSV only (no .xlsx in v1.0); "
                 "the app never changes cell content and never "
                 "invents a missing value, column or SKU.")
    return "\n".join(lines) + "\n"
