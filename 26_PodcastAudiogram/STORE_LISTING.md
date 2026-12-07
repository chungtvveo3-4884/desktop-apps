# Podcast Audiogram Maker — Microsoft Store listing

## App name
**Podcast Audiogram Maker**

## Short description (Store, 1 line)
Turn podcast audio into a vertical video with an animated
waveform, cover art and title — one click, batch a whole
queue, offline.

## Description
Headliner Free lets you make one unwatermarked audiogram a
month. CapCut can do it, but only by hand, step by step.
Podcast Audiogram Maker does it in one click, fully offline,
with no watermark and no subscription:

- Pick an audio file (MP3, WAV, M4A, AAC, FLAC, OGG), a cover
  image and an episode title — get a vertical 9:16 video
  (1080×1920) ready for TikTok, Reels and Shorts, or a square
  1:1 video (1080×1080, Pro) for feeds.
- Animated waveform that moves with your audio — three styles:
  Bars, Wave and Center line (Pro). Your cover art fills the
  background (darkened) and sits large in the frame, the
  episode title and subtitle sit underneath, and a progress bar
  with running time shows listeners how far in they are.
- Batch a whole queue in Pro: add ten episodes, press Render
  once, get ten videos. Free renders 3 audiograms per run,
  Bars style, 9:16 only, one file at a time.
- Audio is copied untouched when it already fits MP4 (MP3 /
  AAC); anything else is re-encoded to AAC 192k. Video is
  H.264, 30 fps. Output length always matches the audio.
- Everything runs on your own machine. No account, no upload,
  no watermark, no subscription.

Honest limits: v1.0 has no automatic captions (no
speech-to-text), so the video shows the episode title, not a
transcript. Render time grows with episode length — a
60-minute episode takes minutes, one file at a time. The
waveform shows amplitude, not a transcript. WAV/FLAC/OGG
sources are re-encoded to AAC 192k; MP3/AAC sources are copied
untouched.

## Keywords (7)
podcast audiogram maker, waveform video maker, podcast to
video, audiogram creator, podcast promotion video, vertical
video maker, social media clips

## Category
Multimedia Design

## Pricing
Free with in-app purchase: Pro unlock $14.99 one-time.
Free: 3 renders per run, Bars waveform, 9:16 only, one file
at a time. Pro: unlimited renders, all 3 waveform styles,
9:16 + 1:1, batch a whole queue, choose output folder.

## Age rating
No to all content questions. Yes to "purchase digital goods"
(Pro unlock) — produces the "In-App Purchases" descriptor.

## Privacy
Yes, my product uses personal information (forced by the
runFullTrust capability declaration). Provide privacy policy
text, no URL: "Podcast Audiogram Maker collects no personal
information. It runs entirely on your device, processes only
the audio and image files you choose, and sends nothing to
any server." Contact: chungtv.veo3@gmail.com.

## Notes for certification
runFullTrust justification: the app is a classic Win32 desktop
app packaged with PyInstaller; it needs to run the bundled
ffmpeg.exe as a child process to render video, and to read /
write the audio, image and video files the user picks.
The app works fully offline and never accesses the network.
Fonts: DejaVu Sans (bundled, OFL-licensed) is used for the
on-video title text.

## Screenshots (1280x800)
- audiogram_good.png — Free, 1 episode ready to render.
- audiogram_bad.png — Free, 1 file rejected (not audio).
- audiogram_pro.png — Pro, 2 episodes rendered, Wave, 1:1.

## App details for packaging
- exe_name: AudiogramMaker
- app_id (expected): ChungTran.PodcastAudiogramMaker
- version: 1.0.2.0
- workflow extra_data: "26_PodcastAudiogram/fonts;fonts"
  (DejaVu fonts for drawtext — same pattern as PdfFiller)
- ffmpeg step: same as VideoTrimmer / LoudnessFixer
  (ffmpeg.exe + ffprobe.exe bundled next to the exe)
- Licence key prefix: AUDI- (test key AUDI-00000000, never ship)
