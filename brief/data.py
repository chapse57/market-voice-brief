"""공개 시세를 받아 SQLite에 넣는다. 같은 날짜를 다시 받아도 행이 늘지 않는다."""
import csv
import io
import sqlite3
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "prices.db"
RAW = "https://raw.githubusercontent.com/datasets"
FX = f"{RAW}/exchange-rates/main/data/daily.csv"  # 미국 연준 H.10, 1달러당 현지 통화
FX_NAMES = {"South Korea": "USDKRW", "Japan": "USDJPY", "China": "USDCNY"}
EIA = {  # 미국 에너지정보청, 달러
    "BRENT": f"{RAW}/oil-prices/main/data/brent-daily.csv",
    "WTI": f"{RAW}/oil-prices/main/data/wti-daily.csv",
    "HENRYHUB": f"{RAW}/natural-gas/main/data/daily.csv",
}
SINCE = "2025-01-01"


def fetch(url: str) -> list[list[str]]:
    with urllib.request.urlopen(url, timeout=60) as r:
        return list(csv.reader(io.StringIO(r.read().decode("utf-8"))))[1:]


def connect(path: Path = DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute(
        "create table if not exists prices ("
        " series text not null, date text not null, value text not null,"
        " primary key (series, date))"
    )
    return con


def save(con: sqlite3.Connection, rows: list[tuple[str, str, str]]) -> int:
    """빈 값은 휴장일이라 넣지 않는다. 0 이하 값은 잘못된 자료로 보고 멈춘다."""
    rows = [r for r in rows if r[1] >= SINCE and r[2].strip()]
    bad = [r for r in rows if float(r[2]) <= 0]
    if bad:
        raise ValueError(f"0 이하 시세 {len(bad)}건: {bad[:3]}")
    con.executemany(
        "insert into prices values (?,?,?) on conflict(series,date) do update set value=excluded.value", rows
    )
    con.commit()
    return len(rows)


def update(con: sqlite3.Connection) -> dict[str, str]:
    rows = [(FX_NAMES[c], d, v) for d, c, v in fetch(FX) if c in FX_NAMES]
    for name, url in EIA.items():
        rows += [(name, r[0], r[1]) for r in fetch(url) if len(r) > 1]
    save(con, rows)
    return dict(con.execute("select series, max(date) from prices group by series"))
