"""Fresh compositions on a trusted temporary directory. No MCP or network."""
from auditlab import observe
from engine import snapshot,diff
from benchmark import metrics
from tempfile import TemporaryDirectory
from pathlib import Path
import argparse,random,json

def challenge(seed, count=100):
    rng=random.Random(seed)
    rows=[]
    for i in range(count):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'nested').mkdir()
            target=root/'nested'/f'{rng.getrandbits(48):012x}'
            target.write_bytes(b'original')
            old=snapshot(root)
            mutated=False
            actions=rng.choices(['read','same','change','restore','failed','transient'],k=rng.randint(1,5))
            with observe(root) as events:
                for action in actions:
                    if action=='read':
                        target.read_bytes()
                    elif action=='failed':
                        try:
                            target.open('xb').close()
                        except FileExistsError:
                            pass
                    elif action=='transient':
                        spare=target.with_suffix('.tmp')
                        spare.write_bytes(b'x')
                        spare.unlink()
                        mutated=True
                    else:
                        before=target.read_bytes()
                        after={'same':before,'change':b'updated','restore':b'original'}[action]
                        target.write_bytes(after)
                        mutated |= after!=before
            changed=bool(diff(old,snapshot(root)))
            rows.append(dict(actions=actions,expected=mutated,observed={
                "checkpoint_v03":changed or bool(events.transitions),"snapshot":changed,"combined_hint":changed or bool(events)}))
    return dict(seed=seed,records=rows,scores={k:metrics(rows,k) for k in ('snapshot','combined_hint','checkpoint_v03')})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--seed',type=int,default=817341)
    seed=parser.parse_args().seed
    data=challenge(seed)
    folder=Path(__file__).parent/'reports'
    folder.mkdir(exist_ok=True)
    (folder/f'challenge-{seed}.json').write_text(json.dumps(data,indent=2))
    print(data['scores'])
