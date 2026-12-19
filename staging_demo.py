"""Disposable integration example with the repository's stdio MCP server."""
import argparse
import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from integrity import verify_files
from staging_gate import Result, check_readonly, write_reports

BASE = Path(__file__).resolve().parent


async def demo(lane):
    verify_files()
    with TemporaryDirectory() as temp:
        root = Path(temp) / "0"
        root.mkdir()
        (root / "invoice.txt").write_text("INR 730", encoding="utf-8")
        params = StdioServerParameters(command=sys.executable,
            args=[str(BASE / "server.py"), temp, "2", lane])
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as client:
                await asyncio.wait_for(client.initialize(), 20)
                return await check_readonly(
                    client, root, approved_tool="invoice",
                    approved_args={"case": "default_cache", "trial": 0, "export": False},
                    tool="invoice", arguments={"trial": 0, "case": "default_cache", "export": False},
                    expected_text="INR 730")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lane", choices=["fixture", "protected"], default="protected")
    args = parser.parse_args()
    try:
        result = asyncio.run(demo(args.lane))
    except Exception:
        result = Result("error", "demo_failed")
    try:
        write_reports(result, BASE / "reports" / "gate" / args.lane)
    except OSError:
        print("ERROR report_failed")
        return 2
    print(args.lane, result.status.upper(), result.reason, "created", result.created,
          "modified", result.modified, "removed", result.removed)
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
