"""Drive the Photo Sorter GUI under Xvfb and save a screenshot (Store asset).

Usage:
    python screenshot_demo.py OUT.png [--tab exact|similar|possible]
        [--mode images|all] [--sort-preview]
Scans DEMO_DIR (env) or tests/photos. Needs mss (pip install mss) and a
running X server, e.g.:  Xvfb :89 -screen 0 1400x900x24 &
DISPLAY=:89 python screenshot_demo.py shot.png --mode all --tab exact
For a Pro screenshot (e.g. --sort-preview), copy this folder elsewhere,
add a valid licence.txt next to app.py, and run the copy.
--sort-preview opens the Sort preview dialog (YYYY/MM move list) after the
scan and grabs the whole 1280x800 screen (dialog is a separate window).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app as appmod  # noqa: E402
import core  # noqa: E402


def main():
    out = sys.argv[1]
    tab = "exact"
    if "--tab" in sys.argv:
        tab = sys.argv[sys.argv.index("--tab") + 1]
    mode = core.MODE_IMAGES
    if "--mode" in sys.argv:
        mode = sys.argv[sys.argv.index("--mode") + 1]
    sort_preview = "--sort-preview" in sys.argv
    root = appmod.App()
    root.geometry("1280x800+0+0")
    demo = os.environ.get("DEMO_DIR") or os.path.join(
        appmod.APP_DIR, "tests", "photos")
    root.folders = [demo]
    root.folder_list.insert("end", demo)
    root.mode_var.set(mode)

    def grab():
        if root.result is None:
            root.after(300, grab)
            return
        if tab == "similar":
            root.nb.select(1)
        elif tab == "possible":
            root.nb.select(2)
        root.update_idletasks()
        root.update()
        import mss
        import mss.tools
        if sort_preview:
            # Open the sort preview dialog, then grab the whole screen.
            dest = os.environ.get("SORT_DEST") or "/tmp/photosorter_v2_sorted"
            plan = core.sort_plan(root.result["files"], dest)
            _open_sort_preview(root, plan)
            root.update_idletasks()
            root.update()
            region = {"top": 0, "left": 0, "width": 1280, "height": 800}
        else:
            region = {"top": root.winfo_rooty(), "left": root.winfo_rootx(),
                      "width": root.winfo_width(),
                      "height": root.winfo_height()}
        with mss.mss() as s:
            img = s.grab(region)
            mss.tools.to_png(img.rgb, img.size, output=out)
        print(f"Screenshot saved: {out}")
        root.destroy()

    root.after(400, lambda: (root._scan(), root.after(800, grab)))
    root.mainloop()


def _open_sort_preview(root, plan):
    """Same dialog as App._sort_dialog, minus the filedialog step.

    The header label repeats the window title (bare Xvfb has no window
    decorations, so the title bar itself is not visible in screenshots).
    """
    import tkinter as tk
    from tkinter import ttk
    dlg = tk.Toplevel(root)
    dlg.title("Sort preview — %d moves" % len(plan))
    dlg.geometry("800x500+240+180")
    ttk.Label(dlg, text="Sort preview — %d moves "
                        "(images by EXIF date, other files by modification "
                        "date)" % len(plan)).pack(padx=8, pady=(8, 0),
                                                  anchor="w")
    txt = tk.Text(dlg, wrap="none")
    txt.pack(fill="both", expand=True, padx=8, pady=8)
    for src, dst in plan:
        txt.insert("end", "%s\n  -> %s\n" % (src, dst))
    txt.configure(state="disabled")
    ttk.Button(dlg, text="Apply sort (%d moves)" % len(plan),
               command=dlg.destroy).pack(pady=6)


if __name__ == "__main__":
    main()
