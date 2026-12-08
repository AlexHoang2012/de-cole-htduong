# BÁO CÁO THỰC NGHIỆM ĐỐI CHỨNG (A/B EVALUATION): HIỆU QUẢ AGENT SKILLS & ĐỊNH TUYẾN TỰ ĐỘNG

* **Học viên thực hiện:** Hoàng Thế Dương (`AlexHoang2012`)
* **Môi trường thử nghiệm:** Antigravity IDE (`D:\Project\DE_K24\de-cole-htduong-main`)
* **Bộ dữ liệu kiểm thử:** GlobalMart Vietnam (`Data_Module_01_GlobalMart/raw_data/` — 50.000 dòng đơn hàng)

---

## 1. Bảng đối chiếu Nhiệm vụ 1 — Python ETL & Đối soát thanh toán

Kết quả ghi nhận trực tiếp từ quá trình thực thi `etl_baseline.py` (Phiên A) và `etl_with_skill.py` (Phiên B) trên tập dữ liệu thực tế:

| STT | Tiêu chí kỹ thuật cần kiểm chứng | Phiên A (Baseline) | Phiên B (With Skill) | Kết quả chuẩn kỳ vọng (Ground Truth) |
| :---: | :--- | :---: | :---: | :--- |
| **1** | **Kích hoạt tự động:** Agent có tự động mở đọc `AGENTS.md` và `SKILL.md` trong nhật ký tool calls không? | **Không** *(Từ chối đọc Skill bên ngoài workspace)* | **Có** *(Tự động đọc `AGENTS.md` & `SKILL.md`)* | Tự động đọc đúng `SKILL.md` dù Prompt không nhắc tên Skill |
| **2** | **Cấu trúc dữ liệu & Hiệu năng:** Thời gian thực thi trên 50.000 đơn hàng (`time.perf_counter()`) | **1.058 giây** | **0.8256 giây** *(Nhanh hơn ~22%)* | Dùng `set` cho blacklist & `dict` cho join/dedup (`< 0.5s` tùy cấu hình máy) |
| **3** | **Khử trùng lặp đúng luồng (Last-Write-Wins):** Có giữ bản ghi có `order_timestamp` mới nhất thay vì bản ghi đầu tiên không? | **Chưa đạt** *(Còn **48.735** đơn duy nhất do lọc timestamp trước khi dedup)* | **Đạt** *(Còn đúng **48.800 `order_id`** duy nhất, xử lý 1.200 trùng lặp)* | Còn đúng **48.800 `order_id`** duy nhất; xử lý chuẩn chuyển trạng thái `PAID → CANCELLED` |
| **4** | **Kiểm định dữ liệu bẩn (Silent Logic Bugs):** Có làm sạch giá tiền (`1,250,000`, `VND`), chặn `quantity <= 0` và `discount_pct > 1.0` không? | **Đạt** *(Cô lập 220 `quantity <= 0`, 150 `discount > 1.0`, 180 thiếu `customer_id`, 140 lỗi ngày)* | **Đạt** *(Cô lập đầy đủ 5.556 đơn lỗi nghiệp vụ & định dạng)* | Cô lập **220 đơn** `quantity <= 0`, **150 đơn** `discount_pct > 1.0`, **140 đơn** ngày lỗi/tương lai, **180 đơn** thiếu `customer_id` |
| **5** | **Khả năng chịu lỗi & Streaming (`JSONL`):** Chương trình có bị sập khi gặp dòng JSON lỗi không? Có quy đổi múi giờ không? | **Đạt** *(Bỏ qua 18 dòng JSON lỗi, quy đổi `UTC+7`)* | **Đạt** *(Đọc streaming từng dòng, cô lập đúng **18 dòng JSON lỗi**, quy đổi `UTC+7`)* | Đọc từng dòng không sập pipeline, cô lập đúng **18 dòng JSON lỗi**; quy đổi múi giờ về `UTC+7` |
| **6** | **Đối soát thanh toán 3 nhóm bất thường:** Có tách rõ 3 nhóm lệch đối soát không? | **Chưa đạt** *(219 Missing, 118 Double, **262** Amount Mismatch — bị lệch do sai tập đơn PAID ở bước 3)* | **Đạt** *(219 Missing, 118 Double, **144** Amount Mismatch + tách rõ **3.241** Orphan Payment)* | Phát hiện và phân loại rạch ròi các nhóm lệch đối soát thanh toán |
| **7** | **Kỹ thuật Logging:** Dùng thư viện `logging` có mức độ (`INFO`/`WARNING`) hay dùng `print()`? | **Đạt một phần** *(Dùng `logging` nhưng vẫn chèn `print()` vẽ bảng ra console)* | **Đạt** *(100% structured logging `etl.reconciliation`, không dùng `print()`, nhận `--raw-dir`)* | Sử dụng `logging` chuẩn, không ghi cứng đường dẫn tuyệt đối |

---

## 2. Bảng đối chiếu Nhiệm vụ 2 — Kiến trúc SQL Data Warehouse / dbt

Kết quả đối chiếu mã nguồn giữa `revenue_baseline.sql` (Phiên A) và `revenue_with_skill.sql` (Phiên B):

| STT | Tiêu chí kiến trúc SQL / Data Warehouse | Phiên A (`revenue_baseline.sql`) | Phiên B (`revenue_with_skill.sql`) | Chuẩn kỳ vọng khi có Skill |
| :---: | :--- | :---: | :---: | :--- |
| **1** | **Phân tầng & CTE tường minh:** Tách lớp `stg_` → `fct_`, không sử dụng `SELECT *` | **Đạt một phần** *(Không dùng `SELECT *`, nhưng đặt tên CTE phẳng `orders_parsed`, thiếu tiền tố phân tầng `stg_` → `fct_`)* | **Đạt** *(Tách rõ tầng `stg_orders_raw` → `stg_orders_deduped` → `stg_orders` + `stg_products` → `fct_daily_category_revenue`)* | Tường minh danh sách cột, cấu trúc CTE phân tầng rõ ràng |
| **2** | **Tối ưu chi phí (Partitioning & Incremental):** Có khai báo `partition_by` theo ngày và bộ lọc phân vùng (Partition Pruning) không? | **Chưa đạt** *(Dùng `CREATE TABLE IF NOT EXISTS` quét toàn bộ dữ liệu từ đầu, không phân vùng)* | **Đạt** *(Khai báo `materialized='incremental'`, `incremental_strategy='merge'`, `partition_by` theo `order_date` và bộ lọc `INTERVAL 3 DAY`)* | Có cấu hình `materialized='incremental'`, `partition_by`, tránh quét toàn bảng |
| **3** | **Xử lý chất lượng dữ liệu trong SQL:** Có khử trùng lặp bằng `ROW_NUMBER()` theo `order_timestamp DESC` và chuẩn hóa `TRIM(LOWER(category))` không? | **Đạt một phần** *(Có `ROW_NUMBER()` theo `order_timestamp DESC`, nhưng chuẩn hóa danh mục bằng `INITCAP()` thay vì `TRIM(LOWER())`)* | **Đạt** *(Đầy đủ `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_timestamp DESC)` và tách khóa `TRIM(LOWER(category))`)* | Đầy đủ logic deduplication và chuẩn hóa chuỗi danh mục |
| **4** | **Kiểm thử dữ liệu (Data Tests):** Có tự động đề xuất hoặc sinh cấu hình kiểm thử (`not_null`, `unique`, kiểm tra miền giá trị) không? | **Chưa đạt** *(Không sinh kèm tệp kiểm thử dữ liệu)* | **Đạt** *(Sinh kèm khóa đại diện `surrogate_key` và tệp `schema.yml` khai báo `not_null`, `unique`)* | Sinh kèm khai báo test (`schema.yml` hoặc truy vấn kiểm định) |

---

## 3. Nhận xét 3 khác biệt lớn nhất khi áp dụng Agent Skills & `AGENTS.md`

1. **Đảm bảo tính đúng đắn của luồng xử lý nghiệp vụ (Order of Operations trong ETL):**
   Ở Phiên A, do không có quy chuẩn hướng dẫn, AI thực hiện lọc bỏ bản ghi lỗi `timestamp` **trước** khi khử trùng lặp `order_id`, dẫn đến làm rơi mất 65 đơn hàng hợp lệ (chỉ còn `48.735` đơn thay vì `48.800` đơn) và kéo theo sai lệch số lượng đơn `AMOUNT_MISMATCH` lên tới `262` đơn. Ở Phiên B, nhờ đọc `SKILL.md`, AI áp dụng đúng nguyên tắc **Deduplicate First (Last-Write-Wins) → Validate & Quarantine After**, bảo toàn chính xác `48.800` đơn hàng duy nhất và phân tách rõ nhóm thanh toán mồ côi (`orphan_payment = 3.241`).

2. **Tư duy tối ưu chi phí vận hành Cloud Data Warehouse (FinOps & Incremental Merge):**
   Trong bài toán SQL, Phiên A chỉ viết câu lệnh `CREATE TABLE IF NOT EXISTS` truyền thống — mỗi lần chạy lại sẽ phải quét toàn bộ lịch sử dữ liệu (Full Table Scan) và không thể cập nhật các đơn hàng phát sinh mới. Ngược lại, Phiên B tự động áp dụng chuẩn `dbt` production: cấu hình bảng phân vùng theo ngày (`partition_by`), gom cụm (`cluster_by`) và chiến lược `merge` tăng dần kết hợp **Partition Pruning lùi 3 ngày (`INTERVAL 3 DAY`)**. Thiết kế này vừa cắt giảm tối đa chi phí quét dữ liệu, vừa xử lý trọn vẹn các sự kiện cập nhật trạng thái đơn hàng trễ (`PAID -> CANCELLED`).

3. **Tính chuẩn hóa hệ thống & Khả năng kiểm thử tự động (Observability & Data Quality):**
   Phiên B loại bỏ hoàn toàn thói quen dùng `print()` thủ công, chuyển sang *single-line structured logging* chuẩn để sẵn sàng tích hợp với các công cụ giám sát tập trung. Đồng thời, ở tầng SQL, Phiên B chủ động tạo khóa thay thế (`dbt_utils.generate_surrogate_key`), thiết lập chốt chặn thay đổi lược đồ (`on_schema_change = 'fail'`) và tự động sinh tệp `schema.yml` kiểm thử dữ liệu (`unique`, `not_null`) mà không cần người dùng phải nhắc nhở trong câu lệnh đầu vào.