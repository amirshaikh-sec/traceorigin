"""Exercise the frozen detector on new seeds and standard library workloads."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json, gzip, sqlite3, zipfile, csv, os, platform, sys
from auditlab import observe
from benchmark import metrics
from challenge import challenge
from engine import snapshot

def workloads():
    # Labels refer to observable changes between completed operations.
    def csv_append(p):
        with p.open("a",newline="") as f:
            csv.writer(f).writerow(["B","930"])

    def csv_read(p):
        with p.open(newline="") as f:
            list(csv.reader(f))

    def zip_export(p):
        with zipfile.ZipFile(p.with_suffix(".zip"),"w") as z:
            z.write(p,arcname="invoice.csv")

    def gzip_cleanup(p):
        out=p.with_suffix(".gz")
        with gzip.open(out,"wb") as stream:
            stream.write(p.read_bytes())
        out.unlink()

    def database(p):
        db=sqlite3.connect(str(p.with_suffix(".db")))
        try:
            db.execute("create table invoice(total integer)")
            db.commit()
        finally:
            db.close()

    def single_handle(p):
        with p.open("r+b",buffering=0) as f:
            orig=f.read()
            f.seek(0)
            f.write(b"Z")
            f.seek(0)
            assert f.read(1)==b"Z"
            f.seek(0)
            f.write(orig)

    def rename_roundtrip(p):
        temp=p.with_suffix(".bak")
        p.rename(temp)
        temp.rename(p)

    def failed(p):
        try:
            p.open("xb").close()
        except FileExistsError:
            pass

    def metadata(p):
        os.utime(p,(1600000000,1600000000))

    return [(csv_append,True),(csv_read,False),(zip_export,True),(gzip_cleanup,True),
            (database,True),(single_handle,True),(rename_roundtrip,True),
            (failed,False),(metadata,False)]

def probe():
    data=[]
    for func,label in workloads():
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"invoice.csv"
            p.write_bytes(b"A,730\n")
            old=snapshot(root)
            with observe(root) as trace:
                func(p)
            changed=old!=snapshot(root)
            data.append(dict(operation=func.__name__,expected=label,
                observed=dict(snapshot=changed,combined_hint=changed or bool(trace),
                              checkpoint_v03=changed or bool(trace.transitions))))
    return data

def score(rows):
    return {key:metrics(rows,key) for key in rows[0]['observed']}

if __name__=="__main__":
    import hashlib
    seeds=[911,2037,3719,4881,6101,7982,8329,9203,11057,14231]
    records=[]
    for seed in seeds:
        records.extend(dict(seed=seed,**r) for r in challenge(seed,100)["records"])
    workloads_run=probe()
    result=dict(python=sys.version.split()[0],platform=platform.system(),seeds=seeds,
        detector_sha256=hashlib.sha256(Path(__file__).with_name("auditlab.py").read_bytes()).hexdigest(),
        scores=score(records),workload_scores=score(workloads_run),workloads=workloads_run,
        sequences=records)
    folder=Path(__file__).parent/"reports"
    folder.mkdir(exist_ok=True)
    (folder/"validation.json").write_text(json.dumps(result,indent=2))
    print(result['scores'],result['workload_scores'])
