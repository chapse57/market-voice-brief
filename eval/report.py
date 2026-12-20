"""lines.jsonl을 읽어 조건별 정확도를 센다."""
import json
import re
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brief.reading import numbers_in  # noqa: E402
from brief.script import DATE  # noqa: E402

rows = [json.loads(x) for x in (Path(__file__).parent / "lines.jsonl").open()]


def second_ok(r: dict) -> bool:
    """둘째 받아쓰기에 현재 값과 변동 폭의 숫자열이 그대로 있는가. 소수점과 끝자리 0은 빼고 견준다."""
    heard = re.sub(r"\D", "", re.sub(r"거래\s*1", "", r["second"]))
    want = [n for n in numbers_in(DATE.sub("", r["text"])) if n != 100]
    return all(re.sub(r"\D", "", f"{n.normalize():f}") in heard for n in want)


by = defaultdict(list)
for r in rows:
    by[r["id"][3]].append(r)
for mode, rs in by.items():
    ok, both, only1, only2 = sum(not r["problems"] for r in rs), 0, 0, 0
    for r in rs:
        a, b = bool(r["problems"]), not second_ok(r)
        both += a and b
        only1 += a and not b
        only2 += b and not a
    way = sum(any(p.startswith("방향") for p in r["problems"]) for r in rs)
    print(f"{mode}: {ok}/{len(rs)} 정확 ({ok/len(rs):.1%}) | 틀림: 두 모델 모두 {both}, Whisper만 {only1}, SenseVoice만 {only2} | 방향 틀림 {way}")
    for sid in sorted({r["id"][2] for r in rs}):
        x = [r for r in rs if r["id"][2] == sid]
        print(f"   목소리 {sid}: {sum(not r['problems'] for r in x)}/{len(x)}")
if "-v" in sys.argv:
    for r in rows:
        if r["id"][3] == "hangul" and (r["problems"] or not second_ok(r)):
            print(r["id"], r["text"], "\n   W", r["heard"], "\n   S", r["second"], "\n  ", r["problems"])
