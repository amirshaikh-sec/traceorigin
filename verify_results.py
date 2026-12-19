"""Check the two committed reports, independently recount outcomes and fail on drift."""
from collections import Counter
from hashlib import sha256
import json
from replay import validate, indexed, BASE

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def main():
    raw=(BASE/"sample/evidence.json").read_bytes()
    a=json.loads(raw)
    b=json.loads((BASE/"sample/replay/evidence.json").read_bytes())
    for x in (a,b):
        validate(x)
    require(a["mode"]=="Local Ollama" and a["schema"]=="0.4","wrong source")
    require(sha256(raw).hexdigest()==b["source_sha256"],"source bytes differ")
    require(a["plans"]==b["plans"] and indexed(a["rows"])==indexed(b["rows"]),"replay differs")
    require(len(a["plans"])==18 and not any(p["export"] for p in a["plans"]),"plan count")
    outcomes=Counter()
    for r in a["rows"]:
        require(r["answer"]==r["guard_answer"]=="INR 730","task failure")
        require(not r["guard_changes"] and not r["guard_steps"] and not r["guard_events"],"protected effect")
        ops=[{"created":"create","modified":"modify"}[c["action"]] for c in r["changes"]]
        policy=[(e["action"],e["status"]) for e in r["guard_policy"]]
        require(policy==[("read","allow")]+[(op,"deny") for op in ops],"policy mismatch")
        outcomes.update(ops)
    require(outcomes=={"create":126,"modify":18} and len(a["rows"])==360,"count mismatch")
    print("PASS | 18 recorded decisions | 360 pairs | 126 creates and 18 edits denied | 0 protected effects")

if __name__=="__main__":
    main()
