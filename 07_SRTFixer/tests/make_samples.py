#!/usr/bin/env python3
"""Generate sample .srt/.vtt files for SRT Subtitle Fixer tests.

Run from the 07_SRTFixer folder:
    python3 tests/make_samples.py
Writes samples/*.srt (and one .vtt) into samples/.
"""

import os

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

GOOD_SRT = """1
00:00:01,000 --> 00:00:04,000
Welcome to the video.

2
00:00:05,000 --> 00:00:08,500
This subtitle file is clean.
Every cue is timed correctly.

3
00:00:10,000 --> 00:00:13,000
Short lines, good reading speed.
"""

# Every planted problem, one per cue, in order:
# 2 = overlap with cue 1; 3 = line over 42 chars; 4 = 3 lines;
# 5 = reading speed over 20 cps; 6 = 0.4 s duration;
# 7 = 9 s duration; 8 = 50 ms gap after cue 7; 9 = empty;
# 10 = duplicate of cue 8's text; 11 = formatting tags; 12 = bad number.
BAD_SRT = """1
00:00:01,000 --> 00:00:04,000
First cue, perfectly fine.

2
00:00:03,500 --> 00:00:06,000
This cue starts before the first one ends.

3
00:00:07,000 --> 00:00:10,000
This single line is far too long for any subtitle track.

4
00:00:11,000 --> 00:00:14,000
Three lines in one cue
is more than viewers
can comfortably read.

5
00:00:15,000 --> 00:00:16,000
Twenty eight characters in one second is too fast.

6
00:00:18,000 --> 00:00:18,400
Blink.

7
00:00:19,000 --> 00:00:28,000
Nine seconds is far too long for a single subtitle cue.

8
00:00:28,050 --> 00:00:30,000
Only fifty milliseconds after the last one.

9
00:00:31,000 --> 00:00:33,000

10
00:00:34,000 --> 00:00:36,000
Only fifty milliseconds after the last one.

11
00:00:37,000 --> 00:00:40,000
<i>Italic text</i> with a <b>bold</b> word.

12
00:00:41,000 --> 00:00:43,000
Numbering jumps here, but that is not a check.
"""

MALFORMED_SRT = """1
00:00:01,000 --> 00:00:03,000
A valid first cue.

2
00:00:04,000 -> 00:00:06,000
Broken arrow, bad timestamp line.

3
00:00:07,000 --> 00:00:09,000
A valid third cue.
"""

EMPTY_SRT = ""

GOOD_VTT = """WEBVTT

00:00:01.000 --> 00:00:04.000
Welcome to the video.

00:00:05.000 --> 00:00:08.500
This WebVTT file is clean too.
"""

FILES = {
    "sample_good.srt": GOOD_SRT,
    "sample_bad.srt": BAD_SRT,
    "sample_malformed.srt": MALFORMED_SRT,
    "sample_empty.srt": EMPTY_SRT,
    "sample_good.vtt": GOOD_VTT,
}


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    for name, content in FILES.items():
        path = os.path.join(SAMPLES_DIR, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        print(f"Wrote {path} ({len(content.encode('utf-8'))} bytes)")


if __name__ == "__main__":
    main()
