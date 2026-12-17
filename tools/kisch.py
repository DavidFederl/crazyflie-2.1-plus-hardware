"""Tiny KiCad schematic writer: symbols + stub wires + labels / power symbols."""
import copy
import math
import uuid as _uuid

from sexp import Str, dump, find, find1
import stocklib

NS = _uuid.UUID("6f1c9d3e-1b0a-4a5e-9a51-c0ffee21b1a5")
PROJECT = "crazyflie_2.1_plus"
GRID = 1.27
POWER_NETS = {}          # net name -> lib_id of power symbol
CHAR_W = 1.05            # approx. text width per char at 1.27 mm font
FOOTPRINT_FN = None      # ref -> footprint lib id


def uid(*parts):
    return str(_uuid.uuid5(NS, "/".join(str(p) for p in parts)))


def r(v):
    v = round(v / 0.01) * 0.01
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def xform(x, y, rot, mirror=False):
    """Lib coords (Y up) -> schematic offset (Y down) for rotation rot (deg, CCW)."""
    sx, sy = x, (y if mirror else -y)
    a = math.radians(rot)
    c, s = round(math.cos(a)), round(math.sin(a))
    # CCW rotation on screen (Y down)
    return (sx * c + sy * s, -sx * s + sy * c)


def font(size=1.27, justify=None, hide=False, bold=False):
    f = ["font", ["size", r(size), r(size)]]
    if bold:
        f.append(["bold", "yes"])
    e = ["effects", f]
    if justify:
        e.append(["justify"] + justify.split())
    if hide:
        e.append(["hide", "yes"])
    return e


class Library:
    def __init__(self):
        self.syms = {}      # lib_id -> sexpr (renamed)

    def add(self, lib_id, sexpr=None):
        if lib_id not in self.syms:
            self.syms[lib_id] = sexpr if sexpr is not None else stocklib.load(lib_id)
        return self.syms[lib_id]

    def get(self, lib_id):
        return self.add(lib_id)


LIB = Library()


class Sheet:
    def __init__(self, name, filename, title, paper="A3", comments=(), page="1"):
        self.name, self.filename, self.title, self.paper = name, filename, title, paper
        self.comments = comments
        self.items = []         # sexpr items (wires, labels, ...)
        self.symbols = []       # (sexpr) placed symbols
        self.used_libs = set()
        self.hier = {}          # hierarchical label name -> shape
        self.sheets = []        # child sheet symbols
        self.uuid = uid("sheet", filename)
        self.path = None        # instance path, set by project
        self.boxes = []         # (ref, x0, y0, x1, y1) for overlap checks
        self.pwr_count = 0
        self.points = {}        # connection point -> net (sanity check)
        self.expected = {}      # (ref, pin) -> net
        self.wnets = {}         # wired net name -> [points]
        self.route_mode = {}    # wired net -> 'hv' | 'vh'
        self.segs = []          # (net, x0, y0, x1, y1)

    # ---- primitives -------------------------------------------------
    def wire(self, x0, y0, x1, y1):
        self.items.append(["wire", ["pts", ["xy", r(x0), r(y0)], ["xy", r(x1), r(y1)]],
                           ["stroke", ["width", "0"], ["type", "default"]],
                           ["uuid", Str(uid(self.filename, "w", x0, y0, x1, y1))]])

    def junction(self, x, y):
        self.items.append(["junction", ["at", r(x), r(y)], ["diameter", "0"],
                           ["color", "0", "0", "0", "0"], ["uuid", Str(uid(self.filename, "j", x, y))]])

    def no_connect(self, x, y):
        self.items.append(["no_connect", ["at", r(x), r(y)], ["uuid", Str(uid(self.filename, "nc", x, y))]])

    def text(self, x, y, s, size=1.27, bold=False, color=None):
        self.items.append(["text", Str(s), ["exclude_from_sim", "no"], ["at", r(x), r(y), "0"],
                           font(size, "left top", bold=bold), ["uuid", Str(uid(self.filename, "t", x, y, s))]])

    def rect(self, x0, y0, x1, y1, dash=True):
        self.items.append(["rectangle", ["start", r(x0), r(y0)], ["end", r(x1), r(y1)],
                           ["stroke", ["width", "0"], ["type", "dash" if dash else "default"]],
                           ["fill", ["type", "none"]], ["uuid", Str(uid(self.filename, "rect", x0, y0))]])

    def _note_point(self, x, y, net, what):
        k = (round(x, 2), round(y, 2))
        if k in self.points and self.points[k] != net:
            raise RuntimeError("%s: point %s used by %s and %s (%s)" % (self.filename, k, self.points[k], net, what))
        self.points[k] = net

    def label(self, x, y, name, d):
        """Local or hierarchical label at (x,y); body extends in direction d (dx,dy)."""
        ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
        just = "left bottom" if ang in (0, 90) else "right bottom"
        self._note_point(x, y, name, "label")
        if name in self.hier:
            just = "left" if ang in (0, 90) else "right"
            self.items.append(["hierarchical_label", Str(name), ["shape", self.hier[name]],
                               ["at", r(x), r(y), str(ang)], font(1.27, just),
                               ["uuid", Str(uid(self.filename, "hl", x, y, name))]])
            extra = 2.0
        else:
            self.items.append(["label", Str(name), ["at", r(x), r(y), str(ang)], font(1.27, just),
                               ["uuid", Str(uid(self.filename, "l", x, y, name))]])
            extra = 0
        L = len(name) * CHAR_W + extra
        x1, y1 = x + d[0] * L, y + d[1] * L
        w = 1.4
        if d[0]:
            self.boxes.append(("label " + name, min(x, x1), y - w, max(x, x1), y + 0.2))
        else:
            self.boxes.append(("label " + name, x - w, min(y, y1), x + 0.2, max(y, y1)))

    # ---- symbols ----------------------------------------------------
    def place(self, ref, lib_id, value, x, y, rot=0, nets=None, dnp=False, fields=None,
              stub=2.54, ref_at=None, val_at=None, in_bom=True, on_board=True, hide_value=False,
              group_power=True, mirror=False):
        sym = LIB.get(lib_id)
        self.used_libs.add(lib_id)
        is_pwr = find1(sym, "power") is not None
        pins = stocklib.pins(sym)
        nets = dict(nets or {})
        for pn in pins:
            if pn not in nets:
                raise RuntimeError("%s pin %s not assigned" % (ref, pn))
        for pn in nets:
            if pn not in pins:
                raise RuntimeError("%s has no pin %s" % (ref, pn))
        s_uuid = uid(self.filename, "sym", ref)
        node = ["symbol", ["lib_id", Str(lib_id)], ["at", r(x), r(y), str(rot)]] + \
               ([["mirror", "x"]] if mirror else []) + [["unit", "1"],
                ["exclude_from_sim", "no"], ["in_bom", "yes" if in_bom else "no"],
                ["on_board", "yes" if on_board else "no"], ["dnp", "yes" if dnp else "no"],
                ["uuid", Str(s_uuid)]]
        # properties
        lib_props = {p[1]: p for p in find(sym, "property")}
        bx0, by0, bx1, by1 = stocklib.bbox(sym)
        corners = [xform(bx0, by0, rot, mirror), xform(bx1, by1, rot, mirror)]
        X0 = x + min(c[0] for c in corners); X1 = x + max(c[0] for c in corners)
        Y0 = y + min(c[1] for c in corners); Y1 = y + max(c[1] for c in corners)
        self.boxes.append((ref, X0, Y0, X1, Y1))
        fields = dict(fields or {})
        if FOOTPRINT_FN and not is_pwr and "Footprint" not in fields:
            fields["Footprint"] = FOOTPRINT_FN(ref)
        props = [("Reference", ref), ("Value", value)]
        for k in ("Footprint", "Datasheet", "Description"):
            v = lib_props[k][2] if k in lib_props else ""
            props.append((k, (fields or {}).get(k, v)))
        for k, v in (fields or {}).items():
            if k not in ("Footprint", "Datasheet", "Description"):
                props.append((k, v))
        for i, (k, v) in enumerate(props):
            if k == "Reference" and ref_at is not None:
                px, py, just = ref_at
                eff = font(1.27, just)
            elif k == "Value" and val_at is not None:
                px, py, just = val_at
                eff = font(1.27, just, hide=hide_value)
            elif k in lib_props and k in ("Reference", "Value"):
                at = find1(lib_props[k], "at")
                ox, oy = xform(float(at[1]), float(at[2]), rot)
                px, py = x + ox, y + oy
                eff = font(1.27, None, hide=(k == "Value" and hide_value) or is_pwr and k == "Reference")
            else:
                px, py = x, y
                eff = font(1.27, None, hide=True)
            if k == "Reference" and is_pwr:
                eff = font(1.27, None, hide=True)
            fang = "90" if rot in (90, 270) else "0"
            node.append(["property", Str(k), Str(v), ["at", r(px), r(py), fang], eff])
            if k in ("Reference", "Value") and not (k == "Value" and hide_value):
                L = len(str(v)) * CHAR_W
                if eff and len(eff) > 2 and eff[2][0] == "justify" and "left" in eff[2]:
                    self.boxes.append((ref + "." + k, px, py - 1.3, px + L, py + 0.2))
                elif eff and len(eff) > 2 and eff[2][0] == "justify" and "right" in eff[2]:
                    self.boxes.append((ref + "." + k, px - L, py - 1.3, px, py + 0.2))
                elif not is_pwr or k == "Value":
                    self.boxes.append((ref + "." + k, px - L / 2, py - 0.7, px + L / 2, py + 0.7))
        for pn in sorted(pins, key=lambda s: (len(s), s)):
            node.append(["pin", Str(pn), ["uuid", Str(uid(self.filename, ref, "pin", pn))]])
        node.append(["instances", ["project", Str(PROJECT),
                                   ["path", Str(self.path), ["reference", Str(ref)], ["unit", "1"]]]])
        self.symbols.append(node)

        if is_pwr:
            return
        # connections
        done = {}
        conns = []
        for pn, p in pins.items():
            net = nets[pn]
            self.expected[(ref, pn)] = net
            ox, oy = xform(p["x"], p["y"], rot, mirror)
            px, py = x + ox, y + oy
            key = (round(px, 2), round(py, 2))
            if key in done:
                if done[key] != net:
                    raise RuntimeError("%s: stacked pins with different nets" % ref)
                continue
            done[key] = net
            a = math.radians(p["angle"])
            # direction from pin end toward body (screen), then stub goes the other way
            bx, by = xform(math.cos(a), math.sin(a), rot, mirror)
            d = (-int(round(bx)), -int(round(by)))
            conns.append((px, py, d, net, ref + "." + pn))
        # group adjacent pins on one side sharing a power net onto a short bus
        grouped = set()
        if group_power:
            from collections import defaultdict
            side = defaultdict(list)
            for c in conns:
                if c[3] in POWER_NETS and c[2][1] == 0:
                    side[(c[2], c[3], round(c[0], 2))].append(c)
            for (d, net, _), lst in side.items():
                lst.sort(key=lambda c: c[1])
                runs, cur = [], [lst[0]]
                for c in lst[1:]:
                    if abs(c[1] - cur[-1][1] - 2.54) < 0.01:
                        cur.append(c)
                    else:
                        runs.append(cur); cur = [c]
                runs.append(cur)
                for run in runs:
                    if len(run) < 2:
                        continue
                    sx = run[0][0] + d[0] * stub
                    for c in run:
                        grouped.add(c)
                        self.wire(c[0], c[1], sx, c[1])
                        self.segs.append((net, c[0], c[1], sx, c[1]))
                        self._note_point(c[0], c[1], net, c[4])
                    y0, y1 = run[0][1], run[-1][1]
                    self.wire(sx, y0, sx, y1)
                    self.segs.append((net, sx, y0, sx, y1))
                    for c in run[1:-1]:
                        self.junction(sx, c[1])
                    # one power symbol at the end of the run (GND: bottom, supplies: top)
                    if net == "GND":
                        self.wire(sx, y1, sx + d[0] * 2.54, y1)
                        self.segs.append((net, sx, y1, sx + d[0] * 2.54, y1))
                        self.junction(sx, y1)
                        self.power(net, sx + d[0] * 2.54, y1, d)
                    else:
                        self.wire(sx, y0, sx + d[0] * 2.54, y0)
                        self.segs.append((net, sx, y0, sx + d[0] * 2.54, y0))
                        self.junction(sx, y0)
                        self.power(net, sx + d[0] * 2.54, y0, d)
        for c in conns:
            if c not in grouped:
                self.connect(c[0], c[1], c[2], c[3], stub, c[4])

    def connect(self, px, py, d, net, stub=2.54, what=""):
        if net is None:
            return
        if net == "NC":
            self.no_connect(px, py)
            return
        sx, sy = px + d[0] * stub, py + d[1] * stub
        if net.startswith("~"):
            name = net[1:]
            self._note_point(px, py, net, what)
            if stub:
                self.wire(px, py, sx, sy)
                self.segs.append((net, px, py, sx, sy))
            self.wnets.setdefault(name, []).append((sx, sy))
            return
        if stub:
            self.wire(px, py, sx, sy)
            self.segs.append((net, px, py, sx, sy))
        self._note_point(px, py, net, what)
        if net in POWER_NETS:
            self.power(net, sx, sy, d)
        else:
            self.label(sx, sy, net, d)

    def power(self, net, x, y, d=(0, -1)):
        lib_id = POWER_NETS[net]
        self._note_point(x, y, net, "power")
        sym = LIB.get(lib_id)
        gnd = net == "GND"
        # default body direction: GND -> down, supplies -> up
        want = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270} if gnd else \
               {(0, -1): 0, (0, 1): 180, (1, 0): 270, (-1, 0): 90}
        rot = want[d]
        self.pwr_count += 1
        ref = "#PWR%s%03d" % (self.name[:1].upper(), self.pwr_count)
        if lib_id == "power:PWR_FLAG":
            ref = "#FLG%s%03d" % (self.name[:1].upper(), self.pwr_count)
        # value text position: beyond the symbol body
        dist = 3.81 if gnd else 3.3
        vx, vy = x + d[0] * dist, y + d[1] * dist
        if d[0]:
            vx += d[0] * len(net) * CHAR_W / 2
        self.place(ref, lib_id, net if lib_id != "power:PWR_FLAG" else "PWR_FLAG", x, y, rot,
                   nets={"1": net}, val_at=(vx, vy, None))

    def flag(self, net, x, y):
        """PWR_FLAG + power symbol pair joined by a short wire (column at x, starting at y)."""
        self.pwr_count += 1
        ref = "#FLG%s%03d" % (self.name[:1].upper(), self.pwr_count)
        if net == "GND":
            self.place(ref, "power:PWR_FLAG", "PWR_FLAG", x, y, 0, nets={"1": net}, val_at=(x, y - 3.81, None))
            self.wire(x, y, x, y + 5.08)
            self.power(net, x, y + 5.08, (0, 1))
        else:
            self.power(net, x, y, (0, -1))
            self.wire(x, y, x, y + 5.08)
            self.place(ref, "power:PWR_FLAG", "PWR_FLAG", x, y + 5.08, 180, nets={"1": net},
                       val_at=(x, y + 9.53, None))

    # ---- child sheets ------------------------------------------------
    def child(self, sheet, x, y, w, h, left=(), right=(), page="2"):
        """left/right: list of (name, shape) or None gaps."""
        node = ["sheet", ["at", r(x), r(y)], ["size", r(w), r(h)], ["exclude_from_sim", "no"],
                ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"], ["fields_autoplaced", "yes"],
                ["stroke", ["width", "0.1524"], ["type", "solid"]],
                ["fill", ["color", "0", "0", "0", "0.0000"]],
                ["uuid", Str(sheet.uuid)],
                ["property", Str("Sheetname"), Str(sheet.name), ["at", r(x), r(y - 0.7), "0"],
                 font(1.27, "left bottom")],
                ["property", Str("Sheetfile"), Str(sheet.filename), ["at", r(x), r(y + h + 0.6), "0"],
                 font(1.27, "left top")]]
        self.boxes.append(("sheet " + sheet.name, x, y - 2, x + w, y + h + 2))
        for side, lst in (("L", left), ("R", right)):
            for i, it in enumerate(lst):
                if it is None:
                    continue
                name, shape = it
                py = y + 2.54 * (i + 1)
                px = x if side == "L" else x + w
                ang = 180 if side == "L" else 0
                node.append(["pin", Str(name), shape, ["at", r(px), r(py), str(ang)],
                             ["uuid", Str(uid(self.filename, "sp", sheet.name, name))],
                             font(1.27, "left" if side == "L" else "right")])
                d = (-1, 0) if side == "L" else (1, 0)
                self.connect(px, py, d, name, 2.54, "sheetpin " + name)
        node.append(["instances", ["project", Str(PROJECT),
                                   ["path", Str(self.path), ["page", Str(page)]]]])
        self.sheets.append(node)
        sheet.path = self.path + "/" + sheet.uuid

    def route(self):
        from collections import Counter
        for name, pts in self.wnets.items():
            net = "~" + name
            mode = self.route_mode.get(name, "hv")
            segs = []
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                c = (x1, y0) if mode == "hv" else (x0, y1)
                for a, b in (((x0, y0), c), (c, (x1, y1))):
                    if abs(a[0] - b[0]) > 1e-6 or abs(a[1] - b[1]) > 1e-6:
                        segs.append((a, b))
            for a, b in segs:
                self.wire(a[0], a[1], b[0], b[1])
                self.segs.append((net, a[0], a[1], b[0], b[1]))
                self._note_point(a[0], a[1], net, "route")
                self._note_point(b[0], b[1], net, "route")
            # junctions: endpoints shared by >=3 wire ends (incl. stubs)
            cnt = Counter()
            for n, x0, y0, x1, y1 in self.segs:
                if n == net:
                    cnt[(round(x0, 2), round(y0, 2))] += 1
                    cnt[(round(x1, 2), round(y1, 2))] += 1
            for p, c in cnt.items():
                if c >= 3:
                    self.junction(*p)
        self.check_segments()

    def check_segments(self):
        """Fail if any wire segment passes over a connection point of another net."""
        def on(seg, p):
            _, x0, y0, x1, y1 = seg
            if abs(x0 - x1) < 1e-6:
                return abs(p[0] - x0) < 1e-6 and min(y0, y1) - 1e-6 <= p[1] <= max(y0, y1) + 1e-6
            if abs(y0 - y1) < 1e-6:
                return abs(p[1] - y0) < 1e-6 and min(x0, x1) - 1e-6 <= p[0] <= max(x0, x1) + 1e-6
            return False
        errs = []
        for seg in self.segs:
            for p, n in self.points.items():
                if n != seg[0] and on(seg, p):
                    errs.append("%s: wire of %s touches point %s of %s" % (self.filename, seg[0], p, n))
        for i, a in enumerate(self.segs):
            for b in self.segs[i + 1:]:
                if a[0] == b[0]:
                    continue
                for p in ((a[1], a[2]), (a[3], a[4])):
                    if on(b, p):
                        errs.append("%s: wire end of %s on wire of %s at %s" % (self.filename, a[0], b[0], p))
        if errs:
            raise RuntimeError("\n".join(sorted(set(errs))[:40]))

    # ---- output ------------------------------------------------------
    def check_overlaps(self):
        bad = []
        b = self.boxes
        for i in range(len(b)):
            for j in range(i + 1, len(b)):
                n1, a0, a1, a2, a3 = b[i]
                n2, c0, c1, c2, c3 = b[j]
                if n1.split(".")[0] == n2.split(".")[0]:
                    continue
                if a0 < c2 - 0.05 and c0 < a2 - 0.05 and a1 < c3 - 0.05 and c1 < a3 - 0.05:
                    if n1.startswith("#") or n2.startswith("#"):
                        continue
                    bad.append((n1, n2))
        return bad

    def render(self, is_root=False):
        tb = ["title_block", ["title", Str(self.title)], ["date", Str("2018-12-07")],
              ["rev", Str("B")], ["company", Str("Bitcraze AB")]]
        for i, c in enumerate(self.comments):
            tb.append(["comment", str(i + 1), Str(c)])
        libsyms = ["lib_symbols"] + [copy.deepcopy(LIB.syms[k]) for k in sorted(self.used_libs)]
        root = ["kicad_sch", ["version", "20250114"], ["generator", Str("eeschema")],
                ["generator_version", Str("9.0")], ["uuid", Str(self.uuid)], ["paper", Str(self.paper)],
                tb, libsyms] + self.items + self.symbols + self.sheets
        if is_root:
            root.append(["sheet_instances", ["path", Str("/"), ["page", Str("1")]]])
        root.append(["embedded_fonts", "no"])
        return dump(root) + "\n"
