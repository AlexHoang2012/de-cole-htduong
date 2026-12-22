# ==============================================================================
# BÀI 1 (Đề bài: Slide 04 | Chữa bài: Slide 05)
# Yêu cầu: Loại bỏ phần tử rỗng trong danh sách tên danh mục chưa chuẩn hóa
#          (có khoảng trắng thừa, viết hoa/thường lẫn lộn) và đưa về dạng viết hoa chữ cái đầu.
# ==============================================================================

# Khởi tạo danh sách (list) chứa 5 chuỗi tên danh mục thô cần làm sạch
raw_cats = [' books ', 'Electronics', 'BOOKS', '  fashion', '']

# Tạo một danh sách rỗng để lưu kết quả sau khi làm sạch
clean_cats = []

# Duyệt qua từng phần tử (item) trong danh sách raw_cats
for item in raw_cats:
    # Cắt bỏ toàn bộ khoảng trắng thừa ở đầu và cuối chuỗi
    text = item.strip()
    # Kiểm tra nếu chuỗi sau khi cắt khoảng trắng không phải là chuỗi rỗng
    if text != '':
        # Viết hoa chữ cái đầu của mỗi từ (.title()) rồi thêm vào cuối danh sách clean_cats (.append())
        clean_cats.append(text.title())

# In danh sách kết quả ra màn hình
print(clean_cats)
# Kết quả: ['Books', 'Electronics', 'Books', 'Fashion']

# ==============================================================================
# BÀI 2 (Đề bài: Slide 07 | Chữa bài: Slide 08)
# Yêu cầu: Thống kê số lần xuất hiện của từng cổng thanh toán trong 6 giao dịch mẫu
#          và xác định 1 cổng được dùng nhiều nhất.
# ==============================================================================

# Nạp riêng lớp Counter từ thư viện có sẵn collections (chữ C bắt buộc viết hoa)
from collections import Counter

gateways = ['MOMO', 'VNPAY', 'MOMO', 'ZALOPAY', 'VNPAY', 'MOMO']

# Đếm tự động số lần xuất hiện của từng phần tử trong danh sách gateways
counts = Counter(gateways)

# Ép kiểu đối tượng Counter sang từ điển (dict) thông thường để in ra gọn hơn
print(dict(counts))
# Kết quả: {'MOMO': 3, 'VNPAY': 2, 'ZALOPAY': 1}

# Lấy ra danh sách gồm 1 phần tử có số lần xuất hiện nhiều nhất dạng [(tên, số_lần)]
print(counts.most_common(1))
# Kết quả: [('MOMO', 3)]

# ==============================================================================
# BÀI 3 (Đề bài: Slide 10 | Chữa bài: Slide 11)
# Yêu cầu: Đọc 3 chuỗi JSON mô tả giao dịch, tính tổng số tiền của cả 3 giao dịch
#          và mở rộng tính riêng tổng tiền của cổng 'MOMO'.
# ==============================================================================

# Nạp toàn bộ thư viện json để xử lý chuỗi định dạng JSON
import json

raw_lines = [
    '{"order_id": "O1", "gateway": "MOMO", "amount": 200000}',
    '{"order_id": "O2", "gateway": "VNPAY", "amount": 350000}',
    '{"order_id": "O3", "gateway": "MOMO", "amount": 150000}',
]

# Khởi tạo 2 biến tích lũy bằng 0 để cộng dồn tổng tiền và tổng tiền riêng của MOMO
total = 0
momo_total = 0

for line in raw_lines:
    # Chuyển chuỗi JSON (str) thành từ điển (dict) để có thể truy xuất giá trị theo tên khóa
    item = json.loads(line)
    # Lấy giá trị số tiền ở khóa 'amount' và cộng dồn vào biến total (tương đương total = total + item['amount'])
    total += item['amount']
    # Kiểm tra nếu giá trị ở khóa 'gateway' bằng đúng chuỗi 'MOMO'
    if item['gateway'] == 'MOMO':
        momo_total += item['amount']

# In nhiều giá trị trên cùng một dòng, cách nhau bởi dấu phẩy
print('Tổng tiền:', total, '| MOMO:', momo_total)
# Kết quả: Tổng tiền: 700000 | MOMO: 350000

# ==============================================================================
# BÀI 4 (Đề bài: Slide 13 | Chữa bài: Slide 14)
# Yêu cầu: Quy đổi 3 chuỗi thời gian ISO-8601 (trộn lẫn múi giờ +07:00 và Z)
#          về múi giờ Việt Nam (+07:00) và in ra ngày dạng 'YYYY-MM-DD'.
# ==============================================================================

# Nạp 3 lớp xử lý ngày giờ (datetime), múi giờ (timezone) và khoảng thời gian (timedelta)
from datetime import datetime, timezone, timedelta

# Định nghĩa đối tượng múi giờ Việt Nam (nhanh hơn giờ quốc tế UTC đúng 7 tiếng)
VN_TZ = timezone(timedelta(hours=7))

times = [
    '2026-02-23T10:15:00+07:00',
    '2026-02-23T22:30:00Z',
    '2026-02-24T01:00:00+07:00',
]

for s in times:
    # Thay thế ký tự 'Z' (giờ UTC) bằng '+00:00' để tương thích với mọi phiên bản Python
    clean_s = s.replace('Z', '+00:00')
    # Đọc chuỗi ISO thành đối tượng ngày giờ (fromisoformat), sau đó quy đổi sang múi giờ Việt Nam (astimezone)
    dt_vn = datetime.fromisoformat(clean_s).astimezone(VN_TZ)
    # Định dạng đối tượng ngày giờ thành chuỗi 'Năm-Tháng-Ngày' (%m chữ thường là tháng, %M chữ hoa là phút)
    print(dt_vn.strftime('%Y-%m-%d'))
# Kết quả:
# 2026-02-23
# 2026-02-24
# 2026-02-24


# ==============================================================================
# BÀI 5 (Đề bài: Slide 15 | Chữa bài: Slide 16)
# Yêu cầu: Đọc 4 chuỗi giao dịch JSON, đếm số lượt của từng cổng thanh toán
#          và tính tổng amount theo từng ngày Việt Nam (+07:00).
# ==============================================================================

import json
from collections import Counter
from datetime import datetime, timezone, timedelta

VN_TZ = timezone(timedelta(hours=7))
events = [
    '{"gateway":"MOMO","amount":200000,"paid_at":"2026-02-23T10:00:00+07:00"}',
    '{"gateway":"VNPAY","amount":300000,"paid_at":"2026-02-23T22:00:00Z"}',
    '{"gateway":"MOMO","amount":100000,"paid_at":"2026-02-24T08:00:00+07:00"}',
    '{"gateway":"MOMO","amount":400000,"paid_at":"2026-02-24T09:00:00+07:00"}',
]

# Khởi tạo một bộ đếm Counter rỗng
gw_counts = Counter()
# Khởi tạo một từ điển rỗng để lưu tổng doanh thu theo từng ngày
rev_by_day = {}

for line in events:
    ev = json.loads(line)
    # Tăng số đếm của cổng thanh toán tương ứng lên 1 (Counter tự mặc định là 0 nếu khóa chưa tồn tại)
    gw_counts[ev['gateway']] += 1
    raw_t = ev['paid_at'].replace('Z', '+00:00')
    day = datetime.fromisoformat(raw_t).astimezone(VN_TZ).strftime('%Y-%m-%d')
    # Lấy tổng tiền hiện tại của ngày 'day' (nếu chưa có thì trả về 0 nhờ .get()), cộng thêm amount rồi gán lại
    rev_by_day[day] = rev_by_day.get(day, 0) + ev['amount']

print(dict(gw_counts))
print(rev_by_day)
# Kết quả:
# {'MOMO': 3, 'VNPAY': 1}
# {'2026-02-23': 200000, '2026-02-24': 800000}

# ==============================================================================
# BÀI 6 (Đề bài: Slide 20 | Chữa bài: Slide 21)
# Yêu cầu: Đếm số dòng bị trùng mã order_id, số đơn hàng duy nhất trong bảng
#          orders (50.000 dòng) và đo thời gian chạy (giây) để so sánh 2 cách.
# ==============================================================================

# Nạp thư viện time để đo thời gian thực thi
import time
# Nạp thư viện pandas và đặt tên viết tắt là pd
import pandas as pd

# Đọc tệp CSV từ đường dẫn vào biến DataFrame (bảng dữ liệu) của pandas
orders = pd.read_csv('/content/orders_raw.csv')
# Đếm tổng số dòng của bảng bằng hàm len()
print('Tổng dòng:', len(orders))  # 50000

# --- CÁCH 1: for + list — Độ phức tạp O(N²) ---
# Ghi nhận mốc thời gian bắt đầu có độ chính xác cao
t0 = time.perf_counter()
# Gán đồng thời: seen là list rỗng lưu mã đã gặp, dup là biến đếm số dòng trùng
seen, dup = [], 0
# Duyệt từng mã đơn hàng trong cột 'order_id' của bảng orders
for oid in orders['order_id']:
    # Kiểm tra xem mã oid đã nằm trong danh sách seen chưa (phải dò tuần tự từ đầu đến cuối list)
    if oid in seen:
        dup += 1
    else:
        seen.append(oid)
# Dùng f-string định dạng thời gian chạy (hiện tại trừ t0) làm tròn 4 chữ số thập phân (.4f)
print(dup, f'{time.perf_counter() - t0:.4f}s')
# Kết quả: 1200  ~14.08s

# --- CÁCH 2: pandas .duplicated() — Độ phức tạp O(N) ---
t0 = time.perf_counter()
# .duplicated() đánh dấu True cho các dòng bị trùng (dùng bảng băm viết bằng C), .sum() đếm tổng số giá trị True
dup = orders['order_id'].duplicated().sum()
dt = time.perf_counter() - t0
# .nunique() đếm số lượng giá trị duy nhất (không trùng lặp) trong cột
uniq = orders['order_id'].nunique()
print(dup, uniq, f'{dt:.4f}s')
# Kết quả: 1200 48800  ~0.0040s (nhanh hơn ~3.531 lần)

# ==============================================================================
# BÀI 7 (Đề bài: Slide 23 | Chữa bài: Slide 24)
# Yêu cầu: Ghép mỗi đơn hàng trong orders (50.000 dòng) với category trong products (2.000 dòng)
#          theo product_id, chuẩn hóa tên danh mục, tìm top 3 và đo thời gian chạy.
# ==============================================================================

import time
import pandas as pd

orders = pd.read_csv('/content/orders_raw.csv')
products = pd.read_csv('/content/products.csv')
print(len(orders), len(products))  # 50000 2000

# --- CÁCH 1: for + lọc .loc — Độ phức tạp O(N × M) ---
t0 = time.perf_counter()
counts = {}
for pid in orders['product_id']:
    # Tạo mặt nạ điều kiện (Series True/False) tìm dòng có product_id khớp với pid
    m = products['product_id'] == pid
    # Lọc cột 'category' tại dòng khớp bằng .loc, sau đó lấy giá trị đầu tiên bằng .iloc[0]
    cat = products.loc[m, 'category'].iloc[0]
    cat = cat.strip().title()
    counts[cat] = counts.get(cat, 0) + 1
print(f'{time.perf_counter() - t0:.4f}s')
# Kết quả: ~12.96s

# --- CÁCH 2: pandas .merge() — Độ phức tạp O(N + M) ---
t0 = time.perf_counter()
# Chọn riêng 2 cột cần thiết từ bảng products và tạo bản sao độc lập (.copy()) để tránh làm thay đổi bảng gốc
prod = products[['product_id', 'category']].copy()
# Chuẩn hóa chuỗi cho toàn bộ cột 'category' cùng lúc (dùng .str để gọi hàm chuỗi trên cột pandas)
prod['category'] = prod['category'].str.strip().str.title()
# Nối bảng orders (chỉ lấy cột product_id) với bảng prod theo khóa 'product_id' kiểu nối trái (how='left')
merged = orders[['product_id']].merge(
    prod, on='product_id', how='left'
)
# Đếm tần suất xuất hiện của từng danh mục (tự sắp xếp giảm dần) bằng .value_counts() và lấy 3 dòng đầu (.head(3))
top3 = merged['category'].value_counts().head(3)
print(f'{time.perf_counter() - t0:.4f}s')
# Kết quả: ~0.012s (nhanh hơn ~1.073 lần)

# ==============================================================================
# BÀI 8 (Đề bài: Slide 26 | Chữa bài: Slide 27)
# Yêu cầu: Đếm tổng số dòng có status == 'PAID' trong orders_raw.csv và đo dung lượng
#          RAM tối đa mà bảng pandas chiếm trong quá trình đọc.
# ==============================================================================

import pandas as pd
path = '/content/orders_raw.csv'

# --- CÁCH 1: Đọc đủ 10 cột — O(N) RAM ---
df = pd.read_csv(path)
# So sánh cả cột 'status' với 'PAID' (ra chuỗi True/False) rồi tính tổng số giá trị True
paid = (df['status'] == 'PAID').sum()
# Đo dung lượng RAM thật sự của từng cột (deep=True bắt buộc để đo cả nội dung chuỗi chữ) rồi cộng tổng (đơn vị byte)
ram = df.memory_usage(deep=True).sum()
print('PAID:', paid)
# Quy đổi từ byte sang MB (1 MB = 1024 * 1024 byte) và in 2 chữ số thập phân
print(f'RAM: {ram / (1024*1024):.2f} MB')
# Kết quả: PAID: 31051 | RAM: 22.62 MB

# --- CÁCH 2: usecols + chunksize — O(K) RAM ---
paid, max_ram = 0, 0
# Tạo bộ đọc tệp: chỉ nạp duy nhất cột 'status' (usecols) và đọc từng lô 5.000 dòng (chunksize)
reader = pd.read_csv(
    path, usecols=['status'], chunksize=5000
)
# Duyệt lần lượt qua từng lô (chunk) DataFrame được đọc ra từ reader
for chunk in reader:
    paid += (chunk['status'] == 'PAID').sum()
    ram = chunk.memory_usage(deep=True).sum()
    # Cập nhật mức RAM đỉnh lớn nhất giữa các lô bằng hàm max()
    max_ram = max(max_ram, ram)
# Quy đổi từ byte sang KB (chia 1024) và in 1 chữ số thập phân
print(paid, f'{max_ram / 1024:.1f} KB')
# Kết quả: 31051  266.7 KB (giảm ~87 lần RAM)

# ==============================================================================
# BÀI 9 (Đề bài: Slide 30 | Lọc lỗi: Slide 29 | Chữa bài: Slide 31)
# Yêu cầu: Đọc tệp payment_events.jsonl (có dòng JSON hỏng). Bỏ qua và đếm dòng lỗi;
#          với dòng hợp lệ, thống kê số lượt từng gateway, tổng paid_amount theo ngày
#          Việt Nam (+07:00) và đo RAM. Mở rộng: tìm ngày cao nhất.
# ==============================================================================

import json
import pandas as pd
path = '/content/payment_events.jsonl'

# --- PHẦN LỌC LỖI TỪ SLIDE 29 (Chuẩn bị dữ liệu cho Cách 1) ---
rows, bad = [], 0
# Mở tệp bằng khối with (tự động đóng tệp khi xong) với bảng mã utf-8
with open(path, encoding='utf-8') as f:
    # Duyệt từng dòng văn bản trực tiếp từ tệp
    for line in f:
        # Thử thực thi đoạn code có khả năng phát sinh lỗi
        try:
            rows.append(json.loads(line))
        # Bắt riêng lỗi sai cú pháp JSON để chương trình không bị dừng đột ngột
        except json.JSONDecodeError:
            bad += 1

# --- CÁCH 1: Cả bảng 7 cột (sau lọc Slide 29) ---
# Tạo bảng DataFrame từ danh sách các từ điển (rows)
df = pd.DataFrame(rows)
ram = df.memory_usage(deep=True).sum()
# Chuyển cột chuỗi ngày giờ chuẩn ISO8601 sang kiểu datetime của pandas và đưa về mốc UTC
dt = pd.to_datetime(
    df['paid_at'], format='ISO8601', utc=True
)
# Truy cập thuộc tính ngày giờ (.dt), đổi sang múi giờ Việt Nam (tz_convert) rồi định dạng thành chuỗi ngày
df['day'] = dt.dt.tz_convert('Asia/Ho_Chi_Minh') \
              .dt.strftime('%Y-%m-%d')
gw = df['gateway'].value_counts()
# Nhóm dữ liệu theo cột 'day' (.groupby) và tính tổng cột 'paid_amount' cho từng nhóm
rev = df.groupby('day')['paid_amount'].sum()
# RAM: 11.22 MB | 90 ngày

# --- CÁCH 2: Lô 5.000 dòng, chỉ giữ 3 cột ---
# Khai báo bộ (tuple) chứa tên 3 cột cần giữ lại (tuple không thể chỉnh sửa, nhẹ hơn list)
KEEP = ('gateway', 'paid_at', 'paid_amount')

# Định nghĩa hàm xử lý cho từng lô dữ liệu (batch) để cộng dồn kết quả vào gw và rev
def xu_ly_lo(batch, gw, rev):
    d = pd.DataFrame(batch)
    dt = pd.to_datetime(
        d['paid_at'], format='ISO8601', utc=True
    )
    d['day'] = dt.dt.tz_convert('Asia/Ho_Chi_Minh') \
                 .dt.strftime('%Y-%m-%d')
    # Cộng dồn Series đếm cổng của lô hiện tại vào tổng gw; fill_value=0 để khóa mới xuất hiện không bị thành NaN
    gw = gw.add(d['gateway'].value_counts(), fill_value=0)
    s = d.groupby('day')['paid_amount'].sum()
    # Trả về cặp kết quả (gw, rev) đã được cộng dồn sau khi xử lý xong lô
    return gw, rev.add(s, fill_value=0)

# Ghi chú từ slide: Gọi hàm xu_ly_lo mỗi khi len(batch) == 5000 (và gọi nốt cho phần dư ở cuối tệp)
# RAM/lô: 671.8 KB (giảm ~17 lần so với Cách 1)