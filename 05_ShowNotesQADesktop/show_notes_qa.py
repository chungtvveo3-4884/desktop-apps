#!/usr/bin/env python3
"""Podcast Show Notes QA Checker — sample v1.0 (offline, stdlib only).

Checks a plain-text show-notes file and reports problems a human editor
would fix before publishing: timestamp/chapter rules, link problems, and
short or missing summary/title fields.

Usage:
    python3 show_notes_qa.py notes.txt [--report report.txt]

Input format (plain text):
    - Optional first line:  Title: <episode title>
    - One summary paragraph (or more) before the timestamps.
    - Timestamps start a line, e.g.  (00:00) Intro  or  00:00 Intro
      (a bullet "- " in front is also accepted).
    - Links anywhere in the text, e.g. https://example.com/page

Exit code: 0 = no errors (warnings allowed), 1 = at least one error.
Limitations (v1, stated honestly): runs fully offline — it does NOT open
links to check they are alive, it does NOT listen to audio to verify a
timestamp matches the content, and it only recognises timestamps that
start a line. English-focused wording; the checks themselves work on any
language text.
"""

import argparse
import re
import sys

TS_RE = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?\(?(\d{1,2}):(\d{2})(?::(\d{2}))?\)?"
    r"(?:\s+(.*))?$"
)
URL_RE = re.compile(r"https?://[^\s\)\]\}<>\"'']+|www\.[^\s\)\]\}<>\"'']+")
PLACEHOLDER_DOMAINS = {
    "example.com", "example.org", "example.net", "test.com",
    "mysite.com", "yoursite.com", "site.com", "domain.com",
}
PLACEHOLDER_TEXT_RE = re.compile(
    r"\[(link|insert link[^\]]*|your link[^\]]*)\]", re.IGNORECASE
)


def parse_timestamp(match):
    """Return (seconds, has_hours, parenthesised) or None for bad values."""
    a, b, c = match.group(1), match.group(2), match.group(3)
    if c is not None:  # HH:MM:SS
        h, m, s = int(a), int(b), int(c)
        if m >= 60 or s >= 60:
            return None
        return h * 3600 + m * 60 + s, True
    m, s = int(a), int(b)
    if s >= 60:
        return None
    return m * 60 + s, False


def fmt_seconds(total):
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def check(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    findings = []  # (severity, code, line_no, message)

    def add(sev, code, line_no, msg):
        findings.append((sev, code, line_no, msg))

    title = None
    ts_entries = []  # (line_no, seconds, has_hours, paren, label)
    links = []  # (line_no, url)
    body_start = 0
    for i, line in enumerate(lines, start=1):
        if i == 1 and line.strip().lower().startswith("title:"):
            title = line.split(":", 1)[1].strip()
            body_start = 1
            continue
        m = TS_RE.match(line)
        if m and (m.group(4) is not None or line.strip().rstrip(")").endswith(
                (m.group(1) + ":" + m.group(2)))):
            # A timestamp line: either it has a label, or the whole line
            # is just the timestamp (label missing).
            parsed = parse_timestamp(m)
            label = (m.group(4) or "").strip()
            paren = line.strip().startswith("(")
            if parsed is None:
                add("ERROR", "T07", i,
                    f"Invalid time value '{m.group(0).strip()}' "
                    "(seconds, or minutes in HH:MM:SS, must be under 60).")
            else:
                seconds, has_hours = parsed
                ts_entries.append((i, seconds, has_hours, paren, label))
                if not label:
                    add("WARNING", "T08", i,
                        "Timestamp has no label text after it.")
            continue
        for url in URL_RE.findall(line):
            links.append((i, url.rstrip(".,;:")))
        if PLACEHOLDER_TEXT_RE.search(line):
            add("WARNING", "L02", i,
                "Placeholder link text found (e.g. [link]) — replace "
                "with a real URL before publishing.")

    # ---- Timestamp checks ----
    if not ts_entries:
        add("ERROR", "T01", 0,
            "No timestamps found — chapters/timestamps section is missing.")
    else:
        first_no, first_sec, _, _, _ = ts_entries[0]
        if first_sec != 0:
            add("ERROR", "T02", first_no,
                f"First timestamp is {fmt_seconds(first_sec)}, not 00:00 — "
                "YouTube chapters require the list to start at 0:00.")
        prev = None
        seen = {}
        for line_no, sec, _, _, _ in ts_entries:
            if prev is not None and sec < prev[1]:
                add("ERROR", "T03", line_no,
                    f"Timestamp {fmt_seconds(sec)} goes backwards after "
                    f"{fmt_seconds(prev[1])} (line {prev[0]}).")
            if sec in seen:
                add("ERROR", "T04", line_no,
                    f"Duplicate timestamp {fmt_seconds(sec)} "
                    f"(first used on line {seen[sec]}).")
            else:
                seen[sec] = line_no
            prev = (line_no, sec)
        if len({e[2] for e in ts_entries}) > 1:
            add("WARNING", "T05", 0,
                "Mixed timestamp formats (some MM:SS, some HH:MM:SS) — "
                "use one format for the whole episode.")
        if len({e[3] for e in ts_entries}) > 1:
            add("WARNING", "T06", 0,
                "Mixed timestamp styles (some (00:00), some bare 00:00) — "
                "pick one style for the whole episode.")

    # ---- Link checks ----
    seen_links = {}
    for line_no, url in links:
        domain = re.sub(r"^https?://", "", url).split("/")[0].lower()
        domain = domain[4:] if domain.startswith("www.") else domain
        if "." not in domain or domain.startswith(".") or ".." in domain:
            add("ERROR", "L01", line_no,
                f"Malformed URL '{url}' (domain looks incomplete).")
        elif domain in PLACEHOLDER_DOMAINS or "example" in domain \
                or "your-link" in domain or "insert-link" in domain:
            add("WARNING", "L02", line_no,
                f"Placeholder link '{url}' — replace with a real URL.")
        if url in seen_links:
            add("WARNING", "L03", line_no,
                f"Duplicate link '{url}' (first used on line "
                f"{seen_links[url]}).")
        else:
            seen_links[url] = line_no
    if not links:
        add("INFO", "L04", 0,
            "No links found — consider adding guest/resource links.")

    # ---- Summary / title checks ----
    text_lines = lines[body_start:]
    first_ts_line = ts_entries[0][0] if ts_entries else len(lines) + 1
    intro = " ".join(
        ln for ln in text_lines[: max(0, first_ts_line - 1 - body_start)]
        if ln.strip()
    )
    total_words = len(" ".join(lines).split())
    if total_words < 100:
        add("WARNING", "S01", 0,
            f"Show notes are short ({total_words} words) — aim for at "
            "least 100 words so listeners and search can find the episode.")
    if ts_entries and len(intro.split()) < 30:
        add("WARNING", "S02", 0,
            f"Summary before the timestamps is very short "
            f"({len(intro.split())} words) — add a 2–3 sentence summary "
            "of what the episode is actually about.")
    if title is None:
        add("INFO", "S04", 0,
            "No 'Title:' line found — title check skipped.")
    elif len(title) > 100:
        add("WARNING", "S03", 1,
            f"Title is {len(title)} characters — titles over ~100 "
            "characters get truncated in most podcast apps.")

    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Podcast Show Notes QA Checker")
    ap.add_argument("notes", help="plain-text show notes file")
    ap.add_argument("--report", help="also write the report to this file")
    args = ap.parse_args(argv)

    try:
        findings = check(args.notes)
    except FileNotFoundError:
        print(f"File not found: {args.notes}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"Not a readable text file: {args.notes}", file=sys.stderr)
        return 2

    errors = sum(1 for f in findings if f[0] == "ERROR")
    warnings = sum(1 for f in findings if f[0] == "WARNING")
    infos = sum(1 for f in findings if f[0] == "INFO")

    out = [f"Show Notes QA — {args.notes}",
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
