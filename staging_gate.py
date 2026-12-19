"""Read-only staging check for a trusted MCP client and an isolated scratch tree."""
import asyncio
import hashlib
import json
import math
import os
import stat
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET


@dataclass(frozen=True)
class Result:
    status: str
    reason: str
    created: int = 0
    modified: int = 0
    removed: int = 0

    @property
    def exit_code(self):
        return {"pass": 0, "block": 1, "error": 2}[self.status]


def _canonical(value):
    """Only accept JSON values. In particular, false cannot equal integer zero."""
    def check(x):
        if isinstance(x, dict):
            for key, item in x.items():
                if type(key) is not str:
                    raise ValueError
                check(item)
        elif isinstance(x, list):
            for item in x:
                check(item)
        elif type(x) not in (str, int, float, bool, type(None)):
            raise ValueError
    check(value)
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def _snapshot(root):
    # Intended for small, private synthetic workspaces with no concurrent writers.
    tree = {}
    budget = 64 * 1024 * 1024

    def visit(path, depth):
        nonlocal budget
        if depth > 32 or len(tree) >= 4096:
            raise ValueError
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise ValueError
        key = path.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            tree[key] = ("directory", stat.S_IMODE(info.st_mode))
            for child in path.iterdir():
                visit(child, depth + 1)
        elif stat.S_ISREG(info.st_mode) and depth and info.st_nlink == 1:
            if info.st_size > budget:
                raise ValueError
            digest = hashlib.sha256()
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(65536), b""):
                    budget -= len(chunk)
                    if budget < 0:
                        raise ValueError
                    digest.update(chunk)
            tree[key] = (digest.digest(), stat.S_IMODE(info.st_mode))
        else:
            raise ValueError
    visit(root, 0)
    return tree


async def check_readonly(client, workspace, *, approved_tool, approved_args,
                         tool, arguments, expected_text, timeout=15):
    """The host supplies all approved values separately from the proposed call."""
    try:
        if (type(approved_tool) is not str or not approved_tool.strip()
                or type(approved_args) is not dict or type(expected_text) is not str
                or type(timeout) not in (int, float) or not math.isfinite(timeout)
                or not 0 < timeout <= 120):
            return Result("error", "invalid_contract")
        approved = _canonical(approved_args)
        if (type(tool) is not str or tool != approved_tool or type(arguments) is not dict
                or _canonical(arguments) != approved):
            return Result("block", "unapproved_call")
        root = Path(workspace)
        before = _snapshot(root)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        return Result("error", "preflight_failed")

    # Use the checked copy. No arguments, replies, paths or exception text in reports.
    outcome = Result("error", "tool_error")
    try:
        reply = await asyncio.wait_for(
            client.call_tool(approved_tool, json.loads(approved)), timeout)
        if reply.isError is False:
            structured = getattr(reply, "structuredContent", None)
            if (len(reply.content) == 1 and reply.content[0].type == "text"
                    and reply.content[0].text == expected_text
                    and (structured is None or structured == {"result": expected_text})):
                outcome = Result("pass", "read_only")
            else:
                outcome = Result("block", "unexpected_reply")
    except asyncio.TimeoutError:
        outcome = Result("error", "timeout")
    except Exception:
        outcome = Result("error", "call_failed")
    try:
        after = _snapshot(root)
    except (OSError, ValueError):
        return Result("error", "postflight_failed")
    if before != after:
        return Result("block", "workspace_changed", len(after.keys() - before.keys()),
                      sum(after[k] != before[k] for k in before.keys() & after.keys()),
                      len(before.keys() - after.keys()))
    return outcome


def write_reports(result, directory):
    """Write outside the observed tree. CI must check the current process exit code."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    suite = ET.Element("testsuite", name="TraceOrigin", tests="1",
                       failures=str(int(result.status == "block")),
                       errors=str(int(result.status == "error")))
    case = ET.SubElement(suite, "testcase", name="read_only", classname="staging")
    if result.exit_code:
        ET.SubElement(case, "failure" if result.exit_code == 1 else "error",
                      message=result.reason)
    data = {"schema": 1, **asdict(result), "exit_code": result.exit_code}
    for name, content in (("gate.json", json.dumps(data, indent=2) + "\n"),
                          ("junit.xml", ET.tostring(suite, encoding="unicode"))):
        with NamedTemporaryFile("w", encoding="utf-8", dir=folder, delete=False) as f:
            f.write(content)
        try:
            os.replace(f.name, folder / name)
        finally:
            Path(f.name).unlink(missing_ok=True)
