"""
Timeline
从经历的时间文本里识别时间点，并按时间倒序排序（只用正则）
"""

import re
from typing import Callable, List, Optional, Tuple, TypeVar

T = TypeVar("T")
Point = Tuple[int, int]

LATEST: Point = (9999, 13)

# YYYY.M(M)、YYYY/M(M)、YYYY年M(M)月、单独的 YYYY。不识别 YYYY-MM，避免与区间分隔符混淆。
_TIME_POINT = re.compile(r"(?<!\d)(\d{4})(?!\d)(?:\s*[./]\s*(\d{1,2})(?!\d)|\s*年\s*(\d{1,2})\s*月)?")
# 单独的“今”要紧跟在区间分隔符后面（如 2021.07-今），避免把“今日头条”这类名称当成至今
_UNTIL_NOW = re.compile(r"至今|现在|目前|[-~～—–]\s*今")


def parse_period(text: Optional[str]) -> Optional[Tuple[Point, Point]]:
    """返回 (开始, 结束)；只有年份的时间点记为该年 0 月；识别不出时间时返回 None。"""
    points: List[Point] = []
    for match in _TIME_POINT.finditer(text or ""):
        year = int(match.group(1))
        month_text = match.group(2) or match.group(3)
        month = int(month_text) if month_text else 0
        if not 0 <= month <= 12:
            month = 0
        points.append((year, month))
    if not points:
        return None
    start = points[0]
    end = LATEST if _UNTIL_NOW.search(text) else points[-1]
    return start, end


def sort_by_time(items: List[T], get_time: Callable[[T], Optional[str]]) -> List[T]:
    """按结束时间、开始时间倒序；识别不出时间的排在最后；相同的保持原顺序。"""
    def key(pair):
        index, item = pair
        period = parse_period(get_time(item))
        if period is None:
            return (1, 0, 0, 0, 0, index)
        (start_y, start_m), (end_y, end_m) = period
        return (0, -end_y, -end_m, -start_y, -start_m, index)

    return [item for _, item in sorted(enumerate(items), key=key)]
