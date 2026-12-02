"""Photo Library Sorter + Duplicate Cleaner (offline).

Tkinter GUI (stdlib only). Free version scans and shows groups (view-only);
Pro ($14.99 one-time) unlocks Delete and Sort. Licence is an offline key
file (licence.txt) — see README.md.

v1.1.0: scan mode toggle — "Images only" (v1 behaviour) or "All file
types" (exact duplicates by SHA-256 for any file, plus name+size
"possible duplicate" hints). Pro v1 licence keys keep working in v2.
"""
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

import core

APP_DIR = os.path.dirname(os.path.abspath(__file__))
THUMB = (120, 120)
PREVIEW = (640, 480)


def thumb_for(path, size=THUMB):
    try:
        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail(size, Image.LANCZOS)
            return ImageTk.PhotoImage(im)
    except Exception:
        return None


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Photo Sorter + Duplicate Cleaner v%s" % core.VERSION)
        self.geometry("1100x700")
        self.folders = []
        self.result = None
        self.mode_var = tk.StringVar(value=core.MODE_IMAGES)
        self.selection = {}          # path -> BooleanVar (selected = delete)
        self.thumbs = []             # keep PhotoImage refs alive
        self.pro = core.is_pro(APP_DIR)
        self._build()

    # ------------------------------------------------------------ layout
    def _build(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=6)

        self.status_var = tk.StringVar(value=self._licence_label())
        ttk.Label(top, textvariable=self.status_var).pack(side="left")
        ttk.Button(top, text="Enter licence key",
                   command=self._licence_dialog).pack(side="right")
        ttk.Button(top, text="Undo last delete",
                   command=self._undo).pack(side="right", padx=4)

        fbox = ttk.LabelFrame(self, text="Folders to scan")
        fbox.pack(fill="x", padx=8, pady=4)
        self.folder_list = tk.Listbox(fbox, height=3)
        self.folder_list.pack(side="left", fill="x", expand=True, padx=4, pady=4)
        btns = ttk.Frame(fbox)
        btns.pack(side="right", padx=4)
        ttk.Button(btns, text="Add folder",
                   command=self._add_folder).pack(fill="x", pady=2)
        ttk.Button(btns, text="Remove selected",
                   command=self._remove_folder).pack(fill="x", pady=2)

        act = ttk.Frame(self)
        act.pack(fill="x", padx=8, pady=4)
        ttk.Label(act, text="Scan mode:").pack(side="left")
        ttk.Radiobutton(act, text="Images only", variable=self.mode_var,
                        value=core.MODE_IMAGES).pack(side="left")
        ttk.Radiobutton(act, text="All file types", variable=self.mode_var,
                        value=core.MODE_ALL).pack(side="left", padx=(0, 10))
        ttk.Button(act, text="Scan", command=self._scan).pack(side="left")
        self.sort_btn = ttk.Button(act, text="Sort into YYYY/MM folders...",
                                   command=self._sort_dialog)
        self.sort_btn.pack(side="left", padx=4)
        self.del_btn = ttk.Button(act, text="Delete selected duplicates",
                                  command=self._delete_selected)
        self.del_btn.pack(side="left", padx=4)
        ttk.Button(act, text="Auto-select duplicates",
                   command=self._auto_select_all).pack(side="left", padx=4)
        ttk.Button(act, text="Export report...",
                   command=self._export).pack(side="left", padx=4)
        self._refresh_pro_buttons()

        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", padx=8, pady=2)
        self.info_var = tk.StringVar(value="Add folders, then press Scan.")
        ttk.Label(self, textvariable=self.info_var).pack(fill="x", padx=8)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=4)
        self.exact_frame = self._group_tab("Exact duplicates")
        self.similar_frame = self._group_tab("Similar photos")
        self.possible_frame = self._group_tab("Possible duplicates")
        self.nb.add(self.exact_frame, text="Exact duplicates")
        self.nb.add(self.similar_frame, text="Similar photos")
        self.nb.add(self.possible_frame, text="Possible duplicates")

    def _group_tab(self, _title):
        outer = ttk.Frame(self.nb)
        canvas = tk.Canvas(outer)
        scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        outer.inner = inner
        outer.canvas = canvas
        return outer

    # ------------------------------------------------------------ licence
    def _licence_label(self):
        return "PRO — full version unlocked" if self.pro else \
            "FREE — view only (Delete / Sort need a Pro licence, $14.99 one-time)"

    def _refresh_pro_buttons(self):
        state = "normal" if self.pro else "disabled"
        self.sort_btn.configure(state=state)
        self.del_btn.configure(state=state)

    def _licence_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Enter licence key")
        dlg.geometry("420x160")
        ttk.Label(dlg, text="Licence key (format PHOTOSORTER-XXXXXXXX):").pack(
            padx=12, pady=(12, 4), anchor="w")
        entry = ttk.Entry(dlg, width=40)
        entry.pack(padx=12, pady=4)
        msg = tk.StringVar()
        ttk.Label(dlg, textvariable=msg, foreground="red").pack(padx=12)

        def save():
            key = entry.get()
            if core.licence_is_valid(key):
                core.write_licence(APP_DIR, key)
                self.pro = True
                self.status_var.set(self._licence_label())
                self._refresh_pro_buttons()
                messagebox.showinfo("Licence", "Pro unlocked. Thank you!")
                dlg.destroy()
            else:
                msg.set("Invalid key. Check the code and try again.")

        ttk.Button(dlg, text="Activate", command=save).pack(pady=8)
        ttk.Label(dlg, text="Keys are issued manually after purchase — see README.md.\n"
                             "Pro v1 keys still work in v2 (free update for Pro owners).",
                  foreground="gray").pack()

    # ------------------------------------------------------------ folders
    def _add_folder(self):
        folder = filedialog.askdirectory(title="Choose a folder to scan")
        if folder and folder not in self.folders:
            self.folders.append(folder)
            self.folder_list.insert("end", folder)

    def _remove_folder(self):
        sel = self.folder_list.curselection()
        for i in reversed(sel):
            self.folder_list.delete(i)
            del self.folders[i]

    # ------------------------------------------------------------ scan
    def _scan(self):
        if not self.folders:
            messagebox.showwarning("Scan", "Add at least one folder first.")
            return
        self.info_var.set("Scanning...")
        self.progress["value"] = 0
        self.update_idletasks()

        def work():
            def progress(done, total):
                self.after(0, lambda: self.progress.configure(
                    maximum=total, value=done))
            result = core.scan(self.folders, mode=self.mode_var.get(),
                               progress=progress)
            self.after(0, lambda: self._show_result(result))

        threading.Thread(target=work, daemon=True).start()

    def _show_result(self, result):
        self.result = result
        self.selection.clear()
        self.thumbs.clear()
        self._render_groups(self.exact_frame, result["exact"], "exact")
        self._render_groups(self.similar_frame, result["similar"], "similar")
        self._render_groups(self.possible_frame, result.get("possible", []),
                            "possible")
        mode_label = "All file types" if result.get("mode") == core.MODE_ALL \
            else "Images only"
        self.info_var.set(
            "Scanned %d files (%s) — %s, %s, %s." % (
                len(result["files"]), mode_label,
                _plural(len(result["exact"]), "exact group"),
                _plural(len(result["similar"]), "similar group"),
                _plural(len(result.get("possible", [])), "possible group")))
        self.progress["value"] = self.progress["maximum"]

    def _render_groups(self, tab, groups, kind):
        inner = tab.inner
        for child in inner.winfo_children():
            child.destroy()
        if not groups:
            ttk.Label(inner, text="No groups found.").pack(padx=8, pady=8)
            return
        for gi, group in enumerate(groups, 1):
            keeper, _dups = core.auto_select(group)
            if kind == "possible":
                title = ("Possible group %d — %d files "
                         "(same name + size, different content — review "
                         "before deleting)" % (gi, len(group)))
            else:
                title = "%s group %d — %d files" % (
                    kind.capitalize(), gi, len(group))
            frame = ttk.LabelFrame(inner, text=title)
            frame.pack(fill="x", padx=6, pady=6)
            for info in group:
                row = ttk.Frame(frame)
                row.pack(fill="x", padx=4, pady=2)
                var = self.selection.get(info["path"])
                if var is None:
                    var = tk.BooleanVar(value=(info is not keeper))
                    self.selection[info["path"]] = var
                ttk.Checkbutton(row, variable=var).pack(side="left")
                img = thumb_for(info["path"])
                if img:
                    self.thumbs.append(img)
                    lbl = ttk.Label(row, image=img, cursor="hand2")
                    lbl.pack(side="left")
                    lbl.bind("<Button-1>",
                             lambda e, p=info["path"]: self._preview(p))
                role = "KEEP" if info is keeper else "duplicate"
                parts = [info["file_type"]]
                if info["width"]:
                    parts.append("%d x %d" % (info["width"], info["height"]))
                parts.append(_fmt_size(info["size"]))
                parts.append(info["date"].strftime("%Y-%m-%d %H:%M"))
                text = "%s\n%s\n%s" % (
                    os.path.basename(info["path"]), info["path"],
                    "  |  ".join(parts))
                ttk.Label(row, text=text, justify="left").pack(
                    side="left", padx=6)
                ttk.Label(row, text=role, foreground=(
                    "green" if info is keeper else "red")).pack(side="right")

    def _auto_select_all(self):
        if not self.result:
            return
        for groups in (self.result["exact"], self.result["similar"],
                       self.result.get("possible", [])):
            for group in groups:
                keeper, dups = core.auto_select(group)
                for info in group:
                    var = self.selection.get(info["path"])
                    if var is not None:
                        var.set(info in dups)
        self.info_var.set("Auto-selected duplicates (keeper = largest/newest).")

    def _preview(self, path):
        dlg = tk.Toplevel(self)
        dlg.title(os.path.basename(path))
        try:
            with Image.open(path) as im:
                im = im.convert("RGB")
                im.thumbnail(PREVIEW, Image.LANCZOS)
                photo = ImageTk.PhotoImage(im)
        except Exception as exc:
            messagebox.showerror("Preview", "Cannot open image: %s" % exc)
            dlg.destroy()
            return
        lbl = ttk.Label(dlg, image=photo)
        lbl.image = photo
        lbl.pack(padx=8, pady=8)
        ttk.Label(dlg, text=path).pack(padx=8, pady=(0, 8))

    # ------------------------------------------------------------ actions
    def _selected_paths(self):
        return [p for p, var in self.selection.items() if var.get()]

    def _delete_selected(self):
        if not self.pro:
            messagebox.showinfo("Pro feature",
                                "Delete needs a Pro licence ($14.99 one-time).")
            return
        paths = self._selected_paths()
        if not paths:
            messagebox.showinfo("Delete", "No duplicates selected.")
            return
        if not messagebox.askyesno(
                "Delete %d files?" % len(paths),
                "%d files will be moved to the _trash folder (not permanently "
                "deleted). You can undo from the main window." % len(paths)):
            return
        core.safe_delete(paths, APP_DIR)
        self.info_var.set("Moved %d files to _trash. Use Undo to restore." % len(paths))
        self._scan()

    def _undo(self):
        restored, missing = core.undo_last(APP_DIR)
        if not restored and not missing:
            messagebox.showinfo("Undo", "Nothing to undo.")
            return
        msg = "Restored %d file(s)." % len(restored)
        if missing:
            msg += "\n%d file(s) could not be restored (missing from _trash)." % len(missing)
        messagebox.showinfo("Undo", msg)
        if self.folders:
            self._scan()

    def _sort_dialog(self):
        if not self.pro:
            messagebox.showinfo("Pro feature",
                                "Sort needs a Pro licence ($14.99 one-time).")
            return
        if not self.result or not self.result["files"]:
            messagebox.showwarning("Sort", "Scan first.")
            return
        dest = filedialog.askdirectory(title="Destination root for YYYY/MM folders")
        if not dest:
            return
        plan = core.sort_plan(self.result["files"], dest)
        dlg = tk.Toplevel(self)
        dlg.title("Sort preview — %d moves" % len(plan))
        dlg.geometry("800x500")
        txt = tk.Text(dlg, wrap="none")
        txt.pack(fill="both", expand=True, padx=8, pady=8)
        for src, dst in plan:
            txt.insert("end", "%s\n  -> %s\n" % (src, dst))
        txt.configure(state="disabled")

        def apply():
            core.apply_sort_plan(plan)
            dlg.destroy()
            messagebox.showinfo("Sort", "Moved %d files." % len(plan))
            self._scan()

        ttk.Button(dlg, text="Apply sort (%d moves)" % len(plan),
                   command=apply).pack(pady=6)

    def _export(self):
        if not self.result:
            messagebox.showwarning("Export", "Scan first.")
            return
        path = filedialog.asksaveasfilename(
            title="Export report",
            defaultextension=".txt",
            filetypes=[("Text report", "*.txt"), ("CSV report", "*.csv")])
        if not path:
            return
        if path.lower().endswith(".csv"):
            core.export_report_csv(path, self.result)
        else:
            core.export_report_txt(path, self.result)
        messagebox.showinfo("Export", "Report saved to:\n%s" % path)


def _fmt_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return "%.1f %s" % (n, unit)
        n /= 1024
    return "%.1f TB" % n


def _plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


if __name__ == "__main__":
    App().mainloop()
