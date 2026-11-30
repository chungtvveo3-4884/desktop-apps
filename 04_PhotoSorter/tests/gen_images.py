"""Generate the test photo set for Photo Sorter tests.

Layout (all under tests/photos/):
  base.jpg            - base photo (random noise, seed 1)
  base_copy.jpg       - byte-identical copy of base.jpg
  base_small.jpg      - base resized to 50% (similar)
  base_lowq.jpg       - base recompressed JPEG quality 60 (similar)
  unique1.jpg         - unrelated photo (seed 2)
  unique2.jpg         - unrelated photo (seed 3)
  unique3.png         - unrelated photo (seed 4, PNG)
  exif_dated.jpg      - photo with EXIF DateTimeOriginal 2021:05:17
Run: python3 gen_images.py
"""
import os
import random
import shutil
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "photos")


def noise_image(seed, size=(400, 300)):
    """Coarse random colour grid: each 20x20 cell is one random colour.

    The cell structure is seed-dependent (so different seeds give very
    different dHashes), yet survives resizing and JPEG recompression
    (so copies of the same image stay within dHash distance <= 5).
    """
    rnd = random.Random(seed)
    im = Image.new("RGB", size)
    px = im.load()
    cell = 20
    cols = (size[0] + cell - 1) // cell
    rows = (size[1] + cell - 1) // cell
    grid = [[(rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255))
             for _ in range(cols)] for _ in range(rows)]
    for y in range(size[1]):
        for x in range(size[0]):
            base = grid[y // cell][x // cell]
            px[x, y] = tuple((c + rnd.randint(-6, 6)) % 256 for c in base)
    return im


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    base = noise_image(1)
    base.save(os.path.join(OUT, "base.jpg"), quality=92)
    shutil.copyfile(os.path.join(OUT, "base.jpg"),
                    os.path.join(OUT, "base_copy.jpg"))
    small = base.resize((200, 150), Image.LANCZOS)
    small.save(os.path.join(OUT, "base_small.jpg"), quality=92)
    base.save(os.path.join(OUT, "base_lowq.jpg"), quality=60)

    noise_image(2).save(os.path.join(OUT, "unique1.jpg"), quality=92)
    noise_image(3).save(os.path.join(OUT, "unique2.jpg"), quality=92)
    noise_image(4).save(os.path.join(OUT, "unique3.png"))

    dated = noise_image(5)
    exif = Image.Exif()
    exif[36867] = "2021:05:17 10:30:00"   # DateTimeOriginal
    dated.save(os.path.join(OUT, "exif_dated.jpg"), quality=92, exif=exif)

    print("generated %d files in %s" % (len(os.listdir(OUT)), OUT))


if __name__ == "__main__":
    main()
