"""숫자를 그대로 읽힐 때와 한글로 풀어 읽힐 때, 음성이 숫자를 얼마나 틀리는지 비교한다.

같은 문장, 같은 목소리, 같은 설정으로 한 번씩만 만든다(재시도 없음).
받아쓰기 모델의 실수와 음성의 실수를 가르려고 다른 받아쓰기 모델(SenseVoice)로 한 번 더 듣는다.
중간에 멈춰도 eval/lines.jsonl에 남은 줄부터 이어서 돈다.
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import sherpa_onnx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brief import data, facts, script, voice  # noqa: E402
from brief.reading import numbers_in, to_speech  # noqa: E402

OUT = Path(__file__).parent / "lines.jsonl"
VOICES = (0, 6)
LAST, WEEKS = date(2026, 12, 18), 10
SV = voice.MODELS / "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"


def digits(text: str) -> str:
    """SenseVoice는 소수점을 빼고 적어서 숫자만 이어 붙여 견준다. 끝자리 0은 읽지 않으므로 뺀다."""
    return "".join(re.sub(r"\D", "", f"{n.normalize():f}") for n in numbers_in(text))


def main() -> None:
    second = sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(SV / "model.int8.onnx"), tokens=str(SV / "tokens.txt"), language="ko", use_itn=False, num_threads=voice.THREADS
    )
    done = {tuple(json.loads(x)["id"]) for x in OUT.open()} if OUT.exists() else set()
    con = data.connect()
    with OUT.open("a") as f:
        for w in range(WEEKS):
            asof = (LAST - timedelta(weeks=w)).isoformat()
            for line in script.draft(facts.compute(con, asof)):
                for sid in VOICES:
                    for mode in ("digits", "hangul"):
                        key = (asof, line["key"], sid, mode)
                        if key in done:
                            continue
                        said = line["text"] if mode == "digits" else to_speech(line["text"])
                        audio, rate = voice.speak(said, sid, 1.05, 8)
                        heard = voice.listen(audio, rate)
                        s = second.create_stream()
                        s.accept_waveform(rate, audio)
                        second.decode_stream(s)
                        row = {
                            "id": key, "text": line["text"], "heard": heard, "problems": voice.compare(line["text"], heard),
                            "second": s.result.text.strip(), "second_ok": digits(line["text"]) == re.sub(r"\D", "", s.result.text),
                        }
                        f.write(json.dumps(row, ensure_ascii=False) + "\n")
                        f.flush()


if __name__ == "__main__":
    main()
