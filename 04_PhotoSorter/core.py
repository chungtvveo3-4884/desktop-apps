"""Photo Library Sorter + Duplicate Cleaner — core engine (no GUI).

Pure logic: scanning, exact/similar duplicate detection, EXIF dates,
sort planning, safe-delete trash + undo, licence validation, reports.
No network calls. Only dependency: Pillow.
"""
import csv
import hashlib
import json
import os
import shutil
from datetime import datetime

from PIL import Image

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
SIMILAR_THRESHOLD = 5          # dHash Hamming distance <= 5 => similar
MAX_UNDO = 50
TRASH_DIRNAME = "_trash"
UNDO_LOG = "undo_log.json"
LICENCE_FILE = "licence.txt"
LICENCE_PREFIX = "PHOTOSORTER-"

# EXIF tags
EXIF_DATETIME_ORIGINAL = 36867
EXIF_DATETIME = 306


# ---------------------------------------------------------------- hashing
def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dhash(path):
    """Difference hash: grayscale, resize 9x8, compare adjacent pixels.

    Returns a 64-bit int, or None if the file cannot be decoded as an image.
    """
    try:
        with Image.open(path) as im:
            im = im.convert("L").resize((9, 8), Image.LANCZOS)
            px = list(im.getdata())
    except Exception:
        return None
    bits = 0
    for y in range(8):
        row = y * 9
        for x in range(8):
            bits = (bits << 1) | (1 if px[row + x] > px[row + x + 1] else 0)
    return bits


def hamming(a, b):
    return bin(a ^ b).count("1")


# ---------------------------------------------------------------- scanning
def collect_images(folders):
    """Recursively collect supported image files under the given folders."""
    found = []
    for folder in folders:
        for root, _dirs, files in os.walk(folder):
            for name in files:
                if os.path.splitext(name)[1].lower() in SUPPORTED_EXTS:
                    found.append(os.path.join(root, name))
    return sorted(found)


def image_info(path):
    """Return dict with path, size, dimensions, date (EXIF or mtime)."""
    info = {"path": path, "size": os.path.getsize(path)}
    try:
        with Image.open(path) as im:
            info["width"], info["height"] = im.size
            info["date"] = exif_date(im)
    except Exception:
        info["width"] = info["height"] = 0
        info["date"] = None
    if info["date"] is None:
        info["date"] = datetime.fromtimestamp(os.path.getmtime(path))
    info["date_source"] = "exif" if _has_exif_date(path) else "mtime"
    return info


def _has_exif_date(path):
    try:
        with Image.open(path) as im:
            exif = im._getexif() or {}
            return bool(exif.get(EXIF_DATETIME_ORIGINAL) or exif.get(EXIF_DATETIME))
    except Exception:
        return False


def exif_date(im):
    """EXIF DateTimeOriginal (else DateTime) as datetime, or None."""
    try:
        exif = im._getexif() or {}
    except Exception:
        return None
    raw = exif.get(EXIF_DATETIME_ORIGINAL) or exif.get(EXIF_DATETIME)
    if not raw:
        return None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(str(raw).strip(), fmt)
        except ValueError:
            continue
    return None


class _UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def scan(folders, progress=None):
    """Scan folders. Returns dict with 'exact' and 'similar' groups.

    Each group is a list of image_info dicts. Exact groups share a SHA-256;
    similar groups share dHash distance <= SIMILAR_THRESHOLD (transitive).
    Files already in an exact group are excluded from similar groups.
    """
    paths = collect_images(folders)
    infos = []
    for i, p in enumerate(paths):
        info = image_info(p)
        try:
            info["sha256"] = file_sha256(p)
        except OSError:
            continue
        info["dhash"] = dhash(p)
        infos.append(info)
        if progress:
            progress(i + 1, len(paths))

    exact = []
    by_hash = {}
    for info in infos:
        by_hash.setdefault(info["sha256"], []).append(info)
    for group in by_hash.values():
        if len(group) > 1:
            exact.append(sorted(group, key=lambda x: x["path"]))

    exact_paths = {info["path"] for g in exact for info in g}
    hashed = [info for info in infos
              if info["dhash"] is not None and info["path"] not in exact_paths]
    uf = _UnionFind(len(hashed))
    for i in range(len(hashed)):
        for j in range(i + 1, len(hashed)):
            if hamming(hashed[i]["dhash"], hashed[j]["dhash"]) <= SIMILAR_THRESHOLD:
                uf.union(i, j)
    buckets = {}
    for i, info in enumerate(hashed):
        buckets.setdefault(uf.find(i), []).append(info)
    similar = [sorted(g, key=lambda x: x["path"]) for g in buckets.values()
               if len(g) > 1]

    return {"files": infos, "exact": exact, "similar": similar}


def auto_select(group):
    """Pick the keeper of a group: largest file, tie-break newest date.

    Returns (keeper, [duplicates to remove]).
    """
    keeper = max(group, key=lambda x: (x["size"], x["date"]))
    return keeper, [info for info in group if info is not keeper]


# ---------------------------------------------------------------- sorting
def sort_plan(files, dest_root):
    """Plan moves into dest_root/YYYY/MM by date. Returns list of
    (src, dst) tuples; dst names are collision-safe (suffix _2, _3...)."""
    plan = []
    seen = {}
    for info in files:
        d = info["date"]
        sub = os.path.join(dest_root, "%04d" % d.year, "%02d" % d.month)
        base = os.path.basename(info["path"])
        dst = os.path.join(sub, base)
        if os.path.exists(dst) or dst in seen:
            stem, ext = os.path.splitext(base)
            n = 2
            while True:
                cand = os.path.join(sub, "%s_%d%s" % (stem, n, ext))
                if not os.path.exists(cand) and cand not in seen:
                    dst = cand
                    break
                n += 1
        seen[dst] = True
        plan.append((info["path"], dst))
    return plan


def apply_sort_plan(plan):
    for src, dst in plan:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
    return len(plan)


# ------------------------------------------------------- safe delete / undo
def trash_dir(app_dir):
    return os.path.join(app_dir, TRASH_DIRNAME)


def safe_delete(paths, app_dir):
    """Move files into _trash (unique names) and append an undo entry.

    Returns the undo entry dict. Never deletes permanently.
    """
    tdir = trash_dir(app_dir)
    os.makedirs(tdir, exist_ok=True)
    moved = []
    for src in paths:
        name = os.path.basename(src)
        dst = os.path.join(tdir, name)
        if os.path.exists(dst):
            stem, ext = os.path.splitext(name)
            n = 2
            while os.path.exists(os.path.join(tdir, "%s_%d%s" % (stem, n, ext))):
                n += 1
            dst = os.path.join(tdir, "%s_%d%s" % (stem, n, ext))
        shutil.move(src, dst)
        moved.append({"src": src, "trash": dst})
    entry = {"time": datetime.now().isoformat(timespec="seconds"),
             "moved": moved}
    log = load_undo_log(app_dir)
    log.append(entry)
    log = log[-MAX_UNDO:]
    save_undo_log(app_dir, log)
    return entry


def load_undo_log(app_dir):
    path = os.path.join(app_dir, UNDO_LOG)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_undo_log(app_dir, log):
    with open(os.path.join(app_dir, UNDO_LOG), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)


def undo_last(app_dir):
    """Restore the most recent undo entry. Returns (restored, missing)."""
    log = load_undo_log(app_dir)
    if not log:
        return [], []
    entry = log.pop()
    restored, missing = [], []
    for item in entry["moved"]:
        if os.path.exists(item["trash"]):
            os.makedirs(os.path.dirname(item["src"]), exist_ok=True)
            shutil.move(item["trash"], item["src"])
            restored.append(item["src"])
        else:
            missing.append(item["src"])
    save_undo_log(app_dir, log)
    return restored, missing


# ---------------------------------------------------------------- licence
def licence_is_valid(key):
    """Valid key: 'PHOTOSORTER-' + 8 hex chars, sum of hex digit values
    mod 16 == 0. Case-insensitive, whitespace tolerated."""
    if not key:
        return False
    key = key.strip().upper()
    if not key.startswith(LICENCE_PREFIX):
        return False
    body = key[len(LICENCE_PREFIX):]
    if len(body) != 8:
        return False
    try:
        values = [int(c, 16) for c in body]
    except ValueError:
        return False
    return sum(values) % 16 == 0


def read_licence(app_dir):
    path = os.path.join(app_dir, LICENCE_FILE)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def write_licence(app_dir, key):
    with open(os.path.join(app_dir, LICENCE_FILE), "w", encoding="utf-8") as f:
        f.write(key.strip() + "\n")


def is_pro(app_dir):
    key = read_licence(app_dir)
    return licence_is_valid(key) if key else False


# ---------------------------------------------------------------- reports
def export_report_txt(path, result):
    lines = ["Photo Sorter + Duplicate Cleaner — scan report",
             "Generated: %s" % datetime.now().isoformat(timespec="seconds"),
             "Files scanned: %d" % len(result["files"]),
             "Exact duplicate groups: %d" % len(result["exact"]),
             "Similar photo groups: %d" % len(result["similar"]), ""]
    for label, groups in (("EXACT DUPLICATES", result["exact"]),
                          ("SIMILAR PHOTOS", result["similar"])):
        lines.append("== %s ==" % label)
        for i, group in enumerate(groups, 1):
            keeper, dups = auto_select(group)
            lines.append("Group %d (keeper: %s):" % (i, keeper["path"]))
            for info in group:
                tag = "KEEP " if info is keeper else "DUP  "
                lines.append("  %s %s  %dx%d  %d bytes  %s" % (
                    tag, info["path"], info["width"], info["height"],
                    info["size"], info["date"].strftime("%Y-%m-%d %H:%M")))
        lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def export_report_csv(path, result):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["group_type", "group_no", "role", "path", "width",
                    "height", "size_bytes", "date", "date_source", "sha256"])
        for label, groups in (("exact", result["exact"]),
                              ("similar", result["similar"])):
            for i, group in enumerate(groups, 1):
                keeper, _ = auto_select(group)
                for info in group:
                    w.writerow([label, i,
                                "keeper" if info is keeper else "duplicate",
                                info["path"], info["width"], info["height"],
                                info["size"],
                                info["date"].strftime("%Y-%m-%d %H:%M:%S"),
                                info["date_source"], info["sha256"]])
    return path
