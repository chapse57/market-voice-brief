"""원고를 만들고, 원고의 숫자와 방향이 계산한 값과 같은지 검사한다."""
import re
from decimal import Decimal

from .facts import Fact
from .reading import numbers_in

UP = re.compile(r"올랐|상승|오른|높아")
DOWN = re.compile(r"내렸|하락|내린|낮아|떨어")
DATE = re.compile(r"(\d+)월\s*(\d+)일")
FLAT = re.compile(r"같았|보합|변동이 없")


def has_batchim(word: str) -> bool:
    return (ord(word[-1]) - 0xAC00) % 28 > 0


def date_text(iso: str) -> str:
    _, m, d = iso.split("-")
    return f"{int(m)}월 {int(d)}일"


def sentence(f: Fact) -> str:
    topic = f.name + ("은" if has_batchim(f.name) else "는")
    if f.name == "브렌트유" or f.key == "WTI":
        topic += " 배럴당"
    particle = "으로" if has_batchim(f.unit) else "로"
    head = f"{topic} {f.value}{f.unit}{particle},"
    if f.direction == "보합":
        return f"{head} 전 거래일과 같았습니다."
    verb = "올랐습니다" if f.direction == "상승" else "내렸습니다"
    return f"{head} 전 거래일보다 {f.change}{f.change_unit} {verb}."


def draft(facts: list[Fact]) -> list[dict]:
    """기준일이 바뀌는 자리마다 날짜를 말한다. 시세마다 발표 날짜가 다르기 때문이다."""
    lines, day = [], None
    for f in facts:
        text = sentence(f)
        if f.date != day:
            text, day = f"{date_text(f.date)} 기준 {text}", f.date
        lines.append({"key": f.key, "text": text})
    return lines


def direction_of(text: str) -> str | None:
    found = [n for n, p in (("상승", UP), ("하락", DOWN), ("보합", FLAT)) if p.search(text)]
    return found[0] if len(found) == 1 else None


def before(f: Fact, text: str) -> bool:
    """'5.43원 내린 1,325.28원'처럼 변동 폭이 앞에 와도 되는 문장인가."""
    verb = "내린|하락한|낮아진|떨어진" if f.direction == "하락" else "오른|상승한|높아진"
    return re.search(rf"{re.escape(f.change)}\s*{f.change_unit}\s*(?:{verb})\s*(?:배럴당\s*)?{re.escape(f.value)}", text) is not None


def check(lines: list[dict], facts: list[Fact]) -> list[str]:
    """모델이 쓴 원고도 같은 검사를 거친다. 문제가 없으면 빈 목록."""
    by_key, problems = {f.key: f for f in facts}, []
    for i, line in enumerate(lines, 1):
        f, text = by_key.get(line.get("key")), line.get("text", "")
        if f is None:
            problems.append(f"{i}번째 줄: '{line.get('key')}' 값은 계산한 적이 없음")
            continue
        dates = DATE.findall(text)
        if any(x != f.date[5:].split("-") for x in ([m.zfill(2), d.zfill(2)] for m, d in dates)):
            problems.append(f"{i}번째 줄: 기준일은 {date_text(f.date)}이어야 함")
        value, change = Decimal(f.value.replace(",", "")), Decimal(f.change.replace(",", ""))
        allowed = {value, change} | ({Decimal(100)} if f.key == "JPYKRW" else set())
        said = numbers_in(DATE.sub("", text))
        extra = [str(n) for n in said if n not in allowed]
        if extra:
            problems.append(f"{i}번째 줄: 계산에 없는 숫자 {', '.join(extra)}")
        if value not in said:
            problems.append(f"{i}번째 줄: 현재 값 {f.value} 빠짐")
        elif change in said and value != change and said.index(value) > said.index(change) and not before(f, text):
            problems.append(f"{i}번째 줄: 현재 값과 변동 폭의 순서가 바뀜")
        if direction_of(text) != f.direction:
            problems.append(f"{i}번째 줄: 방향이 '{f.direction}'이어야 함")
    return problems
