"""숫자를 한글로 읽는 법과, 받아쓴 글에서 숫자를 다시 꺼내는 법."""
import re
from decimal import Decimal

DIGIT = "영일이삼사오육칠팔구"
SMALL = ["", "십", "백", "천"]
BIG = ["", "만", "억", "조"]


def read_int(n: int) -> str:
    if n == 0:
        return "영"
    parts, group = [], 0
    while n:
        n, four = divmod(n, 10000)
        if four:
            text = ""
            for pos in range(3, -1, -1):
                d = four // 10**pos % 10
                if d:
                    text += ("" if d == 1 and pos else DIGIT[d]) + SMALL[pos]
            if group == 1 and four == 1:
                text = ""  # 10000은 '일만'이 아니라 '만'
            parts.append(text + BIG[group])
        group += 1
    return " ".join(reversed(parts))


def read_number(value: str) -> str:
    """'1,325.28' -> '천삼백이십오 점 이팔'"""
    whole, _, frac = value.replace(",", "").partition(".")
    frac = frac.rstrip("0")  # 2.70은 '이 점 칠'로 읽는다
    out = read_int(int(whole))
    return f"{out} 점 {''.join(DIGIT[int(c)] for c in frac)}" if frac else out


def read_month(m: int) -> str:
    return {6: "유", 10: "시"}.get(m, read_int(m)) + "월"


NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def to_speech(text: str) -> str:
    """화면용 문장을 음성용 문장으로 바꾼다. 숫자는 전부 한글로 푼다."""
    text = re.sub(r"(\d+)월", lambda m: read_month(int(m[1])), text)
    text = re.sub(r"(\d+)일", lambda m: read_int(int(m[1])) + "일", text)
    text = text.replace("%", " 퍼센트").replace("-", " ")
    text = NUM.sub(lambda m: read_number(m[0]) + " ", text)
    return re.sub(r"\s+", " ", re.sub(r" (?=[,.](?:\s|$))", "", text)).strip()


HANGUL_NUM = re.compile(r"[영공일이삼사오육칠팔구십백천만]+(?:\s*점\s*[영공일이삼사오육칠팔구]+)")


def parse_hangul(text: str) -> str:
    whole, _, frac = re.sub(r"\s", "", text).partition("점")
    d = {c: i for i, c in enumerate(DIGIT)} | {"공": 0}
    total = four = cur = 0
    for c in whole:
        if c in d:
            cur = d[c]
        elif c == "만":
            total, four, cur = total + (four + cur or 1) * 10000, 0, 0
        else:
            four, cur = four + (cur or 1) * {"십": 10, "백": 100, "천": 1000}[c], 0
    return f"{total + four + cur}." + "".join(str(d[c]) for c in frac)


def numbers_in(text: str) -> list[Decimal]:
    """글에 나온 숫자를 순서대로. 받아쓰기가 한글로 남긴 소수도 숫자로 본다."""
    text = re.sub(r"백\s*엔당", "100엔당", text)
    text = HANGUL_NUM.sub(lambda m: parse_hangul(m[0]), text)
    return [Decimal(m.replace(",", "")) for m in NUM.findall(text)]
