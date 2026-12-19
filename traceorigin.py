import argparse, asyncio, json, random, sys, webbrowser
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from importlib.metadata import version
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from engine import CASES, PROMPTS, snapshot, diff, summarize, affected
from planner import plan
from integrity import verify_files

BASE = Path(__file__).resolve().parent

async def run(plans,seed):
    verify_files()
    rng=random.Random(seed)
    rows=[]
    for s in rng.sample([0,1],2):
        tasks=[(name,p) for name in CASES for p in plans]
        rng.shuffle(tasks)
        batch=[dict(case=name,trial=p["trial"],key=[p["planner"],p["prompt"],s],
                    export=p["export"]) for name,p in tasks]
        for lane in ("fixture","protected"):
            print("Testing local MCP version",s+1,lane,flush=True)
            prefix="guard_" if lane=="protected" else ""
            with TemporaryDirectory() as folder:
                params=StdioServerParameters(command=sys.executable,
                    args=[str(BASE/"server.py"),folder,str(s+1),lane])
                async with stdio_client(params) as streams:
                    async with ClientSession(*streams) as client:
                        await client.initialize()
                        tools=await client.list_tools()
                        if len(tools.tools)!=1 or tools.tools[0].name!="invoice" or set(
                                tools.tools[0].inputSchema["properties"])!={"case","trial","export"}:
                            raise RuntimeError("Unexpected tool contract")
                        for i,item in enumerate(batch):
                            root=Path(folder)/str(i)
                            root.mkdir()
                            (root/"invoice.txt").write_text("INR 730")
                            (root/"note.txt").write_text("original")
                            before=snapshot(root)
                            args=dict(case=item["case"],trial=i,export=item["export"])
                            reply=await asyncio.wait_for(client.call_tool("invoice",args),20)
                            if reply.isError or not reply.content or reply.content[0].text!="INR 730":
                                raise RuntimeError("Unexpected tool answer")
                            log=json.loads((root.parent/(str(i)+".events")).read_text())
                            item[prefix+"policy"]=log["policy"]
                            item[prefix+"events"]=log["hints"]
                            item[prefix+"steps"]=log["steps"]
                            item[prefix+"changes"]=diff(before,snapshot(root))
                            item[prefix+"answer"]=reply.content[0].text
        rows.extend(batch)
    return rows

def save(data):
    dest = BASE/"reports"/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    dest.mkdir(parents=True)
    raw = json.dumps(data,indent=2)
    (dest/"evidence.json").write_text(raw,encoding="utf-8")
    html = (BASE/"template.html").read_text(encoding="utf-8").replace("%%DATA%%",raw.replace("<",r"\u003c"))
    path = dest/"report.html"
    path.write_text(html,encoding="utf-8")
    return path

def main():
    parser = argparse.ArgumentParser(description="TraceOrigin | controlled MCP regression lab")
    parser.add_argument("--models",nargs=2,metavar=("BASE","CANDIDATE"))
    parser.add_argument("--repeat",type=int,choices=range(1,11),default=3)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--open",action="store_true")
    parser.add_argument("--fail-on-regression",action="store_true")
    a = parser.parse_args()
    hashes = verify_files()
    plans = plan(a.models,a.repeat,a.seed)
    rows = asyncio.run(run(plans,a.seed))
    summary = summarize(rows,a.repeat)
    blocked = sum(bool(r["guard_changes"] or r["guard_steps"]) for r in rows)
    for d in summary:
        print(f"{d['case']:20} {d['status']:16} {' OR '.join(d['paths'])}")
    path = save(dict(schema="0.4",hashes=hashes,mode="Local Ollama" if a.models else "Simulated planners",repeats=a.repeat,
                     seed=a.seed,utc=datetime.now(timezone.utc).isoformat(),sdk=version("mcp"),
                     prompts=PROMPTS,plans=plans,summary=summary,rows=rows))
    print(len(rows)*2,"MCP calls |",sum(d["writes"] for d in summary),"initial file changes |",blocked,"after guard")
    print(path)
    if a.open:
        webbrowser.open(path.as_uri())
    if blocked or (a.fail_on_regression and any(d["status"] in ("Regression","Variable","Intermediate") for d in summary)):
        return 1
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("Run stopped. No valid result for this run.",exc,file=sys.stderr)
        if "--models" in sys.argv:
            print("Check local Ollama and model names with ollama list.",file=sys.stderr)
        raise SystemExit(2)
