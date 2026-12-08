"""
GlobalMart Vietnam — Mini ETL & Payment Reconciliation Pipeline.

Đọc dữ liệu từ thư mục raw_data/ (orders_raw.csv, customers.csv, products.csv,
blacklist_customers.txt, payment_events.jsonl), thực hiện:
  1. Làm sạch & chuẩn hóa dữ liệu danh mục (customers, products, blacklist).
  2. Khử trùng lặp đơn hàng theo cơ chế Last-Write-Wins (order_timestamp mới nhất).
  3. Kiểm định tính hợp lệ đơn hàng (lọc blacklist, kiểm tra customer, quantity,
     discount_pct, unit_price, order_timestamp) và tách đơn lỗi sang quarantine.
  4. Tính tổng doanh thu thuần (Net Revenue) chính xác bằng Decimal cho các đơn PAID.
  5. Đọc streaming payment_events.jsonl (chống crash khi gặp dòng JSON lỗi),
     quy đổi thời gian về UTC+7 và đối soát 3 nhóm bất thường:
     - MISSING_PAYMENT
     - DOUBLE_CHARGE
     - AMOUNT_MISMATCH
  6. Xuất báo cáo CSV/JSON ra thư mục output/.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

# Múi giờ chuẩn Việt Nam (UTC+7)
VN_TZ = timezone(timedelta(hours=7))
MAX_VALID_ORDER_DT = datetime(2026, 12, 31, 23, 59, 59)

# Pre-compiled regex cho chuẩn hóa dữ liệu
RE_WHITESPACE = re.compile(r"\s+")
RE_PRICE_STRIP = re.compile(r"(?i)\s*vnd\s*|[\s,]")
RE_NON_DIGITS = re.compile(r"\D+")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("globalmart_etl")


def normalize_text(value: str | None) -> str:
    """Loại bỏ khoảng trắng thừa và chuẩn hóa viết hoa chữ cái đầu mỗi từ."""
    if not value:
        return ""
    cleaned = RE_WHITESPACE.sub(" ", value.strip())
    if cleaned.upper() == "HCM":
        return "Ho Chi Minh"
    return cleaned.title()


def normalize_phone(raw_phone: str | None) -> str:
    """Chuẩn hóa số điện thoại Việt Nam về dạng 10 chữ số bắt đầu bằng 0."""
    if not raw_phone:
        return ""
    digits = RE_NON_DIGITS.sub("", raw_phone.strip())
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits


def clean_unit_price(raw_price: str | None) -> Decimal | None:
    """Làm sạch chuỗi giá tiền (vd: '199,000', '2490000 VND', ' 49000 ') về Decimal."""
    if raw_price is None:
        return None
    cleaned = RE_PRICE_STRIP.sub("", raw_price.strip())
    if not cleaned:
        return None
    try:
        price = Decimal(cleaned)
    except InvalidOperation:
        return None
    return price if price > 0 else None


def parse_order_timestamp(raw_ts: str | None) -> datetime | None:
    """Parse chuỗi order_timestamp theo định dạng YYYY-MM-DD HH:MM:SS."""
    if not raw_ts:
        return None
    try:
        return datetime.strptime(raw_ts.strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def parse_payment_timestamp_vn(raw_ts: str | None) -> datetime | None:
    """Parse chuỗi ISO-8601 (UTC 'Z' hoặc '+07:00') và quy đổi sang múi giờ UTC+7."""
    if not raw_ts:
        return None
    ts_str = raw_ts.strip()
    if ts_str.endswith("Z"):
        ts_str = ts_str[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(ts_str)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=VN_TZ)
    return dt.astimezone(VN_TZ)


def load_blacklist(filepath: Path) -> set[str]:
    """Đọc danh sách customer_id bị chặn vào set để tra cứu O(1)."""
    blacklist: set[str] = set()
    with filepath.open("r", encoding="utf-8") as f:
        for line in f:
            cid = line.strip()
            if cid:
                blacklist.add(cid)
    logger.info("Đã nạp %d khách hàng trong blacklist.", len(blacklist))
    return blacklist


def load_customers(filepath: Path) -> dict[str, dict[str, str]]:
    """Đọc và chuẩn hóa hồ sơ khách hàng vào dict theo customer_id (O(1) lookup)."""
    customers: dict[str, dict[str, str]] = {}
    with filepath.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cid = (row.get("customer_id") or "").strip()
            if not cid:
                continue
            customers[cid] = {
                "customer_id": cid,
                "full_name": normalize_text(row.get("full_name")),
                "phone": normalize_phone(row.get("phone")),
                "email": (row.get("email") or "").strip().lower(),
                "city": normalize_text(row.get("city")),
                "tier": (row.get("tier") or "").strip().upper(),
                "registered_at": (row.get("registered_at") or "").strip(),
            }
    logger.info("Đã nạp %d hồ sơ khách hàng.", len(customers))
    return customers


def load_products(filepath: Path) -> dict[str, dict[str, Any]]:
    """Đọc và chuẩn hóa danh mục sản phẩm vào dict theo product_id (O(1) lookup)."""
    products: dict[str, dict[str, Any]] = {}
    with filepath.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            pid = (row.get("product_id") or "").strip()
            if not pid:
                continue
            is_active_raw = (row.get("is_active") or "").strip().lower()
            products[pid] = {
                "product_id": pid,
                "sku": (row.get("sku") or "").strip(),
                "product_name": RE_WHITESPACE.sub(" ", (row.get("product_name") or "").strip()),
                "category": normalize_text(row.get("category")),
                "unit_price_vnd": clean_unit_price(row.get("unit_price_vnd")),
                "cost_price_vnd": clean_unit_price(row.get("cost_price_vnd")),
                "tax_rate": Decimal((row.get("tax_rate") or "0").strip()),
                "is_active": is_active_raw == "true",
            }
    logger.info("Đã nạp %d sản phẩm.", len(products))
    return products


def load_and_deduplicate_orders(
    filepath: Path,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """
    Đọc orders_raw.csv theo streaming và khử trùng lặp Last-Write-Wins (LWW)
    dựa trên order_timestamp mới nhất.
    Các bản ghi có order_timestamp không parse được sẽ được đưa thẳng vào quarantine.
    """
    dedup_orders: dict[str, dict[str, Any]] = {}
    unparseable_ts_orders: list[dict[str, Any]] = []
    stats = {
        "total_raw_rows": 0,
        "duplicate_rows_dropped": 0,
        "invalid_ts_rows": 0,
    }

    with filepath.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            stats["total_raw_rows"] += 1
            order_id = (row.get("order_id") or "").strip()
            parsed_ts = parse_order_timestamp(row.get("order_timestamp"))

            if parsed_ts is None:
                stats["invalid_ts_rows"] += 1
                bad_row = dict(row)
                bad_row["error_reasons"] = "INVALID_TIMESTAMP"
                unparseable_ts_orders.append(bad_row)
                continue

            record = dict(row)
            record["order_id"] = order_id
            record["_parsed_ts"] = parsed_ts

            existing = dedup_orders.get(order_id)
            if existing is None:
                dedup_orders[order_id] = record
            else:
                stats["duplicate_rows_dropped"] += 1
                # Last-Write-Wins: giữ bản ghi có order_timestamp mới nhất
                if parsed_ts >= existing["_parsed_ts"]:
                    dedup_orders[order_id] = record

    logger.info(
        "Đọc %d dòng đơn hàng thô -> %d đơn duy nhất (bỏ %d bản ghi trùng lặp, %d dòng lỗi timestamp).",
        stats["total_raw_rows"],
        len(dedup_orders),
        stats["duplicate_rows_dropped"],
        stats["invalid_ts_rows"],
    )
    return dedup_orders, unparseable_ts_orders, stats


def validate_order(
    row: dict[str, Any],
    customers: dict[str, dict[str, str]],
    products: dict[str, dict[str, Any]],
    blacklist: set[str],
) -> tuple[bool, dict[str, Any] | None, list[str]]:
    """
    Kiểm định tính hợp lệ của một đơn hàng.
    Trả về (is_valid, cleaned_order, error_reasons).
    """
    reasons: list[str] = []

    order_id = (row.get("order_id") or "").strip()
    customer_id = (row.get("customer_id") or "").strip()
    product_id = (row.get("product_id") or "").strip()
    status = (row.get("status") or "").strip().upper()
    channel = (row.get("channel") or "").strip().upper()
    coupon_code = (row.get("coupon_code") or "").strip().upper()

    # 1. Kiểm tra customer_id tồn tại và không nằm trong blacklist
    if customer_id not in customers:
        reasons.append("UNKNOWN_CUSTOMER")
    if customer_id in blacklist:
        reasons.append("BLACKLISTED_CUSTOMER")

    # 2. Kiểm tra product_id tồn tại
    if product_id not in products:
        reasons.append("UNKNOWN_PRODUCT")

    # 3. Kiểm tra quantity > 0
    quantity: int | None = None
    try:
        qty_val = int((row.get("quantity") or "").strip())
        if qty_val <= 0:
            reasons.append("INVALID_QUANTITY")
        else:
            quantity = qty_val
    except ValueError:
        reasons.append("INVALID_QUANTITY")

    # 4. Kiểm tra unit_price > 0
    unit_price = clean_unit_price(row.get("unit_price"))
    if unit_price is None:
        reasons.append("INVALID_UNIT_PRICE")

    # 5. Kiểm tra discount_pct trong [0.0, 1.0]
    discount_pct: Decimal | None = None
    try:
        disc_val = Decimal((row.get("discount_pct") or "").strip())
        if disc_val < Decimal("0") or disc_val > Decimal("1"):
            reasons.append("INVALID_DISCOUNT")
        else:
            discount_pct = disc_val
    except InvalidOperation:
        reasons.append("INVALID_DISCOUNT")

    # 6. Kiểm tra order_timestamp hợp lệ và <= 2026-12-31
    order_dt: datetime | None = row.get("_parsed_ts")
    if order_dt is None:
        order_dt = parse_order_timestamp(row.get("order_timestamp"))
    if order_dt is None:
        reasons.append("INVALID_TIMESTAMP")
    elif order_dt > MAX_VALID_ORDER_DT:
        reasons.append("FUTURE_TIMESTAMP")

    if reasons:
        return False, None, reasons

    # Tính doanh thu thuần chính xác bằng Decimal (làm tròn về số nguyên VND)
    assert quantity is not None and unit_price is not None and discount_pct is not None and order_dt is not None
    raw_net = Decimal(quantity) * unit_price * (Decimal("1") - discount_pct)
    net_amount = raw_net.quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    cleaned = {
        "order_id": order_id,
        "customer_id": customer_id,
        "customer_city": customers[customer_id]["city"],
        "customer_tier": customers[customer_id]["tier"],
        "product_id": product_id,
        "category": products[product_id]["category"],
        "quantity": quantity,
        "unit_price": unit_price,
        "discount_pct": discount_pct,
        "net_amount": net_amount,
        "order_timestamp": order_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "status": status,
        "channel": channel,
        "coupon_code": coupon_code,
    }
    return True, cleaned, []


def load_payment_events(
    filepath: Path,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, int]]:
    """
    Đọc streaming payment_events.jsonl an toàn với try-except từng dòng.
    Quy đổi paid_at về múi giờ UTC+7 và gom nhóm các giao dịch SUCCESS theo order_id.
    """
    success_payments_by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)
    stats = {
        "total_lines": 0,
        "corrupt_json_lines": 0,
        "valid_events": 0,
        "success_events": 0,
        "non_success_events": 0,
        "invalid_paid_at": 0,
    }

    with filepath.open("r", encoding="utf-8") as f:
        for line_no, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line:
                continue
            stats["total_lines"] += 1

            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                stats["corrupt_json_lines"] += 1
                logger.warning("Bỏ qua dòng JSON hỏng #%d: %s", line_no, exc.msg)
                continue

            if not isinstance(event, dict):
                stats["corrupt_json_lines"] += 1
                logger.warning("Bỏ qua dòng #%d không phải JSON object.", line_no)
                continue

            stats["valid_events"] += 1
            payment_status = str(event.get("payment_status") or "").strip().upper()
            if payment_status != "SUCCESS":
                stats["non_success_events"] += 1
                continue

            paid_at_vn = parse_payment_timestamp_vn(event.get("paid_at"))
            if paid_at_vn is None:
                stats["invalid_paid_at"] += 1

            try:
                paid_amount = Decimal(str(event.get("paid_amount", "0"))).quantize(
                    Decimal("1"), rounding=ROUND_HALF_UP
                )
            except InvalidOperation:
                stats["corrupt_json_lines"] += 1
                logger.warning("Bỏ qua dòng #%d có paid_amount không hợp lệ.", line_no)
                continue

            order_id = str(event.get("order_id") or "").strip()
            stats["success_events"] += 1
            success_payments_by_order[order_id].append(
                {
                    "event_id": str(event.get("event_id") or "").strip(),
                    "order_id": order_id,
                    "paid_amount": paid_amount,
                    "payment_status": payment_status,
                    "paid_at_utc7": paid_at_vn.isoformat() if paid_at_vn else "",
                    "paid_at_dt": paid_at_vn,
                    "gateway": str(event.get("gateway") or "").strip().upper(),
                }
            )

    logger.info(
        "Đọc %d dòng payment_events.jsonl: %d sự kiện SUCCESS hợp lệ, %d dòng JSON hỏng.",
        stats["total_lines"],
        stats["success_events"],
        stats["corrupt_json_lines"],
    )
    return success_payments_by_order, stats


def reconcile_payments(
    paid_orders: dict[str, dict[str, Any]],
    success_payments_by_order: dict[str, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], Counter[str]]:
    """
    Đối soát các đơn hàng hợp lệ có status == 'PAID' với sự kiện thanh toán SUCCESS.
    Phát hiện 3 nhóm bất thường:
      - MISSING_PAYMENT: không có giao dịch SUCCESS nào.
      - DOUBLE_CHARGE: có >= 2 giao dịch SUCCESS.
      - AMOUNT_MISMATCH: tổng tiền thanh toán thực tế != net_amount của đơn hàng.
    """
    anomalies: list[dict[str, Any]] = []
    anomaly_counts: Counter[str] = Counter()

    for order_id, order in paid_orders.items():
        events = success_payments_by_order.get(order_id, [])
        payment_count = len(events)
        total_paid = sum((e["paid_amount"] for e in events), Decimal("0"))
        net_amount: Decimal = order["net_amount"]
        amount_diff = total_paid - net_amount

        flags: list[str] = []
        if payment_count == 0:
            flags.append("MISSING_PAYMENT")
        else:
            if payment_count >= 2:
                flags.append("DOUBLE_CHARGE")
            if total_paid != net_amount:
                flags.append("AMOUNT_MISMATCH")

        if flags:
            for flag in flags:
                anomaly_counts[flag] += 1

            valid_dts = [e["paid_at_dt"] for e in events if e["paid_at_dt"] is not None]
            latest_paid_at = max(valid_dts).isoformat() if valid_dts else ""

            anomalies.append(
                {
                    "order_id": order_id,
                    "customer_id": order["customer_id"],
                    "product_id": order["product_id"],
                    "channel": order["channel"],
                    "order_timestamp": order["order_timestamp"],
                    "net_amount": str(net_amount),
                    "payment_count": payment_count,
                    "total_paid_amount": str(total_paid),
                    "amount_diff": str(amount_diff),
                    "anomaly_types": ";".join(flags),
                    "payment_event_ids": ";".join(e["event_id"] for e in events),
                    "gateways": ";".join(sorted({e["gateway"] for e in events})),
                    "latest_paid_at_utc7": latest_paid_at,
                }
            )

    anomalies.sort(key=lambda r: (r["anomaly_types"], r["order_id"]))
    return anomalies, anomaly_counts


def write_csv(filepath: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    """Ghi danh sách dict ra tệp CSV UTF-8."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_pipeline(raw_dir: Path, output_dir: Path) -> dict[str, Any]:
    """Chạy toàn bộ pipeline ETL & đối soát thanh toán."""
    t0 = time.perf_counter()
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Nạp bảng danh mục & blacklist (O(1) lookup)
    blacklist = load_blacklist(raw_dir / "blacklist_customers.txt")
    customers = load_customers(raw_dir / "customers.csv")
    products = load_products(raw_dir / "products.csv")

    # 2. Đọc & khử trùng lặp đơn hàng (Last-Write-Wins)
    dedup_orders, unparseable_ts_orders, order_load_stats = load_and_deduplicate_orders(
        raw_dir / "orders_raw.csv"
    )

    # 3. Kiểm định đơn hàng (validate_order) & tách Quarantine
    valid_orders: dict[str, dict[str, Any]] = {}
    paid_orders: dict[str, dict[str, Any]] = {}
    quarantine_orders: list[dict[str, Any]] = list(unparseable_ts_orders)
    quarantine_reason_counts: Counter[str] = Counter()
    for _ in unparseable_ts_orders:
        quarantine_reason_counts["INVALID_TIMESTAMP"] += 1

    status_counts: Counter[str] = Counter()
    revenue_by_channel: dict[str, Decimal] = defaultdict(Decimal)
    revenue_by_category: dict[str, Decimal] = defaultdict(Decimal)
    revenue_by_city: dict[str, Decimal] = defaultdict(Decimal)

    for order_id, raw_row in dedup_orders.items():
        is_valid, cleaned, reasons = validate_order(raw_row, customers, products, blacklist)
        if not is_valid or cleaned is None:
            bad_record = {k: v for k, v in raw_row.items() if not k.startswith("_")}
            bad_record["error_reasons"] = ";".join(reasons)
            quarantine_orders.append(bad_record)
            for reason in reasons:
                quarantine_reason_counts[reason] += 1
            continue

        valid_orders[order_id] = cleaned
        status_counts[cleaned["status"]] += 1

        if cleaned["status"] == "PAID":
            paid_orders[order_id] = cleaned
            net_amt = cleaned["net_amount"]
            revenue_by_channel[cleaned["channel"]] += net_amt
            revenue_by_category[cleaned["category"]] += net_amt
            revenue_by_city[cleaned["customer_city"]] += net_amt

    total_net_revenue = sum((o["net_amount"] for o in paid_orders.values()), Decimal("0"))

    # 4. Đọc streaming payment_events.jsonl & đối soát
    success_payments, payment_stats = load_payment_events(raw_dir / "payment_events.jsonl")
    anomalies, anomaly_counts = reconcile_payments(paid_orders, success_payments)

    # 5. Xuất các tệp báo cáo
    anomalies_path = output_dir / "payment_anomalies_report.csv"
    write_csv(
        anomalies_path,
        anomalies,
        fieldnames=[
            "order_id",
            "customer_id",
            "product_id",
            "channel",
            "order_timestamp",
            "net_amount",
            "payment_count",
            "total_paid_amount",
            "amount_diff",
            "anomaly_types",
            "payment_event_ids",
            "gateways",
            "latest_paid_at_utc7",
        ],
    )

    quarantine_path = output_dir / "quarantine_orders.csv"
    write_csv(
        quarantine_path,
        quarantine_orders,
        fieldnames=[
            "order_id",
            "customer_id",
            "product_id",
            "quantity",
            "unit_price",
            "discount_pct",
            "order_timestamp",
            "status",
            "channel",
            "coupon_code",
            "error_reasons",
        ],
    )

    elapsed_sec = round(time.perf_counter() - t0, 3)

    summary = {
        "execution_time_seconds": elapsed_sec,
        "orders": {
            "total_raw_rows": order_load_stats["total_raw_rows"],
            "duplicate_rows_dropped": order_load_stats["duplicate_rows_dropped"],
            "unique_orders_with_valid_ts": len(dedup_orders),
            "valid_orders_total": len(valid_orders),
            "valid_orders_by_status": dict(status_counts),
            "quarantine_orders_total": len(quarantine_orders),
            "quarantine_reasons_breakdown": dict(quarantine_reason_counts.most_common()),
        },
        "revenue_vnd": {
            "total_paid_net_revenue": int(total_net_revenue),
            "by_channel": {k: int(v) for k, v in sorted(revenue_by_channel.items(), key=lambda x: -x[1])},
            "by_category": {k: int(v) for k, v in sorted(revenue_by_category.items(), key=lambda x: -x[1])},
            "by_city": {k: int(v) for k, v in sorted(revenue_by_city.items(), key=lambda x: -x[1])},
        },
        "payments": payment_stats,
        "reconciliation": {
            "paid_orders_checked": len(paid_orders),
            "matched_ok_orders": len(paid_orders) - len(anomalies),
            "anomalous_orders_total": len(anomalies),
            "anomaly_flags_breakdown": dict(anomaly_counts),
        },
        "output_files": {
            "payment_anomalies_report": str(anomalies_path),
            "quarantine_orders": str(quarantine_path),
            "summary_report": str(output_dir / "summary_report.json"),
        },
    }

    summary_path = output_dir / "summary_report.json"
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    return summary


def print_summary(summary: dict[str, Any]) -> None:
    """In báo cáo tổng hợp định dạng rõ ràng ra terminal."""
    orders = summary["orders"]
    rev = summary["revenue_vnd"]
    pay = summary["payments"]
    rec = summary["reconciliation"]

    print("\n" + "=" * 72)
    print(" GLOBALMART VIETNAM — BÁO CÁO ETL & ĐỐI SOÁT THANH TOÁN")
    print("=" * 72)
    print(f" Thời gian thực thi          : {summary['execution_time_seconds']:.3f} giây")
    print("-" * 72)
    print(" 1. TỔNG QUAN ĐƠN HÀNG (orders_raw.csv)")
    print(f"    - Tổng dòng thô           : {orders['total_raw_rows']:>12,}")
    print(f"    - Bản ghi trùng đã lọc    : {orders['duplicate_rows_dropped']:>12,}")
    print(f"    - Đơn hàng hợp lệ         : {orders['valid_orders_total']:>12,}")
    for st, cnt in sorted(orders["valid_orders_by_status"].items()):
        print(f"        + {st:<18}  : {cnt:>12,}")
    print(f"    - Đơn bị cách ly (Lỗi)    : {orders['quarantine_orders_total']:>12,}")
    for reason, cnt in orders["quarantine_reasons_breakdown"].items():
        print(f"        + {reason:<22}: {cnt:>8,}")
    print("-" * 72)
    print(" 2. DOANH THU THUẦN (CHỈ ĐƠN HỢP LỆ TRẠNG THÁI PAID)")
    print(f"    - Tổng doanh thu thuần    : {rev['total_paid_net_revenue']:>18,} VND")
    print("    - Theo kênh bán hàng:")
    for ch, val in rev["by_channel"].items():
        print(f"        + {ch:<18}  : {val:>18,} VND")
    print("-" * 72)
    print(" 3. ĐỐI SOÁT THANH TOÁN (payment_events.jsonl -> UTC+7)")
    print(f"    - Tổng dòng sự kiện đọc   : {pay['total_lines']:>12,}")
    print(f"    - Dòng JSON lỗi đã bỏ qua : {pay['corrupt_json_lines']:>12,}")
    print(f"    - Đơn PAID đối soát       : {rec['paid_orders_checked']:>12,}")
    print(f"    - Khớp thanh toán (OK)    : {rec['matched_ok_orders']:>12,}")
    print(f"    - Đơn hàng bất thường     : {rec['anomalous_orders_total']:>12,}")
    for flag, cnt in sorted(rec["anomaly_flags_breakdown"].items()):
        print(f"        + {flag:<22}: {cnt:>8,}")
    print("-" * 72)
    print(" 4. TỆP BÁO CÁO ĐÃ XUẤT")
    for name, path in summary["output_files"].items():
        print(f"    - {name:<26}: {path}")
    print("=" * 72 + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="GlobalMart ETL & Payment Reconciliation Pipeline"
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("raw_data"),
        help="Thư mục chứa dữ liệu thô (mặc định: raw_data)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="Thư mục xuất báo cáo (mặc định: output)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = run_pipeline(args.raw_dir, args.output_dir)
    print_summary(summary)


if __name__ == "__main__":
    main()
