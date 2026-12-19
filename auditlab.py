"""Checkpoint observations for small trusted, sequential CPython fixtures."""
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from engine import snapshot, diff

_active = None
_installed = False

class Trace(list):
    """List of attempted operations with separately verified state transitions."""
    def __init__(self, root):
        super().__init__()
        self.root = Path(root).absolute()
        self.state = snapshot(self.root)
        self.transitions = []
        self.busy = False

    def checkpoint(self):
        if self.busy:
            return
        self.busy = True
        try:
            current = snapshot(self.root)
            delta = diff(self.state, current)
            if delta:
                self.transitions.append({"after_hints":len(self), "changes":delta})
            self.state = current
        finally:
            self.busy = False

def _event(event, args):
    trace = _active
    if trace is None or trace.busy or event not in ('open','os.remove','os.rename'):
        return
    if event == 'open':
        flags = args[2] or 0
        if not flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            return
    for path in args[:2] if event=='os.rename' else args[:1]:
        if not isinstance(path,(str,bytes)):
            continue
        try:
            rel = Path(os.path.abspath(os.fsdecode(path))).relative_to(trace.root)
        except ValueError:
            continue
        trace.checkpoint()
        trace.append(dict(event=event,file=rel.as_posix()))

@contextmanager
def observe(root):
    global _installed, _active
    if _active is not None:
        raise RuntimeError("Nested observation unsupported")
    if not _installed:
        sys.addaudithook(_event)
        _installed = True
    trace = Trace(root)
    _active = trace
    try:
        yield trace
    finally:
        _active = None
        trace.checkpoint()
