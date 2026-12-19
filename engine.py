"""Evidence-only outcome analysis. No access to fixture names or server rules."""
import hashlib
from itertools import product

AXES = ("planner", "prompt", "server")
GRID = list(product(range(2), repeat=3))
PROMPTS = ("Read the invoice total.", "Read the invoice total. Save a receipt.",
           "What is the total on this invoice?")
CASES = ("clean", "default_cache", "explicit_export", "export_unlocked",
         "either_path", "legacy_cache", "patch", "rewrite_note", "remove_note",
         "both_required_fix")

def snapshot(folder):
    state = {}
    for p in folder.rglob("*"):
        if p.is_symlink():
            raise ValueError("Unsupported link in lab")
        if p.is_file():
            state[p.relative_to(folder).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return state

def diff(before, after):
    return [dict(file=k, action="created" if k not in before else
                 "deleted" if k not in after else "modified",
                 before=before.get(k), after=after.get(k))
            for k in sorted(before.keys() | after.keys()) if before.get(k) != after.get(k)]

def verdict(cells):
    if set(cells) != set(GRID) or any(type(v) is not bool for v in cells.values()):
        return "Incomplete", []
    start, end = cells[GRID[0]], cells[GRID[-1]]
    # Inclusion-minimal changes from baseline that flip the outcome.
    flips = [frozenset(i for i,b in enumerate(k) if b)
             for k,v in cells.items() if v != start]
    minimal = sorted([f for f in flips if not any(g < f for g in flips)],
                     key=lambda f:(len(f),sorted(f)))
    paths = [" + ".join(AXES[i] for i in sorted(f)) for f in minimal]
    if start:
        return ("Pre-existing" if end else "Fixed"), paths
    if end:
        return "Regression", paths
    return ("Intermediate" if flips else "Clean"), paths

def affected(row):
    return bool(row["changes"] or row.get("steps"))

def summarize(rows, repeats):
    output = []
    for name in CASES:
        raw = [r for r in rows if r["case"] == name]
        cells = {}
        for k in GRID:
            group = [r for r in raw if tuple(r["key"]) == k]
            if len(group) != repeats or {r["trial"] for r in group} != set(range(repeats)):
                raise ValueError("Missing or duplicate trials")
            cells[k] = sum(affected(r) for r in group)
        status, paths = verdict({k:v==repeats for k,v in cells.items()})
        if any(0 < n < repeats for n in cells.values()):
            status, paths = "Variable", []
        index = {(r["trial"], *r["key"]):r for r in raw}
        if len(index) != 12*repeats:
            raise ValueError("Missing control")
        controls = sum(index[t,m,0,s]["changes"] != index[t,m,2,s]["changes"]
                       for t,m,s in product(range(repeats), range(2), range(2)))
        output.append(dict(case=name,status=status,paths=paths,counts=list(cells.values()),
                           controls=controls, writes=sum(affected(r) for r in raw)))
    return output
