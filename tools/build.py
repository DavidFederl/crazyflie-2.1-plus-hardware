import json, os, sys
import kisch, footprints
kisch.FOOTPRINT_FN = footprints.footprint_for
import cflib, design
from kisch import PROJECT

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
fail = False
for sh in design.SHEETS:
    sh.route()
    ov = sh.check_overlaps()
    for a, b in ov:
        print("OVERLAP %-10s %-28s %s" % (sh.name, a, b))
for sh in design.SHEETS:
    with open(os.path.join(OUT, sh.filename), "w") as f:
        f.write(sh.render(is_root=(sh is design.root)))
with open(os.path.join(OUT, "Crazyflie.kicad_sym"), "w") as f:
    f.write(cflib.library_text())
footprints.write_library(OUT)
with open(os.path.join(OUT, "sym-lib-table"), "w") as f:
    f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "Crazyflie") (type "KiCad") (uri "${KIPRJMOD}/Crazyflie.kicad_sym") (options "") (descr "Crazyflie 2.1+ project symbols"))\n)\n')
# expected connectivity for verification
exp = {}
for sh in design.SHEETS:
    for (ref, pin), net in sh.expected.items():
        if net == "NC":
            key = ("NC", ref, pin)
        elif net in kisch.POWER_NETS:
            key = ("PWR", net)
        elif sh is not design.root and net in sh.hier:
            key = ("root", net)
        else:
            key = (sh.name, net.lstrip("~"))
        exp.setdefault("|".join(key), []).append("%s.%s" % (ref, pin))
json.dump(exp, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "expected.json"), "w"), indent=1)
print("written", OUT)
