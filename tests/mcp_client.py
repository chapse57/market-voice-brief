"""MCP 서버를 실제로 띄워 도구 세 개를 불러 본다. 음성 모델이 있어야 한다."""
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
ASOF = "2026-12-18"


async def main() -> None:
    server = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp_server" / "server.py")])
    async with stdio_client(server) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        print("도구:", [t.name for t in (await s.list_tools()).tools])

        async def call(name, **args):
            return json.loads((await s.call_tool(name, args)).content[0].text)

        f = {x["key"]: x for x in (await call("get_facts", asof=ASOF))["facts"]}["USDKRW"]
        good = [{"key": "USDKRW", "text": f"달러-원 환율이 {f['change']}원 내린 {f['value']}원을 기록했습니다."}]
        free = [{"key": "USDKRW", "text": f"달러-원 환율은 {f['value']}원입니다. 전 거래일보다 {f['change']}원 내렸습니다."}]
        bad = [{"key": "USDKRW", "text": f"달러-원 환율은 {f['value']}원으로, 1,400원을 앞두고 올랐습니다."}]
        for name, lines in (("어순을 바꾼 원고", good), ("두 문장 원고", free), ("지어낸 원고", bad)):
            print(name, await call("check_script", lines=lines, asof=ASOF))
        r = await call("make_brief", lines=bad, asof=ASOF)
        print("지어낸 원고로 만들기:", r["ok"], r["stage"])
        r = await call("make_brief", lines=free, asof=ASOF)
        print("통과한 원고로 만들기:", r["ok"], r["seconds"], "초", Path(r["video"]).exists())


asyncio.run(main())
