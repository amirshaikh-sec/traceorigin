"""Evaluate the archived decisions under today's controls, keeping provenance."""
import asyncio, json, hashlib
from datetime import datetime,timezone
from importlib.metadata import version
from pathlib import Path
from replay import validate,indexed
from traceorigin import BASE,run,save
from engine import summarize,affected
from integrity import verify_files

async def reproduce():
    hashes=verify_files()
    source=(BASE/"sample/evidence.json").read_bytes()
    previous=json.loads(source)
    plans=validate(previous)
    rows=await run(plans,previous["seed"])
    historical=indexed(previous["rows"])
    denials=0
    for key,r in indexed(rows).items():
        if any(r.get(k)!=v for k,v in historical[key].items()):
            raise ValueError("Historical comparison mismatch")
        denied=[e for e in r["guard_policy"] if e["status"]=="deny"]
        if len(denied)!=int(affected(r)) or r["guard_steps"] or r["guard_changes"]:
            raise ValueError("Policy history differs from expected fixture effects")
        denials+=len(denied)
    data=dict(schema="0.4",hashes=hashes,mode="Recorded decisions under v0.4 (no inference)",
              source_sha256=hashlib.sha256(source).hexdigest(),seed=previous["seed"],
              repeats=previous["repeats"],prompts=previous["prompts"],plans=plans,rows=rows,
              summary=summarize(rows,previous["repeats"]),sdk=version("mcp"),
              utc=datetime.now(timezone.utc).isoformat())
    print(denials,"policy denials,",len(rows)*2,"calls. All archived fields matched.")
    return save(data)

if __name__=="__main__":
    print(asyncio.run(reproduce()))
