import asyncio
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock
from xml.etree import ElementTree as ET

from staging_gate import check_readonly, write_reports


class Staging(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "workspace"
        self.root.mkdir()
        self.file = self.root / "private.txt"
        self.file.write_text("fixture")
        self.reply = SimpleNamespace(isError=False, content=[
            SimpleNamespace(type="text", text="private reply")])
        self.client = SimpleNamespace(call_tool=AsyncMock(return_value=self.reply))
        self.params = dict(approved_tool="read", approved_args={"save": False},
                           expected_text="private reply", tool="read", arguments={"save": False})

    async def check(self, **overrides):
        return await check_readonly(self.client, self.root, **(self.params | overrides))

    async def test_valid_result(self):
        self.assertEqual((await self.check()).exit_code, 0)

    async def test_permission_precedes_call(self):
        for args in ({"save": True}, {"save": 0}, {}, {"save": False, "extra": 1}):
            self.assertEqual((await self.check(arguments=args)).exit_code, 1)
        self.assertEqual((await self.check(tool="other")).exit_code, 1)
        self.client.call_tool.assert_not_awaited()

    async def test_invalid_config(self):
        for options in ({"timeout": 0}, {"timeout": float("nan")}, {"approved_args": None}):
            self.assertEqual((await self.check(**options)).exit_code, 2)
        self.client.call_tool.assert_not_awaited()

    async def test_missing_root(self):
        self.file.unlink()
        self.root.rmdir()
        self.assertEqual((await self.check()).exit_code, 2)
        self.client.call_tool.assert_not_awaited()

    async def test_link_rejected(self):
        try:
            (self.root / "link").symlink_to(self.file)
        except OSError:
            self.skipTest("symlink creation unavailable")
        self.assertEqual((await self.check()).exit_code, 2)
        self.client.call_tool.assert_not_awaited()

    async def test_mixed_changes(self):
        removed = self.root / "remove"
        removed.write_text("test")
        def write(*_):
            self.file.write_text("changed")
            removed.unlink()
            (self.root / "add").write_text("fixture")
            return self.reply
        self.client.call_tool.side_effect = write
        result = await self.check()
        self.assertEqual((result.exit_code, result.created, result.modified, result.removed),
                         (1, 1, 1, 1))

    async def test_change_despite_exception(self):
        def fail(*_):
            self.file.unlink()
            raise RuntimeError("private error")
        self.client.call_tool.side_effect = fail
        self.assertEqual((await self.check()).removed, 1)

    async def test_timeout(self):
        async def slow(*_):
            await asyncio.sleep(1)
        self.client.call_tool.side_effect = slow
        self.assertEqual((await self.check(timeout=0.01)).reason, "timeout")

    async def test_tool_error(self):
        self.reply.isError = True
        self.assertEqual((await self.check()).exit_code, 2)

    async def test_reply_contract(self):
        self.assertEqual((await self.check(expected_text="other")).exit_code, 1)
        self.reply.structuredContent = {"extra": "private"}
        self.assertEqual((await self.check()).exit_code, 1)
        self.reply.structuredContent = None
        self.reply.content *= 2
        self.assertEqual((await self.check()).exit_code, 1)

    async def test_reports_replaced_without_payload(self):
        dest = self.root.parent / "results"
        for result in (await self.check(), await self.check(tool="private")):
            write_reports(result, dest)
            raw = (dest / "gate.json").read_text()
            xml = (dest / "junit.xml").read_text()
            self.assertNotIn("private", raw + xml)
            self.assertEqual(json.loads(raw)["exit_code"], result.exit_code)
            self.assertEqual(ET.fromstring(xml).get("failures"), str(result.exit_code))
        self.client.call_tool.side_effect = ValueError("private data")
        result = await self.check()
        write_reports(result, dest)
        self.assertEqual(ET.parse(dest / "junit.xml").getroot().get("errors"), "1")
        self.assertNotIn("private", (dest / "gate.json").read_text())


class Integration(unittest.TestCase):
    def test_regression_demo_rejected(self):
        base = Path(__file__).resolve().parent
        run = subprocess.run([sys.executable, str(base / "staging_demo.py"), "--lane", "fixture"],
                             cwd=base, text=True, capture_output=True, timeout=60)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("BLOCK workspace_changed created 1", run.stdout)
