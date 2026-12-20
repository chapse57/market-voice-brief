"""원고에 들어갈 숫자를 계산한다. 모델이 아니라 이 코드가 숫자의 출처다."""
import sqlite3
from dataclasses import asdict, dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

STALE_DAYS = 14  # 기준일이 이보다 오래되면 방송에 쓰지 않는다


@dataclass
class Fact:
    key: str
    name: str
    date: str
    value: str
    change: str  # 부호 없는 크기
    direction: str  # 상승 / 하락 / 보합
    unit: str
    change_unit: str

    def as_dict(self) -> dict:
        return asdict(self)


def q(x: Decimal, places: int) -> Decimal:
    return x.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)


SERIES = [  # key, 이름, 단위, 소수 자리, 변동 표시
    ("USDKRW", "달러-원 환율", "원", 2, "abs"),
    ("JPYKRW", "100엔당 원화 환율", "원", 2, "abs"),
    ("USDJPY", "달러-엔 환율", "엔", 2, "abs"),
    ("BRENT", "브렌트유", "달러", 2, "pct"),
    ("WTI", "서부텍사스산 원유", "달러", 2, "pct"),
    ("HENRYHUB", "헨리허브 천연가스", "달러", 2, "pct"),
]


def history(con: sqlite3.Connection, key: str, asof: str, n: int) -> list[tuple[str, Decimal]]:
    if key == "JPYKRW":  # 원-엔은 직접 거래가 없어 두 환율로 계산한다
        sql = (
            "select k.date, k.value, j.value from prices k join prices j on j.date=k.date and j.series='USDJPY'"
            " where k.series='USDKRW' and k.date<=? order by k.date desc limit ?"
        )
        rows = [(d, Decimal(k) / Decimal(j) * 100) for d, k, j in con.execute(sql, (asof, n))]
    else:
        sql = "select date, value from prices where series=? and date<=? order by date desc limit ?"
        rows = [(d, Decimal(v)) for d, v in con.execute(sql, (key, asof, n))]
    return rows[::-1]


def compute(con: sqlite3.Connection, asof: str) -> list[Fact]:
    facts = []
    for key, name, unit, places, mode in SERIES:
        rows = history(con, key, asof, 2)
        if len(rows) < 2:
            continue
        (_, prev), (day, cur) = rows
        if (date.fromisoformat(asof) - date.fromisoformat(day)).days > STALE_DAYS:
            continue
        prev, cur = q(prev, places), q(cur, places)
        diff = cur - prev if mode == "abs" else q((cur - prev) / prev * 100, 2)
        direction = "상승" if diff > 0 else "하락" if diff < 0 else "보합"
        facts.append(
            Fact(key, name, day, f"{cur:,}", f"{abs(diff):,}", direction, unit, unit if mode == "abs" else "%")
        )
    return facts
