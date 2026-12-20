"""원고를 음성으로 만들고, 만든 음성을 다시 받아써서 숫자와 방향을 검사한다."""
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import sherpa_onnx

from .reading import numbers_in, to_speech
from .script import direction_of

MODELS = Path(os.environ.get("BRIEF_MODELS", Path(__file__).resolve().parent.parent / "models"))
TTS = MODELS / "sherpa-onnx-supertonic-3-tts-int8-2026-05-11"
ASR = MODELS / "sherpa-onnx-whisper-turbo"
THREADS = os.cpu_count() or 2
# 틀리면 말 속도와 생성 단계를 바꿔 다시 만든다. 세 번 다 틀리면 그 줄은 내보내지 않는다.
TRIES = [(1.05, 8), (0.95, 8), (1.0, 16)]


@lru_cache
def tts():
    parts = {k: str(TTS / f"{k}.int8.onnx") for k in ("duration_predictor", "text_encoder", "vector_estimator", "vocoder")}
    model = sherpa_onnx.OfflineTtsSupertonicModelConfig(
        **parts, tts_json=str(TTS / "tts.json"), unicode_indexer=str(TTS / "unicode_indexer.bin"), voice_style=str(TTS / "voice.bin")
    )
    return sherpa_onnx.OfflineTts(
        sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(supertonic=model, num_threads=THREADS, provider="cpu"))
    )


@lru_cache
def asr():
    return sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=str(ASR / "turbo-encoder.int8.onnx"), decoder=str(ASR / "turbo-decoder.int8.onnx"),
        tokens=str(ASR / "turbo-tokens.txt"), language="ko", task="transcribe", num_threads=THREADS,
    )


def speak(text: str, voice: int, speed: float, steps: int) -> tuple[np.ndarray, int]:
    cfg = sherpa_onnx.GenerationConfig()
    cfg.sid, cfg.speed, cfg.num_steps = voice, speed, steps
    cfg.extra["lang"] = "ko"
    out = tts().generate(text, cfg)
    return np.array(out.samples, dtype=np.float32), out.sample_rate


def listen(samples: np.ndarray, rate: int) -> str:
    s = asr().create_stream()
    s.accept_waveform(rate, samples)
    asr().decode_stream(s)
    return s.result.text.strip()


def compare(text: str, heard: str) -> list[str]:
    problems, want, got = [], numbers_in(text), numbers_in(heard)
    if want != got:
        problems.append(f"숫자 {[str(n) for n in want]} -> {[str(n) for n in got]}")
    if direction_of(text) != direction_of(heard):
        problems.append(f"방향 {direction_of(text)} -> {direction_of(heard)}")
    return problems


def make_line(text: str, voice: int, speak_fn=speak, listen_fn=listen) -> dict:
    """한 줄을 만들고 검사한다. 통과한 음성만 audio에 담는다."""
    log = []
    for speed, steps in TRIES:
        audio, rate = speak_fn(to_speech(text), voice, speed, steps)
        heard = listen_fn(audio, rate)
        problems = compare(text, heard)
        log.append({"speed": speed, "steps": steps, "heard": heard, "problems": problems})
        if not problems:
            return {"text": text, "ok": True, "audio": audio, "rate": rate, "tries": log}
    return {"text": text, "ok": False, "audio": None, "rate": None, "tries": log}
