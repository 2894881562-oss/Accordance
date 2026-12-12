"""全区间日历慢检。在 Accordance 下运行 python -m tests.verify_ziwei_calendar。"""

import datetime as dt
import hashlib

from core.ziwei import _lunar


def verify():
    # 基准由 lunar-javascript 1.7.7 逐日独立生成。负月份表示闰月。
    expected = "acf4166d04ee1458d287e4e232dc7208efc3d67bf383866dafa6887aa2328e4f"
    digest = hashlib.sha256()
    start, end = dt.date(1900, 12, 31), dt.date(2100, 12, 31)
    count = (end - start).days + 1
    for i in range(count):
        date = start + dt.timedelta(days=i)
        year, month, day = _lunar(date)
        digest.update(f"{date}\t{year}\t{month}\t{day}\n".encode())
    if digest.hexdigest() != expected:
        raise SystemExit(f"日期对照失败，实际指纹 {digest.hexdigest()}")
    print(f"已核对 {start} 至 {end} 共 {count:,} 日，公农历转换指纹一致。")


if __name__ == "__main__":
    verify()
