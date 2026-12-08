---
name: python-etl-reconciliation
description: Builds high-performance, fault-tolerant ETL and payment reconciliation pipelines for large datasets using pure Python standard library (csv, json, datetime, decimal, logging). Enforces O(1) dict/set lookups, Last-Write-Wins deduplication by latest timestamp, dirty currency cleaning, quantity/discount validation guards, resilient streaming JSONL parsing with per-line try-except, UTC (Z) to UTC+7 timezone conversion, and 3-way payment reconciliation (Missing Payment, Double Charge, Amount Mismatch). Use when processing large CSV/JSONL files, building pure-Python ETL scripts, cleaning financial data, or reconciling orders against payment logs.
metadata:
  author: de-cole-htduong
  skill-group: python-etl
---

# Python ETL & Payment Reconciliation (Pure Standard Library)

**Core principle:** Process large financial and operational datasets using **only the Python standard library** (`csv`, `json`, `datetime`, `decimal`, `logging`, `re`, `pathlib`, `collections`) with streaming I/O, $O(1)$ hash-based lookups, strict financial precision (`Decimal`), and per-record fault isolation so dirty rows never crash a pipeline.

---

## When to Use

- Building or refactoring ETL scripts for large `.csv` or `.jsonl` / `.ndjson` files without external dependencies (`pandas`, `polars`, etc.).
- Deduplicating event/order streams using **Last-Write-Wins (LWW)** based on event/update timestamps.
- Cleaning dirty currency strings and enforcing financial data-quality rules (`quantity > 0`, `0 <= discount <= 1.0`).
- Converting UTC ISO-8601 (`Z`) timestamps to **UTC+7** (`Asia/Ho_Chi_Minh`).
- Reconciling order ledgers against payment gateway logs to detect **Missing Payment**, **Double Charge**, and **Amount Mismatch**.

**Do NOT use for:**
- SQL transformations, warehouse modeling, or dbt projects — use the appropriate dbt skill in `.agents/skills/` (starting with `using-dbt-for-analytics-engineering`).

---

## Mandatory Engineering Standards

### 1. Standard Library Only & Structured Logging

- Prefer standard library modules: `csv`, `json`, `datetime`, `decimal`, `logging`, `re`, `pathlib`, `collections`.
- Always configure `logging` (never rely on bare `print()` for pipeline telemetry or errors).
- Log key pipeline counters at completion: `rows_read`, `rows_valid`, `rows_deduped`, `rows_rejected`, and reconciliation category counts.

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("etl.reconciliation")
```

### 2. Performance: $O(1)$ Lookups with `dict` and `set`

- **NEVER** perform membership checks (`if order_id in list_of_ids:`) or nested loops (`for o in orders: for p in payments:`) — that degrades to $O(N \times M)$ and stalls on large files.
- **ALWAYS** index records by business key in a `dict` (`dict[str, dict]` or `defaultdict(list)`) and track unique keys in a `set` for $O(1)$ average-case lookup.
- Stream files line-by-line (generators / iterators) instead of calling `list(csv.DictReader(f))` or `f.readlines()` on raw input. Only keep the deduplicated/indexed working state in memory.

### 3. Streaming `.jsonl` Reading with Per-Line `try-except`

A single malformed JSON line or missing key must **never** crash the pipeline.

```python
import json
import logging
from pathlib import Path
from typing import Iterator

logger = logging.getLogger("etl.jsonl")

def stream_jsonl(path: Path, stats: dict[str, int]) -> Iterator[tuple[int, dict]]:
    """Yield (line_number, parsed_dict) while isolating corrupt lines."""
    with path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            stats["jsonl_read"] = stats.get("jsonl_read", 0) + 1
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError(f"Expected JSON object, got {type(record).__name__}")
                yield line_no, record
            except (json.JSONDecodeError, ValueError) as exc:
                stats["jsonl_parse_errors"] = stats.get("jsonl_parse_errors", 0) + 1
                logger.warning("Line %d skipped (corrupt JSON): %s", line_no, exc)
```

- Always wrap downstream per-row transformation/validation inside a `try ... except (KeyError, ValueError, TypeError, InvalidOperation) as exc:` block as well, logging `line_no` and reason, and optionally routing failed records to a quarantine / dead-letter file.

### 4. Timezone Conversion: UTC (`Z`) to UTC+7

- Use `timezone(timedelta(hours=7))` so the code works reliably across Linux, macOS, and Windows without requiring external `tzdata` packages.
- Normalize trailing `"Z"` to `"+00:00"` before `datetime.fromisoformat()` for compatibility across Python 3.8–3.12+.
- Always compare **timezone-aware** `datetime` objects (never compare raw timestamp strings or mix naive/aware datetimes).

```python
from datetime import datetime, timedelta, timezone

TZ_UTC7 = timezone(timedelta(hours=7))

def parse_utc_to_utc7(ts_str: str) -> datetime:
    """Parse an ISO-8601 UTC timestamp (including trailing 'Z') and convert to UTC+7."""
    if not ts_str or not isinstance(ts_str, str):
        raise ValueError("Empty or non-string timestamp")
    normalized = ts_str.strip()
    if normalized.endswith(("Z", "z")):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ_UTC7)
```

### 5. Deduplication: Last-Write-Wins (LWW) by Latest Timestamp

- Maintain a `dict[str, dict]` keyed by the entity ID (e.g., `order_id` or `transaction_id`).
- When a duplicate key arrives, compare the parsed timezone-aware `updated_at` (or `event_timestamp`) against the stored record:
  - Keep the incoming record if `incoming_ts >= existing_ts` (or strictly `>` if earlier arrival wins ties — document the tie-break rule explicitly).
  - Discard and count stale/out-of-order events (`incoming_ts < existing_ts`).

```python
def upsert_lww(store: dict[str, dict], key: str, record: dict, ts_field: str, stats: dict[str, int]) -> None:
    """Insert or overwrite record only if incoming timestamp is >= existing timestamp."""
    existing = store.get(key)
    if existing is None:
        store[key] = record
        return

    stats["duplicates_seen"] = stats.get("duplicates_seen", 0) + 1
    if record[ts_field] >= existing[ts_field]:
        store[key] = record
        stats["lww_overwrites"] = stats.get("lww_overwrites", 0) + 1
    else:
        stats["lww_stale_ignored"] = stats.get("lww_stale_ignored", 0) + 1
```

### 6. Dirty Currency String Cleaning & `Decimal` Precision

- **NEVER** use binary `float` for money arithmetic; use `decimal.Decimal`.
- Strip whitespace, non-breaking spaces (`\u00a0`), currency symbols (`$`, `₫`, `đ`, `€`, `£`), ISO currency codes (`VND`, `USD`, `EUR`), and thousands separators before parsing.
- Handle accounting negatives like `"(1,250.50)"` -> `-1250.50`.
- Disambiguate thousands vs. decimal separators cleanly (e.g., `"1,234.50"` vs `"1.234.500"`).

```python
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_CURRENCY_NOISE_RE = re.compile(r"[\s\u00a0$€£₫đ]|(?i:vnd|usd|eur)")

def clean_currency(raw_value: object) -> Decimal:
    """Clean dirty currency strings into exact Decimal values."""
    if raw_value is None:
        raise ValueError("Missing currency value")
    if isinstance(raw_value, (int, Decimal)):
        return Decimal(raw_value)

    text = str(raw_value).strip()
    if not text:
        raise ValueError("Blank currency string")

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    text = _CURRENCY_NOISE_RE.sub("", text)

    # Handle multiple dots used as thousands separators (e.g., "1.250.000")
    if text.count(".") > 1 and "," not in text:
        text = text.replace(".", "")
    # Handle European format "1.250,50" -> "1250.50"
    elif "." in text and "," in text and text.rfind(",") > text.rfind("."):
        text = text.replace(".", "").replace(",", ".")
    else:
        # Standard format "1,250.50" or "1,250,000" -> remove commas
        text = text.replace(",", "")

    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Unparseable currency value: {raw_value!r}") from exc

    return -abs(amount) if negative else amount
```

### 7. Business Validation Guards (Quantity & Discount)

Block invalid records before they enter deduplication or financial aggregation:

- **Quantity guard:** Reject if `quantity <= 0` (must be strictly positive).
- **Discount guard:** Reject if `discount < 0` or `discount > 1.0` (when discount is expressed as a ratio `0.0`–`1.0`). If raw data uses `"15%"`, convert to `Decimal("0.15")` *before* validating `Decimal("0") <= discount <= Decimal("1.0")`.
- **Unit price / amount guard:** Reject negative unit prices (`unit_price < 0`) unless explicitly modeling refunds/credit notes.

```python
def validate_order_line(quantity: int, unit_price: Decimal, discount: Decimal) -> Decimal:
    """Validate business rules and compute net line amount."""
    if quantity <= 0:
        raise ValueError(f"INVALID_QUANTITY: quantity must be > 0, got {quantity}")
    if discount < Decimal("0") or discount > Decimal("1.0"):
        raise ValueError(f"INVALID_DISCOUNT: discount must be in [0.0, 1.0], got {discount}")
    if unit_price < Decimal("0"):
        raise ValueError(f"INVALID_PRICE: unit_price must be >= 0, got {unit_price}")

    net = (Decimal(quantity) * unit_price) * (Decimal("1") - discount)
    return net.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```

---

## Payment Reconciliation: 3 Discrepancy Categories

When reconciling **Orders** (`orders_by_id: dict[str, dict]`) against **Payments** (`payments_by_order: dict[str, list[dict]]`):

> **Critical rule:** Store payments as a **list per `order_id`** (`defaultdict(list)`), **NOT** a single overwritten `dict[order_id, payment]`. Overwriting payments by `order_id` hides **Double Charge** anomalies! (First deduplicate identical `payment_id` events via LWW, then group unique successful payments by `order_id`.)

### Classification Logic

| Discrepancy Category | Condition | Recommended Output Fields |
| :--- | :--- | :--- |
| **`MISSING_PAYMENT`** | `order_id` exists in `orders_by_id`, but `len(payments_by_order.get(order_id, [])) == 0` | `order_id`, `expected_amount`, `paid_amount=0`, `order_ts_utc7` |
| **`DOUBLE_CHARGE`** | `len(payments_by_order[order_id]) > 1` (multiple distinct captured/succeeded payment transactions for the same `order_id`) | `order_id`, `payment_count`, `payment_ids`, `expected_amount`, `total_paid_amount`, `overpaid_delta` |
| **`AMOUNT_MISMATCH`** | Exactly 1 payment exists (or total paid differs from expected) and `abs(paid_amount - expected_amount) > tolerance` | `order_id`, `payment_id`, `expected_amount`, `paid_amount`, `delta = paid_amount - expected_amount` |

*(Optional hygiene check: also track `ORPHAN_PAYMENT` for `order_id in payments_by_order` where `order_id not in orders_by_id` in summary metrics so no money disappears silently.)*

### Reference Implementation Pattern

```python
from collections import defaultdict
from decimal import Decimal

def reconcile_payments(
    orders_by_id: dict[str, dict],
    payments_by_id: dict[str, dict],
    tolerance: Decimal = Decimal("0.01"),
) -> dict[str, list[dict]]:
    """
    Reconcile deduplicated orders against deduplicated successful payments in O(N + M).
    Returns dict with keys: missing_payment, double_charge, amount_mismatch, matched, orphan_payment.
    """
    payments_by_order: dict[str, list[dict]] = defaultdict(list)
    for payment in payments_by_id.values():
        payments_by_order[payment["order_id"]].append(payment)

    results: dict[str, list[dict]] = {
        "missing_payment": [],
        "double_charge": [],
        "amount_mismatch": [],
        "matched": [],
        "orphan_payment": [],
    }

    for order_id, order in orders_by_id.items():
        expected = order["expected_amount"]
        txns = payments_by_order.get(order_id, [])

        if not txns:
            results["missing_payment"].append({
                "order_id": order_id,
                "expected_amount": expected,
                "paid_amount": Decimal("0.00"),
                "delta": -expected,
                "order_ts_utc7": order["updated_at_utc7"].isoformat(),
            })
            continue

        total_paid = sum((t["amount"] for t in txns), Decimal("0.00"))
        delta = total_paid - expected

        if len(txns) > 1:
            results["double_charge"].append({
                "order_id": order_id,
                "payment_count": len(txns),
                "payment_ids": [t["payment_id"] for t in txns],
                "expected_amount": expected,
                "paid_amount": total_paid,
                "delta": delta,
            })
        elif abs(delta) > tolerance:
            results["amount_mismatch"].append({
                "order_id": order_id,
                "payment_id": txns[0]["payment_id"],
                "expected_amount": expected,
                "paid_amount": total_paid,
                "delta": delta,
            })
        else:
            results["matched"].append({
                "order_id": order_id,
                "payment_id": txns[0]["payment_id"],
                "amount": total_paid,
            })

    # O(1) check for payments with no matching order
    for order_id, txns in payments_by_order.items():
        if order_id not in orders_by_id:
            for t in txns:
                results["orphan_payment"].append(t)

    return results
```

---

## Pre-Delivery Verification Checklist

Before finalizing any Python ETL / reconciliation script, verify:

1. **Zero external dependencies**: Uses only Python standard library (`csv`, `json`, `datetime`, `decimal`, `logging`, `re`, `pathlib`, `collections`).
2. **Complexity**: No $O(N^2)$ list scans or nested joins; all lookups use `dict` or `set`.
3. **Deduplication**: Out-of-order duplicate records are resolved via LWW using timezone-aware timestamps, not arrival order.
4. **Data cleaning & guards**: Dirty currency strings parse cleanly to `Decimal`; `quantity <= 0` and `discount > 1.0` (or `< 0`) are rejected and logged.
5. **Streaming fault tolerance**: `.jsonl` is read line-by-line with per-line `try-except`; corrupt lines are counted and logged without crashing.
6. **Timezone accuracy**: All UTC (`Z`) timestamps are converted to UTC+7 (`+07:00`).
7. **Reconciliation coverage**: Output explicitly separates `Missing Payment`, `Double Charge`, and `Amount Mismatch` (and preserves `payment_id`s for auditability).
8. **Smoke test**: Run the script on sample data containing edge cases (corrupt JSON line, dirty currency, `quantity=0`, `discount=1.2`, stale duplicate timestamp, `Z` timestamp, missing payment, double charge, amount mismatch) and verify counts balance.
