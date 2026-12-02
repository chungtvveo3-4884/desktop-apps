#!/usr/bin/env python3
"""SRT Subtitle Fixer — engine (v1.0).

Parses SRT (and WebVTT) subtitle files, runs 12 QA checks (S01-S12),
and auto-fixes the problems it finds. Pure stdlib, no network, no
account. The GUI (app.py) calls these; the test suite
(test_desktop.py) exercises every check and fix against sample files.

Checks:
    S01 ERROR   Malformed cue (bad timestamp or structure)
    S02 ERROR   Overlapping cues
    S03 WARNING Line over 42 characters
    S04 WARNING More than 2 lines in a cue
    S05 WARNING Reading speed over 20 chars/second
    S06 WARNING Cue shorter than 0.8 seconds
    S07 WARNING Cue longer than 7 seconds
    S08 WARNING Gap under 0.1 seconds between cues
    S09 WARNING Empty cue (no text)
    S10 WARNING Duplicate text (same as previous cue)
    S11 WARNING Formatting tags present (<i>, <b>, <font>, {...})
    S12 ERROR   No valid cues in file

Free vs Pro (enforced in app.py, not here):
    Free: 4 core checks (S01, S02, S09, S12) + basic fix (renumber,
    drop empty cues, fix overlaps).
    Pro ($9.99 one-time): all 12 checks + full auto-fix + batch folder.
"""

import re

# ---------------------------------------------------------------------------
# QA check registry: (code, worst severity, short title)
# ---------------------------------------------------------------------------
ALL_CHECKS = [
    ("S01", "ERROR", "Malformed cue (bad timestamp or structure)"),
    ("S02", "ERROR", "Overlapping cues"),
    ("S03", "WARNING", "Line over 42 characters"),
    ("S04", "WARNING", "More than 2 lines in a cue"),
    ("S05", "WARNING", "Reading speed over 20 chars/second"),
    ("S06", "WARNING", "Cue shorter than 0.8 seconds"),
    ("S07", "WARNING", "Cue longer than 7 seconds"),
    ("S08", "WARNING", "Gap under 0.1 seconds between cues"),
    ("S09", "WARNING", "Empty cue (no text)"),
    ("S10", "WARNING", "Duplicate text (same as previous cue)"),
    ("S11", "WARNING", "Formatting tags present"),
    ("S12", "ERROR", "No valid cues in file"),
]

FREE_CHECKS = ["S01", "S02", "S09", "S12"]

MAX_LINE = 42          # max chars per subtitle line
MAX_LINES = 2          # max lines per cue
MAX_CPS = 20.0         # max chars per second (incl. spaces)
MIN_DUR_MS = 800       # min cue duration
MAX_DUR_MS = 7000      # max cue duration
MIN_GAP_MS = 100       # min gap between cues
OVERLAP_PAD_MS = 100   # pad kept when clamping an overlap (= MIN_GAP_MS,
                       # so a fixed file passes the S08 gap check)
MIN_KEPT_DUR_MS = 400  # never shrink a cue below this when fixing
CPS_MARGIN_MS = 100    # safety margin when extending a cue for reading speed

TS_RE = re.compile(
    r"^(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*"
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})")
TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>|\{[^}]*\}|\\[a-zA-Z]+")


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------
def ts_to_ms(h, m, s, ms):
    return (int(h) * 3600 + int(m) * 60 + int(s)) * 1000 + int(ms)


def ms_to_ts(ms):
    ms = max(0, int(ms))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_ts(text):
    """Parse 'HH:MM:SS,mmm' or 'HH:MM:SS.mmm' to ms, or None."""
    m = re.match(r"^(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})$", text.strip())
    if not m:
        return None
    return ts_to_ms(*m.groups())


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
def parse_srt(text):
    """Parse SRT/VTT text.

    Returns (cues, malformed) where cues is a list of dicts
    {num, start, end, lines, line_no} and malformed is a list of
    (line_no, message) for blocks that could not be parsed.
    A WEBVTT header line is skipped, not an error.
    """
    # Normalise line endings and strip a UTF-8 BOM.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.split("\n")
    cues = []
    malformed = []
    i = 0
    # Skip a WEBVTT header block.
    if lines and lines[0].strip().upper().startswith("WEBVTT"):
        i = 1
        while i < len(lines) and lines[i].strip() == "":
            i += 1
    while i < len(lines):
        # Skip blank lines between blocks.
        while i < len(lines) and lines[i].strip() == "":
            i += 1
        if i >= len(lines):
            break
        block_start = i + 1  # 1-based line number
        block = []
        while i < len(lines) and lines[i].strip() != "":
            block.append(lines[i])
            i += 1
        if not block:
            continue
        cue, error = _parse_block(block, block_start)
        if cue is not None:
            cues.append(cue)
        else:
            malformed.append((block_start, error))
    return cues, malformed


def _parse_block(block, line_no):
    """Parse one blank-line-separated block. Returns (cue, None) or
    (None, error message)."""
    first = block[0].strip()
    ts_line = None
    num = None
    if first.isdigit():
        num = int(first)
        if len(block) < 2:
            return None, "cue has an index but no timestamp line"
        ts_line = block[1].strip()
        text_lines = block[2:]
    else:
        # VTT-style cue without an index, or a malformed block.
        ts_line = first
        text_lines = block[1:]
    m = TS_RE.match(ts_line)
    if not m:
        return None, f"bad timestamp line: '{ts_line}'"
    start = ts_to_ms(*m.groups()[:4])
    end = ts_to_ms(*m.groups()[4:])
    if end <= start:
        return None, ("end time is not after start time: "
                      f"'{ts_line}'")
    return {"num": num, "start": start, "end": end,
            "lines": [ln for ln in text_lines],
            "line_no": line_no}, None


def render_srt(cues):
    """Render a cue list back to SRT text (renumbered from 1)."""
    out = []
    for i, cue in enumerate(cues, 1):
        out.append(str(i))
        out.append(f"{ms_to_ts(cue['start'])} --> {ms_to_ts(cue['end'])}")
        out.extend(cue["lines"])
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# QA checks
# ---------------------------------------------------------------------------
def check_srt(text):
    """Run the 12 QA checks. Returns a list of dicts
    {code, severity, title, status, messages} where status is
    PASS / WARN / FAIL / INFO."""
    cues, malformed = parse_srt(text)
    findings = {code: [] for code, _, _ in ALL_CHECKS}

    for line_no, msg in malformed:
        findings["S01"].append(f"(line {line_no}) {msg}")
    if not cues:
        findings["S12"].append("No valid cues found in the file.")
        return _rows(findings)

    prev = None
    prev_text = None
    for cue in cues:
        n = cue["num"] if cue["num"] is not None else "?"
        text_joined = " ".join(cue["lines"])
        plain = TAG_RE.sub("", text_joined)
        dur_ms = cue["end"] - cue["start"]
        dur_s = dur_ms / 1000.0
        if prev is not None:
            if cue["start"] < prev["end"]:
                findings["S02"].append(
                    f"cue {n} starts at {ms_to_ts(cue['start'])} before "
                    f"previous cue ends at {ms_to_ts(prev['end'])}.")
            gap = cue["start"] - prev["end"]
            if 0 <= gap < MIN_GAP_MS:
                findings["S08"].append(
                    f"cue {n}: only {gap} ms gap after previous cue.")
        if not text_joined.strip():
            findings["S09"].append(f"cue {n} has no text.")
        if len(cue["lines"]) > MAX_LINES:
            findings["S04"].append(
                f"cue {n} has {len(cue['lines'])} lines (max {MAX_LINES}).")
        for ln in cue["lines"]:
            if len(ln) > MAX_LINE:
                findings["S03"].append(
                    f"cue {n}: line of {len(ln)} chars "
                    f"(max {MAX_LINE}): '{ln[:50]}'.")
                break
        if text_joined.strip():
            cps = len(text_joined) / dur_s if dur_s > 0 else 999.0
            if cps > MAX_CPS:
                findings["S05"].append(
                    f"cue {n}: {cps:.1f} chars/second "
                    f"(max {MAX_CPS:.0f}).")
            if dur_ms < MIN_DUR_MS:
                findings["S06"].append(
                    f"cue {n}: only {dur_ms} ms long "
                    f"(min {MIN_DUR_MS} ms).")
            if dur_ms > MAX_DUR_MS:
                findings["S07"].append(
                    f"cue {n}: {dur_ms} ms long "
                    f"(max {MAX_DUR_MS} ms).")
            if TAG_RE.search(text_joined):
                findings["S11"].append(
                    f"cue {n} contains formatting tags.")
            if prev_text is not None and plain.strip() == prev_text:
                findings["S10"].append(
                    f"cue {n} repeats the previous cue's text.")
            prev_text = plain.strip()
        prev = cue
    return _rows(findings)


def _rows(findings):
    rows = []
    for code, worst, title in ALL_CHECKS:
        hits = findings.get(code, [])
        if not hits:
            status = "PASS"
        elif worst == "ERROR":
            status = "FAIL"
        elif worst == "WARNING":
            status = "WARN"
        else:
            status = "INFO"
        rows.append({"code": code, "severity": worst, "title": title,
                     "status": status, "messages": hits})
    return rows


# ---------------------------------------------------------------------------
# Auto-fix
# ---------------------------------------------------------------------------
def fix_srt(text, full=True):
    """Auto-fix a subtitle file.

    full=True (Pro): every fix below. full=False (Free): renumber,
    drop empty cues, fix overlaps only.
    Returns (fixed_text, applied) where applied is a list of short
    human-readable descriptions of what changed.
    Malformed blocks are dropped (reported, not guessed).
    """
    cues, malformed = parse_srt(text)
    applied = []
    if malformed:
        applied.append(f"Dropped {len(malformed)} malformed block(s).")
    if not cues:
        return "", applied

    # 1. Drop empty cues.
    before = len(cues)
    cues = [c for c in cues
            if " ".join(c["lines"]).strip() != ""]
    if len(cues) < before:
        applied.append(f"Removed {before - len(cues)} empty cue(s).")

    # 2. Strip formatting tags (full only).
    if full:
        changed = 0
        for cue in cues:
            new_lines = [TAG_RE.sub("", ln) for ln in cue["lines"]]
            new_lines = [ln.strip() for ln in new_lines]
            if new_lines != cue["lines"]:
                cue["lines"] = [ln for ln in new_lines if ln != ""]
                changed += 1
        if changed:
            applied.append(f"Stripped formatting tags from {changed} cue(s).")

    # 3. Merge duplicate-text cues into the previous cue (full only).
    if full:
        merged = 0
        kept = []
        for cue in cues:
            plain = TAG_RE.sub("", " ".join(cue["lines"])).strip()
            if kept:
                prev_plain = TAG_RE.sub(
                    "", " ".join(kept[-1]["lines"])).strip()
                if plain and plain == prev_plain:
                    kept[-1]["end"] = cue["end"]
                    merged += 1
                    continue
            kept.append(cue)
        cues = kept
        if merged:
            applied.append(f"Merged {merged} duplicate cue(s).")

    # 4. Split cues that are too long / too fast / too many lines
    #    (full only) and wrap long lines.
    if full:
        cues, n_split = _split_problem_cues(cues)
        if n_split:
            applied.append(f"Split {n_split} cue(s) that were too long, "
                           f"too fast or had too many lines.")
        wrapped = 0
        for cue in cues:
            new_lines = []
            for ln in cue["lines"]:
                new_lines.extend(_wrap_line(ln))
            if new_lines != cue["lines"]:
                cue["lines"] = new_lines
                wrapped += 1
        if wrapped:
            applied.append(f"Wrapped long lines in {wrapped} cue(s) "
                           f"(max {MAX_LINE} chars/line).")

    # 5. Fix durations that are too short and reading speed that is too
    #    fast (full only): extend the end time up to the next cue's
    #    start minus the pad. Splitting a cue does NOT fix reading
    #    speed (it halves text and time together), so CPS is fixed
    #    here by extension, never by splitting.
    if full:
        extended = 0
        for idx, cue in enumerate(cues):
            text = " ".join(cue["lines"])
            if not text.strip():
                continue
            dur = cue["end"] - cue["start"]
            need = max(MIN_DUR_MS,
                       len(text) / MAX_CPS * 1000 + CPS_MARGIN_MS)
            if dur < need:
                limit = (cues[idx + 1]["start"] - OVERLAP_PAD_MS
                         if idx + 1 < len(cues) else
                         cue["start"] + MAX_DUR_MS)
                new_end = min(cue["start"] + need, limit)
                if new_end > cue["end"]:
                    cue["end"] = int(new_end)
                    extended += 1
        if extended:
            applied.append(f"Extended {extended} cue(s) that were too "
                           f"short or too fast to read.")

    # 6. Fix overlaps and too-small gaps, in time order.
    fixed, n_overlap = _fix_overlaps(cues)
    cues = fixed
    if n_overlap:
        applied.append(f"Fixed {n_overlap} overlap(s)/gap(s).")

    # 7. Renumber is implicit in render_srt.
    return render_srt(cues), applied


def _wrap_line(line):
    """Split one line into <= MAX_LINE chunks at word boundaries."""
    if len(line) <= MAX_LINE:
        return [line]
    words = line.split(" ")
    out = []
    cur = ""
    for word in words:
        if not cur:
            cur = word
        elif len(cur) + 1 + len(word) <= MAX_LINE:
            cur += " " + word
        else:
            out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    # A single over-long word is hard-split.
    final = []
    for chunk in out:
        while len(chunk) > MAX_LINE:
            final.append(chunk[:MAX_LINE])
            chunk = chunk[MAX_LINE:]
        if chunk:
            final.append(chunk)
    return final


def _split_cue_at(cue, frac=0.5):
    """Split one cue into two at a time fraction; text is split at the
    nearest word boundary to the same fraction. Returns [cue1, cue2]."""
    words = " ".join(cue["lines"]).split(" ")
    if len(words) < 2:
        return [cue]
    cut = max(1, int(len(words) * frac))
    part1 = " ".join(words[:cut])
    part2 = " ".join(words[cut:])
    mid = cue["start"] + int((cue["end"] - cue["start"]) * frac)
    # Keep a small gap between the two halves.
    end1 = max(cue["start"] + MIN_KEPT_DUR_MS, mid - MIN_GAP_MS // 2)
    start2 = min(cue["end"] - MIN_KEPT_DUR_MS, mid + MIN_GAP_MS // 2)
    if start2 <= end1:
        return [cue]
    first = {"num": cue["num"], "start": cue["start"], "end": end1,
             "lines": _wrap_line(part1), "line_no": cue["line_no"]}
    second = {"num": cue["num"], "start": start2, "end": cue["end"],
              "lines": _wrap_line(part2), "line_no": cue["line_no"]}
    return [first, second]


def _split_problem_cues(cues):
    """Split cues that violate duration or line-count rules.
    Reading speed is NOT fixed by splitting (it halves text and time
    together), so CPS is handled by extension in fix_srt step 5.
    Returns (new_cues, split_count)."""
    out = []
    split_count = 0
    for cue in cues:
        text = " ".join(cue["lines"])
        dur_ms = cue["end"] - cue["start"]
        needs = (dur_ms > MAX_DUR_MS
                 or len(cue["lines"]) > MAX_LINES)
        if needs and len(text.split(" ")) >= 2:
            parts = _split_cue_at(cue)
            if len(parts) == 2:
                out.extend(parts)
                split_count += 1
                continue
        out.append(cue)
    return out, split_count


def _fix_overlaps(cues):
    """Walk cues in time order; clamp each previous end to the next
    start minus the pad when they overlap or the gap is too small.
    Returns (cues, fix_count)."""
    cues = sorted(cues, key=lambda c: c["start"])
    fixed = 0
    for i in range(len(cues) - 1):
        cur, nxt = cues[i], cues[i + 1]
        gap = nxt["start"] - cur["end"]
        if gap < MIN_GAP_MS:
            new_end = nxt["start"] - OVERLAP_PAD_MS
            # Never shrink the current cue below the kept minimum; if
            # clamping would, shift the next cue later instead.
            if new_end - cur["start"] >= MIN_KEPT_DUR_MS:
                cur["end"] = new_end
            else:
                nxt["start"] = cur["end"] + OVERLAP_PAD_MS
                if nxt["end"] <= nxt["start"]:
                    nxt["end"] = nxt["start"] + MIN_KEPT_DUR_MS
            fixed += 1
    return cues, fixed
