#!/usr/bin/env python3
"""PDF Form Filler & Signer — Desktop Edition (v1.0).

A small offline Windows desktop app (Python 3, tkinter + pypdf +
reportlab + Pillow) for filling PDF forms and signing them. No
network, no account, no data leaves the machine.

How it works:
    1. Open a PDF with an AcroForm. Fields are LISTED by name, type
       and current value (there is no page preview — pypdf cannot
       render a PDF page to an image).
    2. Select a field, type a new value, press "Set value".
    3. Add a signature: type your name (rendered in a cursive
       script font) or draw with the mouse, then place it on a page.
    4. "Save filled PDF..." writes a NEW file — the original is
       never overwritten.

Free vs Pro:
    Free runs 3 filled forms per calendar month and 1 saved
    signature.
    Pro ($9.99 one-time) unlocks unlimited fills, unlimited saved
    signatures and batch-folder mode.
    Licence is an offline key file: the app looks for licence.txt
    next to this script (or next to the .exe). A valid key is
    "PDFFILL-" + 8 hex chars whose digit values sum to a multiple
    of 16. Real keys are issued manually after purchase (see
    README.md).

Honest limits (shown in the app, the report and the Store listing):
    * No page preview — fields are listed, not drawn on the page.
    * A placed signature is an IMAGE, not a certified digital
      signature — it has no legal digital-signature value.
    * XFA forms (Adobe LiveCycle) are not supported.
    * Scanned PDFs (no form fields) cannot be filled.

Run:
    python3 app.py
    python3 app.py --screenshot out.png [good|bad|pro]  (Store shots)
"""

import os
import re
import sys

# The engine module lives next to this file.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_filler as eng  # noqa: E402

APP_TITLE = "PDF Form Filler & Signer"
PRO_PRICE = "$9.99"

KEY_RE = re.compile(r"^PDFFILL-[0-9A-F]{8}$")


def validate_key(key):
    """True if key matches PDFFILL-XXXXXXXX and the hex digits sum to
    a multiple of 16. The check is case-insensitive on input."""
    if not key:
        return False
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    hexpart = key[len("PDFFILL-"):]
    return sum(int(c, 16) for c in hexpart) % 16 == 0


def app_base():
    return os.path.dirname(os.path.abspath(sys.argv[0]))


def licence_path():
    """licence.txt next to this script (or next to the frozen .exe)."""
    return os.path.join(app_base(), "licence.txt")


def data_dir():
    """Local data dir (signatures + usage counter) next to the app."""
    return os.path.join(app_base(), "data")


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


def short(text, limit=30):
    """Truncate long text for table cells (lesson from Image Resizer:
    never let a long value run off the right edge)."""
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ---------------------------------------------------------------------------
# GUI (tkinter stdlib only). All Tk creation lives in main().
# ---------------------------------------------------------------------------
def main():
    import tkinter as tk
    from tkinter import (filedialog, messagebox, scrolledtext,
                         simpledialog, ttk)

    pro = is_pro()
    state = {"pro": pro, "pdf": "", "fields": [], "values": {},
             "sig_image": "", "sig_name": "", "placements": [],
             "draw_strokes": [], "draw_current": [],
             "preview_img": None}

    root = tk.Tk()
    root.title(APP_TITLE + ("  —  Pro" if pro else "  —  Free"))
    root.geometry("1180x780")

    # ---- top bar: edition + licence ----
    top = tk.Frame(root)
    top.pack(fill=tk.X, padx=8, pady=6)
    edition_var = tk.StringVar(
        value=("Pro — unlimited fills, signatures + batch"
               if pro else
               "Free — 3 fills/month, 1 saved signature "
               "(Pro unlocks all)"))
    tk.Label(top, textvariable=edition_var,
             font=("TkDefaultFont", 10, "bold")).pack(side=tk.LEFT)

    def refresh_edition():
        state["pro"] = is_pro()
        edition_var.set("Pro — unlimited fills, signatures + batch"
                        if state["pro"] else
                        "Free — 3 fills/month, 1 saved signature "
                        "(Pro unlocks all)")
        root.title(APP_TITLE + ("  —  Pro" if state["pro"]
                                else "  —  Free"))

    def enter_key():
        key = simpledialog.askstring(
            "Enter licence key",
            "Paste your Pro licence key (format PDFFILL-XXXXXXXX):",
            parent=root)
        if key is None:
            return
        if validate_key(key):
            save_licence_key(key)
            refresh_edition()
            messagebox.showinfo(
                "Pro unlocked",
                "Licence key accepted. Unlimited fills, unlimited "
                "saved signatures and batch-folder mode are unlocked.")
        else:
            messagebox.showerror(
                "Invalid key",
                "That key does not look valid. It must be PDFFILL- "
                "followed by 8 hex characters (0-9, A-F).")

    def buy_pro():
        messagebox.showinfo(
            "Buy Pro — $9.99 one-time",
            "Pro is a one-time $9.99 purchase (no subscription).\n\n"
            "Buy it from the Microsoft Store listing for "
            f"'{APP_TITLE}'. After purchase you receive a licence key "
            "by email — paste it here with 'Enter licence key' and "
            "everything unlocks. No account and no internet connection "
            "are needed to use the app.")

    tk.Button(top, text="Enter licence key", command=enter_key).pack(
        side=tk.RIGHT, padx=2)
    tk.Button(top, text=f"Buy Pro — {PRO_PRICE}", command=buy_pro).pack(
        side=tk.RIGHT, padx=2)

    # ---- file row ----
    file_frame = tk.Frame(root)
    file_frame.pack(fill=tk.X, padx=8, pady=4)
    file_var = tk.StringVar(value="No PDF opened yet.")
    tk.Label(file_frame, textvariable=file_var, wraplength=900,
             justify=tk.LEFT).pack(side=tk.LEFT)

    def load_sample(name):
        here = os.path.dirname(os.path.abspath(__file__))
        exe_dir = app_base()
        candidates = [os.path.join(here, "samples", name),
                      os.path.join(exe_dir, "samples", name),
                      os.path.join(exe_dir, name),
                      os.path.join(os.getcwd(), "samples", name)]
        for path in candidates:
            if os.path.isfile(path):
                open_pdf(path)
                return
        messagebox.showerror("Sample missing",
                             f"Could not find {name} next to the app.")

    tk.Button(file_frame, text="Load sample (no form)",
              command=lambda: load_sample("sample_noform.pdf")).pack(
        side=tk.RIGHT, padx=2)
    tk.Button(file_frame, text="Load sample (form)",
              command=lambda: load_sample("sample_good.pdf")).pack(
        side=tk.RIGHT, padx=2)

    def open_pdf(path=None):
        if path is None:
            picked = filedialog.askopenfilename(
                title="Open a PDF form",
                filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
            if not picked:
                return
            path = picked
        state["pdf"] = path
        state["values"] = {}
        state["placements"] = []
        refresh_placements()
        info = eng.list_fields(path)
        if not info["ok"]:
            state["fields"] = []
            refresh_fields()
            file_var.set(f"{os.path.basename(path)} — {info['error']}")
            status_var.set(info["error"])
            log_line(info["error"])
            return
        state["fields"] = info["fields"]
        refresh_fields()
        if not info["fields"]:
            file_var.set(f"{os.path.basename(path)} — {info['pages']} "
                         f"pages, no form fields.")
            status_var.set("No form fields found — this PDF may be "
                           "scanned or have no form. Try another file.")
            log_line("No form fields in this PDF.")
        else:
            file_var.set(f"{os.path.basename(path)} — {info['pages']} "
                         f"pages, {len(info['fields'])} form fields.")
            status_var.set(f"{len(info['fields'])} fields found — "
                           "select a field, set values, add a signature, "
                           "then save.")
            log_line(f"Opened {os.path.basename(path)}: "
                     f"{len(info['fields'])} fields on {info['pages']} "
                     "page(s).")

    tk.Button(file_frame, text="Open PDF...",
              command=lambda: open_pdf()).pack(side=tk.RIGHT, padx=2)

    # ---- main area: fields (left) + signature (right) ----
    main_pane = tk.PanedWindow(root, orient=tk.HORIZONTAL, sashrelief=tk.RAISED)
    main_pane.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

    # -- left: field list + editor --
    left = tk.LabelFrame(main_pane, text="Form fields (listed by name — "
                         "no page preview)")
    main_pane.add(left, width=640)

    cols = ("field", "type", "value")
    tree = ttk.Treeview(left, columns=cols, show="headings", height=8)
    tree.heading("field", text="Field")
    tree.heading("type", text="Type")
    tree.heading("value", text="Current / new value")
    tree.column("field", width=230)
    tree.column("type", width=90, anchor=tk.CENTER)
    tree.column("value", width=280)
    tree.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
    for tag, fg in (("edited", "#0055aa"), ("empty", "#777777")):
        tree.tag_configure(tag, foreground=fg)

    def refresh_fields():
        for item in tree.get_children():
            tree.delete(item)
        if state["pdf"] and not state["fields"]:
            tree.insert("", tk.END, values=(
                "— No form fields —", "—",
                "Scanned or plain PDF"), tags=("empty",))
            return
        for f in state["fields"]:
            name = f["name"]
            shown = state["values"].get(name, f["value"])
            tag = ("edited",) if name in state["values"] else ("empty",)
            tree.insert("", tk.END, values=(
                short(name), f["type"], short(shown, 34)), tags=tag)

    edit_frame = tk.Frame(left)
    edit_frame.pack(fill=tk.X, padx=4, pady=4)
    tk.Label(edit_frame, text="Selected field:").pack(side=tk.LEFT)
    sel_var = tk.StringVar(value="(none)")
    sel_label = tk.Label(edit_frame, textvariable=sel_var, wraplength=300,
                         justify=tk.LEFT)
    sel_label.pack(side=tk.LEFT, padx=4)
    value_entry = tk.Entry(edit_frame, width=26)
    value_entry.pack(side=tk.LEFT, padx=4)
    value_combo = ttk.Combobox(edit_frame, width=24, state="readonly")
    value_combo.pack(side=tk.LEFT, padx=4)
    value_combo.pack_forget()

    def selected_field():
        sel = tree.selection()
        if not sel:
            return None
        idx = tree.index(sel[0])
        if idx >= len(state["fields"]):
            return None
        return state["fields"][idx]

    def on_select(_event=None):
        f = selected_field()
        if f is None:
            return
        sel_var.set(f["name"])
        cur = state["values"].get(f["name"], f["value"])
        if f["type"] in ("dropdown", "listbox") and f["options"]:
            value_entry.pack_forget()
            value_combo.pack(side=tk.LEFT, padx=4)
            value_combo["values"] = f["options"]
            value_combo.set(cur if cur in f["options"] else f["options"][0])
        elif f["type"] == "checkbox":
            value_entry.pack_forget()
            value_combo.pack(side=tk.LEFT, padx=4)
            value_combo["values"] = ["on", "off"]
            value_combo.set("on" if cur in ("/Yes", "Yes", "on") else "off")
        elif f["type"] == "signature":
            value_entry.pack_forget()
            value_combo.pack_forget()
            status_var.set("Signature fields cannot be filled by typing — "
                           "place a signature image instead.")
        else:
            value_combo.pack_forget()
            value_entry.pack(side=tk.LEFT, padx=4)
            value_entry.delete(0, tk.END)
            value_entry.insert(0, cur)

    tree.bind("<<TreeviewSelect>>", on_select)

    def set_value():
        f = selected_field()
        if f is None:
            messagebox.showwarning("No field selected",
                                   "Select a field in the list first.")
            return
        if f["type"] == "signature":
            messagebox.showinfo(
                "Signature field",
                "Signature fields cannot be filled by typing. Use the "
                "signature panel on the right to place an image.")
            return
        if f["type"] in ("dropdown", "listbox", "checkbox"):
            value = value_combo.get()
        else:
            value = value_entry.get()
        state["values"][f["name"]] = value
        refresh_fields()
        log_line(f"Set {f['name']} = {value!r} (not saved yet)")
        status_var.set(f"Value set for '{short(f['name'], 24)}' — "
                       "press 'Save filled PDF...' to write the file.")

    def clear_values():
        state["values"] = {}
        refresh_fields()
        status_var.set("Edited values cleared.")

    btn_row = tk.Frame(left)
    btn_row.pack(fill=tk.X, padx=4, pady=2)
    tk.Button(btn_row, text="Set value", command=set_value).pack(
        side=tk.LEFT, padx=2)
    tk.Button(btn_row, text="Clear edited values",
              command=clear_values).pack(side=tk.LEFT, padx=2)

    # -- right: signature panel --
    right = tk.LabelFrame(main_pane, text="Signature (image — not a "
                          "certified digital signature)")
    main_pane.add(right, width=500)

    tk.Label(right, text="Type your name:").pack(anchor=tk.W, padx=4)
    name_entry = tk.Entry(right, width=40)
    name_entry.insert(0, "Tran Chung")
    name_entry.pack(fill=tk.X, padx=4, pady=2)

    preview = tk.Canvas(right, width=380, height=75, bg="white",
                        highlightthickness=1, highlightbackground="#999")
    preview.pack(padx=4, pady=2)

    def render_typed():
        name = name_entry.get().strip()
        if not name:
            messagebox.showwarning("Empty name",
                                   "Type a name for the signature first.")
            return
        tmp = os.path.join(os.getcwd(), "_sig_typed.png")
        res = eng.render_typed_signature(name, tmp)
        if not res["ok"]:
            messagebox.showerror("Signature failed", res["message"])
            return
        state["sig_image"] = tmp
        state["sig_name"] = name
        show_preview(tmp)
        log_line(f"Typed signature rendered: {name}")
        status_var.set(f"Signature ready: '{short(name, 24)}' — "
                       "add a placement below, then save.")

    def show_preview(png_path):
        try:
            img = tk.PhotoImage(file=png_path)
        except tk.TclError:
            return
        # Shrink to fit the preview canvas.
        while img.width() > 370 or img.height() > 86:
            img = img.subsample(2, 2)
        state["preview_img"] = img
        preview.delete("all")
        preview.create_image(190, 45, image=img)

    tk.Button(right, text="Render typed signature",
              command=render_typed).pack(padx=4, pady=2)

    tk.Label(right, text="Or draw with the mouse:").pack(
        anchor=tk.W, padx=4)
    draw_canvas = tk.Canvas(right, width=380, height=70, bg="white",
                            highlightthickness=1, highlightbackground="#999")
    draw_canvas.pack(padx=4, pady=2)

    def draw_start(event):
        state["draw_current"] = [(event.x, event.y)]

    def draw_move(event):
        cur = state["draw_current"]
        if not cur:
            return
        x0, y0 = cur[-1]
        draw_canvas.create_line(x0, y0, event.x, event.y, width=3,
                                fill="#121c60", capstyle=tk.ROUND,
                                smooth=True)
        cur.append((event.x, event.y))

    def draw_end(_event):
        if state["draw_current"]:
            state["draw_strokes"].append(list(state["draw_current"]))
            state["draw_current"] = []

    draw_canvas.bind("<Button-1>", draw_start)
    draw_canvas.bind("<B1-Motion>", draw_move)
    draw_canvas.bind("<ButtonRelease-1>", draw_end)

    def clear_drawing():
        state["draw_strokes"] = []
        state["draw_current"] = []
        draw_canvas.delete("all")

    def use_drawing():
        if not state["draw_strokes"]:
            messagebox.showwarning("Nothing drawn",
                                   "Draw a signature on the canvas first.")
            return
        tmp = os.path.join(os.getcwd(), "_sig_drawn.png")
        res = eng.render_drawn_signature(state["draw_strokes"], tmp)
        if not res["ok"]:
            messagebox.showerror("Signature failed", res["message"])
            return
        state["sig_image"] = tmp
        state["sig_name"] = "Drawn signature"
        show_preview(tmp)
        status_var.set("Drawn signature ready — add a placement below.")

    draw_btns = tk.Frame(right)
    draw_btns.pack(fill=tk.X, padx=4, pady=2)
    tk.Button(draw_btns, text="Use this drawing",
              command=use_drawing).pack(side=tk.LEFT, padx=2)
    tk.Button(draw_btns, text="Clear drawing",
              command=clear_drawing).pack(side=tk.LEFT, padx=2)

    # Saved signatures.
    tk.Label(right, text="Saved signatures:").pack(anchor=tk.W, padx=4)
    sig_list = tk.Listbox(right, height=2)
    sig_list.pack(fill=tk.X, padx=4, pady=2)

    def refresh_sig_list():
        sig_list.delete(0, tk.END)
        for name in sorted(eng.list_signatures(data_dir())):
            sig_list.insert(tk.END, name)

    def save_current_sig():
        if not state["sig_image"]:
            messagebox.showwarning("No signature",
                                   "Render or draw a signature first.")
            return
        saved = eng.list_signatures(data_dir())
        if not state["pro"] and len(saved) >= 1:
            messagebox.showinfo(
                "Pro feature",
                "Free saves 1 signature. Buy Pro ($9.99 one-time) to "
                "save unlimited signatures.")
            return
        name = simpledialog.askstring(
            "Save signature", "Name for this signature:",
            parent=root, initialvalue=state["sig_name"] or "My signature")
        if not name:
            return
        res = eng.save_signature(name, state["sig_image"], data_dir())
        if res["ok"]:
            refresh_sig_list()
            log_line(res["message"])
        else:
            messagebox.showerror("Save failed", res["message"])

    def use_saved_sig():
        sel = sig_list.curselection()
        if not sel:
            messagebox.showwarning("No signature selected",
                                   "Select a saved signature first.")
            return
        name = sig_list.get(sel[0])
        path = eng.list_signatures(data_dir()).get(name)
        if path:
            state["sig_image"] = path
            state["sig_name"] = name
            show_preview(path)
            status_var.set(f"Using saved signature '{short(name, 24)}'.")

    sig_btns = tk.Frame(right)
    sig_btns.pack(fill=tk.X, padx=4, pady=2)
    tk.Button(sig_btns, text="Save this signature",
              command=save_current_sig).pack(side=tk.LEFT, padx=2)
    tk.Button(sig_btns, text="Use selected",
              command=use_saved_sig).pack(side=tk.LEFT, padx=2)

    # Placement.
    place_frame = tk.Frame(right)
    place_frame.pack(fill=tk.X, padx=4, pady=4)
    tk.Label(place_frame, text="Page:").pack(side=tk.LEFT)
    page_entry = tk.Entry(place_frame, width=4)
    page_entry.insert(0, "1")
    page_entry.pack(side=tk.LEFT, padx=2)
    tk.Label(place_frame, text="Position:").pack(side=tk.LEFT)
    anchor_var = tk.StringVar(value=eng.DEFAULT_ANCHOR)
    ttk.Combobox(place_frame, textvariable=anchor_var, width=14,
                 values=eng.ANCHORS, state="readonly").pack(
        side=tk.LEFT, padx=2)
    tk.Label(place_frame, text="Width:").pack(side=tk.LEFT)
    width_entry = tk.Entry(place_frame, width=6)
    width_entry.insert(0, "180")
    width_entry.pack(side=tk.LEFT, padx=2)

    place_list = tk.Listbox(right, height=2)
    place_list.pack(fill=tk.X, padx=4, pady=2)

    def refresh_placements():
        place_list.delete(0, tk.END)
        for p in state["placements"]:
            label = p.get("label") or short(
                os.path.basename(p["image"]), 20)
            place_list.insert(
                tk.END,
                f"p{p['page'] + 1} · {p['anchor']} · {p['width']:.0f} pt · "
                f"{label}")

    def add_placement():
        if not state["sig_image"]:
            messagebox.showwarning("No signature",
                                   "Render or draw a signature first.")
            return
        if not state["pdf"]:
            messagebox.showwarning("No PDF", "Open a PDF first.")
            return
        try:
            page_no = int(page_entry.get()) - 1
        except ValueError:
            messagebox.showerror("Bad page", "Page must be a number.")
            return
        try:
            width = float(width_entry.get())
        except ValueError:
            messagebox.showerror("Bad width", "Width must be a number.")
            return
        state["placements"].append(
            {"page": page_no, "image": state["sig_image"],
             "anchor": anchor_var.get(), "width": width, "y_offset": 0,
             "label": state["sig_name"]})
        refresh_placements()
        log_line(f"Placement added: page {page_no + 1}, "
                 f"{anchor_var.get()}, {width:.0f} pt")
        status_var.set("Placement added — press 'Save filled PDF...' "
                       "to write the file.")

    def clear_placements():
        state["placements"] = []
        refresh_placements()

    place_btns = tk.Frame(right)
    place_btns.pack(fill=tk.X, padx=4, pady=2)
    tk.Button(place_btns, text="Add placement",
              command=add_placement).pack(side=tk.LEFT, padx=2)
    tk.Button(place_btns, text="Clear placements",
              command=clear_placements).pack(side=tk.LEFT, padx=2)

    refresh_sig_list()

    # ---- bottom: save / batch / status / log / limits ----
    bottom = tk.Frame(root)
    bottom.pack(fill=tk.X, padx=8, pady=4)
    status_var = tk.StringVar(value="Open a PDF form to start.")
    status_label = tk.Label(bottom, textvariable=status_var,
                            font=("TkDefaultFont", 10, "bold"),
                            wraplength=1100, justify=tk.LEFT)
    status_label.pack(side=tk.LEFT)

    def do_save():
        if not state["pdf"]:
            messagebox.showwarning("No PDF", "Open a PDF first.")
            return
        if not state["values"] and not state["placements"]:
            messagebox.showwarning(
                "Nothing to save",
                "Set at least one field value or add a signature "
                "placement first.")
            return
        if not state["pro"] and state["values"]:
            if not eng.can_fill_free(data_dir()):
                messagebox.showinfo(
                    "Free limit reached",
                    "Free fills 3 forms per calendar month. You have "
                    "used them all — buy Pro ($9.99 one-time) for "
                    "unlimited fills.")
                return
        default = os.path.splitext(os.path.basename(state["pdf"]))[0] \
            + "_filled.pdf"
        out = filedialog.asksaveasfilename(
            title="Save filled PDF as",
            defaultextension=".pdf", initialfile=default,
            filetypes=[("PDF files", "*.pdf")])
        if not out:
            return
        res = eng.fill_and_sign(state["pdf"], state["values"],
                                state["placements"], out)
        if res["ok"]:
            if state["values"] and not state["pro"]:
                used = eng.record_fill(data_dir())
                log_line(f"Free fills used this month: {used}/3")
            log_line(res["message"])
            status_var.set(res["message"])
            messagebox.showinfo("Saved", res["message"])
        else:
            messagebox.showerror("Save failed", res["message"])
            status_var.set(res["message"])

    def do_batch():
        if not state["pro"]:
            messagebox.showinfo(
                "Pro feature",
                "Batch-folder mode is a Pro feature. Buy Pro ($9.99 "
                "one-time) to unlock it.")
            return
        if not state["values"] and not state["placements"]:
            messagebox.showwarning(
                "Nothing to do",
                "Set at least one field value or add a signature "
                "placement first.")
            return
        folder = filedialog.askdirectory(title="Choose folder of PDFs")
        if not folder:
            return
        out_dir = filedialog.askdirectory(
            title="Choose output folder")
        if not out_dir:
            return
        res = eng.batch_fill(folder, state["values"],
                             state["placements"], out_dir)
        log_line(res["message"])
        status_var.set(res["message"])
        if res["ok"]:
            messagebox.showinfo("Batch done", res["message"])
        else:
            messagebox.showerror("Batch failed", res["message"])

    save_btn = tk.Button(bottom, text="Save filled PDF...",
                         command=do_save,
                         font=("TkDefaultFont", 12, "bold"),
                         bg="#1f6feb", fg="white", padx=16, pady=6)
    save_btn.pack(side=tk.RIGHT, padx=2)
    tk.Button(bottom, text="Batch folder [Pro]",
              command=do_batch).pack(side=tk.RIGHT, padx=2)

    log = scrolledtext.ScrolledText(root, height=2, wrap=tk.WORD)
    log.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

    def log_line(text):
        log.insert(tk.END, text + "\n")
        log.see(tk.END)

    limits = tk.Label(
        root,
        text="Limits — No page preview (fields are listed by name). "
             "Signatures are images, not certified digital signatures. "
             "XFA forms and scanned PDFs are not supported. Offline.",
        fg="#666666", wraplength=1240, justify=tk.LEFT)
    limits.pack(fill=tk.X, padx=8, pady=(0, 6))

    refresh_fields()

    # -- screenshot demo mode (for Store screenshots; not part of normal use)
    # Usage: python3 app.py --screenshot out.png [good|bad|pro]
    # Needs mss (pip install mss) and an X server (e.g. Xvfb on Linux).
    if "--screenshot" in sys.argv:
        _idx = sys.argv.index("--screenshot")
        _out = sys.argv[_idx + 1]
        _mode = (sys.argv[_idx + 2] if len(sys.argv) > _idx + 2
                 else "good")
        root.geometry("1280x800")

        def _demo():
            if _mode == "bad":
                load_sample("sample_noform.pdf")
                status_var.set("No form fields found — this PDF may be "
                               "scanned or have no form.")
            elif _mode == "pro":
                state["pro"] = True
                # NOTE: refresh_edition() re-reads licence.txt and
                # would flip Pro back to Free in demo mode, so set
                # the labels directly here.
                edition_var.set("Pro — unlimited fills, signatures "
                                "+ batch")
                root.title(APP_TITLE + "  —  Pro")
                load_sample("sample_good.pdf")
                state["values"] = {
                    "full_name": "Tran Chung",
                    "email": "chung@example.com",
                    "phone": "+84 912 345 678",
                    "date_of_birth": "25/11/1990",
                    "agree_terms": "on",
                    "country": "Vietnam",
                    "comments": "Available from January.",
                    "reference_name": "Nguyen Van A",
                }
                refresh_fields()
                _tmp = os.path.join(os.getcwd(), "_sig_typed.png")
                eng.render_typed_signature("Tran Chung", _tmp)
                state["sig_image"] = _tmp
                state["sig_name"] = "Tran Chung"
                show_preview(_tmp)
                state["placements"] = [{"page": 0, "image": _tmp,
                                        "anchor": "bottom-right",
                                        "width": 180, "y_offset": 0,
                                        "label": "Tran Chung"}]
                refresh_placements()
                status_var.set("Pro: form filled + signature placed — "
                               "save to export.")
                log_line("Pro demo: 8 fields filled, 1 signature placed.")
            else:  # good
                load_sample("sample_good.pdf")
                status_var.set("Free: 8 fields found — fill values, add "
                               "a signature, save.")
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
