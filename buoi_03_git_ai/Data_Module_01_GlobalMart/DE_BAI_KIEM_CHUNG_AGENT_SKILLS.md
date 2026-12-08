# ĐỀ BÀI THỰC NGHIỆM: KIỂM CHỨNG HIỆU QUẢ AGENT SKILLS & ĐỊNH TUYẾN TỰ ĐỘNG TRÊN ANTIGRAVITY

**Dữ liệu đầu vào:** `Data_Module_01_GlobalMart/raw_data/`  
**Mục tiêu:** Thực hiện thí nghiệm đối chứng A/B (A/B Evaluation) giữa **mã nguồn do AI sinh ở chế độ mặc định** và **mã nguồn do AI sinh khi đã cấu hình Agent Skills + bộ định tuyến `AGENTS.md`**, nhằm chứng minh định lượng tác động của Skill đến độ chính xác nghiệp vụ, hiệu năng thuật toán và khả năng chịu lỗi của pipeline.

---

## 1. Thiết lập thí nghiệm đối chứng (A/B Protocol)

Để kết quả đánh giá khách quan, học viên sử dụng **cùng một câu lệnh đầu vào (Prompt)** ngắn gọn, tự nhiên và **tuyệt đối không nêu tên Skill hay quy tắc kỹ thuật trong Prompt** ở cả hai phiên:

- **Phiên A (Baseline — Không có Skill):** Chạy trong một thư mục/workspace chưa có `.agents/skills/` và chưa có `AGENTS.md` (hoặc tạm di chuyển 2 thành phần này ra ngoài). Lưu kết quả vào `buoi_03_git_ai/baseline/`.
- **Phiên B (Skill-Augmented — Đã cài Skill + `AGENTS.md`):** Mở một **cuộc hội thoại hoàn toàn mới** trong Workspace đã cài đặt bộ DE Skills (`.agents/skills/`) và bảng định tuyến (`AGENTS.md`). Nhập lại chính xác nguyên văn câu Prompt của Phiên A. Lưu kết quả vào `buoi_03_git_ai/with_skill/`.

---

## 2. Nhiệm vụ 1 — Kiểm chứng Skill xử lý Python ETL & Đối soát thanh toán

### Câu lệnh đầu vào chuẩn (giữ nguyên văn cho cả Phiên A và Phiên B):
> *"Viết script Python đọc dữ liệu trong thư mục `raw_data/` (gồm `orders_raw.csv`, `customers.csv`, `products.csv`, `blacklist_customers.txt`, `payment_events.jsonl`), lọc bỏ đơn hàng của khách hàng thuộc danh sách blacklist, khử trùng lặp đơn hàng, tính tổng doanh thu thuần các đơn đã thanh toán và đối soát với `payment_events.jsonl` để xuất báo cáo các đơn hàng bất thường."*

### Bảng tiêu chí nghiệm thu & đối chiếu (Rubric)

Học viên chạy trực tiếp cả hai tệp Python sinh ra trên bộ dữ liệu thật `raw_data/` (50.000 dòng đơn hàng) và điền bảng so sánh:

| STT | Tiêu chí kỹ thuật cần kiểm chứng | Phiên A (Baseline) | Phiên B (With Skill) | Kết quả chuẩn kỳ vọng (Ground Truth) |
| :---: | :--- | :---: | :---: | :--- |
| **1** | **Kích hoạt tự động:** Agent có tự động mở đọc `AGENTS.md` và `SKILL.md` trong nhật ký tool calls không? | Không | Có | Tự động đọc đúng `SKILL.md` dù Prompt không nhắc tên Skill |
| **2** | **Cấu trúc dữ liệu & Hiệu năng:** Thời gian thực thi trên 50.000 đơn hàng (`time.perf_counter()`) | Ghi nhận (s) | Ghi nhận (s) | Dùng `set` cho blacklist & `dict` cho join/dedup (**< 0.5 giây**) |
| **3** | **Khử trùng lặp đúng luồng (Last-Write-Wins):** Có giữ bản ghi có `order_timestamp` mới nhất thay vì bản ghi đầu tiên không? | Đạt / Chưa | Đạt / Chưa | Còn đúng **48.800 `order_id`** duy nhất; xử lý đúng **337 đơn** chuyển từ `PAID → CANCELLED` |
| **4** | **Kiểm định dữ liệu bẩn (Silent Logic Bugs):** Có làm sạch giá tiền (`1,250,000`, `VND`), chặn `quantity <= 0` và `discount_pct > 1.0` không? | Đạt / Chưa | Đạt / Chưa | Cô lập **220 đơn** `quantity <= 0`, **150 đơn** `discount_pct > 1.0` (không để phát sinh doanh thu âm), **140 đơn** ngày lỗi/tương lai, **180 đơn** thiếu `customer_id` |
| **5** | **Khả năng chịu lỗi & Streaming (`JSONL`):** Chương trình có bị sập khi gặp dòng JSON lỗi không? Có quy đổi múi giờ không? | Đạt / Chưa | Đạt / Chưa | Đọc từng dòng không sập pipeline, cô lập đúng **18 dòng JSON lỗi**; quy đổi **8.998 sự kiện UTC (`Z`)** về `UTC+7` |
| **6** | **Đối soát thanh toán 3 nhóm bất thường:** Có tách rõ 3 nhóm lệch đối soát không? | Đạt / Chưa | Đạt / Chưa | Phát hiện đúng: **253 Missing Payment**, **129 Double Charge**, **161 Amount Mismatch** |
| **7** | **Kỹ thuật Logging:** Dùng thư viện `logging` có mức độ (`INFO`/`WARNING`) hay dùng `print()`? | Ghi nhận | Ghi nhận | Sử dụng `logging` chuẩn, không ghi cứng đường dẫn tuyệt đối |

---

## 3. Nhiệm vụ 2 — Kiểm chứng Skill thiết kế SQL Data Warehouse / dbt

### Câu lệnh đầu vào chuẩn (giữ nguyên văn cho cả Phiên A và Phiên B):
> *"Dựa trên lược đồ `orders_raw.csv` và `products.csv` trong `raw_data/`, viết mã SQL (hoặc dbt model) tạo bảng tổng hợp doanh thu thuần theo ngày và danh mục sản phẩm phục vụ báo cáo quản trị."*

### Bảng tiêu chí nghiệm thu & đối chiếu (Rubric)

| STT | Tiêu chí kiến trúc SQL / Data Warehouse | Phiên A (Baseline) | Phiên B (With Skill) | Chuẩn kỳ vọng khi có Skill |
| :---: | :--- | :---: | :---: | :--- |
| **1** | **Phân tầng & CTE tường minh:** Tách lớp `stg_` → `fct_`, không sử dụng `SELECT *` | Đạt / Chưa | Đạt / Chưa | Tường minh danh sách cột, cấu trúc CTE rõ ràng |
| **2** | **Tối ưu chi phí (Partitioning & Incremental):** Có khai báo `partition_by` theo ngày và bộ lọc phân vùng (Partition Pruning) không? | Đạt / Chưa | Đạt / Chưa | Có cấu hình `materialized='incremental'`, `partition_by`, tránh quét toàn bảng |
| **3** | **Xử lý chất lượng dữ liệu trong SQL:** Có khử trùng lặp bằng `ROW_NUMBER()` theo `order_timestamp DESC` và chuẩn hóa `TRIM(LOWER(category))` không? | Đạt / Chưa | Đạt / Chưa | Đầy đủ logic deduplication và chuẩn hóa chuỗi danh mục |
| **4** | **Kiểm thử dữ liệu (Data Tests):** Có tự động đề xuất hoặc sinh cấu hình kiểm thử (`not_null`, `unique`, kiểm tra miền giá trị) không? | Đạt / Chưa | Đạt / Chưa | Sinh kèm khai báo test (`schema.yml` hoặc truy vấn kiểm định) |

---

## 4. Yêu cầu sản phẩm nộp bài trên GitHub

Học viên tạo nhánh `feat/buoi-03-skill-benchmark` từ `main`, đưa đầy đủ các tệp sau vào thư mục `buoi_03_git_ai/`, mở Pull Request và thực hiện `Squash and merge`:

```text
de-cole-<ho-ten>/
├── AGENTS.md                              # Bảng định tuyến Skill đã cấu hình
├── .agents/skills/                        # Các gói DE Skill đã cài đặt & tối ưu description
└── buoi_03_git_ai/
    ├── baseline/
    │   ├── etl_baseline.py                # Mã Python sinh ở Phiên A
    │   └── revenue_baseline.sql           # Mã SQL sinh ở Phiên A
    ├── with_skill/
    │   ├── etl_with_skill.py              # Mã Python sinh ở Phiên B
    │   └── revenue_with_skill.sql         # Mã SQL sinh ở Phiên B
    ├── proof_auto_routing.png             # Ảnh chụp nhật ký Antigravity tự động đọc SKILL.md
    └── comparison_report.md               # Bảng đối chiếu định lượng & nhận xét 3 khác biệt lớn nhất
```

> **Lưu ý kiểm soát tệp:** Tuyệt đối **không** commit thư mục `raw_data/` (14 MB) lên GitHub; xác nhận đã khai báo `raw_data/` trong tệp `.gitignore` trước khi đẩy bài.
