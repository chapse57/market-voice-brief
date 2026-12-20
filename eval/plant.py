"""검사기를 시험한다. 원고와 다르게 읽은 음성을 일부러 만들어 넣고, 검사가 잡는지 센다.

숫자 한 자리를 바꾼 음성 30개, 방향을 뒤집은 음성 10개. 바꾼 자리는 고정된 난수 씨앗으로 고른다.
"""
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brief import data, facts, script, voice  # noqa: E402
from brief.reading import to_speech  # noqa: E402

rnd = random.Random(20261220)
con = data.connect()
lines = []
for asof in ("2026-12-18", "2026-12-04", "2026-11-20", "2026-11-06", "2026-10-23", "2026-10-09", "2026-10-02"):
    lines += [x["text"] for x in script.draft(facts.compute(con, asof))]
rnd.shuffle(lines)


def one_digit(text: str) -> str:
    """현재 값이나 변동 폭에서 한 자리를 다른 숫자로 바꾼다. 날짜와 '100엔당'은 건드리지 않는다."""
    spots = [i for m in re.finditer(r"\d[\d,]*\.\d+", text) for i in range(*m.span()) if text[i].isdigit()]
    i = rnd.choice(spots)
    return text[:i] + rnd.choice([c for c in "123456789" if c != text[i]]) + text[i + 1 :]


def flip(text: str) -> str:
    return text.replace("내렸", "올랐") if "내렸" in text else text.replace("올랐", "내렸")


out, caught = [], {"숫자": 0, "방향": 0}
for i, text in enumerate(lines[:40]):
    kind = "숫자" if i < 30 else "방향"
    wrong = one_digit(text) if kind == "숫자" else flip(text)
    audio, rate = voice.speak(to_speech(wrong), i % 2 * 6, 1.05, 8)
    heard = voice.listen(audio, rate)
    problems = voice.compare(text, heard)
    caught[kind] += bool(problems)
    out.append({"kind": kind, "script": text, "spoken": wrong, "heard": heard, "problems": problems})
Path(__file__).with_name("plant.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"숫자 한 자리 바꿈: {caught['숫자']}/30 잡음, 방향 뒤집음: {caught['방향']}/10 잡음")
for r in out:
    if not r["problems"]:
        print("놓침", r)
