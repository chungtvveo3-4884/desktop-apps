#!/usr/bin/env python3
"""Podcast Show Notes QA Checker — Desktop Edition (v1.0).

A small offline Windows desktop app (Python 3, stdlib tkinter only) that
wraps the proven show_notes_qa.py engine (16 checks: T01-T08, L01-L04,
S01-S04). No network, no account, no data leaves the machine.

Free vs Pro:
    Free runs the 8 core checks only.
    Pro ($9.99 one-time) unlocks all 16 checks.
    Licence is an offline key file: the app looks for licence.txt next to
    this script (or next to the .exe). A valid key is 16 characters,
    "SHOWNOTES-" + 8 hex chars whose digit values sum to a multiple of 16.
    Real keys are issued manually after purchase (see README.md).

Run:
    python3 app.py
"""

import os
import re
import sys
import tempfile

# The engine module lives next to this file (bundled copy of the v1.0 CLI).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import show_notes_qa  # noqa: E402

APP_TITLE = "Podcast Show Notes QA Checker"
PRO_PRICE = "$9.99"

# ---------------------------------------------------------------------------
# Check registry: (code, worst severity, short title)
# Severity is the worst a check can report: ERROR, WARNING, or INFO.
# ---------------------------------------------------------------------------
ALL_CHECKS = [
    ("T01", "ERROR", "No timestamps found"),
    ("T02", "ERROR", "First timestamp is not 00:00"),
    ("T03", "ERROR", "Timestamps go backwards"),
    ("T04", "ERROR", "Duplicate timestamps"),
    ("T05", "WARNING", "Mixed timestamp formats (MM:SS and HH:MM:SS)"),
    ("T06", "WARNING", "Mixed timestamp styles ((00:00) and bare 00:00)"),
    ("T07", "ERROR", "Invalid time value (seconds/minutes >= 60)"),
    ("T08", "WARNING", "Timestamp has no label text"),
    ("L01", "ERROR", "Malformed URL"),
    ("L02", "WARNING", "Placeholder link (example.com, [link], ...)"),
    ("L03", "WARNING", "Duplicate link"),
    ("L04", "INFO", "No links found"),
    ("S01", "WARNING", "Show notes under 100 words"),
    ("S02", "WARNING", "Summary before timestamps under 30 words"),
    ("S03", "WARNING", "Title over ~100 characters"),
    ("S04", "INFO", "No 'Title:' line found"),
]

# Free edition runs these 8 core checks only.
FREE_CHECKS = ["T01", "T02", "T03", "T04", "T07", "L01", "S01", "S02"]

KEY_RE = re.compile(r"^SHOWNOTES-[0-9A-F]{8}$")


def validate_key(key):
    """True if key matches SHOWNOTES-XXXXXXXX and the hex digits sum to
    a multiple of 16. The check is case-insensitive on input."""
    if not key:
        return False
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    hexpart = key[len("SHOWNOTES-"):]
    return sum(int(c, 16) for c in hexpart) % 16 == 0


def licence_path():
    """licence.txt next to this script (or next to the frozen .exe)."""
    base = os.path.dirname(os.path.abspath(sys.argv[0]))
    return os.path.join(base, "licence.txt")


def load_licence_key():
    """Return the stored key string, or '' if there is none."""
    for path in (licence_path(), os.path.join(os.getcwd(), "licence.txt")):
        try:
            with open(path, encoding="utf-8") as f:
                key = f.read().strip()
            if key:
                return key
        except (OSError, UnicodeDecodeError):
            continue
    return ""


def save_licence_key(key):
    with open(licence_path(), "w", encoding="utf-8") as f:
        f.write(key.strip().upper() + "\n")


def is_pro():
    return validate_key(load_licence_key())


def active_checks(pro):
    """Check codes the current edition runs, in display order."""
    wanted = ALL_CHECKS if pro else [c for c in ALL_CHECKS if c[0] in FREE_CHECKS]
    return [c[0] for c in wanted]


def run_checks(text, pro):
    """Run the engine on `text` (str). Returns (rows, score, total).

    rows: list of dicts {code, severity, title, status, messages}.
    status is PASS / WARN / FAIL / INFO. Score counts checks with no
    ERROR or WARNING finding (INFO notes do not count against the score).
    """
    with tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp.write(text)
        tmp_path = tmp.name
    try:
        findings = show_notes_qa.check(tmp_path)
    finally:
        os.unlink(tmp_path)

    by_code = {}
    for sev, code, line_no, msg in findings:
        loc = f"line {line_no}" if line_no else "whole file"
        by_code.setdefault(code, []).append((sev, f"({loc}) {msg}"))

    rows = []
    passed = 0
    for code, worst, title in ALL_CHECKS:
        if code not in active_checks(pro):
            continue
        hits = by_code.get(code, [])
        if not hits:
            status = "PASS"
            passed += 1
        else:
            sevs = [s for s, _ in hits]
            if "ERROR" in sevs:
                status = "FAIL"
            elif "WARNING" in sevs:
                status = "WARN"
            else:
                status = "INFO"
                passed += 1  # info notes are advisory, not failures
        rows.append({
            "code": code,
            "severity": worst,
            "title": title,
            "status": status,
            "messages": [m for _, m in hits],
        })
    total = len(active_checks(pro))
    return rows, passed, total


def report_text(text, rows, passed, total, pro):
    """Plain-text report (same shape as the CLI v1.0 report)."""
    lines = [f"{APP_TITLE} — QA Report",
             f"Edition: {'Pro (16 checks)' if pro else 'Free (8 core checks)'}",
             f"Score: {passed}/{total} checks passed", ""]
    for row in rows:
        lines.append(f"[{row['status']}] {row['code']} — {row['title']}")
        for msg in row["messages"]:
            lines.append(f"    {msg}")
    lines.append("")
    lines.append("Result: " + ("FAIL — errors found, fix before publishing."
                               if any(r["status"] == "FAIL" for r in rows)
                               else "PASS — no errors (warnings are advisory)."))
    return "\n".join(lines) + "\n"


def report_html(text, rows, passed, total, pro):
    """Minimal standalone HTML report."""
    import html as htmlmod
    rows_html = "".join(
        "<tr><td>{status}</td><td>{code}</td><td>{title}</td><td>{msgs}</td></tr>".format(
            status=row["status"], code=row["code"],
            title=htmlmod.escape(row["title"]),
            msgs="<br>".join(htmlmod.escape(m) for m in row["messages"]) or "&mdash;")
        for row in rows)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{APP_TITLE} — QA Report</title>
<style>body{{font-family:sans-serif;max-width:900px;margin:2em auto;padding:0 1em}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:6px 8px;text-align:left}}
th{{background:#222;color:#fff}} .FAIL{{color:#b00;font-weight:bold}}
.WARN{{color:#a60;font-weight:bold}} .PASS{{color:#080;font-weight:bold}}</style>
</head><body>
<h1>{APP_TITLE} — QA Report</h1>
<p>Edition: {'Pro (16 checks)' if pro else 'Free (8 core checks)'} &nbsp;|&nbsp; Score: <strong>{passed}/{total}</strong> checks passed</p>
<table><tr><th>Status</th><th>Code</th><th>Check</th><th>Details</th></tr>
{rows_html}
</table>
<p><em>Checked offline. The tool does not open links or listen to audio;
timestamps are only recognised at the start of a line.</em></p>
</body></html>
"""


# ---------------------------------------------------------------------------
# GUI (tkinter stdlib only). All Tk creation lives in main().
# ---------------------------------------------------------------------------
def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

    pro = is_pro()
    state = {"text_path": None, "rows": [], "passed": 0, "total": 0, "pro": pro}

    root = tk.Tk()
    root.title(APP_TITLE + ("  —  Pro" if pro else "  —  Free"))
    root.geometry("900x700")

    # ---- top bar: edition + licence ----
    top = tk.Frame(root)
    top.pack(fill=tk.X, padx=8, pady=6)
    edition_var = tk.StringVar(
        value=("Pro — all 16 checks unlocked" if pro
               else "Free — 8 core checks (Pro unlocks all 16)"))
    tk.Label(top, textvariable=edition_var, font=("TkDefaultFont", 10, "bold")).pack(side=tk.LEFT)

    def refresh_edition():
        state["pro"] = is_pro()
        edition_var.set("Pro — all 16 checks unlocked" if state["pro"]
                        else "Free — 8 core checks (Pro unlocks all 16)")
        root.title(APP_TITLE + ("  —  Pro" if state["pro"] else "  —  Free"))

    def enter_key():
        key = simpledialog.askstring(
            "Enter licence key",
            "Paste your Pro licence key (format SHOWNOTES-XXXXXXXX):",
            parent=root)
        if key is None:
            return
        if validate_key(key):
            save_licence_key(key)
            refresh_edition()
            messagebox.showinfo("Pro unlocked",
                                "Licence key accepted. All 16 checks are now unlocked.")
        else:
            messagebox.showerror(
                "Invalid key",
                "That key does not look valid. It must be SHOWNOTES- followed "
                "by 8 hex characters (0-9, A-F).")

    def buy_pro():
        messagebox.showinfo(
            "Buy Pro — $9.99 one-time",
            "Pro is a one-time $9.99 purchase (no subscription).\n\n"
            "Buy it from the Microsoft Store listing for "
            f"'{APP_TITLE}'. After purchase you receive a licence key "
            "by email — paste it here with 'Enter licence key' and all "
            "16 checks unlock. No account and no internet connection "
            "are needed to use the app.")

    tk.Button(top, text="Enter licence key", command=enter_key).pack(side=tk.RIGHT, padx=2)
    tk.Button(top, text=f"Buy Pro — {PRO_PRICE}", command=buy_pro).pack(side=tk.RIGHT, padx=2)

    # ---- input buttons ----
    btns = tk.Frame(root)
    btns.pack(fill=tk.X, padx=8, pady=4)

    text_widget = scrolledtext.ScrolledText(root, height=12, wrap=tk.WORD)
    text_widget.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

    def load_text(content, path=None):
        text_widget.delete("1.0", tk.END)
        text_widget.insert("1.0", content)
        state["text_path"] = path

    def import_file():
        path = filedialog.askopenfilename(
            title="Import show notes",
            filetypes=[("Text files", "*.txt *.md"), ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                load_text(f.read(), path)
        except (OSError, UnicodeDecodeError):
            messagebox.showerror("Cannot read file",
                                 f"Could not read {path} as UTF-8 text.")

    def load_sample(name):
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, name)
        try:
            with open(path, encoding="utf-8") as f:
                load_text(f.read(), path)
        except OSError:
            messagebox.showerror("Sample missing", f"Could not read {path}.")

    tk.Button(btns, text="Import File (.txt/.md)", command=import_file).pack(side=tk.LEFT, padx=2)
    tk.Button(btns, text="Load Sample (good)",
              command=lambda: load_sample("sample_good.txt")).pack(side=tk.LEFT, padx=2)
    tk.Button(btns, text="Load Sample (bad)",
              command=lambda: load_sample("sample_bad.txt")).pack(side=tk.LEFT, padx=2)
    tk.Button(btns, text="Clear",
              command=lambda: load_text("")).pack(side=tk.LEFT, padx=2)

    # ---- big check button + score ----
    check_frame = tk.Frame(root)
    check_frame.pack(fill=tk.X, padx=8, pady=6)
    score_var = tk.StringVar(value="No check run yet.")
    progress = ttk.Progressbar(check_frame, length=300, maximum=16)
    progress.pack(side=tk.RIGHT, padx=6)
    tk.Label(check_frame, textvariable=score_var,
             font=("TkDefaultFont", 11, "bold")).pack(side=tk.RIGHT)

    # ---- results table ----
    cols = ("status", "code", "check", "details")
    tree = ttk.Treeview(root, columns=cols, show="headings", height=12)
    tree.heading("status", text="Status")
    tree.heading("code", text="Code")
    tree.heading("check", text="Check")
    tree.heading("details", text="Details")
    tree.column("status", width=70, anchor=tk.CENTER)
    tree.column("code", width=60, anchor=tk.CENTER)
    tree.column("check", width=280)
    tree.column("details", width=450)
    tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
    for tag, fg in (("FAIL", "#b00000"), ("WARN", "#9a6a00"),
                    ("PASS", "#007000"), ("INFO", "#0055aa")):
        tree.tag_configure(tag, foreground=fg)

    def do_check():
        text = text_widget.get("1.0", tk.END)
        if not text.strip():
            messagebox.showwarning("Nothing to check",
                                   "Paste show notes or import a file first.")
            return
        rows, passed, total = run_checks(text, state["pro"])
        state.update(rows=rows, passed=passed, total=total)
        for item in tree.get_children():
            tree.delete(item)
        for row in rows:
            details = " ; ".join(row["messages"]) if row["messages"] else "OK"
            tree.insert("", tk.END,
                        values=(row["status"], row["code"], row["title"], details),
                        tags=(row["status"],))
        progress.config(maximum=total)
        progress.config(value=passed)
        score_var.set(f"Score: {passed}/{total} checks passed"
                      + ("" if state["pro"] else "  (Free: 8 core checks — Pro unlocks 16)"))

    tk.Button(check_frame, text="Check Notes", command=do_check,
              font=("TkDefaultFont", 12, "bold"),
              bg="#1f6feb", fg="white", padx=18, pady=6).pack(side=tk.LEFT)

    # ---- export buttons ----
    exp = tk.Frame(root)
    exp.pack(fill=tk.X, padx=8, pady=6)

    def export(kind):
        if not state["rows"]:
            messagebox.showwarning("Nothing to export", "Run a check first.")
            return
        text = text_widget.get("1.0", tk.END)
        if kind == "txt":
            content = report_text(text, state["rows"], state["passed"],
                                  state["total"], state["pro"])
            path = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text report", "*.txt")])
        else:
            content = report_html(text, state["rows"], state["passed"],
                                  state["total"], state["pro"])
            path = filedialog.asksaveasfilename(
                defaultextension=".html",
                filetypes=[("HTML report", "*.html")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            messagebox.showinfo("Exported", f"Report saved to:\n{path}")
        except OSError as e:
            messagebox.showerror("Export failed", str(e))

    tk.Button(exp, text="Export Report (HTML)",
              command=lambda: export("html")).pack(side=tk.LEFT, padx=2)
    tk.Button(exp, text="Export Report (TXT)",
              command=lambda: export("txt")).pack(side=tk.LEFT, padx=2)
    tk.Label(exp, text="Offline — nothing you paste or import leaves this computer.",
             fg="gray").pack(side=tk.RIGHT)

    # -- screenshot demo mode (for Store screenshots; not part of normal use)
    # Usage: python3 app.py --screenshot out.png [sample_good.txt|sample_bad.txt]
    # Needs mss (pip install mss) and an X server (e.g. Xvfb on Linux).
    if "--screenshot" in sys.argv:
        _idx = sys.argv.index("--screenshot")
        _out = sys.argv[_idx + 1]
        _sample = (sys.argv[_idx + 2] if len(sys.argv) > _idx + 2
                   else "sample_good.txt")
        root.geometry("1280x800")

        def _demo():
            load_sample(_sample)
            do_check()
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
