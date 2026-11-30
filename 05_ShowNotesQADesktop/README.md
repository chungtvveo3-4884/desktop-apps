# Podcast Show Notes QA Checker — Desktop Edition

A small offline Windows desktop app that checks podcast show notes before
you publish: timestamp/chapter rules, link problems, and short or missing
summary/title fields. It wraps the proven `show_notes_qa.py` engine (16
checks: T01–T08, L01–L04, S01–S04), Python 3 standard library only.
No network, no account, nothing you paste or import leaves your computer.

## Run it

```bash
python app.py
```

Requires Python 3.8+ with tkinter (ships with standard Python on Windows).

1. **Import File** (.txt / .md) or paste your show notes into the text box
   (or try **Load Sample (good)** / **Load Sample (bad)**).
2. Click the big **Check Notes** button.
3. Read the results table: one row per check — PASS / WARN / FAIL / INFO —
   plus the score bar (e.g. 14/16 passed).
4. **Export Report (HTML)** or **Export Report (TXT)** to save the results.

## The 16 checks

| Code | Level | What it checks |
|------|-------|----------------|
| T01 | Error | No timestamps found |
| T02 | Error | First timestamp is not 00:00 (YouTube chapters must start at 0:00) |
| T03 | Error | Timestamps go backwards |
| T04 | Error | Duplicate timestamps |
| T05 | Warning | Mixed formats (MM:SS and HH:MM:SS) |
| T06 | Warning | Mixed styles ((00:00) and bare 00:00) |
| T07 | Error | Invalid time value (seconds/minutes ≥ 60) |
| T08 | Warning | Timestamp has no label text |
| L01 | Error | Malformed URL |
| L02 | Warning | Placeholder link (example.com, [link], …) |
| L03 | Warning | Duplicate link |
| L04 | Note | No links found |
| S01 | Warning | Show notes under 100 words |
| S02 | Warning | Summary before timestamps under 30 words |
| S03 | Warning | Title over ~100 characters |
| S04 | Note | No `Title:` line found |

Input format: optional first line `Title: <episode title>`, a summary
paragraph, then timestamps starting a line, e.g. `(00:00) Intro` or
`00:00 Intro` (a leading `- ` bullet is also accepted). Links anywhere.

## Free vs Pro

- **Free** runs the 8 core checks only: T01, T02, T03, T04, T07, L01, S01, S02.
- **Pro ($9.99 one-time, no subscription)** unlocks all 16 checks.

Pro is unlocked with an offline licence key. The app looks for a file
named `licence.txt` next to the script (or next to the .exe). A valid key
is 16 characters: `SHOWNOTES-` + 8 hex characters (0–9, A–F) whose digit
values sum to a multiple of 16. You can also paste a key with the
**Enter licence key** button in the app.

**Real keys are issued manually after purchase** — buy Pro from the
Microsoft Store listing and the key is sent to you by email. There is no
server, no activation call, and no account. The checksum is a light
offline check, not copy protection: it stops casual sharing, it does not
stop a determined user from generating a key. That is a deliberate
trade-off for a $9.99 offline tool with no backend to run.

## Build a Windows .exe (on Windows)

```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name "ShowNotesQA" app.py
```

Copy `show_notes_qa.py`, `sample_good.txt`, `sample_bad.txt` next to the
exe (PyInstaller `--onefile` users: add
`--add-data "show_notes_qa.py;." --add-data "sample_good.txt;." --add-data "sample_bad.txt;."`).
The licence file `licence.txt` goes next to the exe; the app also checks
the current working directory.

## Package as MSIX for the Microsoft Store

1. Build the .exe as above (or use `dotnet`/`MakeAppx` directly).
2. Create an MSIX package with the **MSIX Packaging Tool** (free from the
   Microsoft Store) or `MakeAppx.exe` from the Windows SDK:
   - Package name: a reverse-domain name you own, e.g. `com.blueTran.ShowNotesQA`
   - Publisher: must match your Store developer account identity.
   - Entry point: `ShowNotesQA.exe`.
3. Submit the .msixbundle in Partner Center. **Microsoft signs the
   package on submission** — you do not need to buy a code-signing
   certificate.
4. Store listing copy is in `STORE_LISTING.md` (title, 150-word
   description, keywords, $9.99 one-time price).

## Honest limitations (same as the v1.0 engine)

- Does NOT open links to check they are alive (fully offline).
- Does NOT listen to audio to verify a timestamp matches the content.
- Only recognises timestamps that start a line.
- The 100-word / 30-word / 100-character thresholds are practical
  guidelines, not any platform's rules.

## Files

| File | What it is |
|------|------------|
| `app.py` | The desktop app (tkinter GUI) |
| `show_notes_qa.py` | The check engine (bundled copy of the v1.0 CLI, logic unchanged) |
| `sample_good.txt` | Sample notes that pass clean |
| `sample_bad.txt` | Sample notes with planted errors (5 errors + 6 warnings) |
| `requirements.txt` | Stdlib only — nothing to install |
| `STORE_LISTING.md` | Microsoft Store listing copy |
