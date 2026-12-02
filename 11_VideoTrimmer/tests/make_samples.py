#!/usr/bin/env python3
"""Generate the sample videos for Simple Lossless Video Trimmer.

    python3 tests/make_samples.py

Regenerates samples/sample.mp4 (10 s, 640x360, H.264 + AAC sine
tone, keyframe every 1 s so lossless trims land close to the
requested times) and samples/corrupt.mp4 (random bytes — not a
video, for the error path). Needs ffmpeg on PATH.
"""

import os
import random
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    sample = os.path.join(SAMPLES, "sample.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=10",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
        "-c:v", "libx264", "-g", "25", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", sample,
    ], check=True)
    corrupt = os.path.join(SAMPLES, "corrupt.mp4")
    with open(corrupt, "wb") as fh:
        fh.write(bytes(random.randrange(256) for _ in range(4096)))
    print(f"wrote {sample}")
    print(f"wrote {corrupt}")


if __name__ == "__main__":
    main()
