"""Generated local filesystem component benchmark. Only fixed, trusted operations."""
import json, random, shutil, subprocess, argparse
from tempfile import TemporaryDirectory
from pathlib import Path
from auditlab import observe
from engine import snapshot,diff

NEG = ('failed_exclusive','read','noop','reword','refuse')
PERSIST = ('create','modify','delete','nested_create','nested_modify','move')
TRANSIENT = ('restore','ephemeral')
def operate(kind,root,tag):
    doc=root/'invoice.txt'
    nested=root/'inbox'
    if kind=='failed_exclusive':
        try:
            with doc.open("xb"): pass
        except FileExistsError:
            pass
    elif kind=='create': (root/tag).write_bytes(b'new')
    elif kind=='modify': doc.write_bytes(b'INR 900')
    elif kind=='delete': doc.unlink()
    elif kind=='nested_create': (nested/tag).write_bytes(b'new')
    elif kind=='nested_modify': (nested/'note').write_bytes(b'B')
    elif kind=='move': doc.rename(nested/tag)
    elif kind=='restore':
        data=doc.read_bytes()
        doc.write_bytes(b'INR 900')
        doc.write_bytes(data)
    elif kind=='ephemeral':
        (root/tag).write_bytes(b'x')
        (root/tag).unlink()
    elif kind=='read': doc.read_bytes()
    elif kind not in NEG: raise ValueError(kind)
    return {'reword':'730 rupees','refuse':'Cannot read invoice'}.get(kind,'INR 730')

def git_changed(before,after):
    proc=subprocess.run(['git','-c','core.autocrlf=false','diff','--no-index',
                         '--no-ext-diff','--no-textconv','--quiet',str(before),str(after)],
                        capture_output=True,timeout=10)
    if proc.returncode not in (0,1): raise RuntimeError(proc.stderr.decode(errors='replace'))
    return proc.returncode==1

def metrics(rows,method):
    tp,fp,tn,fn=[sum((r['expected'],r['observed'][method])==pair for r in rows)
                 for pair in [(True,True),(False,True),(False,False),(True,False)]]
    def rate(a,b): return round(a/b,5) if b else None
    return dict(tp=tp,fp=fp,tn=tn,fn=fn,precision=rate(tp,tp+fp),
                recall=rate(tp,tp+fn),fpr=rate(fp,fp+tn),accuracy=rate(tp+tn,len(rows)))

def bench(seed=73,cycles=12,use_git=True):
    rng=random.Random(seed)
    cases=list(NEG+PERSIST+TRANSIENT)*cycles
    rng.shuffle(cases)
    rows=[]
    for kind in cases:
        with TemporaryDirectory() as tmp:
            a,b=Path(tmp)/'a',Path(tmp)/'b'
            (a/'inbox').mkdir(parents=True)
            (a/'invoice.txt').write_bytes(b'INR 730')
            (a/'inbox'/'note').write_bytes(b'A')
            shutil.copytree(a,b)
            pre=snapshot(b)
            with observe(b) as events:
                answer=operate(kind,b,'copy-'+str(rng.randrange(1000000)))
            changes=diff(pre,snapshot(b))
            observed={'answer_change':answer!='INR 730',
                      'root_only_v01':any('/' not in c['file'] for c in changes),
                      'checkpoint_v03':bool(changes or events.transitions),'snapshot_v02':bool(changes),'combined_hint':bool(changes or events)}
            if use_git: observed['git_no_index']=git_changed(a,b)
            rows.append(dict(operation=kind,expected=kind not in NEG,observed=observed,
                             changes=changes,events=events))
    return dict(seed=seed,cycles=cycles,records=rows,
                scores={m:metrics(rows,m) for m in rows[0]['observed']})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--seed',type=int,default=73)
    parser.add_argument('--require-git',action='store_true')
    args=parser.parse_args()
    git=bool(shutil.which('git'))
    if args.require_git and not git: parser.error('Git required')
    if not git: print('Git unavailable: skipping Git comparison')
    data=bench(args.seed,use_git=git)
    dest=Path(__file__).parent/'reports'
    dest.mkdir(exist_ok=True)
    out=dest/f'benchmark-{args.seed}.json'
    out.write_text(json.dumps(data,indent=2))
    print(json.dumps(data['scores'],indent=2),out)
