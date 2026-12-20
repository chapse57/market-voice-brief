"""음성 모델 없이 도는 시험. 음성 자리는 가짜로 바꿔 넣는다."""
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brief import data, facts, script  # noqa: E402
from brief.reading import numbers_in, read_number, to_speech  # noqa: E402

voice = pytest.importorskip("brief.voice")


@pytest.fixture
def con(tmp_path):
    c = data.connect(tmp_path / "p.db")
    data.save(c, [
        ("USDKRW", "2026-12-10", "1330.71"), ("USDKRW", "2026-12-11", "1325.28"),
        ("USDJPY", "2026-12-10", "161.46"), ("USDJPY", "2026-12-11", "161.33"),
        ("BRENT", "2026-12-14", "84.28"), ("BRENT", "2026-12-15", "83.33"),
        ("WTI", "2026-12-14", "79.19"), ("WTI", "2026-12-15", "79.19"),
    ])
    return c


@pytest.mark.parametrize("value,spoken", [
    ("1,325.28", "천삼백이십오 점 이팔"), ("0.13", "영 점 일삼"), ("2.70", "이 점 칠"),
    ("906.05", "구백육 점 영오"), ("110", "백십"), ("10000", "만"), ("21", "이십일"), ("5.00", "오"),
])
def test_read_number(value, spoken):
    assert read_number(value) == spoken


def test_spoken_decimals_read_back():
    for n in range(1, 200000, 37):
        v = Decimal(n) / 100
        if v != int(v):
            assert numbers_in(read_number(str(v))) == [v]


def test_speech_text_has_no_digits():
    said = to_speech("10월 6일 기준 달러-원 환율은 1,325.28원으로, 1.13% 내렸습니다.")
    assert said == "시월 육일 기준 달러 원 환율은 천삼백이십오 점 이팔 원으로, 일 점 일삼 퍼센트 내렸습니다."


def test_facts(con):
    f = {x.key: x for x in facts.compute(con, "2026-12-18")}
    assert (f["USDKRW"].value, f["USDKRW"].change, f["USDKRW"].direction) == ("1,325.28", "5.43", "하락")
    assert f["JPYKRW"].value == "821.47"
    assert (f["BRENT"].change, f["BRENT"].change_unit) == ("1.13", "%")
    assert f["WTI"].direction == "보합"


def test_old_prices_are_not_used(con):
    assert facts.compute(con, "2027-02-01") == []


def test_future_prices_do_not_leak(con):
    f = {x.key: x for x in facts.compute(con, "2026-12-14")}
    assert "BRENT" not in f  # 12/15 값을 미리 보면 안 된다. 하루치뿐이라 변동도 못 구한다


def test_reload_does_not_duplicate(con):
    data.save(con, [("USDKRW", "2026-12-11", "1325.28")])
    assert con.execute("select count(*) from prices").fetchone()[0] == 8


def test_bad_price_stops(con):
    with pytest.raises(ValueError):
        data.save(con, [("WTI", "2026-12-16", "-1")])


def test_default_script_passes(con):
    f = facts.compute(con, "2026-12-18")
    assert script.check(script.draft(f), f) == []


@pytest.mark.parametrize("old,new", [
    ("내렸", "올랐"), ("1,325.28", "1,352.28"), ("5.43", "54.3"), ("12월 11일", "12월 12일"),
])
def test_wrong_script_is_caught(con, old, new):
    f = facts.compute(con, "2026-12-18")
    lines = script.draft(f)
    lines[0]["text"] = lines[0]["text"].replace(old, new)
    assert script.check(lines, f)


def test_swapped_value_and_change_is_caught(con):
    f = facts.compute(con, "2026-12-18")
    assert script.check([{"key": "USDKRW", "text": "달러-원 환율은 5.43원으로, 1,325.28원 내렸습니다."}], f)


def test_change_before_value_is_allowed_when_it_reads_right(con):
    f = facts.compute(con, "2026-12-18")
    ok = [{"key": "USDKRW", "text": "달러-원 환율이 전 거래일보다 5.43원 내린 1,325.28원을 기록했습니다."}]
    assert script.check(ok, f) == []


def test_unknown_key_is_caught(con):
    assert script.check([{"key": "GOLD", "text": "금값은 올랐습니다."}], facts.compute(con, "2026-12-18"))


TEXT = "달러-원 환율은 1,325.28원으로, 전 거래일보다 5.43원 내렸습니다."


def fake(heard):
    it = iter(heard)
    return dict(speak_fn=lambda *a: (np.zeros(10, dtype=np.float32), 100), listen_fn=lambda *a: next(it))


def test_retry_until_heard_right():
    r = voice.make_line(TEXT, 0, **fake([TEXT.replace("1,325", "1,035"), TEXT]))
    assert r["ok"] and len(r["tries"]) == 2


def test_never_right_gives_no_audio():
    r = voice.make_line(TEXT, 0, **fake([TEXT.replace("5.43", "5.4")] * 3))
    assert not r["ok"] and r["audio"] is None


def test_opposite_direction_heard_is_caught():
    assert voice.compare(TEXT, TEXT.replace("내렸", "올랐"))


def test_failed_line_is_left_out(con, tmp_path):
    from brief.make import make

    def line_fn(text, voice_id):
        ok = "브렌트" not in text
        return {"text": text, "ok": ok, "audio": np.zeros(4410, dtype=np.float32) if ok else None, "rate": 44100 if ok else None, "tries": []}

    r = make("2026-12-18", tmp_path / "o", line_fn=line_fn, con=con)
    assert r["dropped"] == ["BRENT"] and not r["ok"] and Path(r["video"]).exists()
