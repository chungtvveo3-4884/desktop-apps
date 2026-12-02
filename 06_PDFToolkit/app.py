#!/usr/bin/env python3
"""Offline PDF Toolkit Pro — Desktop Edition (v1.0).

A small offline Windows desktop app (Python 3, tkinter + pypdf only)
for everyday PDF jobs: merge, split, optimize, extract text, rotate,
and a 10-point QA check. No network, no account, no data leaves the
machine.

Free vs Pro:
    Free runs Merge, Split and Info + QA (4 core checks) only.
    Pro ($9.99 one-time) unlocks Optimize, Extract Text, Rotate,
    Batch-folder mode and all 10 QA checks.
    Licence is an offline key file: the app looks for licence.txt next
    to this script (or next to the .exe). A valid key is
    "PDFTOOL-" + 8 hex chars whose digit values sum to a multiple of 16.
    Real keys are issued manually after purchase (see README.md).

Run:
    python3 app.py
    python3 app.py --screenshot out.png [good|bad]   (Store screenshots)
"""

import os
import re
import sys

# The engine module lives next to this file.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_toolkit as eng  # noqa: E402

APP_TITLE = "Offline PDF Toolkit Pro"
PRO_PRICE = "$9.99"

KEY_RE = re.compile(r"^PDFTOOL-[0-9A-F]{8}$")


def validate_key(key):
    """True if key matches PDFTOOL-XXXXXXXX and the hex digits sum to
    a multiple of 16. The check is case-insensitive on input."""
    if not key:
        return False
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    hexpart = key[len("PDFTOOL-"):]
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


OPS = [
    ("merge", "Merge PDFs into one", True),
    ("split", "Split PDF (per page / range / every N)", True),
    ("info", "Info + QA check (10 checks)", True),
    ("optimize", "Optimize (rebuild, strip metadata)", False),
    ("extract", "Extract text to .txt", False),
    ("rotate", "Rotate pages (90/180/270)", False),
]


def op_label(code):
    for c, label, _free in OPS:
        if c == code:
            return label
    return code


def report_text(rows, passed, total, pro):
    """Plain-text QA report."""
    lines = [f"{APP_TITLE} — QA Report",
             f"Edition: {'Pro (10 checks)' if pro else 'Free (4 core checks)'}",
             f"Score: {passed}/{total} checks passed", ""]
    for row in rows:
        lines.append(f"[{row['status']}] {row['code']} — {row['title']}")
        for msg in row["messages"]:
            lines.append(f"    {msg}")
    lines.append("")
    lines.append("Result: " + ("FAIL — errors found."
                               if any(r["status"] == "FAIL" for r in rows)
                               else "PASS — no errors (warnings are advisory)."))
    return "\n".join(lines) + "\n"


def report_html(rows, passed, total, pro):
    """Minimal standalone HTML QA report."""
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
<p>Edition: {'Pro (10 checks)' if pro else 'Free (4 core checks)'} &nbsp;|&nbsp; Score: <strong>{passed}/{total}</strong> checks passed</p>
<table><tr><th>Status</th><th>Code</th><th>Check</th><th>Details</th></tr>
{rows_html}
</table>
<p><em>Checked offline. Nothing leaves this computer.</em></p>
</body></html>
"""


# ---------------------------------------------------------------------------
# GUI (tkinter stdlib only). All Tk creation lives in main().
# ---------------------------------------------------------------------------
def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

    pro = is_pro()
    state = {"files": [], "rows": [], "passed": 0, "total": 0, "pro": pro,
             "batch_folder": "", "out_dir": ""}

    root = tk.Tk()
    root.title(APP_TITLE + ("  —  Pro" if pro else "  —  Free"))
    root.geometry("900x700")

    # ---- top bar: edition + licence ----
    top = tk.Frame(root)
    top.pack(fill=tk.X, padx=8, pady=6)
    edition_var = tk.StringVar(
        value=("Pro — all operations + 10 checks unlocked" if pro
               else "Free — Merge, Split, Info + 4 core checks (Pro unlocks all)"))
    tk.Label(top, textvariable=edition_var,
             font=("TkDefaultFont", 10, "bold")).pack(side=tk.LEFT)

    def refresh_edition():
        state["pro"] = is_pro()
        edition_var.set("Pro — all operations + 10 checks unlocked" if state["pro"]
                        else "Free — Merge, Split, Info + 4 core checks (Pro unlocks all)")
        root.title(APP_TITLE + ("  —  Pro" if state["pro"] else "  —  Free"))
        refresh_op_list()

    def enter_key():
        key = simpledialog.askstring(
            "Enter licence key",
            "Paste your Pro licence key (format PDFTOOL-XXXXXXXX):",
            parent=root)
        if key is None:
            return
        if validate_key(key):
            save_licence_key(key)
            refresh_edition()
            messagebox.showinfo(
                "Pro unlocked",
                "Licence key accepted. All operations and all 10 checks "
                "are now unlocked.")
        else:
            messagebox.showerror(
                "Invalid key",
                "That key does not look valid. It must be PDFTOOL- followed "
                "by 8 hex characters (0-9, A-F).")

    def buy_pro():
        messagebox.showinfo(
            "Buy Pro — $9.99 one-time",
            "Pro is a one-time $9.99 purchase (no subscription).\n\n"
            "Buy it from the Microsoft Store listing for "
            f"'{APP_TITLE}'. After purchase you receive a licence key "
            "by email — paste it here with 'Enter licence key' and "
            "everything unlocks. No account and no internet connection "
            "are needed to use the app.")

    tk.Button(top, text="Enter licence key", command=enter_key).pack(side=tk.RIGHT, padx=2)
    tk.Button(top, text=f"Buy Pro — {PRO_PRICE}", command=buy_pro).pack(side=tk.RIGHT, padx=2)

    # ---- file list ----
    files_frame = tk.LabelFrame(root, text="PDF files (in merge order)")
    files_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
    listbox = tk.Listbox(files_frame, height=6)
    listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

    def refresh_listbox():
        listbox.delete(0, tk.END)
        for path in state["files"]:
            listbox.insert(tk.END, os.path.basename(path))

    def add_files():
        paths = filedialog.askopenfilenames(
            title="Add PDF files",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
        for path in paths:
            if path not in state["files"]:
                state["files"].append(path)
        refresh_listbox()

    def remove_selected():
        sel = listbox.curselection()
        if not sel:
            return
        del state["files"][sel[0]]
        refresh_listbox()

    def move_selected(delta):
        sel = listbox.curselection()
        if not sel:
            return
        i = sel[0]
        j = i + delta
        if 0 <= j < len(state["files"]):
            state["files"][i], state["files"][j] = \
                state["files"][j], state["files"][i]
            refresh_listbox()
            listbox.selection_set(j)

    def load_sample(name):
        here = os.path.dirname(os.path.abspath(__file__))
        exe_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
        candidates = [os.path.join(here, "samples", name),
                      os.path.join(exe_dir, "samples", name),
                      os.path.join(exe_dir, name),
                      os.path.join(os.getcwd(), "samples", name)]
        for path in candidates:
            if os.path.isfile(path):
                if path not in state["files"]:
                    state["files"].append(path)
                    refresh_listbox()
                return
        messagebox.showerror("Sample missing",
                             f"Could not find {name} next to the app.")

    file_btns = tk.Frame(files_frame)
    file_btns.pack(fill=tk.X, padx=4, pady=2)
    tk.Button(file_btns, text="Add PDFs...", command=add_files).pack(side=tk.LEFT, padx=2)
    tk.Button(file_btns, text="Remove", command=remove_selected).pack(side=tk.LEFT, padx=2)
    tk.Button(file_btns, text="Move up", command=lambda: move_selected(-1)).pack(side=tk.LEFT, padx=2)
    tk.Button(file_btns, text="Move down", command=lambda: move_selected(1)).pack(side=tk.LEFT, padx=2)
    tk.Button(file_btns, text="Load sample (good)",
              command=lambda: load_sample("sample_good.pdf")).pack(side=tk.LEFT, padx=2)
    tk.Button(file_btns, text="Load sample (bad)",
              command=lambda: load_sample("sample_bad.pdf")).pack(side=tk.LEFT, padx=2)
    tk.Button(file_btns, text="Clear",
              command=lambda: (state["files"].clear(), refresh_listbox())).pack(side=tk.LEFT, padx=2)

    # ---- operation picker ----
    op_frame = tk.LabelFrame(root, text="Operation")
    op_frame.pack(fill=tk.X, padx=8, pady=4)
    op_var = tk.StringVar(value="merge")
    op_radios = {}
    for idx, (code, label, free) in enumerate(OPS):
        text = label + ("" if free else "  [Pro]")
        rb = tk.Radiobutton(op_frame, text=text, variable=op_var, value=code)
        rb.grid(row=idx // 3, column=idx % 3, sticky=tk.W, padx=4, pady=2)
        op_radios[code] = rb

    def refresh_op_list():
        for code, _label, free in OPS:
            op_radios[code].config(
                state=tk.NORMAL if (free or state["pro"]) else tk.DISABLED)
        if op_var.get() not in eng.FREE_OPS and not state["pro"]:
            op_var.set("merge")

    # ---- options row: split / rotate / batch / output ----
    opt = tk.Frame(root)
    opt.pack(fill=tk.X, padx=8, pady=4)
    tk.Label(opt, text="Split:").pack(side=tk.LEFT)
    split_mode = tk.StringVar(value="each")
    ttk.Combobox(opt, textvariable=split_mode, width=14,
                 values=["each", "range", "every"],
                 state="readonly").pack(side=tk.LEFT, padx=2)
    split_entry = tk.Entry(opt, width=12)
    split_entry.insert(0, "1-3,5")
    split_entry.pack(side=tk.LEFT, padx=2)
    tk.Label(opt, text="Rotate:").pack(side=tk.LEFT, padx=(8, 0))
    rot_var = tk.StringVar(value="90")
    ttk.Combobox(opt, textvariable=rot_var, width=6,
                 values=["90", "180", "270"],
                 state="readonly").pack(side=tk.LEFT, padx=2)
    batch_var = tk.BooleanVar(value=False)
    tk.Checkbutton(opt, text="Batch folder [Pro]", variable=batch_var).pack(side=tk.LEFT, padx=8)
    tk.Label(opt, text="Output folder:").pack(side=tk.LEFT)
    out_entry = tk.Entry(opt, width=28)
    out_entry.pack(side=tk.LEFT, padx=2)

    def choose_out():
        folder = filedialog.askdirectory(title="Choose output folder")
        if folder:
            out_entry.delete(0, tk.END)
            out_entry.insert(0, folder)
            state["out_dir"] = folder

    tk.Button(opt, text="Browse...", command=choose_out).pack(side=tk.LEFT, padx=2)

    # ---- run button + status ----
    run_frame = tk.Frame(root)
    run_frame.pack(fill=tk.X, padx=8, pady=6)
    status_var = tk.StringVar(value="Add PDFs, pick an operation, then Run.")
    tk.Label(run_frame, textvariable=status_var,
             font=("TkDefaultFont", 10, "bold")).pack(side=tk.LEFT)

    # ---- results table (QA checks) ----
    cols = ("status", "code", "check", "details")
    tree = ttk.Treeview(root, columns=cols, show="headings", height=8)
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

    # ---- log ----
    log = scrolledtext.ScrolledText(root, height=5, wrap=tk.WORD)
    log.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

    def log_line(text):
        log.insert(tk.END, text + "\n")
        log.see(tk.END)

    def show_checks(path):
        rows = eng.check_pdf(path)
        active = [r for r in rows if r["code"] in eng.FREE_CHECKS] \
            if not state["pro"] else rows
        passed = sum(1 for r in active if r["status"] in ("PASS", "INFO"))
        state.update(rows=active, passed=passed, total=len(active))
        for item in tree.get_children():
            tree.delete(item)
        for row in active:
            details = " ; ".join(row["messages"]) if row["messages"] else "OK"
            tree.insert("", tk.END,
                        values=(row["status"], row["code"], row["title"], details),
                        tags=(row["status"],))
        info = eng.pdf_info(path)
        if info.get("ok") and info.get("pages") is not None:
            log_line(f"{os.path.basename(path)}: {info['pages']} pages, "
                     f"{info['size_bytes']:,} bytes, "
                     f"{'has text' if info['has_text'] else 'no text'}")
        return passed, len(active)

    def default_out_dir():
        folder = out_entry.get().strip()
        if folder:
            return folder
        if state["files"]:
            return os.path.dirname(state["files"][0])
        return os.getcwd()

    def do_run():
        op = op_var.get()
        pro = state["pro"]
        if op not in eng.FREE_OPS and not pro:
            messagebox.showinfo(
                "Pro feature",
                f"'{op_label(op)}' is a Pro feature. Buy Pro ($9.99 "
                "one-time) to unlock it, or pick a Free operation.")
            return
        batch = batch_var.get()
        if batch and not pro:
            messagebox.showinfo("Pro feature",
                                "Batch-folder mode is a Pro feature.")
            return
        if batch:
            folder = filedialog.askdirectory(title="Choose folder of PDFs")
            if not folder:
                return
            files = sorted(os.path.join(folder, f) for f in os.listdir(folder)
                           if f.lower().endswith(".pdf"))
            if not files:
                messagebox.showwarning("No PDFs", "That folder has no PDFs.")
                return
        else:
            files = list(state["files"])
        if not files:
            messagebox.showwarning("No files", "Add at least one PDF first.")
            return
        if op == "merge" and len(files) < 2 and not batch:
            messagebox.showwarning("Need 2+ files",
                                   "Merge needs at least 2 PDFs.")
            return
        out_dir = default_out_dir()
        os.makedirs(out_dir, exist_ok=True)
        log_line(f"Running {op_label(op)} on {len(files)} file(s)...")
        if op == "info":
            for path in files:
                passed, total = show_checks(path)
                log_line(f"{os.path.basename(path)}: QA {passed}/{total} passed"
                         + ("" if pro else " (Free: 4 core checks)"))
            status_var.set("QA check done — see the table above.")
            return
        if op == "merge":
            out = os.path.join(out_dir, "merged.pdf")
            res = eng.merge_pdfs(files, out)
            log_line(res["message"])
            status_var.set(res["message"] if res["ok"] else "Merge failed.")
            return
        # Per-file operations.
        for path in files:
            base = os.path.splitext(os.path.basename(path))[0]
            if op == "split":
                mode = split_mode.get()
                spec = split_entry.get().strip()
                every = 1
                if mode == "every":
                    try:
                        every = int(spec.split(",")[0].split("-")[0])
                    except ValueError:
                        every = 1
                res = eng.split_pdf(path, out_dir, mode, spec=spec, every=every)
            elif op == "optimize":
                res = eng.optimize_pdf(
                    path, os.path.join(out_dir, base + "_optimized.pdf"))
            elif op == "extract":
                res = eng.extract_text(
                    path, os.path.join(out_dir, base + ".txt"))
            elif op == "rotate":
                res = eng.rotate_pdf(
                    path, os.path.join(out_dir, base + "_rotated.pdf"),
                    int(rot_var.get()))
            else:
                res = {"ok": False, "message": f"Unknown operation: {op}"}
            log_line(res["message"])
        status_var.set(f"{op_label(op)} done — output in {out_dir}")

    tk.Button(run_frame, text="Run", command=do_run,
              font=("TkDefaultFont", 12, "bold"),
              bg="#1f6feb", fg="white", padx=18, pady=6).pack(side=tk.RIGHT)

    # ---- export buttons ----
    exp = tk.Frame(root)
    exp.pack(fill=tk.X, padx=8, pady=6)

    def export(kind):
        if not state["rows"]:
            messagebox.showwarning("Nothing to export",
                                   "Run 'Info + QA check' first.")
            return
        if kind == "txt":
            content = report_text(state["rows"], state["passed"],
                                  state["total"], state["pro"])
            path = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text report", "*.txt")])
        else:
            content = report_html(state["rows"], state["passed"],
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

    tk.Button(exp, text="Export QA Report (HTML)",
              command=lambda: export("html")).pack(side=tk.LEFT, padx=2)
    tk.Button(exp, text="Export QA Report (TXT)",
              command=lambda: export("txt")).pack(side=tk.LEFT, padx=2)
    tk.Label(exp, text="Offline — nothing you open leaves this computer.",
             fg="gray").pack(side=tk.RIGHT)

    refresh_op_list()

    # -- screenshot demo mode (for Store screenshots; not part of normal use)
    # Usage: python3 app.py --screenshot out.png [good|bad]
    # Needs mss (pip install mss) and an X server (e.g. Xvfb on Linux).
    if "--screenshot" in sys.argv:
        _idx = sys.argv.index("--screenshot")
        _out = sys.argv[_idx + 1]
        _sample = (sys.argv[_idx + 2] if len(sys.argv) > _idx + 2
                   else "good")
        root.geometry("1280x800")

        def _demo():
            name = ("sample_good.pdf" if _sample == "good"
                    else "sample_bad.pdf")
            load_sample(name)
            op_var.set("info")
            do_run()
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
