"""대화하는 모델이 브리핑을 만들 수 있게 여는 MCP 서버.

원고는 모델이 쓰고, 숫자는 이 서버가 계산한다. 계산에 없는 숫자나 반대 방향이 원고에 있으면 음성을 만들지 않는다.
"""
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mcp.server.mcpserver import MCPServer  # noqa: E402

from brief import data, facts, script  # noqa: E402

mcp = MCPServer("market-voice-brief")


def day(asof: str | None) -> str:
    return date.fromisoformat(asof).isoformat() if asof else date.today().isoformat()


@mcp.tool()
def get_facts(asof: str | None = None) -> dict:
    """원고에 쓸 시세, 변동 폭, 방향, 기준일을 돌려준다. asof는 YYYY-MM-DD이고 비우면 오늘이다."""
    found = facts.compute(data.connect(), day(asof))
    return {"asof": day(asof), "facts": [f.as_dict() for f in found], "example": script.draft(found)}


@mcp.tool()
def check_script(lines: list[dict], asof: str | None = None) -> dict:
    """원고의 숫자와 방향이 계산한 값과 같은지 검사한다. lines는 [{"key": "USDKRW", "text": "..."}] 형식이다."""
    problems = script.check(lines, facts.compute(data.connect(), day(asof)))
    return {"ok": not problems, "problems": problems}


@mcp.tool()
def make_brief(lines: list[dict] | None = None, asof: str | None = None, voice: int = 0) -> dict:
    """원고를 검사한 뒤 음성과 자막 영상을 만든다. lines를 비우면 기본 원고를 쓴다. 음성이 숫자를 틀리게 읽은 줄은 빠진다."""
    from brief.make import make  # 음성 모델은 무거워서 쓸 때만 올린다

    if not 0 <= voice <= 9:
        return {"ok": False, "problems": ["voice는 0~9"]}
    return make(day(asof), data.ROOT / "out" / day(asof), voice, lines)


if __name__ == "__main__":
    # 음성 라이브러리가 표준 출력에 찍는 글자가 MCP 통신에 섞이지 않게, 통신용 출력을 따로 떼어 둔다
    wire = os.dup(1)
    os.dup2(2, 1)
    sys.stdout = os.fdopen(wire, "w", encoding="utf-8")
    mcp.run()
