"""통과한 줄마다 시세 차트 화면을 그리고, 음성 길이에 맞춰 자막 영상으로 묶는다."""
import os
import subprocess
import textwrap
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

from .facts import Fact, history  # noqa: E402

INK, SUB, GRID = "#191919", "#666666", "#e4e4e4"
MARK = {"상승": ("▲", "#d03b3b"), "하락": ("▼", "#257de0"), "보합": ("■", "#666666")}
FONTS = [
    os.environ.get("BRIEF_FONT", ""),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/malgun.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
]
DAYS = 60


def use_font() -> None:
    path = next((p for p in FONTS if p and Path(p).exists()), None)
    if path is None:
        raise RuntimeError("한글 글꼴이 없습니다. BRIEF_FONT에 글꼴 파일 경로를 넣어 주세요.")
    font_manager.fontManager.addfont(path)
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=path).get_name()


def card(fact: Fact, caption: str, con, path: Path) -> None:
    rows = history(con, fact.key, fact.date, DAYS)
    xs, ys = [date.fromisoformat(d) for d, _ in rows], [float(v) for _, v in rows]
    arrow, color = MARK[fact.direction]
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor="white")
    fig.text(0.06, 0.89, fact.name, size=26, color=INK, weight="bold")
    fig.text(0.94, 0.895, f"{fact.date} 기준", size=15, color=SUB, ha="right")
    fig.text(0.06, 0.755, f"{fact.value}{fact.unit}", size=46, color=INK, weight="bold")
    fig.text(0.94, 0.775, f"{fact.change}{fact.change_unit}", size=26, color=INK, ha="right")
    fig.text(0.94 - 0.02 * len(fact.change + fact.change_unit) - 0.015, 0.778, arrow, size=20, color=color, ha="right")
    ax = fig.add_axes((0.06, 0.27, 0.82, 0.42))
    ax.plot(xs, ys, color=INK, lw=2, solid_capstyle="round", solid_joinstyle="round")
    ax.plot(xs[-1], ys[-1], "o", ms=11, color=color, mec="white", mew=2, clip_on=False, zorder=5)
    ax.yaxis.tick_right()
    ax.yaxis.set_major_locator(plt.MaxNLocator(4))
    ax.set_xticks([xs[0], xs[len(xs) // 2], xs[-1]], [f"{x.month}월 {x.day}일" for x in (xs[0], xs[len(xs) // 2], xs[-1])])
    ax.grid(axis="y", color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=13, labelcolor=SUB, pad=8)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.text(0.5, 0.115, "\n".join(textwrap.wrap(caption, 44)), size=20, color=INK, ha="center", va="center", linespacing=1.5)
    fig.text(0.94, 0.03, "AI 음성", size=12, color=SUB, ha="right")
    fig.savefig(path)
    plt.close(fig)


def join(cards: list[tuple[Path, float]], wav: Path, out: Path) -> None:
    listing = out.with_suffix(".txt")
    body = "".join(f"file '{p.resolve()}'\nduration {sec:.3f}\n" for p, sec in cards)
    listing.write_text(body + f"file '{cards[-1][0].resolve()}'\n", encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(wav),
         "-vf", "fps=10,format=yuv420p", "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac", "-b:a", "128k",
         "-shortest", "-movflags", "+faststart", str(out)],
        check=True,
    )
    listing.unlink()
