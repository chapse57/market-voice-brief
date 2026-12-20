"""시세 -> 사실 -> 원고 -> 음성 -> 검사 -> 영상. 검사를 통과하지 못한 줄은 결과물에 넣지 않는다."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import soundfile as sf

from . import data, facts, script, video, voice

GAP = 0.45  # 줄 사이 쉬는 시간(초)


def make(asof: str, out: Path, voice_id: int = 0, lines: list[dict] | None = None, line_fn=voice.make_line, con=None) -> dict:
    con = con or data.connect()
    found = facts.compute(con, asof)
    if not found:
        raise ValueError(f"{asof} 기준으로 쓸 수 있는 시세가 없습니다.")
    lines = lines or script.draft(found)
    problems = script.check(lines, found)
    if problems:
        return {"asof": asof, "ok": False, "stage": "원고 검사", "problems": problems}

    out.mkdir(parents=True, exist_ok=True)
    video.use_font()
    by_key = {f.key: f for f in found}
    made, clips, cards = [], [], []
    for i, line in enumerate(lines):
        r = line_fn(line["text"], voice_id)
        made.append({"key": line["key"], "text": r["text"], "ok": r["ok"], "tries": r["tries"]})
        if not r["ok"]:
            continue
        gap = np.zeros(int(GAP * r["rate"]), dtype=np.float32)
        clips += [r["audio"], gap]
        png = out / f"card_{i}.png"
        video.card(by_key[line["key"]], line["text"], con, png)
        cards.append((png, (len(r["audio"]) + len(gap)) / r["rate"]))
        rate = r["rate"]

    dropped = [m["key"] for m in made if not m["ok"]]
    report = {"asof": asof, "ok": not dropped, "voice": voice_id, "dropped": dropped, "lines": made}
    if clips:
        sf.write(out / "brief.wav", np.concatenate(clips), rate, subtype="PCM_16")
        video.join(cards, out / "brief.wav", out / "brief.mp4")
        report |= {"audio": str(out / "brief.wav"), "video": str(out / "brief.mp4"), "seconds": round(sum(s for _, s in cards), 1)}
        for png, _ in cards:
            png.unlink()
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> int:
    p = argparse.ArgumentParser(description="경제 시세 음성·영상 브리핑 만들기")
    p.add_argument("--asof", default=date.today().isoformat())
    p.add_argument("--voice", type=int, default=0, choices=range(10))
    p.add_argument("--out", type=Path)
    p.add_argument("--no-update", action="store_true", help="시세를 새로 받지 않는다")
    a = p.parse_args()
    if not a.no_update:
        data.update(data.connect())
    r = make(a.asof, a.out or data.ROOT / "out" / a.asof, a.voice)
    print(json.dumps({k: v for k, v in r.items() if k != "lines"}, ensure_ascii=False, indent=2))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
