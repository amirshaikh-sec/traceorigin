"""Re-execute saved planner decisions. No model traffic, no imported commands."""
import json, asyncio, sys
from itertools import product
from pathlib import Path
from engine import PROMPTS, CASES, summarize
from traceorigin import run, BASE

def validate(d):
    n=d["repeats"]
    if type(n)!=int or not 1<=n<=10 or d["prompts"]!=list(PROMPTS):
        raise ValueError("Unexpected experiment")
    if d.get("schema") not in (None,"0.3","0.4") or type(d["seed"]) is not int:
        raise ValueError("Unsupported schema or seed")
    if d.get("schema")=="0.4":
        from integrity import verify_files
        if d.get("hashes")!=verify_files():
            raise ValueError("Version mismatch")
    plans=d["plans"]
    keys=list(product(range(2),range(n),range(3)))
    actual=[(p["planner"],p["trial"],p["prompt"]) for p in plans]
    if sorted(actual)!=keys or any(type(p["export"])!=bool for p in plans):
        raise ValueError("Invalid planner grid")
    if len(d["rows"])!=len(CASES)*len(plans)*2 or summarize(d["rows"],n)!=d["summary"]:
        raise ValueError("Summary or row count mismatch")
    decisions={(p["planner"],p["trial"],p["prompt"]):p["export"] for p in plans}
    for r in d["rows"]:
        m,p,s=r["key"]
        if r["export"] is not decisions[m,r["trial"],p]:
            raise ValueError("Decision mismatch")
        if d.get("schema") in ("0.3","0.4") and not all(isinstance(r.get(k),list) for k in ("steps","guard_steps","events","guard_events")):
            raise ValueError("Incomplete checkpoint evidence")
    return plans

def indexed(rows):
    return {(r["case"],r["trial"],*r["key"]):r for r in rows}

async def verify(d):
    plans=validate(d)
    result=await run(plans,d["seed"])
    if d.get("schema")!="0.4":
        for r in result:
            del r["policy"],r["guard_policy"]
    if "schema" not in d and all("steps" not in r and "guard_steps" not in r for r in d["rows"]):
        for r in result:
            del r["steps"],r["guard_steps"]
    if all("events" not in r and "guard_events" not in r for r in d["rows"]):
        for r in result:
            del r["events"],r["guard_events"]
    if indexed(result)!=indexed(d["rows"]):
        raise ValueError("Replayed evidence does not match")
    print(f"PASS: {len(plans)} recorded decisions, {len(result)*2} calls, all rows match")
    return result

if __name__=="__main__":
    path=Path(sys.argv[1]) if len(sys.argv)>1 else BASE/"sample/evidence.json"
    asyncio.run(verify(json.loads(path.read_text(encoding="utf-8"))))
