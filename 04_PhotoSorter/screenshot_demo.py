"""Drive the Photo Sorter GUI under Xvfb and save a screenshot (Store asset).

Usage:
    python screenshot_demo.py OUT.png [--tab exact|similar]
Scans tests/photos. Needs mss (pip install mss) and a running X server,
e.g.:  Xvfb :99 -screen 0 1400x900x24 &  DISPLAY=:99 python screenshot_demo.py shot.png
For a Pro screenshot, copy this folder elsewhere, add a valid licence.txt
next to app.py, and run the copy.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app as appmod  # noqa: E402


def main():
    out = sys.argv[1]
    tab = "exact"
    if "--tab" in sys.argv:
        tab = sys.argv[sys.argv.index("--tab") + 1]
    root = appmod.App()
    root.geometry("1280x800")
    photos = os.environ.get("PHOTOS_DIR") or os.path.join(
        appmod.APP_DIR, "tests", "photos")
    root.folders = [photos]
    root.folder_list.insert("end", photos)

    def grab():
        if root.result is None:
            root.after(300, grab)
            return
        if tab == "similar":
            root.nb.select(1)
        root.update_idletasks()
        root.update()
        import mss
        import mss.tools
        with mss.mss() as s:
            img = s.grab({"top": root.winfo_rooty(), "left": root.winfo_rootx(),
                          "width": root.winfo_width(),
                          "height": root.winfo_height()})
            mss.tools.to_png(img.rgb, img.size, output=out)
        print(f"Screenshot saved: {out}")
        root.destroy()

    root.after(400, lambda: (root._scan(), root.after(500, grab)))
    root.mainloop()


if __name__ == "__main__":
    main()
