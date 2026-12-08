"""
GlobalMart Vietnam — Pure-Python ETL & Payment Reconciliation Pipeline.

Xử lý dữ liệu từ thư mục raw_data/ (orders_raw.csv, customers.csv, products.csv,
blacklist_customers.txt, payment_events.jsonl) chỉ bằng thư viện chuẩn Python:
  1. Nạp danh mục khách hàng, sản phẩm (dict) và blacklist (set) để tra cứu O(1).
  2. Đọc streaming orders_raw.csv và khử trùng lặp Last-Write-Wins (LWW)
     theo order_timestamp mới nhất (timezone-aware UTC+7).
  3. Làm sạch chuỗi tiền tệ bằng Decimal, kiểm định nghiệp vụ (blacklist,
     customer/product hợp lệ, quantity > 0, 0.0 <= discount_pct <= 1.0,
     timestamp hợp lệ <= 2026-12-31) và tách đơn lỗi sang quarantine.
  4. Tính tổng doanh thu thuần (Net Revenue) chính xác bằng Decimal cho đơn PAID.
  5. Đọc streaming payment_events.jsonl với try-except từng dòng, quy đổi toàn bộ
     timestamp UTC ('Z') sang UTC+7, khử trùng event_id (LWW) và đối soát 3 nhóm:
       - MISSING_PAYMENT
       - DOUBLE_CHARGE
       - AMOUNT_MISMATCH
     (kèm thống kê ORPHAN_PAYMENT để không bỏ sót dòng tiền).
  6. Xuất báo cáo bất thường, quarantine và tổng hợp ra thư mục output.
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
from typing import Any, Iterator

# Múi giờ chuẩn Việt Nam (UTC+7) — không phụ thuộc gói tzdata ngoài
TZ_UTC7 = timezone(timedelta(hours=7))
MAX_VALID_ORDER_DT = datetime(2026, 12, 31, 23, 59, 59, tzinfo=TZ_UTC7)
DEFAULT_TOLERANCE = Decimal("0.00")

# Pre-compiled regex để tối ưu hiệu năng trên tập dữ liệu lớn
_WHITESPACE_RE = re.compile(r"\s+")
_NON_DIGITS_RE = re.compile(r"\D+")
_CURRENCY_NOISE_RE = re.compile(r"[\s\u00a0$€£₫đ]|(?i:vnd|usd|eur)")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("etl.reconciliation")


def normalize_text(value: str | None) -> str:
    """Loại bỏ khoảng trắng thừa và chuẩn hóa viết hoa chữ cái đầu mỗi từ."""
    if not value:
        return ""
    cleaned = _WHITESPACE_RE.sub(" ", value.strip())
    upper = cleaned.upper()
    if upper in {"HCM", "TP HCM", "TP.HCM", "HO CHI MINH"}:
        return "Ho Chi Minh"
    if upper in {"HANOI", "HA NOI"}:
        return "Ha Noi"
    return cleaned.title()


def normalize_phone(raw_phone: str | None) -> str:
    """Chuẩn hóa số điện thoại Việt Nam về 10 chữ số bắt đầu bằng 0."""
    if not raw_phone:
        return ""
    digits = _NON_DIGITS_RE.sub("", raw_phone.strip())
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits


def clean_currency(raw_value: object) -> Decimal:
    """Làm sạch chuỗi tiền tệ bẩn (vd: '1,250,000', '2490000 VND', '(500)') về Decimal chính xác."""
    if raw_value is None:
        raise ValueError("Missing currency value")
    if isinstance(raw_value, (int, Decimal)):
        return Decimal(raw_value)

    text = str(raw_value).strip()
    if not text:
        raise ValueError("Blank currency string")
    if text.isdigit():
        return Decimal(text)

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    text = _CURRENCY_NOISE_RE.sub("", text)
    if not text:
        raise ValueError(f"Unparseable currency value: {raw_value!r}")

    # Xử lý dấu phân cách hàng nghìn vs thập phân
    if text.count(".") > 1 and "," not in text:
        text = text.replace(".", "")
    elif "." in text and "," in text and text.rfind(",") > text.rfind("."):
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", "")

    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Unparseable currency value: {raw_value!r}") from exc

    return -abs(amount) if negative else amount


def parse_discount(raw_discount: object) -> Decimal:
    """Parse chiết khấu về tỷ lệ Decimal trong [0.0, 1.0] (hỗ trợ cả dạng '15%')."""
    if raw_discount is None:
        raise ValueError("Missing discount_pct")
    text = str(raw_discount).strip()
    if not text:
        raise ValueError("Blank discount_pct")

    try:
        if text.endswith("%"):
            value = Decimal(text[:-1].strip()) / Decimal("100")
        else:
            value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Unparseable discount_pct: {raw_discount!r}") from exc

    return value


def parse_utc_to_utc7(ts_str: str | None, assume_utc_if_naive: bool = True) -> datetime:
    """Parse chuỗi ISO-8601 (bao gồm hậu tố UTC 'Z') và quy đổi sang UTC+7 (aware)."""
    if not ts_str or not isinstance(ts_str, str):
        raise ValueError("Empty or non-string timestamp")
    normalized = ts_str.strip()
    if not normalized:
        raise ValueError("Blank timestamp")
    if normalized.endswith(("Z", "z")):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        if not assume_utc_if_naive:
            return dt.replace(tzinfo=TZ_UTC7)
        dt = dt.replace(tzinfo=timezone.utc)
    if dt.tzinfo == TZ_UTC7:
        return dt
    return dt.astimezone(TZ_UTC7)


def parse_order_timestamp_utc7(raw_ts: str | None) -> datetime | None:
    """Parse order_timestamp (YYYY-MM-DD HH:MM:SS hoặc ISO-8601) thành datetime UTC+7."""
    if not raw_ts or not isinstance(raw_ts, str):
        return None
    text = raw_ts.strip()
    if not text:
        return None
    try:
        return parse_utc_to_utc7(text, assume_utc_if_naive=False)
    except ValueError:
        return None


def load_blacklist(path: Path) -> set[str]:
    """Đọc blacklist_customers.txt vào set để kiểm tra O(1)."""
    blacklist: set[str] = set()
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            cid = line.strip()
            if cid:
                blacklist.add(cid)
    logger.info("Loaded %d blacklisted customers from %s", len(blacklist), path.name)
    return blacklist


def load_customers(path: Path) -> dict[str, dict[str, str]]:
    """Đọc streaming customers.csv và lập chỉ mục dict theo customer_id (O(1))."""
    customers: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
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
    logger.info("Loaded %d customers from %s", len(customers), path.name)
    return customers


def load_products(path: Path) -> dict[str, dict[str, Any]]:
    """Đọc streaming products.csv và lập chỉ mục dict theo product_id (O(1))."""
    products: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8", newline="") as fh:
        for line_no, row in enumerate(csv.DictReader(fh), start=2):
            pid = (row.get("product_id") or "").strip()
            if not pid:
                continue
            try:
                unit_price = clean_currency(row.get("unit_price_vnd"))
                cost_price = clean_currency(row.get("cost_price_vnd"))
                tax_rate = Decimal((row.get("tax_rate") or "0").strip())
            except (ValueError, InvalidOperation) as exc:
                logger.warning("Product line %d (%s) parse issue: %s", line_no, pid, exc)
                continue

            is_active = (row.get("is_active") or "").strip().lower() == "true"
            products[pid] = {
                "product_id": pid,
                "sku": (row.get("sku") or "").strip(),
                "product_name": _WHITESPACE_RE.sub(" ", (row.get("product_name") or "").strip()),
                "category": normalize_text(row.get("category")),
                "unit_price_vnd": unit_price,
                "cost_price_vnd": cost_price,
                "tax_rate": tax_rate,
                "is_active": is_active,
            }
    logger.info("Loaded %d products from %s", len(products), path.name)
    return products


def upsert_order_lww(
    store: dict[str, dict[str, Any]],
    order_id: str,
    record: dict[str, Any],
    stats: dict[str, int],
) -> None:
    """
    Khử trùng lặp đơn hàng theo Last-Write-Wins (LWW) dựa trên order_timestamp (UTC+7).
    Quy tắc hòa (tie-break): incoming_ts >= existing_ts ghi đè bản ghi cũ.
    Bản ghi có timestamp hợp lệ luôn ưu tiên hơn bản ghi có timestamp lỗi (None).
    """
    existing = store.get(order_id)
    if existing is None:
        store[order_id] = record
        return

    stats["duplicates_seen"] += 1
    inc_ts: datetime | None = record["_parsed_ts"]
    ext_ts: datetime | None = existing["_parsed_ts"]

    should_overwrite = False
    if inc_ts is not None and ext_ts is None:
        should_overwrite = True
    elif inc_ts is not None and ext_ts is not None and inc_ts >= ext_ts:
        should_overwrite = True

    if should_overwrite:
        old_status = (existing.get("status") or "").strip().upper()
        new_status = (record.get("status") or "").strip().upper()
        if old_status == "PAID" and new_status == "CANCELLED":
            stats["paid_to_cancelled_transitions"] += 1
        store[order_id] = record
        stats["lww_overwrites"] += 1
    else:
        stats["lww_stale_ignored"] += 1


def load_and_deduplicate_orders(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    """Đọc streaming orders_raw.csv và khử trùng lặp LWW trong O(N)."""
    dedup_orders: dict[str, dict[str, Any]] = {}
    stats: dict[str, int] = {
        "rows_read": 0,
        "missing_order_id": 0,
        "duplicates_seen": 0,
        "lww_overwrites": 0,
        "lww_stale_ignored": 0,
        "paid_to_cancelled_transitions": 0,
    }

    with path.open("r", encoding="utf-8", newline="") as fh:
        for line_no, row in enumerate(csv.DictReader(fh), start=2):
            stats["rows_read"] += 1
            order_id = (row.get("order_id") or "").strip()
            if not order_id:
                stats["missing_order_id"] += 1
                logger.warning("Order line %d skipped: missing order_id", line_no)
                continue

            row["order_id"] = order_id
            row["_parsed_ts"] = parse_order_timestamp_utc7(row.get("order_timestamp"))
            upsert_order_lww(dedup_orders, order_id, row, stats)

    logger.info(
        "Orders dedup complete: rows_read=%d, unique_orders=%d, duplicates_seen=%d "
        "(overwrites=%d, stale_ignored=%d, paid_to_cancelled=%d)",
        stats["rows_read"],
        len(dedup_orders),
        stats["duplicates_seen"],
        stats["lww_overwrites"],
        stats["lww_stale_ignored"],
        stats["paid_to_cancelled_transitions"],
    )
    return dedup_orders, stats


def validate_order(
    row: dict[str, Any],
    customers: dict[str, dict[str, str]],
    products: dict[str, dict[str, Any]],
    blacklist: set[str],
) -> tuple[bool, dict[str, Any] | None, list[str]]:
    """
    Kiểm định toàn diện một đơn hàng sau khử trùng lặp.
    Trả về (is_valid, cleaned_order, rejection_reasons).
    """
    reasons: list[str] = []

    order_id = (row.get("order_id") or "").strip()
    customer_id = (row.get("customer_id") or "").strip()
    product_id = (row.get("product_id") or "").strip()
    status = (row.get("status") or "").strip().upper()
    channel = (row.get("channel") or "").strip().upper()
    coupon_code = (row.get("coupon_code") or "").strip().upper()

    # 1. Kiểm tra khách hàng tồn tại & blacklist (O(1))
    if customer_id not in customers:
        reasons.append("UNKNOWN_CUSTOMER")
    if customer_id in blacklist:
        reasons.append("BLACKLISTED_CUSTOMER")

    # 2. Kiểm tra sản phẩm tồn tại (O(1))
    if product_id not in products:
        reasons.append("UNKNOWN_PRODUCT")

    # 3. Quantity guard: quantity > 0
    quantity: int | None = None
    try:
        qty_val = int((row.get("quantity") or "").strip())
        if qty_val <= 0:
            reasons.append("INVALID_QUANTITY")
        else:
            quantity = qty_val
    except ValueError:
        reasons.append("INVALID_QUANTITY")

    # 4. Currency cleaning & unit_price guard: unit_price > 0
    unit_price: Decimal | None = None
    try:
        price_val = clean_currency(row.get("unit_price"))
        if price_val <= Decimal("0"):
            reasons.append("INVALID_UNIT_PRICE")
        else:
            unit_price = price_val
    except ValueError:
        reasons.append("INVALID_UNIT_PRICE")

    # 5. Discount guard: 0.0 <= discount_pct <= 1.0
    discount_pct: Decimal | None = None
    try:
        disc_val = parse_discount(row.get("discount_pct"))
        if disc_val < Decimal("0") or disc_val > Decimal("1.0"):
            reasons.append("INVALID_DISCOUNT")
        else:
            discount_pct = disc_val
    except ValueError:
        reasons.append("INVALID_DISCOUNT")

    # 6. Timestamp guard: hợp lệ và <= 2026-12-31 23:59:59+07:00
    order_dt: datetime | None = row.get("_parsed_ts")
    if order_dt is None:
        order_dt = parse_order_timestamp_utc7(row.get("order_timestamp"))
    if order_dt is None:
        reasons.append("INVALID_TIMESTAMP")
    elif order_dt > MAX_VALID_ORDER_DT:
        reasons.append("FUTURE_TIMESTAMP")

    if reasons:
        return False, None, reasons

    assert (
        quantity is not None
        and unit_price is not None
        and discount_pct is not None
        and order_dt is not None
    )

    # Tính doanh thu thuần bằng Decimal (làm tròn về đồng VND theo ROUND_HALF_UP)
    raw_net = Decimal(quantity) * unit_price * (Decimal("1") - discount_pct)
    net_amount = raw_net.quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    cleaned_order = {
        "order_id": order_id,
        "customer_id": customer_id,
        "customer_city": customers[customer_id]["city"],
        "customer_tier": customers[customer_id]["tier"],
        "product_id": product_id,
        "category": products[product_id]["category"],
        "quantity": quantity,
        "unit_price": unit_price,
        "discount_pct": discount_pct,
        "expected_amount": net_amount,
        "order_ts_utc7": order_dt,
        "status": status,
        "channel": channel,
        "coupon_code": coupon_code,
    }
    return True, cleaned_order, []


def stream_jsonl(path: Path, stats: dict[str, int]) -> Iterator[tuple[int, dict[str, Any]]]:
    """Đọc streaming từng dòng .jsonl, cô lập an toàn mọi dòng JSON bị hỏng."""
    with path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            stats["jsonl_read"] += 1
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError(f"Expected JSON object, got {type(record).__name__}")
                yield line_no, record
            except (json.JSONDecodeError, ValueError) as exc:
                stats["jsonl_parse_errors"] += 1
                logger.warning("Line %d skipped (corrupt JSON): %s", line_no, exc)


def load_payment_events(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    """
    Đọc streaming payment_events.jsonl, quy đổi paid_at sang UTC+7,
    khử trùng lặp theo event_id (LWW) và giữ các giao dịch SUCCESS.
    """
    payments_by_event_id: dict[str, dict[str, Any]] = {}
    stats: dict[str, int] = {
        "jsonl_read": 0,
        "jsonl_parse_errors": 0,
        "row_validation_errors": 0,
        "utc_z_converted": 0,
        "non_success_events": 0,
        "duplicate_event_ids": 0,
        "success_events_unique": 0,
    }

    for line_no, raw_event in stream_jsonl(path, stats):
        try:
            event_id = str(raw_event.get("event_id") or "").strip()
            order_id = str(raw_event.get("order_id") or "").strip()
            if not event_id or not order_id:
                raise ValueError("Missing event_id or order_id")

            payment_status = str(raw_event.get("payment_status") or "").strip().upper()
            raw_paid_at = raw_event.get("paid_at")
            if isinstance(raw_paid_at, str) and raw_paid_at.strip().endswith(("Z", "z")):
                stats["utc_z_converted"] += 1
            paid_at_utc7 = parse_utc_to_utc7(raw_paid_at, assume_utc_if_naive=True)

            if payment_status != "SUCCESS":
                stats["non_success_events"] += 1
                continue

            paid_amount = clean_currency(raw_event.get("paid_amount")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
            gateway = str(raw_event.get("gateway") or "").strip().upper()

            payment_record = {
                "payment_id": event_id,
                "order_id": order_id,
                "amount": paid_amount,
                "payment_status": payment_status,
                "paid_at_utc7": paid_at_utc7,
                "gateway": gateway,
            }

            existing = payments_by_event_id.get(event_id)
            if existing is None:
                payments_by_event_id[event_id] = payment_record
            else:
                stats["duplicate_event_ids"] += 1
                if paid_at_utc7 >= existing["paid_at_utc7"]:
                    payments_by_event_id[event_id] = payment_record

        except (KeyError, ValueError, TypeError, InvalidOperation) as exc:
            stats["row_validation_errors"] += 1
            logger.warning("Payment line %d skipped (invalid data): %s", line_no, exc)

    stats["success_events_unique"] = len(payments_by_event_id)
    logger.info(
        "Payments loaded: lines_read=%d, parse_errors=%d, row_errors=%d, "
        "utc_z_converted=%d, unique_success_events=%d",
        stats["jsonl_read"],
        stats["jsonl_parse_errors"],
        stats["row_validation_errors"],
        stats["utc_z_converted"],
        stats["success_events_unique"],
    )
    return payments_by_event_id, stats


def reconcile_payments(
    paid_orders_by_id: dict[str, dict[str, Any]],
    payments_by_id: dict[str, dict[str, Any]],
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> dict[str, list[dict[str, Any]]]:
    """
    Đối soát các đơn PAID hợp lệ với các giao dịch thanh toán SUCCESS trong O(N + M).
    Phân tách rõ 3 nhóm bất thường:
      - missing_payment: Không có giao dịch SUCCESS nào.
      - double_charge: Có >= 2 giao dịch SUCCESS khác nhau cho cùng 1 order_id.
      - amount_mismatch: Có đúng 1 giao dịch nhưng |paid_amount - expected_amount| > tolerance.
    Kèm orphan_payment (giao dịch SUCCESS không khớp đơn PAID hợp lệ nào).
    """
    payments_by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for payment in payments_by_id.values():
        payments_by_order[payment["order_id"]].append(payment)

    results: dict[str, list[dict[str, Any]]] = {
        "missing_payment": [],
        "double_charge": [],
        "amount_mismatch": [],
        "matched": [],
        "orphan_payment": [],
    }

    for order_id, order in paid_orders_by_id.items():
        expected: Decimal = order["expected_amount"]
        txns = payments_by_order.get(order_id, [])

        if not txns:
            results["missing_payment"].append(
                {
                    "anomaly_type": "MISSING_PAYMENT",
                    "order_id": order_id,
                    "customer_id": order["customer_id"],
                    "product_id": order["product_id"],
                    "channel": order["channel"],
                    "order_ts_utc7": order["order_ts_utc7"].isoformat(),
                    "expected_amount": expected,
                    "paid_amount": Decimal("0"),
                    "delta": -expected,
                    "payment_count": 0,
                    "payment_ids": "",
                    "gateways": "",
                    "latest_paid_at_utc7": "",
                }
            )
            continue

        total_paid = sum((t["amount"] for t in txns), Decimal("0"))
        delta = total_paid - expected
        payment_ids = ";".join(sorted(t["payment_id"] for t in txns))
        gateways = ";".join(sorted({t["gateway"] for t in txns if t["gateway"]}))
        latest_paid_at = max(t["paid_at_utc7"] for t in txns).isoformat()

        if len(txns) > 1:
            results["double_charge"].append(
                {
                    "anomaly_type": "DOUBLE_CHARGE",
                    "order_id": order_id,
                    "customer_id": order["customer_id"],
                    "product_id": order["product_id"],
                    "channel": order["channel"],
                    "order_ts_utc7": order["order_ts_utc7"].isoformat(),
                    "expected_amount": expected,
                    "paid_amount": total_paid,
                    "delta": delta,
                    "payment_count": len(txns),
                    "payment_ids": payment_ids,
                    "gateways": gateways,
                    "latest_paid_at_utc7": latest_paid_at,
                }
            )
        elif abs(delta) > tolerance:
            results["amount_mismatch"].append(
                {
                    "anomaly_type": "AMOUNT_MISMATCH",
                    "order_id": order_id,
                    "customer_id": order["customer_id"],
                    "product_id": order["product_id"],
                    "channel": order["channel"],
                    "order_ts_utc7": order["order_ts_utc7"].isoformat(),
                    "expected_amount": expected,
                    "paid_amount": total_paid,
                    "delta": delta,
                    "payment_count": 1,
                    "payment_ids": payment_ids,
                    "gateways": gateways,
                    "latest_paid_at_utc7": latest_paid_at,
                }
            )
        else:
            results["matched"].append(
                {
                    "order_id": order_id,
                    "payment_id": txns[0]["payment_id"],
                    "amount": total_paid,
                }
            )

    # Kiểm tra O(1) các giao dịch thanh toán không khớp đơn PAID hợp lệ
    for order_id, txns in payments_by_order.items():
        if order_id not in paid_orders_by_id:
            for txn in txns:
                results["orphan_payment"].append(
                    {
                        "payment_id": txn["payment_id"],
                        "order_id": order_id,
                        "amount": txn["amount"],
                        "gateway": txn["gateway"],
                        "paid_at_utc7": txn["paid_at_utc7"].isoformat(),
                    }
                )

    return results


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    """Ghi danh sách bản ghi ra tệp CSV mã hóa UTF-8."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def resolve_default_raw_dir() -> Path:
    """Ưu tiên thư mục raw_data/ tại CWD; fallback về đường dẫn tương đối trong repo."""
    cwd_raw = Path("raw_data")
    if cwd_raw.is_dir():
        return cwd_raw
    repo_raw = Path(__file__).resolve().parent.parent / "Data_Module_01_GlobalMart" / "raw_data"
    if repo_raw.is_dir():
        return repo_raw
    return cwd_raw


def run_pipeline(raw_dir: Path, output_dir: Path) -> dict[str, Any]:
    """Chạy toàn bộ pipeline ETL và đối soát thanh toán."""
    start_time = time.perf_counter()
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Starting GlobalMart ETL pipeline | raw_dir=%s | output_dir=%s", raw_dir, output_dir)

    # 1. Nạp dữ liệu tham chiếu (O(1) lookup)
    blacklist = load_blacklist(raw_dir / "blacklist_customers.txt")
    customers = load_customers(raw_dir / "customers.csv")
    products = load_products(raw_dir / "products.csv")

    # 2. Đọc & khử trùng lặp đơn hàng theo LWW (order_timestamp mới nhất)
    dedup_orders, order_stats = load_and_deduplicate_orders(raw_dir / "orders_raw.csv")

    # 3. Kiểm định dữ liệu đơn hàng & tách Quarantine
    valid_orders: dict[str, dict[str, Any]] = {}
    paid_orders: dict[str, dict[str, Any]] = {}
    quarantine_orders: list[dict[str, Any]] = []
    quarantine_reasons: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()

    revenue_by_channel: dict[str, Decimal] = defaultdict(Decimal)
    revenue_by_category: dict[str, Decimal] = defaultdict(Decimal)
    revenue_by_city: dict[str, Decimal] = defaultdict(Decimal)

    for order_id, raw_row in dedup_orders.items():
        is_valid, cleaned, reasons = validate_order(raw_row, customers, products, blacklist)
        if not is_valid or cleaned is None:
            bad_record = {k: v for k, v in raw_row.items() if not k.startswith("_")}
            bad_record["rejection_reasons"] = ";".join(reasons)
            quarantine_orders.append(bad_record)
            for reason in reasons:
                quarantine_reasons[reason] += 1
            continue

        valid_orders[order_id] = cleaned
        status_counts[cleaned["status"]] += 1

        if cleaned["status"] == "PAID":
            paid_orders[order_id] = cleaned
            amt = cleaned["expected_amount"]
            revenue_by_channel[cleaned["channel"]] += amt
            revenue_by_category[cleaned["category"]] += amt
            revenue_by_city[cleaned["customer_city"]] += amt

    total_net_revenue = sum((o["expected_amount"] for o in paid_orders.values()), Decimal("0"))

    # 4. Đọc streaming payment_events.jsonl (UTC -> UTC+7) & đối soát 3 nhóm bất thường
    payments_by_id, payment_stats = load_payment_events(raw_dir / "payment_events.jsonl")
    reconciliation = reconcile_payments(paid_orders, payments_by_id, tolerance=DEFAULT_TOLERANCE)

    # Hợp nhất danh sách bất thường (3 nhóm tách biệt rõ ràng) để xuất CSV
    anomalies_rows = (
        reconciliation["missing_payment"]
        + reconciliation["double_charge"]
        + reconciliation["amount_mismatch"]
    )
    anomalies_rows.sort(key=lambda r: (r["anomaly_type"], r["order_id"]))

    # 5. Xuất báo cáo
    anomalies_path = output_dir / "payment_anomalies_report.csv"
    write_csv(
        anomalies_path,
        anomalies_rows,
        fieldnames=[
            "anomaly_type",
            "order_id",
            "customer_id",
            "product_id",
            "channel",
            "order_ts_utc7",
            "expected_amount",
            "paid_amount",
            "delta",
            "payment_count",
            "payment_ids",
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
            "rejection_reasons",
        ],
    )

    elapsed_seconds = round(time.perf_counter() - start_time, 4)

    summary = {
        "execution_time_seconds": elapsed_seconds,
        "orders": {
            "rows_read": order_stats["rows_read"],
            "rows_deduped": len(dedup_orders),
            "duplicates_seen": order_stats["duplicates_seen"],
            "lww_overwrites": order_stats["lww_overwrites"],
            "lww_stale_ignored": order_stats["lww_stale_ignored"],
            "paid_to_cancelled_transitions": order_stats["paid_to_cancelled_transitions"],
            "rows_valid": len(valid_orders),
            "rows_rejected": len(quarantine_orders),
            "valid_by_status": dict(sorted(status_counts.items())),
            "rejection_reasons": dict(quarantine_reasons.most_common()),
        },
        "net_revenue_vnd": {
            "total_paid_net_revenue": int(total_net_revenue),
            "by_channel": {
                k: int(v) for k, v in sorted(revenue_by_channel.items(), key=lambda x: -x[1])
            },
            "by_category": {
                k: int(v) for k, v in sorted(revenue_by_category.items(), key=lambda x: -x[1])
            },
            "by_city": {
                k: int(v) for k, v in sorted(revenue_by_city.items(), key=lambda x: -x[1])
            },
        },
        "payments": payment_stats,
        "reconciliation": {
            "paid_orders_checked": len(paid_orders),
            "matched": len(reconciliation["matched"]),
            "missing_payment": len(reconciliation["missing_payment"]),
            "double_charge": len(reconciliation["double_charge"]),
            "amount_mismatch": len(reconciliation["amount_mismatch"]),
            "anomalies_total": len(anomalies_rows),
            "orphan_payment": len(reconciliation["orphan_payment"]),
        },
        "output_files": {
            "payment_anomalies_report": str(anomalies_path),
            "quarantine_orders": str(quarantine_path),
            "summary_report": str(output_dir / "summary_report.json"),
        },
    }

    summary_path = output_dir / "summary_report.json"
    with summary_path.open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    # Structured completion telemetry via logging
    logger.info(
        "Pipeline completed in %.4fs | rows_read=%d | rows_deduped=%d | rows_valid=%d | rows_rejected=%d",
        elapsed_seconds,
        summary["orders"]["rows_read"],
        summary["orders"]["rows_deduped"],
        summary["orders"]["rows_valid"],
        summary["orders"]["rows_rejected"],
    )
    logger.info(
        "Total PAID Net Revenue: %s VND (%d valid PAID orders)",
        f"{summary['net_revenue_vnd']['total_paid_net_revenue']:,}",
        summary["reconciliation"]["paid_orders_checked"],
    )
    logger.info(
        "Reconciliation | matched=%d | missing_payment=%d | double_charge=%d | "
        "amount_mismatch=%d | orphan_payment=%d",
        summary["reconciliation"]["matched"],
        summary["reconciliation"]["missing_payment"],
        summary["reconciliation"]["double_charge"],
        summary["reconciliation"]["amount_mismatch"],
        summary["reconciliation"]["orphan_payment"],
    )
    logger.info(
        "Reports written: anomalies=%s | quarantine=%s | summary=%s",
        anomalies_path,
        quarantine_path,
        summary_path,
    )

    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="GlobalMart Pure-Python ETL & Payment Reconciliation Pipeline"
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=resolve_default_raw_dir(),
        help="Thư mục chứa dữ liệu thô (mặc định: raw_data/)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output_with_skill"),
        help="Thư mục xuất báo cáo (mặc định: output_with_skill/)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_pipeline(args.raw_dir, args.output_dir)


if __name__ == "__main__":
    main()
