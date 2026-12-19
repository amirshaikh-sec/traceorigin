"""Local change detector. Trust the distributed baseline separately."""
from pathlib import Path
import hashlib,json
BASE=Path(__file__).resolve().parent
FILES=("controls.py","server.py","policy.py","engine.py","auditlab.py","planner.py","traceorigin.py","requirements.txt")

def manifest(folder=BASE):
    return {name:hashlib.sha256((folder/name).read_bytes().replace(b"\r\n",b"\n")).hexdigest() for name in FILES}

def verify_files(folder=BASE):
    expected=json.loads((folder/"baseline.json").read_text())
    current=manifest(folder)
    if current!=expected:
        raise ValueError("Local baseline mismatch. Review code changes before running.")
    return current

if __name__=="__main__":
    print(json.dumps(verify_files(),indent=2))
