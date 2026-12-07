#!/usr/bin/env python3
"""Generate sample files for Podcast Audiogram Maker.

Run from the 26_PodcastAudiogram folder:
    python3 tests/make_samples.py
Writes samples/sample_ep1.mp3 (6s, 440 Hz with tremolo so the
waveform visibly varies), samples/sample_ep2.wav (3s, 660 Hz),
samples/sample_cover.png (1200x1200 cover art drawn with PIL)
and samples/sample_bad.txt (not an audio file — error case).

Regenerated on every test run; the test suite calls this first.
"""

import os
import subprocess
import sys

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-800:]
    return proc


def make_audio():
    # 6s MP3 with tremolo so showwaves has something to draw.
    # Level: the sine lavfi source is quiet (peak ~-18 dB), so
    # +15 dB brings it to ~-3 dB peak — a realistic podcast
    # level. (With -6 dB the waveform was barely visible even
    # with draw=full:scale=sqrt.)
    run(["ffmpeg", "-y", "-f", "lavfi",
         "-i", "sine=frequency=440:duration=6",
         "-af", "tremolo=f=0.7:d=0.9,volume=15dB",
         "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k",
         os.path.join(SAMPLES_DIR, "sample_ep1.mp3")])
    # 3s WAV, different pitch.
    run(["ffmpeg", "-y", "-f", "lavfi",
         "-i", "sine=frequency=660:duration=3",
         "-af", "tremolo=f=1.0:d=0.8,volume=15dB",
         "-ac", "2", "-c:a", "pcm_s16le",
         os.path.join(SAMPLES_DIR, "sample_ep2.wav")])


def make_cover():
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1200, 1200), (22, 35, 61))
    draw = ImageDraw.Draw(img)
    # Diagonal accent bands.
    for i, col in enumerate(((255, 64, 129), (64, 180, 255),
                             (255, 200, 60))):
        draw.rectangle([0, 180 + i * 90, 1200, 230 + i * 90],
                       fill=col)
    try:
        font_big = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            150)
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 64)
    except OSError:
        font_big = ImageFont.load_default()
        font_small = ImageFont.load_default()
    draw.text((80, 480), "MIDNIGHT", fill=(255, 255, 255),
              font=font_big)
    draw.text((80, 650), "CASE FILES", fill=(255, 255, 255),
              font=font_big)
    draw.text((80, 880), "True stories, told after dark",
              fill=(204, 204, 204), font=font_small)
    img.save(os.path.join(SAMPLES_DIR, "sample_cover.png"))


def make_bad():
    with open(os.path.join(SAMPLES_DIR, "sample_bad.txt"),
              "w", encoding="utf-8") as fh:
        fh.write("This is not an audio file.\n")


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    make_audio()
    make_cover()
    make_bad()
    print("samples written to", SAMPLES_DIR)


if __name__ == "__main__":
    main()
