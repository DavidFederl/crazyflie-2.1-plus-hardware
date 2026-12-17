"""Compare KiCad-exported netlist connectivity against the transcribed design."""
import json, subprocess, sys
sys.path.insert(0, ".")
from sexp import parse, find, find1
sch, exp_path = sys.argv[1], sys.argv[2]
import tempfile, os
out = os.path.join(tempfile.mkdtemp(), "net.kicad_net")
subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, sch],
               check=True, capture_output=True)
root = parse(open(out).read())
nets = find1(root, "nets")
got = {}
for n in find(nets, "net"):
    name = find1(n, "name")[1]
    pins = sorted("%s.%s" % (find1(nd, "ref")[1], find1(nd, "pin")[1]) for nd in find(n, "node"))
    got[name] = pins
exp = json.load(open(exp_path))
gs = {frozenset(v): k for k, v in got.items()}
es = {}
for k, v in exp.items():
    if k.startswith("NC|"):
        continue
    es[frozenset(v)] = k
ok = True
for s, k in es.items():
    if s not in gs:
        ok = False
        # find best match
        cand = [(len(s & g), gk, sorted(g)) for g, gk in gs.items() if s & g]
        print("MISMATCH expected", k, sorted(s))
        for c in cand:
            print("     got", c[1], c[2])
# NC pins must be alone
for k, v in exp.items():
    if k.startswith("NC|"):
        p = v[0]
        for g, gk in gs.items():
            if p in g and len(g) > 1:
                ok = False
                print("NC pin connected:", p, gk)
extra = [gk for g, gk in gs.items() if g not in es and len(g) > 1]
for e in extra:
    print("EXTRA net in KiCad:", e, got[e])
print("nets expected:", len(es), "kicad:", len(got), "->", "OK" if ok and not extra else "FAIL")
# show net names for named nets
