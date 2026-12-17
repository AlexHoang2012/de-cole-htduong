# Slide 7
order_id      = 'ORD-01'
is_active_raw = ' false '
status_raw    = ' paid '
price_raw     = ' 1,250,000 VND '
qty           = 2
disc          = 0.15

# Kiểm thử thêm khi đổi is_active_raw = ' true ':
# - Với ' false ': LOAI — sản phẩm ngừng hoạt động
# - Với ' true ' : HOP LE — 2,125,000 VND
# • Kiểm tra điều kiện: Xác định giao dịch có đồng thời hoạt động ('true'), đã thanh toán ('PAID'), qty > 0 và 0 <= disc <= 1 hay không (không gọi bool(is_active_raw)).
# • Xử lý khi đạt: Làm sạch price_raw sang số nguyên int, tính doanh thu = round(qty × price × (1 - disc)) và in 'HOP LE' kèm số tiền.
# • Xử lý khi không đạt: In 'LOAI' kèm lý do cụ thể đầu tiên bị vi phạm.

if is_active_raw.strip().lower() != "true":
    print(f"LOAI - Sản phẩm ngừng hoạt động")
elif status_raw.strip().lower() != "paid":
    print(f"LOAI - Giao dịch chưa được thanh toán")
elif qty <=0:
    print(f"LOAI - Số lượng không hợp lệ")
elif not (0 <= disc <= 1):
    print("LOAI — Chiết khấu không hợp lệ")
else:
    price = int(price_raw.upper().replace("VND","").replace(",","").strip())
    revenue = round(qty * price * (1 - disc))
    print(f"HOP LE — {revenue:,} VND")

# ==============================================================================
# Slide 10 
# ==============================================================================
amounts = [150000, -50000, 300000, 0, 450000, 9999999, 200000]
limit   = 5000000   # Ngưỡng cảnh báo giao dịch bất thường

# Kết quả mong đợi: Tổng = 900,000 VND | Dừng tại chỉ số: 5
# • Nhiệm vụ: Duyệt danh sách amounts từ đầu đến cuối; bỏ qua các giá trị <= 0 bằng continue; cộng dồn các giá trị hợp lệ vào biến total.
# • Điều kiện dừng sớm: Nếu gặp giao dịch >= limit, lưu lại chỉ số vị trí phát hiện (stop_idx) và thoát vòng lặp ngay bằng break.
# • Thực hành 2 cách: Viết bằng vòng lặp while (tự quản lý chỉ số i) rồi viết lại bằng for ... enumerate().

# Cách 1: Dùng while
total_while, i, stop_idx_while = 0, 0, -1
while i < len(amounts):
    if amounts[i] >= limit:
        stop_idx_while = i
        break
    if amounts[i] <= 0:
        i += 1
        continue
    total_while += amounts[i]
    i += 1
print(f'Cách 1 (while) -> Tổng: {total_while:,} VND | Dừng tại chỉ số: {stop_idx_while}')

# Cách 2: Dùng for + enumerate()
total, stop_idx = 0, -1
for i, amt in enumerate(amounts):
    if amt >= limit:
        stop_idx = i
        break
    if amt <= 0:
        continue
    total += amt
print(f'Cách 2 (enumerate) -> Tổng: {total:,} VND | Dừng tại chỉ số: {stop_idx}')


# ==============================================================================
# Slide 13
# ==============================================================================
# Mỗi dòng: [0] mã_sp | [1] tên_sp | [2] tồn_kho | [3] đơn_giá
inventory = [
    ['SP01', 'Chuot',    15, 250000],
    ['SP02', 'Ban phim',  0, 600000],
    ['SP03', 'Man hinh',  4, 3500000],
    ['SP04', 'Tai nghe', 20, 400000],
]

# Kết quả mong đợi:
# - Hết hàng  : ['SP02']
# - Tổng tồn  : 25,750,000 VND
# - Lớn nhất  : Man hinh (14,000,000 VND)
# • Yêu cầu 1: Tìm và lưu danh sách mã các sản phẩm đã hết hàng (tồn_kho == 0) vào out_of_stock.
# • Yêu cầu 2: Tính tổng giá trị tồn kho của toàn bộ bảng (tồn_kho × đơn_giá).
# • Yêu cầu 3: Tìm tên sản phẩm và giá trị tồn kho lớn nhất trong kho hàng.

print('\n--- Slide 13 (Thực hành 3) ---')
out_of_stock = []
total_val = 0
best_name, best_val = '', -1

for sku, name, stock, price in inventory:
    if stock == 0:
        out_of_stock.append(sku)
    val = stock * price
    total_val += val
    if val > best_val:
        best_val, best_name = val, name

print('Hết hàng:', out_of_stock)
print(f'Tổng tồn: {total_val:,} VND')
print(f'Lớn nhất: {best_name} ({best_val:,} VND)')


# ==============================================================================
# Slide 16 (Áp dụng Slide 15) — Thực hành 4: Thao tác Mảng (Lọc, Trùng & Top-K)
# ==============================================================================
raw_scores = [85, -10, 92, 105, 70, 92, -5, 88]

# Kết quả mong đợi:
# top3       = [92, 88, 85]
# raw_scores = [85, -10, 92, 105, 70, 92, -5, 88]
# • Nhiệm vụ 1: Khởi tạo mảng mới clean_scores để lọc các điểm trong [0, 100] và không chứa giá trị trùng lặp.
# • Nhiệm vụ 2: Sắp xếp giảm dần và trích 3 điểm cao nhất vào biến top3.
# • Ràng buộc bảo toàn: Không xóa trực tiếp trên raw_scores và không dùng raw_scores.sort() làm đổi dữ liệu gốc.

print('\n--- Slide 16 (Thực hành 4) ---')
seen, clean_scores = set(), []
for x in raw_scores:
    if 0 <= x <= 100 and x not in seen:
        seen.add(x)
        clean_scores.append(x)

top3 = sorted(clean_scores, reverse=True)[:3]
print('clean_scores =', clean_scores)
print('top3         =', top3)
print('raw_scores   =', raw_scores)


# ==============================================================================
# Slide 19 (Áp dụng Slide 18) — Thực hành 5: Thao tác dict: Đếm & Tra cứu an toàn
# ==============================================================================
unit_price = {
    'A01': 120000,
    'A02': 350000,
    'A03': 80000,
}
sold_skus = ['A01', 'A02', 'A01', 'A99', 'A03', 'A01', 'A99']

# Kết quả mong đợi:
# counts    = {'A01': 3, 'A02': 1, 'A03': 1}
# total_rev = 790,000 VND
# unknown   = {'A99'}
# • Nhiệm vụ 1: Khởi tạo từ điển counts = {} đếm số lượt bán của từng mã sản phẩm hợp lệ có trong unit_price.
# • Nhiệm vụ 2: Tính tổng doanh thu total_rev từ các lượt bán hợp lệ.
# • Nhiệm vụ 3: Thu thập các mã sản phẩm không tồn tại trong unit_price vào tập hợp unknown (không gây KeyError).

print('\n--- Slide 19 (Thực hành 5) ---')
counts    = {}
unknown   = set()
total_rev = 0

for sku in sold_skus:
    price = unit_price.get(sku)
    if price is None:
        unknown.add(sku)
        continue
    counts[sku] = counts.get(sku, 0) + 1
    total_rev += price

print('counts    =', counts)
print(f'total_rev = {total_rev:,} VND')
print('unknown   =', unknown)


# ==============================================================================
# Slide 22 (Áp dụng Slide 21) — Thực hành 6: Tổng hợp trên mảng các dict (list[dict])
# ==============================================================================
sales = [
    {'city': 'Ha Noi',  'status': 'PAID',      'amount': 500000},
    {'city': 'TP HCM',  'status': 'PAID',      'amount': 800000},
    {'city': 'Ha Noi',  'status': 'CANCELLED', 'amount': 300000},
    {'city': 'Ha Noi',  'status': 'PAID',      'amount': 400000},
    {'city': 'Da Nang', 'status': 'PAID',      'amount': 800000},
]

# Kết quả mong đợi:
# city_rev = {'Ha Noi': 900000, 'TP HCM': 800000, 'Da Nang': 800000}
# Cao nhất : Ha Noi (900,000 VND)
# • Nhiệm vụ 1: Duyệt mảng sales, chỉ giữ các bản ghi có status == 'PAID' và cộng dồn doanh thu theo từng thành phố vào từ điển city_rev.
# • Nhiệm vụ 2: Duyệt city_rev.items() để tìm thành phố có doanh thu cao nhất.
# • Quy tắc bằng doanh thu: Nếu hai thành phố bằng doanh thu, chọn tên thành phố đứng trước theo thứ tự A → Z.

print('\n--- Slide 22 (Thực hành 6) ---')
city_rev = {}
for r in sales:
    if r['status'] != 'PAID':
        continue
    c = r['city']
    city_rev[c] = city_rev.get(c, 0) + r['amount']

best_city, best_rev = '', -1
for city, rev in city_rev.items():
    if rev > best_rev or (rev == best_rev and city < best_city):
        best_city, best_rev = city, rev

print('city_rev =', city_rev)
print(f'Cao nhất : {best_city} ({best_rev:,} VND)')


# ==============================================================================
# Slide 24 — Bài 1 (Dạng list): Tạo bảng valid_orders từ bảng order
# ==============================================================================
# Cấu trúc mỗi dòng (6 phần tử theo chỉ mục [0]..[5]):
# [0] mã đơn | [1] trạng thái hoạt động | [2] trạng thái đơn
# [3] đơn giá | [4] số lượng | [5] tỷ lệ chiết khấu
order = [
    ['O1', 'true',  'PAID',      ' 1,000,000 VND ', 2, 0.10],
    ['O2', 'false', 'PAID',      '500,000',         1, 0.00],
    ['O3', 'true',  'CANCELLED', '400000 VND',      3, 0.05],
]

# Kết quả mong đợi:
# valid_orders = [['O1', 1000000, 2, 0.1, 1800000]]
# Tổng doanh thu: 1,800,000 VND (1/3 đơn)
# • Nhiệm vụ: Từ 3 đơn hàng hiện có trong bảng order, hãy tạo 1 bảng đơn hàng mới có tên valid_orders, trong đó chỉ được phép ghi nhận các đơn hàng có giá trị active == 'true', status == 'PAID', số lượng > 0 và chiết khấu trong [0, 1]; sau đó tính tổng doanh thu của các đơn hàng trong bảng valid_orders đó.
# • Dòng ghi nhận: Lưu dạng [mã_đơn, giá_int, số_lượng, chiết_khấu, doanh_thu] với doanh_thu = round(qty × price × (1 - disc)).

print('\n--- Slide 24 (Bài 1 - Dạng list) ---')
valid_orders = []
for row in order:
    is_active = row[1].strip().lower() == 'true'
    is_paid   = row[2].strip().upper() == 'PAID'
    if not (is_active and is_paid):
        continue
    if row[4] <= 0 or not (0 <= row[5] <= 1):
        continue
    price = int(row[3].replace(',', '').replace('VND', '').strip())
    rev   = round(row[4] * price * (1 - row[5]))
    valid_orders.append([row[0], price, row[4], row[5], rev])

total_rev = 0
for item in valid_orders:
    total_rev += item[4]

print('valid_orders =', valid_orders)
print(f'Tổng doanh thu: {total_rev:,} VND ({len(valid_orders)}/{len(order)} đơn)')

# ==============================================================================
# Slide 27 — Bài 2 (Dạng dict): Nhiều dòng dữ liệu
# ==============================================================================

orders_dict = [
  {'oid':'O1','ts':'08:00','cid':'C1','active':'true', 'status':'PAID',     'price':'1,000,000 VND','qty':2,'disc':0.10},
  {'oid':'O1','ts':'08:05','cid':'C1','active':'true', 'status':'CANCELLED','price':'1,000,000 VND','qty':2,'disc':0.10},
  {'oid':'O2','ts':'08:01','cid':'C2','active':'false','status':'PAID',     'price':'500,000',      'qty':1,'disc':0.00},
  {'oid':'O3','ts':'08:02','cid':'C3','active':'true', 'status':'PAID',     'price':'400000 VND',   'qty':0,'disc':0.05},
  {'oid':'O4','ts':'08:03','cid':'C4','active':'true', 'status':'PAID',     'price':'500,000',      'qty':1,'disc':15.0},
  {'oid':'O5','ts':'08:04','cid':'C9','active':'true', 'status':'PAID',     'price':'300,000 VND',  'qty':1,'disc':0.00},
  {'oid':'O6','ts':'08:06','cid':'C5','active':'true', 'status':'PAID',     'price':' 500,000 VND ','qty':2,'disc':0.10},
]
blacklist = ['C9']   # Quy mô kiểm thử mở rộng: N = 50.000 đơn, B = 10.000 phần tử chặn

#Đầu ra yêu cầu: Tính số đơn hợp lệ, tổng doanh thu (900.000 VND từ đơn O6) và số đơn bị loại theo 3 nhóm (blacklist, inactive, invalid_boundary) với thời gian chạy < 0,5s ở quy mô 50.000 × 10.000.

print('\n--- Slide 27 (Bài 2 - Dạng dict) ---')
# Bước 1: Đổi blacklist sang set O(1) & lọc trùng giữ bản ghi có giờ (ts) mới nhất
bl_set = set(blacklist)
latest = {}
for r in orders_dict:
    oid = r['oid']
    if oid not in latest or r['ts'] >= latest[oid]['ts']:
        latest[oid] = r

# Bước 2 & 3: Duyệt các đơn duy nhất, phân loại lỗi và tính doanh thu đơn hợp lệ
q = {'blacklist': 0, 'inactive': 0, 'invalid_boundary': 0}
valid_cnt, total_rev = 0, 0

for r in latest.values():
    if r['cid'] in bl_set:
        q['blacklist'] += 1
        continue
    if r['status'].strip().upper() != 'PAID':
        continue
    if r['active'].strip().lower() != 'true':
        q['inactive'] += 1
        continue
    if r['qty'] <= 0 or not (0 <= r['disc'] <= 1):
        q['invalid_boundary'] += 1
        continue

    price = int(r['price'].replace(',', '').replace('VND', '').strip())
    valid_cnt += 1
    total_rev += round(r['qty'] * price * (1 - r['disc']))

print(f'Số đơn hợp lệ : {valid_cnt}')
print(f'Tổng doanh thu: {total_rev:,} VND')
print('Thống kê lỗi  :', q)
# Kết quả mong đợi:
# Số đơn hợp lệ : 1
# Tổng doanh thu: 900,000 VND
# Thống kê lỗi  : {'blacklist': 1, 'inactive': 1, 'invalid_boundary': 2}

# ==============================================================================
# Slide 31 — Thao tác chuẩn hóa & tách chuỗi: strip, split, join
# ==============================================================================
# • Yêu cầu 1: Gộp nhiều khoảng trắng liên tiếp ở giữa chuỗi và đưa về chữ thường.
# • Yêu cầu 2: Tách dòng nhật ký (Log) chứa nhiều dấu ':' bằng maxsplit=1 để lấy ngày, cấp độ, tên dịch vụ (svc) và nội dung thông điệp (msg).

print('--- Slide 31 (Chuẩn hóa chuỗi & tách Log) ---')

# 1. Gộp nhiều khoảng trắng liên tiếp ở giữa chuỗi
raw = '  ha   noi  '
clean = ' '.join(raw.strip().lower().split())
print('Chuỗi sạch:', clean)  # -> ha noi

# 2. Tách chuỗi chứa nhiều dấu ':' bằng maxsplit=1
line = ' 2026-03-15 | ERROR | auth: timeout: 30s '
parts = [p.strip() for p in line.split('|')]
date_str = parts[0][:10]
level    = parts[1].upper()
svc, msg = parts[2].split(':', 1)

print('Ngày  :', date_str)
print('Cấp độ:', level)
print(svc.strip(), '|', msg.strip())  # -> auth | timeout: 30s
