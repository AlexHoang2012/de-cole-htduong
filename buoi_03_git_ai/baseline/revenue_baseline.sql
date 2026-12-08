-- =============================================================================
-- GlobalMart Vietnam — Bảng Tổng Hợp Doanh Thu Thuần Theo Ngày & Danh Mục
-- File      : revenue_baseline.sql
-- Nguồn dữ liệu:
--   - raw.orders_raw  (từ raw_data/orders_raw.csv)
--   - raw.products    (từ raw_data/products.csv)
-- Mục đích  : Tạo bảng mart_daily_category_revenue phục vụ báo cáo quản trị.
-- Dialect   : Standard SQL / PostgreSQL-compatible
-- =============================================================================

CREATE TABLE IF NOT EXISTS mart_daily_category_revenue AS
WITH orders_parsed AS (
    -- Bước 1: Làm sạch định dạng chuỗi, giá tiền bẩn (vd: "199,000", "2490000 VND")
    -- và ép kiểu an toàn các trường số / thời gian từ bảng thô orders_raw.
    SELECT
        TRIM(order_id)                                              AS order_id,
        TRIM(customer_id)                                           AS customer_id,
        TRIM(product_id)                                            AS product_id,
        UPPER(TRIM(status))                                         AS status,
        UPPER(TRIM(channel))                                        AS channel,

        -- Ép kiểu quantity an toàn (chỉ nhận chuỗi số nguyên)
        CASE
            WHEN TRIM(CAST(quantity AS VARCHAR)) ~ '^-?[0-9]+$'
                THEN CAST(TRIM(CAST(quantity AS VARCHAR)) AS INTEGER)
            ELSE NULL
        END                                                         AS quantity,

        -- Làm sạch unit_price: bỏ chữ 'VND', dấu phẩy, khoảng trắng rồi ép kiểu NUMERIC
        CASE
            WHEN REGEXP_REPLACE(TRIM(CAST(unit_price AS VARCHAR)), '(?i)\s*vnd\s*|[\s,]', '', 'g') ~ '^[0-9]+(\.[0-9]+)?$'
                THEN CAST(
                    REGEXP_REPLACE(TRIM(CAST(unit_price AS VARCHAR)), '(?i)\s*vnd\s*|[\s,]', '', 'g')
                    AS NUMERIC(18, 2)
                )
            ELSE NULL
        END                                                         AS unit_price,

        -- Ép kiểu discount_pct an toàn
        CASE
            WHEN TRIM(CAST(discount_pct AS VARCHAR)) ~ '^-?[0-9]+(\.[0-9]+)?$'
                THEN CAST(TRIM(CAST(discount_pct AS VARCHAR)) AS NUMERIC(6, 4))
            ELSE NULL
        END                                                         AS discount_pct,

        -- Kiểm tra định dạng timestamp hợp lệ (YYYY-MM-DD HH:MM:SS)
        CASE
            WHEN TRIM(CAST(order_timestamp AS VARCHAR)) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$'
                THEN CAST(TRIM(CAST(order_timestamp AS VARCHAR)) AS TIMESTAMP)
            ELSE NULL
        END                                                         AS order_timestamp
    FROM raw.orders_raw
    WHERE TRIM(COALESCE(order_id, '')) <> ''
),

orders_deduplicated AS (
    -- Bước 2: Khử trùng lặp đơn hàng theo cơ chế Last-Write-Wins (LWW)
    -- Mỗi order_id chỉ giữ lại bản ghi có order_timestamp mới nhất.
    SELECT
        order_id,
        customer_id,
        product_id,
        status,
        channel,
        quantity,
        unit_price,
        discount_pct,
        order_timestamp,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY order_timestamp DESC
        ) AS rn
    FROM orders_parsed
    WHERE order_timestamp IS NOT NULL
),

valid_paid_orders AS (
    -- Bước 3: Lọc đơn hàng hợp lệ và đã thanh toán (PAID), tính doanh thu chính xác bằng NUMERIC
    SELECT
        order_id,
        customer_id,
        product_id,
        CAST(order_timestamp AS DATE)                               AS order_date,
        quantity,
        unit_price,
        discount_pct,
        CAST(quantity * unit_price AS NUMERIC(18, 0))               AS gross_revenue_vnd,
        ROUND(quantity * unit_price * discount_pct, 0)              AS discount_amount_vnd,
        ROUND(quantity * unit_price * (1 - discount_pct), 0)        AS net_revenue_vnd
    FROM orders_deduplicated
    WHERE rn = 1
      AND status = 'PAID'
      AND quantity > 0
      AND unit_price > 0
      AND discount_pct BETWEEN 0.0 AND 1.0
      AND order_timestamp <= TIMESTAMP '2026-12-31 23:59:59'
      -- Lưu ý mở rộng (nếu nạp thêm bảng customers & blacklist_customers vào DWH):
      -- AND EXISTS (SELECT 1 FROM raw.customers c WHERE c.customer_id = orders_deduplicated.customer_id)
      -- AND NOT EXISTS (SELECT 1 FROM raw.blacklist_customers b WHERE b.customer_id = orders_deduplicated.customer_id)
),

products_cleaned AS (
    -- Bước 4: Chuẩn hóa bảng danh mục sản phẩm (loại bỏ khoảng trắng thừa & chuẩn hóa viết hoa/thường category)
    SELECT
        TRIM(product_id)                                            AS product_id,
        TRIM(sku)                                                   AS sku,
        REGEXP_REPLACE(TRIM(product_name), '\s+', ' ', 'g')         AS product_name,
        INITCAP(REGEXP_REPLACE(TRIM(category), '\s+', ' ', 'g'))    AS category,
        CAST(unit_price_vnd AS NUMERIC(18, 0))                      AS list_price_vnd,
        CAST(cost_price_vnd AS NUMERIC(18, 0))                      AS cost_price_vnd,
        CAST(tax_rate AS NUMERIC(5, 4))                             AS tax_rate,
        LOWER(TRIM(CAST(is_active AS VARCHAR))) = 'true'            AS is_active
    FROM raw.products
    WHERE TRIM(COALESCE(product_id, '')) <> ''
)

-- Bước 5: Tổng hợp doanh thu thuần theo ngày và danh mục sản phẩm phục vụ báo cáo quản trị
SELECT
    o.order_date,
    p.category,
    COUNT(DISTINCT o.order_id)                                      AS paid_order_count,
    SUM(o.quantity)                                                 AS total_units_sold,
    SUM(o.gross_revenue_vnd)                                        AS gross_revenue_vnd,
    SUM(o.discount_amount_vnd)                                      AS total_discount_vnd,
    SUM(o.net_revenue_vnd)                                          AS net_revenue_vnd,
    ROUND(
        SUM(o.net_revenue_vnd) / NULLIF(COUNT(DISTINCT o.order_id), 0),
        0
    )                                                               AS avg_order_value_vnd,
    SUM(o.quantity * p.cost_price_vnd)                              AS total_cogs_vnd,
    SUM(o.net_revenue_vnd) - SUM(o.quantity * p.cost_price_vnd)     AS gross_profit_vnd,
    ROUND(
        100.0 * (SUM(o.net_revenue_vnd) - SUM(o.quantity * p.cost_price_vnd))
        / NULLIF(SUM(o.net_revenue_vnd), 0),
        2
    )                                                               AS gross_margin_pct
FROM valid_paid_orders AS o
INNER JOIN products_cleaned AS p
    ON o.product_id = p.product_id
GROUP BY
    o.order_date,
    p.category
ORDER BY
    o.order_date DESC,
    net_revenue_vnd DESC;
