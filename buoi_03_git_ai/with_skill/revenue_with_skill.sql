-- =============================================================================
-- GlobalMart Vietnam — dbt Layered Analytics Model
-- File         : buoi_03_git_ai/with_skill/revenue_with_skill.sql
-- Target Model : fct_daily_category_revenue
-- Grain        : 1 row per (order_date, category_norm)
-- Layers       : raw sources -> stg_orders & stg_products -> fct_daily_category_revenue
-- Cost Control : Incremental (merge) + Daily Partitioning + Partition Pruning
-- =============================================================================

{{
    config(
        materialized = 'incremental',
        unique_key = 'daily_category_key',
        incremental_strategy = 'merge',
        partition_by = {
            'field': 'order_date',
            'data_type': 'date',
            'granularity': 'day'
        },
        cluster_by = ['category_norm'],
        on_schema_change = 'fail'
    )
}}

-- -----------------------------------------------------------------------------
-- LAYER 1 (STAGING): stg_orders
-- Đọc từ {{ source('globalmart_raw', 'orders_raw') }} với danh sách cột tường minh,
-- làm sạch giá tiền bẩn, chuẩn hóa kiểu dữ liệu, lọc phân vùng (partition pruning)
-- khi chạy incremental và khử trùng lặp Last-Write-Wins (ROW_NUMBER DESC).
-- -----------------------------------------------------------------------------
WITH stg_orders_raw AS (
    SELECT
        TRIM(CAST(order_id AS STRING))                                           AS order_id,
        TRIM(CAST(customer_id AS STRING))                                        AS customer_id,
        TRIM(CAST(product_id AS STRING))                                         AS product_id,
        SAFE_CAST(TRIM(CAST(quantity AS STRING)) AS INT64)                       AS quantity,
        -- Làm sạch chuỗi tiền tệ bẩn ("199,000", "2490000 VND", khoảng trắng) về NUMERIC chính xác
        SAFE_CAST(
            REGEXP_REPLACE(
                TRIM(CAST(unit_price AS STRING)),
                r'(?i)\s*vnd\s*|[\s,]',
                ''
            ) AS NUMERIC
        )                                                                        AS unit_price_vnd,
        SAFE_CAST(TRIM(CAST(discount_pct AS STRING)) AS NUMERIC)                 AS discount_pct,
        SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', TRIM(CAST(order_timestamp AS STRING)))
                                                                                 AS order_timestamp,
        UPPER(TRIM(CAST(status AS STRING)))                                      AS order_status,
        UPPER(TRIM(CAST(channel AS STRING)))                                     AS sales_channel,
        NULLIF(UPPER(TRIM(CAST(coupon_code AS STRING))), '')                     AS coupon_code
    FROM {{ source('globalmart_raw', 'orders_raw') }}
    WHERE TRIM(COALESCE(CAST(order_id AS STRING), '')) != ''
    {% if is_incremental() %}
        -- Partition Pruning: chỉ quét cửa sổ 3 ngày gần nhất để bắt kịp các webhook
        -- cập nhật trạng thái muộn (vd: PAID -> CANCELLED) mà không quét toàn bảng.
        AND DATE(
            SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', TRIM(CAST(order_timestamp AS STRING)))
        ) >= DATE_SUB(
            (SELECT COALESCE(MAX(order_date), DATE '1970-01-01') FROM {{ this }}),
            INTERVAL 3 DAY
        )
    {% endif %}
),

stg_orders_deduped AS (
    -- Khử trùng lặp Last-Write-Wins: giữ bản ghi có order_timestamp mới nhất cho mỗi order_id
    SELECT
        order_id,
        customer_id,
        product_id,
        quantity,
        unit_price_vnd,
        discount_pct,
        order_timestamp,
        DATE(order_timestamp)                                                    AS order_date,
        order_status,
        sales_channel,
        coupon_code,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY order_timestamp DESC
        )                                                                        AS row_num
    FROM stg_orders_raw
    WHERE order_timestamp IS NOT NULL
),

stg_orders AS (
    -- Áp dụng các chốt chặn chất lượng dữ liệu (Data Hygiene & Business Guards)
    SELECT
        order_id,
        customer_id,
        product_id,
        order_date,
        order_timestamp,
        order_status,
        sales_channel,
        coupon_code,
        quantity,
        unit_price_vnd,
        discount_pct,
        CAST(quantity * unit_price_vnd AS NUMERIC)                               AS gross_revenue_vnd,
        ROUND(quantity * unit_price_vnd * discount_pct, 0)                       AS discount_amount_vnd,
        ROUND(quantity * unit_price_vnd * (1 - discount_pct), 0)                 AS net_revenue_vnd
    FROM stg_orders_deduped
    WHERE row_num = 1
      AND order_status = 'PAID'
      AND quantity > 0
      AND unit_price_vnd > 0
      AND discount_pct BETWEEN 0.0 AND 1.0
      AND order_timestamp <= TIMESTAMP '2026-12-31 23:59:59'
),

-- -----------------------------------------------------------------------------
-- LAYER 1 (STAGING): stg_products
-- Đọc từ {{ source('globalmart_raw', 'products') }} với danh sách cột tường minh,
-- chuẩn hóa danh mục bằng TRIM(LOWER(category)) để gom nhất quán mọi biến thể chữ hoa/thường.
-- -----------------------------------------------------------------------------
stg_products AS (
    SELECT
        TRIM(CAST(product_id AS STRING))                                         AS product_id,
        TRIM(CAST(sku AS STRING))                                                AS sku,
        REGEXP_REPLACE(TRIM(CAST(product_name AS STRING)), r'\s+', ' ')          AS product_name,
        TRIM(LOWER(REGEXP_REPLACE(CAST(category AS STRING), r'\s+', ' ')))       AS category_norm,
        INITCAP(TRIM(REGEXP_REPLACE(CAST(category AS STRING), r'\s+', ' ')))     AS category_display,
        SAFE_CAST(TRIM(CAST(unit_price_vnd AS STRING)) AS NUMERIC)               AS catalog_unit_price_vnd,
        SAFE_CAST(TRIM(CAST(cost_price_vnd AS STRING)) AS NUMERIC)               AS cost_price_vnd,
        SAFE_CAST(TRIM(CAST(tax_rate AS STRING)) AS NUMERIC)                     AS tax_rate,
        LOWER(TRIM(CAST(is_active AS STRING))) = 'true'                          AS is_active
    FROM {{ source('globalmart_raw', 'products') }}
    WHERE TRIM(COALESCE(CAST(product_id AS STRING), '')) != ''
),

-- -----------------------------------------------------------------------------
-- LAYER 2 (FACT / MART): fct_daily_category_revenue
-- Tổng hợp doanh thu thuần theo ngày (order_date) và danh mục chuẩn hóa (category_norm).
-- Lưu ý kiến trúc: Trong dự án dbt thực tế nên tách stg_orders & stg_products thành
-- 2 file riêng trong models/staging/ và gọi qua {{ ref('stg_orders') }}, {{ ref('stg_products') }}.
-- -----------------------------------------------------------------------------
fct_daily_category_revenue AS (
    SELECT
        {{ dbt_utils.generate_surrogate_key(['o.order_date', 'p.category_norm']) }}
                                                                                 AS daily_category_key,
        o.order_date                                                             AS order_date,
        p.category_norm                                                          AS category_norm,
        ANY_VALUE(p.category_display)                                            AS category_name,
        COUNT(DISTINCT o.order_id)                                               AS paid_order_count,
        SUM(o.quantity)                                                          AS total_units_sold,
        SUM(o.gross_revenue_vnd)                                                 AS gross_revenue_vnd,
        SUM(o.discount_amount_vnd)                                               AS total_discount_vnd,
        SUM(o.net_revenue_vnd)                                                   AS net_revenue_vnd,
        ROUND(
            SAFE_DIVIDE(SUM(o.net_revenue_vnd), COUNT(DISTINCT o.order_id)),
            0
        )                                                                        AS avg_order_value_vnd,
        SUM(o.quantity * p.cost_price_vnd)                                       AS total_cogs_vnd,
        SUM(o.net_revenue_vnd) - SUM(o.quantity * p.cost_price_vnd)              AS gross_profit_vnd,
        ROUND(
            100.0 * SAFE_DIVIDE(
                SUM(o.net_revenue_vnd) - SUM(o.quantity * p.cost_price_vnd),
                SUM(o.net_revenue_vnd)
            ),
            2
        )                                                                        AS gross_margin_pct
    FROM stg_orders AS o
    INNER JOIN stg_products AS p
        ON o.product_id = p.product_id
    GROUP BY
        o.order_date,
        p.category_norm
)

SELECT
    daily_category_key,
    order_date,
    category_norm,
    category_name,
    paid_order_count,
    total_units_sold,
    gross_revenue_vnd,
    total_discount_vnd,
    net_revenue_vnd,
    avg_order_value_vnd,
    total_cogs_vnd,
    gross_profit_vnd,
    gross_margin_pct
FROM fct_daily_category_revenue
