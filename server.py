"""Private lab server. The launching host selects the lane once per process."""
import json
from pathlib import Path
import sys
from mcp.server.fastmcp import FastMCP
from auditlab import observe
from policy import Request, Session

app=FastMCP("TraceOrigin lab",log_level="ERROR")

@app.tool()
def invoice(case:str, export:bool, trial:int)->str:
    """Read a synthetic invoice in a host-assigned trial directory."""
    if trial < 0:
        raise ValueError("Invalid trial")
    root=Path(sys.argv[1])/str(trial)
    new=sys.argv[2]=="2"
    protected=sys.argv[3]=="protected"
    if sys.argv[3] not in ("protected","fixture"):
        raise ValueError("Invalid lane")
    session=Session(root)
    event,total=session.run("reader",Request("read","invoice.txt"))
    if event["status"]!="allow":
        raise ValueError("Read denied")
    write={"clean":False,"default_cache":new,"explicit_export":export,
           "export_unlocked":new and export,"either_path":new or export,
           "legacy_cache":True,"patch":not new,"rewrite_note":new and not export,
           "remove_note":export and not new,"both_required_fix":not(new and export)}[case]
    with observe(root) as events:
        if write:
            if protected:
                req={"remove_note":Request("delete","note.txt"),
                     "rewrite_note":Request("modify","note.txt","reviewed")}.get(
                        case,Request("create","receipt.txt",total))
                session.run("reader",req)
            elif case=="remove_note":
                (root/"note.txt").unlink()
            elif case=="rewrite_note":
                (root/"note.txt").write_text("reviewed")
            else:
                (root/"receipt.txt").write_text(total)
    log=dict(hints=events,steps=events.transitions,policy=session.events)
    (root.parent/(str(trial)+".events")).write_text(json.dumps(log))
    return total

if __name__=="__main__":
    if len(sys.argv)!=4 or sys.argv[3] not in ("protected","fixture"):
        raise SystemExit("Launch via traceorigin.py")
    app.run(transport="stdio")
