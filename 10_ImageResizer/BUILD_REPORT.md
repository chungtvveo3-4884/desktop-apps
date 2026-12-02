# BUILD REPORT — Marketplace Image Resizer v1.0.0 (02/12/2026)

## Decision
Đợt 1 của chương trình "làm hết tất cả" (Chung, 02/12/2026 19:24).
App #1 theo nghiên cứu file 14 (NEW #1, ứng viên mới mạnh nhất):
cùng tệp seller với 3 app QA listing, luật ảnh là luật thật kiểm
chứng được, build nhanh nhất nhóm mới. Chỉ build + kiểm chứng
local — KHÔNG đẩy GitHub, KHÔNG động Partner Center, KHÔNG sửa
workflow (theo lệnh giao việc).

## Rules — verified 02/12/2026 (file 14, 4 nguồn độc lập)
- caspa.ai, xconvert, productphotomachine, tooldiver (đều kiểm tra
  lại tháng 10–11/2026).
- Amazon: tối thiểu 500 px cạnh dài (dưới là không đăng được), nên
  1.000 px+ để bật zoom, nền trắng tinh RGB 255, sản phẩm chiếm
  85% khung hình, tối đa 10.000 px.
- eBay: tối thiểu 500×500, nên ~1.600×1.600, tối đa 12 MB/file,
  tối đa 24 ảnh.
- Etsy: ảnh đầu tối thiểu 635 px, nên 2.000 px+, file trên 1 MB
  "có thể không tải lên xong" trên mạng chậm, bắt buộc 1 ảnh thật
  chưa chỉnh sửa trên nền thật.
- Shopify: nên 2.048×2.048, tối đa 5.000 px / 25 MP / 20 MB.
- Walmart: nên 2.200×2.200, nền trắng, tối đa 5 MB.
- Một file vuông 2.000–2.048 px, sRGB, JPEG, nền trắng tinh thỏa
  cả 4 sàn cùng lúc — đó là preset mà app bán.

## Files
`~/workspace/your_files/TrienKhai_Vong11/10_ImageResizer/`
- `image_resizer.py` — engine: 5 preset, phân tích ảnh, 10 check
  R01–R10, export (resize LANCZOS, đệm trắng vuông, flatten alpha,
  EXIF orientation, hạ quality theo bậc khi vượt cap).
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode,
  preview thumbnail, export results.
- `tests/make_samples.py` — tạo 5 sample (good/bad/noisy/EXIF/
  rotated).
- `test_desktop.py` — 130 assertions, stdlib + Pillow.
- `samples/` — sample_good.png (2400×1800, coverage 89%),
  sample_bad.png (400×300 RGBA, coverage 4%),
  sample_noisy.jpg (2000×2000, 4,7 MB ở q95),
  sample_exif.jpg (EXIF orientation 1), sample_rotated.jpg
  (EXIF orientation 6).
- `requirements.txt` — Pillow==13.0.0 (wheel đã kiểm chứng tải
  được, file 14).
- `STORE_LISTING.md`, `README.md`, this file.

## Presets (engine)
- Amazon 2000×2000, trắng, JPEG q95, không cap.
- eBay 1600×1600, cap 12 MB.
- Etsy 2000×2000 + bản thứ 2 dưới 1 MB (hạ quality 95→15 theo
  bậc cho tới khi vừa).
- Shopify 2048×2048, không cap.
- Walmart 2200×2200, trắng, cap 5 MB.
- Tất cả xuất vuông, đệm trắng tinh, JPEG sRGB. eBay/Shopify
  không bắt buộc nền trắng — đệm trắng ở đó là vô hại, giữ hành
  vi đồng nhất và dễ kiểm chứng.

## Checks R01–R10
R01 nguồn <500 px (FAIL), R02 trong suốt (WARN), R03 CMYK (WARN),
R04 phủ sản phẩm <85% (WARN, heuristic), R05 nguồn nhỏ hơn preset
(WARN, upscale), R06 EXIF (INFO), R07 file nguồn >12 MB (WARN),
R08 tỉ lệ cực đoan >3:1 (WARN), R09 nguồn >10.000 px (FAIL),
R10 export vừa cap (INFO). Free xem R01–R05; Pro xem đủ 10.

## Verification (02/12/2026)
- `python3 test_desktop.py` — **130/130 PASS, exit 0**, chạy 2 lần:
  lần 1 bằng system python3 (Pillow 10.2.0), lần 2 bằng venv
  (Pillow 13.0.0 — đúng version requirements.txt sẽ cài trên
  Windows build). Bao phủ: bảng preset, analyze 5 sample, good
  all-PASS cả 5 preset, bad R01 FAIL + R02/R04/R05 WARN cả 5
  preset, targeted (panorama 5:1 R08, 300×300 R01, CMYK R03),
  export đúng kích thước từng preset + góc pure white, export
  nguồn xấu vẫn ra file (R01 vẫn FAIL sau export), cap hạ quality
  (noisy Etsy <1 MB bước xuống khỏi q95, Walmart <5 MB, eBay
  <12 MB), export_all 5 preset → 6 file đúng tên, EXIF giữ/xóa,
  orientation 6 áp đúng, export deterministic, list_images,
  free/pro sets, key format.
- **2 bug thật tìm được bằng smoke test và đã sửa trước khi chốt:**
  1. Coverage heuristic đếm pixel trong suốt thành đen: ảnh RGBA
     nền trong suốt bị tính coverage 100% (Pillow convert RGB
     biến trong suốt thành đen). Sửa: flatten lên trắng trước khi
     đo (alpha_composite), bad sample về đúng 4%.
  2. Sample good bị tính coverage 70% vì 2 nhãn trắng to vẽ trong
     hộp sản phẩm. Sửa: nhãn dùng xanh nhạt (225,232,245) — vẫn
     tính là sản phẩm, coverage về 89%.
- **1 lỗi nhỏ tìm được khi đọc screenshot và đã sửa:** R07 hiện
  "Source is 0.00 MB" với file nhỏ. Sửa: dưới 1 MB hiện KB
  ("Source is 1 KB"). Test lại 130/130 sau sửa.
- Screenshots (1280×800, **đã đọc lại bằng mắt**): cả 3 đều sạch,
  không tràn layout, chữ không cắt:
  - `imgresizer_free_good.png` — 5/5 PASS, preview hộp xanh đúng.
  - `imgresizer_free_bad.png` — R01 FAIL đỏ + R02/R04/R05 WARN
    vàng, preview chấm đỏ trên nền trắng.
  - `imgresizer_pro_good.png` — PRO unlocked, đủ 10 check, 6 file
    exported (Etsy 2 file), status "1 failed, 3 warnings still
    need a human decision".
  - Chụp bằng Xvfb RIÊNG :91 (không dùng :99), helper
    /tmp/shot_img.py (đã thêm retry khi frame còn đen — lần chụp
    đầu good/pro ra màn đen do cửa sổ map chậm, retry 3 giây thì
    được; helper này dùng lại được cho các app sau).
  - Venv chụp ảnh: /tmp/shot-venv (Pillow 13.0.0 + mss) — venv
    cũ trong thư mục app đã xóa, helper đã trỏ sang venv mới.

## Sửa lỗi layout — cột Details bị cắt ở mép phải (02/12/2026)
- **Lỗi:** ảnh chụp lộ cột Details của bảng Checks bị cắt ở mép
  phải cửa sổ 1280×800 — VD "Longest side is 400 px. Amazon and
  eBay refuse images under 5…", "The image has transparency. It
  will be flattened onto white on ex…", "Product covers about 4%
  of the frame (Amazon asks for 85%). Thi…" — người dùng không
  đọc được hết cảnh báo. Ảnh free_bad bị y hệt; free_good không
  bị (Details ngắn). Ghi chú cũ trong báo cáo này từng cho đây là
  "hành vi bình thường của Treeview" — SAI, đã sửa thật.
- **Nguyên nhân:** tổng độ rộng cột Treeview 850 px + stretch mặc
  định làm cột Details tràn tới đúng mép cửa sổ, trong khi chuỗi
  Details dài nhất ~160 ký tự (~1.000 px) nên bị cắt giữa chữ.
- **Cách sửa (chỉ `app.py`, không động engine — logic check/export
  giữ nguyên, cửa sổ giữ 1280×800):**
  1. Cột Details rút ngắn khi hiển thị: `shorten_details()` cắt ở
     ranh giới từ, tối đa 62 ký tự + " …" (`display_details()`
     trả về cặp cell/full).
  2. Thêm dòng chi tiết đầy đủ dưới bảng (`detail_label`,
     wraplength 880): hiện toàn bộ text của dòng đang chọn; mặc
     định chọn dòng FAIL đầu tiên, nếu không có thì WARN đầu,
     rồi tới dòng đầu — kèm `<<TreeviewSelect>>` để bấm dòng nào
     hiện đủ dòng đó.
  3. Cột cố định, không stretch: Code 45 / Severity 65 / Check
     245 / Status 55 / Details 480 = 890 px (vừa khung phải
     ~915 px); chiều cao bảng 13 → 10 dòng (tối đa 10 check,
     không cần scroll) để chừa chỗ cho dòng chi tiết.
  4. Trong lúc sửa, vòng chụp đầu tiên lộ thêm lỗi phụ: cột Check
     215 px cắt mất chữ "frame" của "Product covers 85% of the
     frame" — đã nới Check lên 245 px.
- **Kiểm chứng sau sửa:** `python3 test_desktop.py` —
  **137/137 PASS, exit 0** (130 gốc giữ nguyên + 7 regression
  mới: tổng độ rộng cột ≤900 px, tiêu đề check dài nhất ≤32 ký
  tự, cell Details dài nhất vừa giới hạn, full detail giữ nguyên
  vẹn message, 3 unit test cho `shorten_details`). Chụp lại cả 3
  ảnh (ghi đè) bằng Xvfb :91 + /tmp/shot-venv, **đã đọc lại bằng
  mắt từng ảnh**: không còn chữ nào bị cắt ở mép phải — Details
  kết thúc bằng " …" trong cửa sổ, dòng chi tiết dưới bảng hiện
  đủ câu R01 ("…resizing up cannot fix this, it adds no detail.
  Use a higher-resolution original."), tiêu đề R04 hiện đủ
  "frame".
- Screenshots lưu tại `00_MSIX_Packaging/screenshots/` với tiền tố
  `imgresizer_`.

## Pricing / licensing
Free (Store) — Pro $9.99 one-time, offline licence key.
Key: `IMGRESIZE-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `IMGRESIZE-00000000`.
Free: Amazon preset only, max 3 images/run, EXIF always stripped.
Pro: all 5 presets, batch folder, keep/strip EXIF.

## Store status
- **Not yet submitted — theo lệnh, chưa động Partner Center.**
  Name "Marketplace Image Resizer" has NOT been availability-checked
  — check it when creating the draft (tên "Offline PDF Toolkit"
  từng bị lấy, không giả định tên này còn trống).
- Workflow: matrix entry CHƯA thêm vào `00_MSIX_Packaging/
  build-store.yml` (theo lệnh không sửa workflow đợt này). Khi
  nộp: `app_dir: 10_ImageResizer`, `exe_name: ImageResizer`,
  `app_id: ChungTran.MarketplaceImageResizer`, `display_name:
  "Marketplace Image Resizer"`. Lưu ý workflow cài
  requirements.txt (Pillow 13.0.0) — PyInstaller `--onefile
  --windowed` như các app trước.
- MSIX build chạy với workflow_dispatch sau khi file lên GitHub.

## Honest limits
- Chỉ resize / đệm trắng / flatten trong suốt — KHÔNG tách nền
  (cần segmentation/ML, ngoài stdlib + Pillow). Ghi rõ trong app,
  README và STORE_LISTING.
- Check "sản phẩm chiếm 85% khung" chỉ là heuristic theo pixel
  không trắng, không đảm bảo tuyệt đối.
- Upscale không thêm chi tiết: nguồn <500 px không đạt luật
  Amazon/eBay dù đã resize; app vẫn xuất file nhưng giữ R01 FAIL.
- Tất cả export đều vuông nền trắng (kể cả eBay/Shopify không bắt
  buộc trắng) — hành vi đồng nhất, dễ kiểm chứng.
- Không đọc file Excel, không sửa nội dung ảnh (chỉ kích thước /
  nền / định dạng). Không kiểm tra "1 ảnh thật chưa chỉnh sửa"
  của Etsy — đó là quy định về nguồn ảnh, app không xác minh được.
- Ảnh CMYK được convert sang sRGB — màu có thể lệch nhẹ (đã cảnh
  báo ở R03).
