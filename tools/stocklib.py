"""Load symbols from the installed KiCad stock libraries, flattening `extends`."""
import copy
import os
from sexp import parse, find, find1, Str

SYMDIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
_cache = {}


def _lib(name):
    if name not in _cache:
        with open(os.path.join(SYMDIR, name + ".kicad_sym")) as f:
            root = parse(f.read())
        _cache[name] = {s[1]: s for s in find(root, "symbol")}
    return _cache[name]


def load(lib_id):
    """Return the flattened symbol s-expr renamed to lib_id (e.g. 'Device:R')."""
    lib, name = lib_id.split(":")
    syms = _lib(lib)
    sym = copy.deepcopy(syms[name])
    ext = find1(sym, "extends")
    if ext:
        parent = load(lib + ":" + ext[1])
        pname = parent[1].split(":")[1]
        new = [x for x in parent if not (isinstance(x, list) and x and x[0] == "property")]
        # child's properties override
        props = {p[1]: p for p in find(parent, "property")}
        for p in find(sym, "property"):
            props[p[1]] = p
        body = [x for x in new[2:] if not (isinstance(x, list) and x[0] == "symbol")]
        units = [x for x in new if isinstance(x, list) and x[0] == "symbol"]
        for u in units:
            u[1] = Str(u[1].replace(pname, name, 1))
        sym = ["symbol", Str(name)] + body + list(props.values()) + units
    sym[1] = Str(lib_id)
    return sym


def pins(sym):
    """Return {number: dict(x, y, angle, length, name, type)} in library coords (Y up)."""
    out = {}
    for u in find(sym, "symbol"):
        parts = u[1].rsplit("_", 2)
        unit, style = int(parts[1]), int(parts[2])
        if unit not in (0, 1) or style not in (0, 1):
            continue
        for p in find(u, "pin"):
            at = find1(p, "at")
            num = find1(p, "number")[1]
            out[str(num)] = dict(x=float(at[1]), y=float(at[2]), angle=int(float(at[3])),
                                 length=float(find1(p, "length")[1]),
                                 name=str(find1(p, "name")[1]), type=p[1])
    return out


def bbox(sym):
    xs, ys = [], []

    def walk(n):
        if not isinstance(n, list):
            return
        if n and n[0] in ("xy", "start", "end", "center", "mid") and len(n) >= 3:
            try:
                xs.append(float(n[1])); ys.append(float(n[2]))
            except ValueError:
                pass
        if n and n[0] == "property":
            return
        for c in n:
            walk(c)
    for u in find(sym, "symbol"):
        walk(u)
    for p in pins(sym).values():
        xs.append(p["x"]); ys.append(p["y"])
    if not xs:
        return (-1, -1, 1, 1)
    return (min(xs), min(ys), max(xs), max(ys))


if __name__ == "__main__":
    import sys
    for lid in sys.argv[1:]:
        s = load(lid)
        print(lid, "bbox", bbox(s))
        for k, v in sorted(pins(s).items()):
            print("   ", k, v)
        for p in find(s, "property"):
            print("    prop", p[1], p[2], find1(p, "at"))
