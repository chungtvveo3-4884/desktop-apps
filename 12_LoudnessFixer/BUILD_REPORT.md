# BUILD REPORT — Podcast Loudness Fixer v1.0.0 (02/12/2026)

## Decision
Đợt 2 trong chương trình "làm hết tất cả" của Chung (lệnh 02/12/2026
19:24). App #3 file 13: chuẩn hóa độ to podcast — stereo −16 LUFS /
mono −19 LUFS, true peak −1 dBTP. Đối thủ: Lufsonic $49 (Windows),
AudioQC €39 (Mac-only), PX7 €15 (Mac-only); Youlean chỉ đo, không
chuẩn hóa file. Giá bán: Pro **$14,99 một lần** — rẻ hơn Lufsonic
3 lần, đúng khuôn $9–$30.

## Chuẩn + cách làm — đã kiểm chứng bằng ffmpeg thật
- Engine `loudness.py` dùng ffmpeg `loudnorm` dual-pass: pass 1 đo
  (integrated LUFS, true peak, LRA, threshold), pass 2 áp
  `measured_I/TP/LRA/thresh` + `offset` + `linear=true` (chỉ đổi
  gain, không nén động), rồi đo lại output để kiểm chứng.
- Đo bằng ffmpeg 8.1.2 trên máy này. Target: stereo −16, mono −19,
  TP −1 dBTP, LRA 11 LU. Dung sai hứa trong app: ±0,5 LUFS.
- Input MP3/WAV/M4A; output giữ nguyên định dạng (MP3 → libmp3lame
  192k, WAV → pcm_s16le, M4A → aac 192k), lưu cạnh file gốc với hậu
  tố `_fixed`, file gốc không bao giờ bị ghi đè.

## Files
`~/workspace/your_files/TrienKhai_Vong11/12_LoudnessFixer/`
- `loudness.py` — engine: probe (ffprobe, fallback parse `ffmpeg
  -i`), measure, assess, normalize, licence key.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — tạo 4 sample audio bằng ffmpeg + engine.
- `test_desktop.py` — 61 assertions, ffmpeg thật, không mock.
- `samples/` — sample_good.wav (−16,0 LUFS), sample_bad_loud.mp3
  (−9,3 LUFS), sample_bad_quiet.wav (−30,1 LUFS), sample_mono.wav
  (mono, −12,0 LUFS).
- `requirements.txt` — stdlib only (ffmpeg là binary ngoài, không
  phải dependency Python).
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026)
- `python3 test_desktop.py` — **62/62 PASS**, exit 0 (chạy lại lần
  cuối trên đúng code đã giao + 1 regression test mới, ~4,5 phút).
- **Packaging bug found + fixed by main agent 02/12 (before MSIX build):**
  `_bundled()` searched only the script dir / cwd / `_MEIPASS` — under
  PyInstaller onefile the bundled `ffmpeg.exe` lives next to the installed
  exe, i.e. `dirname(sys.executable)`, which was NOT searched, so the
  shipped app would have found no ffmpeg on a real Windows machine.
  Fixed: `dirname(abspath(sys.executable))` added to the search bases.
  Regression test added (fake `ffmpeg` + patched `sys.executable` → found).
  Same fix applied to Video Trimmer `find_ffmpeg()` (02/12).
  cuối trên đúng code đã giao). Bao gồm: probe (kênh, thời lượng,
  codec), measure (good −16, loud −9, quiet −30, mono −12),
  assess (IN SPEC / TOO LOUD / TOO QUIET / PEAK TOO HIGH), chuẩn
  mặc định mono −19 / stereo −16, normalize MP3 ồn → −16 (±0,5,
  TP ≤ −0,9, giữ thời lượng, file gốc nguyên vẹn), WAV lặng → −16,
  mono → −19 tự động, custom target −14, file đã chuẩn normalize
  lại vẫn −16, M4A round-trip (aac), convert WAV → MP3 theo đuôi
  file đích, metadata (Free xóa tag artist, Pro giữ), lỗi (file
  text, .flac không hỗ trợ, file thiếu, output trùng input), key
  (test key hợp lệ, key sai tổng, chữ thường, sai prefix), và
  **regression test GUI** (xem mục bug).
- Screenshots 1280×800, **đã đọc lại bằng mắt, layout sạch, không
  tràn, không cắt chữ**, trong
  `00_MSIX_Packaging/screenshots/`:
  - `loudness_free_good.png` — Free, sample_good.wav −16,1 LUFS,
    IN SPEC (xanh).
  - `loudness_free_bad.png` — Free, 2 file out of spec: −9,3 TOO
    LOUD và −30,1 TOO QUIET (đỏ).
  - `loudness_pro_good.png` — Pro sau normalize: Before −9,3 /
    −30,1, After −16,4 / −16,1, cả 2 IN SPEC.
  Chụp bằng Xvfb riêng display **:95** (không dùng :99).

## Bugs tìm được + đã sửa
1. **Bug thật, phát hiện qua screenshot review (ảnh pro đầu tiên):
   cột Before hiển thị sai giá trị After.** `normalize_all()` ghi
   đè `entry["measured"] = result["after"]`, nên sau khi normalize
   cột Before hiện −16,4/−16,1 thay vì −9,3/−30,1. Sửa: giữ nguyên
   `entry["measured"]` (giá trị đo gốc); cột After lấy từ
   `result["after"]`. Đã thêm **regression test GUI** chạy App
   thật dưới Xvfb :95, assert Before giữ −9/−30 và After là −16
   (4 assertions, đều PASS).
2. **Bug thật trong engine, phát hiện khi tạo sample: codec chọn
   theo đuôi file NGUỒN thay vì file ĐÍCH.** `normalize_file(wav
   → .mp3)` sẽ ghi PCM vào container MP3. Sửa: codec lấy từ đuôi
   `dst`, kèm kiểm tra đuôi đích không hỗ trợ → LoudnessError.
   Test "wav -> mp3 output is mp3" bao lại.
3. **Hành vi đo lường (không phải bug code): tone sine của lavfi
   chỉ đạt đỉnh khoảng −18 dBFS, không phải 0 dBFS** — mức đo ban
   đầu lệch ~20 dB so với dự tính. Xử lý: `make_samples.py` tự
   hiệu chuẩn — tạo tone rồi normalize bằng chính engine tới đúng
   giá trị LUFS mục tiêu và verify lại (±0,5), thay vì đoán từ
   dBFS. Test suite cũng dùng giá trị đo được, không đoán tuyệt
   đối.
4. **Vấn đề chụp screenshot (không phải bug app): chụp bằng sleep
   cố định cho ra ảnh đen** khi máy tải nặng (demo đo/normalize
   chạy trong `__init__`, cửa sổ chỉ hiện sau khi demo xong; sleep
   12–30s không đủ). Sửa: app in `DEMO READY` khi demo xong,
   script chụp đợi marker này (timeout 60s good/bad, 150s pro)
   rồi mới grab. Chụp lại đủ 3 ảnh đúng nội dung.
5. Lỗi thao tác khi chụp: lần đầu chạy script bằng system python
   (không có mss — mss ở trong venv) và grabber không có DISPLAY
   (sửa: `mss.mss(display=":95")` + chạy script bằng venv python).
   Không ảnh hưởng app.

## Pricing / licensing
Free (Store) — Pro $14,99 one-time, offline licence key.
Key: `LOUDNESS-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `LOUDNESS-00000000`.

## Bundle ffmpeg cho bản Windows (chưa làm — việc của workflow)
- Workflow tải zip đã pin từ gyan.dev (`ffmpeg-release-essentials.zip`
  redirect 303 sang `ffmpeg-9.1-essentials_build.zip`, ~109–113 MB),
  giải nén **`ffmpeg.exe` + `ffprobe.exe`**, stage cạnh exe app
  trước bước MSIX. App tìm binary theo thứ tự: env
  `LOUDNESS_FIXER_FFMPEG`/`FFPROBE` → cạnh script/exe/`_MEIPASS` →
  PATH. Nếu chỉ có `ffmpeg.exe`, probe fallback sang parse
  `ffmpeg -i` (đã implement, chưa có test riêng vì ffprobe có sẵn
  trên máy dev).
- Build essentials là **GPL** (có libx264): kèm licence + attribution
  của ffmpeg trong package. MSIX ~110 MB, giới hạn Store 25 GB.
- Chi tiết đầy đủ trong README.md.

## Store status
- **Chưa nộp.** Tên "Podcast Loudness Fixer" CHƯA kiểm tra còn trống
  trên Partner Center — kiểm tra khi tạo draft (tên "Offline PDF
  Toolkit" plain từng bị lấy, không giả định tên này còn trống).
- **KHÔNG đẩy GitHub, KHÔNG động Partner Center, KHÔNG sửa
  workflow** trong đợt này theo lệnh — code chỉ nằm local. Khi nộp:
  thêm entry vào `00_MSIX_Packaging/build-store.yml` (app_dir:
  `12_LoudnessFixer`, exe_name: `LoudnessFixer`, app_id:
  `ChungTran.PodcastLoudnessFixer`, display_name: "Podcast
  Loudness Fixer") + nối bước bundle ffmpeg.exe/ffprobe.exe vào
  workflow, rồi build MSIX qua workflow_dispatch.

## Honest limits (ghi trong app + STORE_LISTING)
- Tăng gain cho file lặng cũng nâng cả tiếng nền (noise floor) —
  app không khử ồn.
- Lossy in → lossy out: normalize MP3 không khôi phục chất lượng
  gốc; WAV in → WAV out giữ lossless.
- Không tách giọng, không khử ồn, không de-ess. Gain tuyến tính
  (`linear=true`): file có đoạn to/nhỏ không đều vẫn giữ độ không
  đều; LRA chỉ báo cáo, không ép xuống.
- MP3 encode làm lệch nhẹ kết quả: normalize MP3 về −16 đo lại
  được −16,4 (vẫn trong ±0,5).
- LRA của tone sine thuần là 0,0 LU — đúng bản chất tín hiệu test,
  không phải lỗi đo.
