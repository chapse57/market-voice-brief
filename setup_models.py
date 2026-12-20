"""음성 모델을 models/에 받는다. 만들기에 필요한 것은 약 700MB, --eval을 붙이면 비교 실험용 모델까지 받는다."""
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
NEED = ["tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11", "asr-models/sherpa-onnx-whisper-turbo"]
EVAL = ["asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"]


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name in NEED + (EVAL if "--eval" in sys.argv else []):
        if (out / name.split("/")[1]).exists():
            print("있음:", name)
            continue
        print("받는 중:", name)
        with tempfile.TemporaryFile() as f:
            with urllib.request.urlopen(f"{BASE}/{name}.tar.bz2", timeout=120) as r:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            f.seek(0)
            with tarfile.open(fileobj=f, mode="r:bz2") as t:
                t.extractall(out, filter="data")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else Path(__file__).parent / "models")
