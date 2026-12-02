# BUILD REPORT — Shopify Product QA Checker (v1.0)
Ngày: 02/12/2026. Đợt 2 chương trình "làm hết tất cả".
Chỉ build + kiểm chứng local — KHÔNG đẩy GitHub, KHÔNG động
Partner Center, KHÔNG sửa workflow.

## App tóm tắt
- Thư mục: `~/workspace/your_files/TrienKhai_Vong11/15_ShopifyQA/`
- Đọc file CSV `products_export` của Shopify → kiểm tra **35
  check (S01–S35)** → sửa lỗi cơ khí → xuất CSV đã sửa (hoặc
  batch cả thư mục ở bản Pro).
- Free: 10 check lõi (S01–S10) + basic fix. Pro $9,99 một lần:
  đủ 35 check + full fix + batch thư mục. Key Pro:
  `SHOPIFYQA-` + 8 hex, tổng chữ số mod 16 == 0; key test
  `SHOPIFYQA-00000000` (chỉ dùng cho screenshot, không ship).
- Stdlib thuần (csv, io, os, re, tkinter). Không mạng, không API
  Shopify, không tài khoản.

## Vì sao 35 check thay vì 30
Khuôn AmazonQA/eBayQA là 30 check, nhưng đặc tả đợt này liệt kê
rõ 4 nhóm bắt buộc phải có — Title trùng lặp, Barcode, Image Src
(đủ 4 khía cạnh), Variant option, Published/Status — nên cần 35
mới phủ hết mà không gộp 2 lỗi không liên quan vào 1 check.
Free vẫn đúng 10 check lõi như khuôn.

## Danh sách check + nguồn luật (kiểm chứng 02/12/2026)
| Mã | Mức | Check | Nguồn |
|----|-----|-------|-------|
| S01 | ERROR | Thiếu cột bắt buộc Title / Handle | Shopify Help Center "Using CSV files to import and export products": new product chỉ bắt buộc Title; thêm variant/cập nhật bắt buộc thêm Handle |
| S02 | ERROR | Trùng tên cột header | Định dạng CSV Shopify (cột trùng gây mơ hồ) |
| S03 | ERROR | File không phân cách bằng dấu phẩy | Cùng nguồn trên: file CSV phải comma-separated |
| S04 | ERROR | Không có dòng dữ liệu | Cùng nguồn trên |
| S05 | ERROR | Title trống | Cùng nguồn trên: Title bắt buộc |
| S06 | WARN | Title > 70 ký tự | SEO best practice: Google cắt tiêu đề khoảng 60–70 ký tự |
| S07 | ERROR | Title > 255 ký tự | Giới hạn import Shopify (Matrixify, từ hành vi import thật): Title dài hơn 255 ký tự làm fail dòng |
| S08 | ERROR | Dòng sản phẩm không có Handle | Cùng nguồn Help Center: Handle là định danh duy nhất; Shopify chỉ tự sinh handle cho sản phẩm đơn mới, không gắn được variant/cập nhật nếu thiếu |
| S09 | ERROR | Handle không phải slug hợp lệ (chữ hoa/khoảng trắng/ký tự lạ, hoặc > 255 ký tự) | Help Center: handle chỉ gồm chữ, gạch ngang, số, không khoảng trắng; giới hạn 255 ký tự (Matrixify) |
| S10 | ERROR | Một Handle mang 2 Title khác nhau | Help Center: các dòng cùng Handle là variant của MỘT sản phẩm |
| S11 | WARN | Body (HTML) trống, < 50 ký tự text, hoặc > 5000 ký tự | Best practice (mô tả quá ngắn = thin content; quá dài ít ai đọc hết) |
| S12 | WARN | Body HTML hỏng (thẻ không đóng/lẻ) | Định dạng rich text Shopify |
| S13 | ERROR | Body chứa `<script>`/`<iframe>`/`<form>`/`<object>`/`<embed>` | Shopify strip nội dung active khi import |
| S14 | WARN | SEO Title trống | SEO best practice (rơi về Title sản phẩm) |
| S15 | WARN | SEO Title > 70 ký tự | Cùng S06 (Google cắt ~60–70) |
| S16 | WARN | SEO Description trống | SEO best practice (Google tự sinh snippet) |
| S17 | WARN | SEO Description > 160 ký tự | SEO best practice (snippet Google ~155–160) |
| S18 | WARN | Vendor trống | Cột chuẩn trong CSV Shopify |
| S19 | WARN | Type trống | Cột chuẩn; Type điều khiển collection/filter |
| S20 | WARN | Tags trống | Cột chuẩn; tag điều khiển search/filter |
| S21 | ERROR | > 250 tag/sản phẩm | Shopify Help Center "Creating and using tags": tối đa 250 tag/sản phẩm, mỗi tag tối đa 255 ký tự (Plus mới không giới hạn) |
| S22 | ERROR | Variant Price trống | Định dạng CSV Shopify: giá trống = $0.00 |
| S23 | ERROR | Variant Price âm hoặc không phải số | Cùng nguồn trên |
| S24 | ERROR | Compare-at price ≤ Variant Price (hoặc không phải số) | Logic sale: compare-at phải cao hơn giá mới hiện giảm giá |
| S25 | WARN | Variant SKU trống | Best practice tồn kho (không SKU thì khó tracking) |
| S26 | WARN | Variant SKU trùng | Best practice tồn kho; Shopify không ép SKU duy nhất nên chỉ WARN, ghi rõ trong message |
| S27 | WARN | Barcode không phải 8/12/13/14 chữ số | Định dạng GTIN: EAN-8 / UPC-A / EAN-13 / GTIN-14 (chỉ kiểm tra hình dạng, không tra registry) |
| S28 | ERROR | Inventory Qty âm hoặc không phải số nguyên | Định dạng CSV Shopify |
| S29 | WARN | Sản phẩm không có Image Src nào | Best practice: sản phẩm không ảnh gần như không bán được |
| S30 | ERROR | Image Src không phải URL http(s) hợp lệ | Cột Image Src trong CSV Shopify phải là URL |
| S31 | WARN | Cùng Image Src ở 2 sản phẩm khác nhau | Best practice (ảnh trùng gây nhầm lẫn) |
| S32 | WARN | Có ảnh nhưng Image Alt Text trống | SEO + accessibility |
| S33 | ERROR | Option value không có option name | Định dạng CSV Shopify: variant option cần có tên |
| S34 | ERROR | Status không phải Active/Draft/Archived (hoặc Published không phải TRUE/FALSE ở file cũ) | Định dạng CSV Shopify (cột Status bản mới, Published bản cũ) |
| S35 | WARN | Cùng Title ở 2 sản phẩm khác nhau | SEO best practice (2 sản phẩm cùng Title cạnh tranh nhau) |

Phân biệt rõ trong app + listing: S06/S11/S14–S17/S35 là SEO
best practice (Google), không phải luật Shopify; S07/S09 (255)
là giới hạn import đã kiểm chứng; còn lại là định dạng CSV
Shopify đã công bố.

## Kiểm chứng — test suite: 209/209 PASS
Chạy thật bằng `python3 test_desktop.py` (stdlib, không GUI,
không mạng), exit 0. Suite tự sinh lại sample trước khi chạy.
200 test gốc vẫn PASS đủ + 9 regression test mới cho lỗi layout
(mục dưới).
- Parse/nhóm sản phẩm: 4 sản phẩm/5 dòng (good), 9 sản phẩm/
  10 dòng (bad), orphan phát hiện đúng, delimiter `;` phát
  hiện đúng, BOM phát hiện đúng, file trống raise ValueError,
  render round-trip giữ nguyên sản phẩm/dòng.
- Sample good: **35/35 PASS**.
- Sample bad — discrimination (file tốt, nội dung xấu):
  S01–S04 PASS (cấu trúc file đúng); FAIL: S05, S07, S08, S09,
  S10, S13, S21, S22, S23, S24, S28, S30, S33, S34; WARN: S06,
  S11, S12, S14, S15, S16, S17, S18, S19, S20, S25, S26, S27,
  S29, S31, S32, S35. Message kiểm tra đúng tên sản phẩm/SKU/
  handle (vd S26 nêu `DUP-001`, S31 nêu handle còn lại).
- Targeted boundary (mỗi check có test riêng): Title 70/71,
  255/256; SEO Title 70/71; SEO Desc 160/161; Tags 250/251;
  barcode 8/12/13/14 PASS, 11/chữ WARN; giá 0 PASS, -1/"abc"
  FAIL, "$12.50" PASS; compare-at == giá FAIL, > giá PASS;
  qty -2/2.5/"many" FAIL, 0 PASS; handle space/hoa/underscore/
  256 FAIL, 255 PASS; status Active/Draft/Archived/active/DRAFT
  PASS, "Live" FAIL; Published "maybe" FAIL (file không cột
  Status), FALSE PASS; HTML: thẻ khớp PASS, `<b>` không đóng
  WARN, thẻ đóng lẻ WARN, script/iframe FAIL; body 10 ký tự
  WARN, 6000 ký tự WARN; option2 không tên FAIL; thiếu cột
  Title/Handle → S01 FAIL; trùng header → S02 FAIL; file `;` →
  S03 FAIL (vẫn parse được dòng); header-only → S04 FAIL;
  alias "URL Handle" nhận đúng.
- Fixer basic (Free): S09 về PASS; S07/S08/S13 vẫn FAIL (chỉ
  Pro mới sửa).
- Fixer full (Pro) trên sample bad: **12 check về PASS** (S01–
  S04, S07, S08, S09, S12, S13, S15, S17, S21); **9 FAIL còn
  lại** (S05, S10, S22, S23, S24, S28, S30, S33, S34);
  **14 WARN còn lại** (S06, S11, S14, S16, S18, S19, S20, S25,
  S26, S27, S29, S31, S32, S35); tổng **23 vấn đề còn lại cho
  người quyết** (đúng con số hiện ở ảnh pro).
- Không bịa giá trị (assert trực tiếp trên file đã sửa): giá
  "abc" còn nguyên, `DUP-001` còn đủ 2 lần, compare-at 10 còn
  nguyên, Status "Live" còn nguyên, URL "not-a-url" còn nguyên;
  handle orphan được sinh từ Title (`orphan-product`); khối
  `<script>` bị gỡ; `<b>` lẻ bị gỡ; tags cắt đúng 250.
- Idempotency: fix lần 2 không đổi gì. Fix file good: không áp
  dụng gì, vẫn 35/35 PASS.
- Licence key: test key `SHOPIFYQA-00000000` hợp lệ; sai prefix,
  sai tổng chữ số, key ngắn, key thường đều xử lý đúng
  (lowercase được chấp nhận).

## Screenshot (1280×800, đã đọc lại bằng mắt — chụp lại 02/12/2026
sau khi sửa lỗi layout, Xvfb riêng display **:96** + mss, venv tạm
đã xóa)
- `00_MSIX_Packaging/screenshots/shopify_free_good.png` —
  Free, sample good: 10/10 PASS; dòng S01 tự động được chọn,
  dòng chi tiết dưới bảng hiện "S01 — PASS: Passed — no issues
  found for this check." Không còn chữ nào bị cắt.
- `00_MSIX_Packaging/screenshots/shopify_free_bad.png` —
  Free, sample bad: FAIL đỏ / WARN vàng; dòng S05 (FAIL đầu)
  tự động được chọn; ô Details rút gọn ở ranh giới từ + " …"
  (vd "handle 'blue-mug': Title is empty — Shopify requires
  a Title …"); dòng chi tiết dưới bảng hiện đầy đủ:
  "S05 — FAIL: handle 'blue-mug': Title is empty — Shopify
  requires a Title for every product." Không còn chữ nào bị
  cắt ở mép phải.
- `00_MSIX_Packaging/screenshots/shopify_pro_good.png` —
  Pro sau full fix: S01–S04 + S07/S08/S09/S12/S13/S15/S17/S21
  PASS; S05 (FAIL đầu) tự động được chọn, chi tiết đầy đủ
  hiện dưới bảng; status "Pro: mechanical issues fixed;
  23 issues still need a human decision." Bảng cuộn được
  (35 dòng, hiện 28 dòng đầu) — hành vi Treeview chuẩn,
  giống AmazonQA.

## Fixer làm gì (và không làm gì)
- Basic (Free): trim whitespace mọi ô, bỏ dòng trống hoàn toàn,
  chuẩn hóa Handle thành slug thường, bỏ cột header trùng (giữ
  bản đầu).
- Full (Pro): thêm bỏ dòng orphan (không Handle, không Title,
  không sản phẩm phía trên); sinh Handle thiếu từ Title (Shopify
  cũng tự sinh khi import — ghi rõ trong báo cáo); trim Title
  255 / SEO Title 70 / SEO Description 160 ở ranh giới từ; khử
  trùng tag + cắt 250; gỡ khối script/iframe/object/embed/style
  và thẻ `<form>`, bỏ thẻ HTML lẻ/không đóng trong Body.
- Không bao giờ: bịa title/giá/SKU/ảnh/mô tả; đổi compare-at,
  SKU trùng, barcode, qty âm, URL ảnh hỏng, Status sai, ảnh
  trùng — tất cả để lại cho người quyết.

## Giới hạn thật (ghi trong app + STORE_LISTING.md)
- Chỉ kiểm tra file CSV export. Không kết nối API Shopify,
  không kiểm tra storefront/theme, không tải hay xem ảnh thật
  (chỉ kiểm tra URL).
- Barcode chỉ kiểm tra hình dạng (8/12/13/14 chữ số), không tra
  registry GTIN thật.
- Giới hạn SEO 70/160 ký tự là best practice hiển thị Google,
  không phải luật Shopify.
- Tags > 250 chỉ áp dụng store thường; Shopify Plus không giới
  hạn (message S21 dùng giới hạn 250 của store thường).
- File CSV phải là comma-separated; file `;`/tab/pipe bị báo
  S03 và vẫn parse để chạy các check còn lại.

## Bug tìm được + đã sửa
1. **Parse trả 0 dòng (bug thật, chặn toàn bộ test):** biến
   tích lũy `raw_rows = []` trong `parse_csv_bytes` đã che mất
   danh sách dòng đã parse trước vòng lặp. Sửa: đổi tên danh
   sách parse thành `parsed`, accumulator giữ tên `raw_rows`.
2. **S10 gộp 2 lỗi:** bản đầu S10 vừa báo "cùng Handle khác
   Title" vừa báo "cùng Title khác Handle" — tách ra: S10 giữ
   nghĩa gốc, trùng Title thành S35 riêng (WARN).
3. **Test Published "maybe" sai:** engine ưu tiên cột Status
   khi cột này tồn tại (đúng hành vi file export mới); test đã
   sửa để dùng header không có cột Status.
4. **Test đếm tags sai:** `list.count("tag")` đếm ô, không đếm
   tag trong ô — sửa thành đếm số tag trong ô Tags (kỳ vọng
   đúng 250 sau fix).
5. **Lỗi layout: cột Details bị cắt ở mép phải (sửa 02/12/2026,
   sau khi chụp screenshot lần đầu):** nguyên nhân kép — (a)
   `run_checks` đưa nguyên message dài vào ô Details, không
   rút gọn; (b) cột Treeview để `stretch` mặc định (True) nên
   khi bảng rộng hơn tổng độ rộng cột, cột Details bị kéo dài
   tới tận mép cửa sổ và chữ bị cắt giữa từ ở mép phải
   (vd "…requires a Title for ever…"). Dòng chi tiết dưới bảng
   lúc đó luôn trống vì không có dòng nào được chọn mặc định.
   Cách sửa (theo đúng mẫu Image Resizer `app.py`, không đổi
   logic check/fix, không đổi kích thước cửa sổ):
   - Thêm `TREE_COLUMNS` (code 60 / severity 90 / check 330 /
     status 70 / details 480, tổng 1030 px) + `stretch=False`
     cho mọi cột, tổng vừa khung 1280.
   - Thêm `shorten_details` (rút gọn ở ranh giới từ, tối đa
     62 ký tự + " …") + `display_details(row)` → (cell rút
     gọn, full text nguyên vẹn); dòng PASS: ô trống, full text
     "Passed — no issues found for this check."
   - `run_checks` lưu `_row_details` theo từng dòng, tự động
     chọn dòng FAIL đầu tiên (không có FAIL thì WARN đầu, không
     có thì dòng đầu) và hiện đủ chi tiết dưới bảng; bấm dòng
     nào thì hiện đủ dòng đó (`_on_select` / `_show_detail`,
     thay cho `_show_details` cũ chạy lại `check_file`).
   - Regression test mới (9 check): tổng độ rộng cột ≤ 1240,
     rút gọn không cắt giữa từ, ô ≤ 65 ký tự, full text giữ
     nguyên message 1 cho mọi dòng của sample bad. Suite lên
     **209/209 PASS** (200 gốc + 9 mới). Chụp lại cả 3 ảnh,
     đã đọc bằng mắt: không còn chữ nào bị cắt, dòng chi tiết
     dưới bảng hiện đầy đủ ở cả 3 ảnh.

## File giao
- `15_ShopifyQA/shopify_qa.py` — engine (35 check + fix).
- `15_ShopifyQA/app.py` — GUI tkinter, Free/Pro, batch folder,
  demo `--screenshot good|bad|pro`.
- `15_ShopifyQA/test_desktop.py` — suite 200 test, PASS 100%.
- `15_ShopifyQA/tests/make_samples.py` — sinh sample.
- `15_ShopifyQA/samples/sample_good.csv` (4 sp/5 dòng, 35/35
  PASS), `samples/sample_bad.csv` (9 sp/10 dòng, kích hoạt đúng
  31/35 check, S01–S04 PASS để chứng minh phân biệt).
- `15_ShopifyQA/requirements.txt` (stdlib only),
  `README.md`, `STORE_LISTING.md`, `BUILD_REPORT.md` (file này).
- Screenshots: `00_MSIX_Packaging/screenshots/shopify_free_good.png`,
  `shopify_free_bad.png`, `shopify_pro_good.png` (1280×800).

## Chưa làm (theo đặc tả — chờ đợt sau)
- Đẩy GitHub, sửa workflow build-store.yml, nộp Partner Center.
