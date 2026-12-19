"""Use with a small, trusted local task that writes only to its assigned folder."""
from contextlib import contextmanager
from pathlib import Path
from auditlab import observe

@contextmanager
def review(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Expected a dedicated, real lab directory")
    result = {"status": "incomplete"}
    with observe(root) as trace:
        yield result
    result.update(
        status=("change" if trace.transitions else "review" if trace else "quiet"),
        transitions=trace.transitions,
        hints=list(trace),
    )

if __name__ == "__main__":
    import json
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder:
        receipt = Path(folder)/"receipt.txt"
        with review(folder) as result:
            receipt.write_text("INR 730")
            receipt.unlink()
        print(json.dumps(result,indent=2))
