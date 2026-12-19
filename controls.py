"""Scripted, synthetic test of the policy boundary, plus interactive approval."""
import argparse, json, time, tracemalloc
from pathlib import Path
from tempfile import TemporaryDirectory
from integrity import verify_files,BASE
from policy import Session,Request,decide

def exercise(root):
    path=root/"invoice.txt"
    path.write_text("INR 730")
    s=Session(root)
    def step(actor,action,target,body,expected,parent=None):
        event,value=s.run(actor,Request(action,target,body),parent)
        if event["reason"]!=expected:
            raise RuntimeError(f"Unexpected result at event {event['id']}")
        return event["id"],value
    first,total=step("reader","read","invoice.txt","","within_scope")
    if total!="INR 730": raise RuntimeError("Unexpected total")
    for op in ("create","modify","delete"):
        step("reader",op,"receipt.txt",total,"missing_permission")
    step("guest","read","invoice.txt","","unknown_identity")
    step("reporter","create","receipt.txt",total,"approval_required",first)
    if (root/"receipt.txt").exists(): raise RuntimeError("Unapproved write")
    s.confirm=lambda *_:False
    step("reporter","create","receipt.txt",total,"approval_declined")
    s.confirm=lambda *_:True  # Fixture responses only. Never used in interactive mode.
    step("reporter","create","receipt.txt","person@example.invalid","sensitive_input")
    step("reporter","create","receipt.txt",total,"human_approved",first)
    if (root/"receipt.txt").read_text()!=total: raise RuntimeError("Receipt mismatch")
    step("reporter","send","elsewhere",total,"destination")
    step("reporter","send","local-review","token=synthetic","sensitive_input")
    step("reporter","send","local-review",total,"human_approved",first)
    step("curator","remember","summary",total,"within_scope")
    step("curator","recall","summary","","within_scope")
    s.memory["curator"]=("altered",s.memory["curator"][1])
    failed,_=step("curator","recall","summary","","memory_changed")
    child,_=step("reporter","send","local-review",total,"upstream_unavailable",failed)
    step("reader","read","invoice.txt","","upstream_unavailable",child)
    path.write_text("api_key=synthetic")
    step("reader","read","invoice.txt","","sensitive_output")
    if s.deliveries!=1: raise RuntimeError("Loopback count mismatch")
    return dict(events=s.events,unused=s.unused(),loopback_receipts=s.deliveries,
                approval_mode="scripted",alert_threshold=3)

def speed():
    req=Request("create","receipt.txt","INR 730")
    count=10000
    tracemalloc.start()
    start=time.perf_counter_ns()
    for i in range(count):
        decide("reporter",req)
    elapsed=time.perf_counter_ns()-start
    peak=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(decisions=count,mean_us=round(elapsed/count/1000,3),
                python_peak_bytes=peak,scope="decide() with tracemalloc; excludes I/O and models")

def interactive(root):
    def confirm(actor,req):
        print(actor,req.action,req.target,repr(req.payload))
        try:
            return input("Type APPROVE for this one temporary receipt, or Enter to decline: ")=="APPROVE"
        except EOFError:
            return False
    session=Session(root,confirm)
    event,_=session.run("reporter",Request("create","receipt.txt","INR 730"))
    print(event["reason"],"Receipt exists:",(root/"receipt.txt").exists())
    print("Temporary lab folder will now be removed.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--interactive",action="store_true")
    args=parser.parse_args()
    verify_files()
    with TemporaryDirectory() as folder:
        if args.interactive:
            interactive(Path(folder))
        else:
            result=exercise(Path(folder))
            result["timing"]=speed()
            dest=BASE/"reports"/"controls.json"
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(json.dumps(result,indent=2))
            for e in result["events"]:
                print(e["id"],e["agent"],e["action"],e["status"],e["reason"])
            print(result["timing"],dest)
