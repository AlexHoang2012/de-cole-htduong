# AGENTS.md — Bảng Định Tuyến Skill Tự Động (Workspace Skill Router)

Tài liệu này là **bảng định tuyến bắt buộc** cho AI Agent khi làm việc trong workspace `de-cole-htduong-main`.
**Nguyên tắc bắt buộc:** Trước khi viết code, chạy lệnh, hoặc thiết kế giải pháp cho bất kỳ yêu cầu nào, Agent **PHẢI** đối chiếu tác vụ với bảng dưới đây và **tự động đọc file `SKILL.md` tương ứng** trong `.agents/skills/`.

---

## 1. Tác Vụ Xử Lý Dữ Liệu Python / CSV / JSONL / Đối Soát Thanh Toán

Khi yêu cầu liên quan đến:
- Viết hoặc tối ưu script ETL bằng **Python thuần / thư viện chuẩn** (`csv`, `json`, `datetime`, `decimal`, `logging`).
- Xử lý dữ liệu lớn bằng `set`/`dict` ($O(1)$ lookup), streaming đọc file `.csv` / `.jsonl` kèm `try-except` từng dòng.
- Khử trùng lặp **Last-Write-Wins (LWW)** theo timestamp mới nhất.
- Làm sạch chuỗi tiền tệ bẩn, chặn dữ liệu sai nghiệp vụ (`quantity <= 0`, `discount > 1.0`).
- Quy đổi múi giờ **UTC (`Z`) → UTC+7**.
- Đối soát thanh toán (**Missing Payment**, **Double Charge**, **Amount Mismatch**).

👉 **BẮT BUỘC đọc:** [`.agents/skills/python-etl-reconciliation/SKILL.md`](.agents/skills/python-etl-reconciliation/SKILL.md)

---

## 2. Tác Vụ Thiết Kế SQL Data Warehouse & dbt

Khi yêu cầu liên quan đến thiết kế Data Warehouse, viết SQL transformation, kiểm thử, tài liệu hóa, vận hành hoặc nâng cấp dự án **dbt**, Agent **PHẢI** đọc đúng skill tương ứng dưới đây:

| Nhóm tác vụ / Từ khóa nhận diện | Skill cần đọc (`.agents/skills/...`) |
| :--- | :--- |
| **Xây dựng / chỉnh sửa dbt model SQL**, `ref()`, `source()`, data test, debug lỗi local | [`.agents/skills/using-dbt-for-analytics-engineering/SKILL.md`](.agents/skills/using-dbt-for-analytics-engineering/SKILL.md) |
| **Đổi tên / xóa / đổi kiểu cột** trên model có downstream consumers, model versioning, contracts, **dbt Mesh** | [`.agents/skills/working-with-dbt-mesh/SKILL.md`](.agents/skills/working-with-dbt-mesh/SKILL.md) |
| **Viết dbt Unit Test** (YAML mock input/output, TDD cho model SQL) | [`.agents/skills/adding-dbt-unit-test/SKILL.md`](.agents/skills/adding-dbt-unit-test/SKILL.md) |
| **Chạy lệnh dbt CLI** (`dbt run`, `dbt test`, `dbt build`, `dbt compile`, `dbt show`) | [`.agents/skills/running-dbt-commands/SKILL.md`](.agents/skills/running-dbt-commands/SKILL.md) |
| **Xây dựng dbt Semantic Layer** (semantic models, metrics, dimensions, MetricFlow, time spines) | [`.agents/skills/building-dbt-semantic-layer/SKILL.md`](.agents/skills/building-dbt-semantic-layer/SKILL.md) |
| **Trả lời câu hỏi phân tích / KPI** bằng SQL hoặc Semantic Layer | [`.agents/skills/answering-natural-language-questions-with-dbt/SKILL.md`](.agents/skills/answering-natural-language-questions-with-dbt/SKILL.md) |
| **Tạo sơ đồ lineage / DAG** của dbt model bằng Mermaid | [`.agents/skills/creating-mermaid-dbt-dag/SKILL.md`](.agents/skills/creating-mermaid-dbt-dag/SKILL.md) |
| **Kiểm tra & bổ sung tài liệu schema YAML** (audit/backfill model & column descriptions) | [`.agents/skills/maintaining-dbt-documentation/SKILL.md`](.agents/skills/maintaining-dbt-documentation/SKILL.md) |
| **Truy vấn metadata dự án dbt v2** (`dbt show --info`, `info_schema()`, model/test chưa có doc/test) | [`.agents/skills/querying-the-dbt-information-schema/SKILL.md`](.agents/skills/querying-the-dbt-information-schema/SKILL.md) |
| **Tối ưu & debug dbt State** (cloning, skip rebuild, `lag_tolerance`) | [`.agents/skills/using-dbt-state/SKILL.md`](.agents/skills/using-dbt-state/SKILL.md) |
| **Chẩn đoán lỗi dbt Cloud / platform job** (run logs, Admin API, lỗi không ổn định) | [`.agents/skills/troubleshooting-dbt-job-errors/SKILL.md`](.agents/skills/troubleshooting-dbt-job-errors/SKILL.md) |
| **Nâng cấp phiên bản dbt** (dbt 1.3–1.7 lên bản mới nhất) | [`.agents/skills/upgrading-dbt/SKILL.md`](.agents/skills/upgrading-dbt/SKILL.md) |
| **Chuyển đổi dbt-core sang dbt v2** (triage lỗi migration, `dbt-autofix`) | [`.agents/skills/migrating-dbt-core-to-v2/SKILL.md`](.agents/skills/migrating-dbt-core-to-v2/SKILL.md) |
| **Di chuyển dự án dbt giữa các nền tảng DW** (Snowflake ↔ Databricks ↔ BigQuery…) | [`.agents/skills/migrating-dbt-project-across-platforms/SKILL.md`](.agents/skills/migrating-dbt-project-across-platforms/SKILL.md) |
| **Tra cứu tài liệu chính thức của dbt** (dbt Core, dbt Cloud, Semantic Layer) | [`.agents/skills/fetching-dbt-docs/SKILL.md`](.agents/skills/fetching-dbt-docs/SKILL.md) |
| **Cấu hình dbt MCP Server** cho IDE / AI tool | [`.agents/skills/configuring-dbt-mcp-server/SKILL.md`](.agents/skills/configuring-dbt-mcp-server/SKILL.md) |
| **Kiểm toán chất lượng / bảo mật các Agent Skills** trong `.agents/skills/` | [`.agents/skills/auditing-skills/SKILL.md`](.agents/skills/auditing-skills/SKILL.md) |

---

## 3. Quy Tắc Phối Hợp Nhiều Skill

1. **Tác vụ lai (End-to-End Pipeline):** Nếu yêu cầu bao gồm cả bước xử lý/làm sạch dữ liệu bằng Python (`CSV`/`JSONL`) và bước mô hình hóa trên SQL Data Warehouse (`dbt`), Agent **đọc cả hai nhóm skill** tương ứng (`python-etl-reconciliation` + các skill `dbt` phù hợp).
2. **Kiểm tra Breaking Change trước khi sửa dbt model:** Nếu sắp đổi tên, xóa hoặc đổi kiểu cột của một model đã có downstream consumers, **luôn đọc `working-with-dbt-mesh/SKILL.md` trước** `using-dbt-for-analytics-engineering/SKILL.md`.
3. **Không tự suy đoán quy chuẩn khi đã có Skill:** Luôn tuân thủ đúng hướng dẫn, checklist và coding convention bên trong từng file `SKILL.md`.
