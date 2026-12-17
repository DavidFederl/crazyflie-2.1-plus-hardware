"""Negotiated-congestion grid router for crazyflie_2.1_plus.kicad_pcb (run with KiCad's python).

* 0.05 mm grid, 8-direction moves (0/45/90 degree tracks), through vias.
* Signal layers F.Cu, In1.Cu, In2.Cu, B.Cu; GND is poured on all layers after routing.
* Every SMD GND pad gets a short stub to a stitching via (connects the GND pours of all layers).
* PathFinder-style rip-up and reroute: nets may overlap during the search; overlaps get
  more expensive each iteration (present + history cost) until a legal solution remains.
* Removes existing tracks/vias first, writes the result, re-pours zones.

usage: route_negotiate.py <board.kicad_pcb> [max_iterations]
"""
import heapq
import math
import sys
import time
from array import array

import pcbnew

PCB = sys.argv[1]
MAXIT = int(sys.argv[2]) if len(sys.argv) > 2 else 40
DUMP = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
DIAG = int(sys.argv[5]) if len(sys.argv) > 5 else 0
DUMP_STOP = int(sys.argv[4]) if len(sys.argv) > 4 else 999
MM, TO = pcbnew.FromMM, pcbnew.ToMM
T0 = time.time()


def log(*a):
    print("[%5.0fs]" % (time.time() - T0), *a, flush=True)


board = pcbnew.LoadBoard(PCB)
if "--keep-tracks" not in sys.argv:
    for t in list(board.GetTracks()):
        board.Remove(t)

RES = 0.05
X0 = Y0 = 70.0
N = 1200
NN = N * N
ONLY_GND = "--gnd-fanout-only" in sys.argv
NO_RIP = "--no-rip" in sys.argv
if board.GetCopperLayerCount() == 6:
    LAYERS = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
    RL = [0, 2, 3, 5]                # In1 / In4 are GND planes
else:
    LAYERS = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
    RL = [0, 2, 3]                   # In1 is the GND plane
ALL = list(range(len(LAYERS)))
CLR = 0.1
MARGIN = 0.005
VIA_D, VIA_DRILL = 0.35, 0.15
FREE, BLOCK = -1, -2

POWER = {"+BATT", "VCOM", "/VUSB", "/VCOM_EXP", "Net-(D3-A)", "Net-(D4-A)", "Net-(D5-A)", "Net-(D6-A)"}
W_SIG, W_PWR = 0.1, 0.2


def width_of(name):
    return W_PWR if name in POWER else W_SIG


def disc(r):
    k = int(math.ceil(r / RES))
    return [(dx, dy) for dx in range(-k, k + 1) for dy in range(-k, k + 1) if (dx * dx + dy * dy) * RES * RES <= r * r + 1e-12]


def centre(ix, iy):
    return X0 + (ix + 0.5) * RES, Y0 + (iy + 0.5) * RES


def cellof(x, y):
    return int((x - X0) / RES), int((y - Y0) / RES)


def layers_of(item):
    if isinstance(item, pcbnew.PAD) and item.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
        return list(ALL)
    return [i for i, l in enumerate(LAYERS) if item.IsOnLayer(l)]


# ------------------------------------------------------------------ static obstacle maps
# keep-off radius from foreign pad copper to a track centre line (per width class) / via centre
R_STATIC = {W_SIG: W_SIG / 2 + CLR + MARGIN, W_PWR: W_PWR / 2 + CLR + MARGIN}
R_VIA_STATIC = VIA_D / 2 + CLR + MARGIN
smap = {w: [array("i", [FREE]) * NN for _ in LAYERS] for w in R_STATIC}
vmap = array("i", [FREE]) * NN            # via legality (all layers merged)


def put(m, k, net):
    v = m[k]
    if v == FREE:
        m[k] = net
    elif v != net:
        m[k] = BLOCK


pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
log("rasterising", len(pads), "pads")
for p in pads:
    net = p.GetNetCode() if p.GetNetCode() > 0 else -1000 - len(str(id(p)))
    ls = layers_of(p)
    bb = p.GetBoundingBox()
    rmax = max(max(R_STATIC.values()), R_VIA_STATIC)
    x0, y0 = cellof(TO(bb.GetLeft()) - rmax, TO(bb.GetTop()) - rmax)
    x1, y1 = cellof(TO(bb.GetRight()) + rmax, TO(bb.GetBottom()) + rmax)
    for iy in range(max(0, y0), min(N, y1 + 1)):
        for ix in range(max(0, x0), min(N, x1 + 1)):
            cx, cy = centre(ix, iy)
            pos = pcbnew.VECTOR2I(MM(cx), MM(cy))
            k = iy * N + ix
            if not p.HitTest(pos, MM(rmax)):
                continue
            for w, r in R_STATIC.items():
                if p.HitTest(pos, MM(r)):
                    for li in ls:
                        put(smap[w][li], k, net)
            if p.HitTest(pos, MM(R_VIA_STATIC)):
                put(vmap, k, net)

log("board edge / keep-outs")
edges = []
for d in board.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
        edges.append(((TO(d.GetStart().x), TO(d.GetStart().y)), (TO(d.GetEnd().x), TO(d.GetEnd().y))))
inside = bytearray(NN)
for iy in range(N):
    yy = Y0 + (iy + 0.5) * RES
    xs = sorted(a[0] + (yy - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in edges if (a[1] > yy) != (b[1] > yy))
    for a, b in zip(xs[0::2], xs[1::2]):
        i0, i1 = max(0, int((a - X0) / RES) + 1), min(N, int((b - X0) / RES) + 1)
        inside[iy * N + i0: iy * N + i1] = b"\x01" * max(0, i1 - i0)


def erode(src, r):
    """square erosion by r (conservative for a disc): separable run-length min filter"""
    k = int(math.ceil(r / RES))
    tmp = bytearray(NN)
    for iy in range(N):
        row = src[iy * N:(iy + 1) * N]
        ix = 0
        while ix < N:
            if row[ix]:
                j = ix
                while j < N and row[j]:
                    j += 1
                a, b = ix + k, j - k
                if b > a:
                    tmp[iy * N + a: iy * N + b] = b"\x01" * (b - a)
                ix = j
            else:
                ix += 1
    out = bytearray(NN)
    for ix in range(N):
        col = tmp[ix::N]
        iy = 0
        while iy < N:
            if col[iy]:
                j = iy
                while j < N and col[j]:
                    j += 1
                a, b = iy + k, j - k
                for y in range(a, b):
                    out[y * N + ix] = 1
                iy = j
            else:
                iy += 1
    return out


EDGE = 0.25
ok_trk = {w: erode(inside, EDGE + w / 2) for w in R_STATIC}
ok_via = erode(inside, EDGE + VIA_D / 2)
for z in board.Zones():
    if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
        bb = z.GetBoundingBox()
        x0, y0 = cellof(TO(bb.GetLeft()) - 0.3, TO(bb.GetTop()) - 0.3)
        x1, y1 = cellof(TO(bb.GetRight()) + 0.3, TO(bb.GetBottom()) + 0.3)
        for iy in range(max(0, y0), min(N, y1 + 1)):
            for ix in range(max(0, x0), min(N, x1 + 1)):
                k = iy * N + ix
                ok_via[k] = 0
                for w in ok_trk:
                    ok_trk[w][k] = 0
for w in R_STATIC:
    for li in ALL:
        m = smap[w][li]
        o = ok_trk[w]
        for k in range(NN):
            if not o[k]:
                m[k] = BLOCK
for k in range(NN):
    if not ok_via[k]:
        vmap[k] = BLOCK
KEEP = "--keep-tracks" in sys.argv
if KEEP:
    for t in board.GetTracks():
        net = t.GetNetCode()
        if isinstance(t, pcbnew.PCB_VIA):
            pts_ = [(t.GetPosition(), t.GetPosition())]
            half, ls = TO(t.GetWidth(pcbnew.F_Cu)) / 2, list(ALL)
        else:
            pts_ = [(t.GetStart(), t.GetEnd())]
            half, ls = TO(t.GetWidth()) / 2, [LAYERS.index(t.GetLayer())]
        for a, b in pts_:
            x0, y0, x1, y1 = TO(a.x), TO(a.y), TO(b.x), TO(b.y)
            L = math.hypot(x1 - x0, y1 - y0)
            n = max(1, int(L / (RES / 2)))
            for w, r in R_STATIC.items():
                for i in range(n + 1):
                    cx, cy = cellof(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)
                    for dx, dy in disc(half + r - w / 2 + w / 2):
                        jx, jy = cx + dx, cy + dy
                        if 0 <= jx < N and 0 <= jy < N:
                            for li in ls:
                                put(smap[w][li], jy * N + jx, net)
            for i in range(n + 1):
                cx, cy = cellof(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)
                for dx, dy in disc(half + R_VIA_STATIC):
                    jx, jy = cx + dx, cy + dy
                    if 0 <= jx < N and 0 <= jy < N:
                        put(vmap, jy * N + jx, net)
# keep-out areas embedded in footprints
for fp in board.GetFootprints():
    for z in fp.Zones():
        if not z.GetIsRuleArea():
            continue
        bb = z.GetBoundingBox()
        ols = z.Outline()
        zl = [i for i, l in enumerate(LAYERS) if z.IsOnLayer(l)]
        x0, y0 = cellof(TO(bb.GetLeft()) - 0.2, TO(bb.GetTop()) - 0.2)
        x1, y1 = cellof(TO(bb.GetRight()) + 0.2, TO(bb.GetBottom()) + 0.2)
        for iy in range(max(0, y0), min(N, y1 + 1)):
            for ix in range(max(0, x0), min(N, x1 + 1)):
                cx, cy = centre(ix, iy)
                p = pcbnew.VECTOR2I(MM(cx), MM(cy))
                k = iy * N + ix
                if z.GetDoNotAllowVias() and (ols.Contains(p) or ols.Collide(p, MM(VIA_D / 2 + 0.05))):
                    vmap[k] = BLOCK
                inside_z = ols.Contains(p) or ols.Collide(p, MM(W_PWR / 2 + 0.05))
                if not inside_z:
                    continue
                if z.GetDoNotAllowTracks():
                    for li in zl:
                        for w in smap:
                            smap[w][li][k] = BLOCK
# drilled holes: vias must keep 0.45 mm centre distance to any hole
HOLE_R = 0.45
hole_block = bytearray(NN)


def mark_hole(x, y, r=HOLE_R):
    for dx, dy in disc(r):
        ix, iy = cellof(x, y)
        jx, jy = ix + dx, iy + dy
        if 0 <= jx < N and 0 <= jy < N:
            hole_block[jy * N + jx] = 1


for p in pads:
    if p.HasHole():
        d = TO(max(p.GetDrillSize().x, p.GetDrillSize().y))
        mark_hole(TO(p.GetPosition().x), TO(p.GetPosition().y), HOLE_R + d / 2 - VIA_DRILL / 2)
for t in board.GetTracks():
    if isinstance(t, pcbnew.PCB_VIA):
        mark_hole(TO(t.GetPosition().x), TO(t.GetPosition().y))
log("static maps ready")

# ------------------------------------------------------------------ connections
netinfo = board.GetNetInfo()
gnd = board.FindNet("GND").GetNetCode()


def pad_cells(p):
    out = set()
    bb = p.GetBoundingBox()
    x0, y0 = cellof(TO(bb.GetLeft()), TO(bb.GetTop()))
    x1, y1 = cellof(TO(bb.GetRight()), TO(bb.GetBottom()))
    ls = [l for l in layers_of(p) if l in RL]
    for iy in range(max(0, y0), min(N, y1 + 1)):
        for ix in range(max(0, x0), min(N, x1 + 1)):
            cx, cy = centre(ix, iy)
            if p.HitTest(pcbnew.VECTOR2I(MM(cx), MM(cy)), 0):
                for li in ls:
                    out.add(li * NN + iy * N + ix)
    if not out:
        ix, iy = cellof(TO(p.GetPosition().x), TO(p.GetPosition().y))
        for li in ls:
            out.add(li * NN + iy * N + ix)
    return out


class Net:
    def __init__(self, code, name, groups):
        self.code, self.name, self.groups = code, name, groups      # groups: list of cell sets
        self.w = width_of(name)
        self.paths = []          # list of (path, end_via)
        self.marks = {m: set() for m in ("sig", "pwr", "via")}
        self.centre, self.vias = set(), set()
        self.failed = False


nets = {}
for p in pads:
    if p.GetNetCode() <= 0 or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
        continue
    nets.setdefault(p.GetNetCode(), []).append(p)
jobs = []
for code, ps in nets.items():
    name = netinfo.GetNetItem(code).GetNetname()
    if code == gnd:
        smd = [p for p in ps if layers_of(p) != ALL]
        jobs.append(Net(code, name, [pad_cells(p) for p in smd]))
        jobs[-1].fanout = True
        continue
    if len(ps) < 2:
        continue
    # pads that touch (stacked / overlapping) belong to one group
    groups = []
    for p in ps:
        c = pad_cells(p)
        for g in groups:
            if g & c:
                g |= c
                break
        else:
            groups.append(c)
    if len(groups) > 1:
        n = Net(code, name, groups)
        n.fanout = False
        jobs.append(n)
if ONLY_GND:
    jobs = [j for j in jobs if j.fanout]
elif "--keep-tracks" in sys.argv:
    jobs = [j for j in jobs if not j.fanout]          # GND already fanned out
log(len(jobs), "nets to route")

# ------------------------------------------------------------------ negotiation state
# occupancy, one map per "kind of thing being placed": signal track, power track, via.
# A net marks, in each map, every cell where the centre of that kind of object would
# violate clearance to the net's copper. Legality of a step = centre cell not marked by others.
KINDS = {"sig": W_SIG, "pwr": W_PWR, "via": VIA_D}
occ = {m: [array("H", [0]) * NN for _ in LAYERS] for m in KINDS}
hist = [array("f", [0.0]) * NN for _ in LAYERS]
pres_fac = 0.5
DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
WRONG = 1.8      # cost factor for moving against a layer's preferred direction
DIAG_COST = 1.15
PREF = {}
for i, li in enumerate(RL):
    horiz = (i % 2 == 0)
    PREF[li] = [(dx, dy, c * (DIAG_COST if dx and dy else (1.0 if (dy == 0) == horiz else WRONG))) for dx, dy, c in DIRS]
VIA_COST = 15.0
HW = 1.25          # weighted A* (faster, slightly sub-optimal)
_dcache = {}


def dsc(r):
    if r not in _dcache:
        _dcache[r] = disc(r)
    return _dcache[r]


def kind(net):
    return "pwr" if net.w == W_PWR else "sig"


def geometry(path, end_via):
    """centre-line states and via cells of a path"""
    centre_ = set(path)
    vias = set()
    for a_, b_ in zip(path, path[1:]):
        if a_ // NN != b_ // NN:
            vias.add(a_ % NN)
    if end_via and path:
        vias.add(path[-1] % NN)
    return centre_, vias


def marks_of(net, centre_, vias):
    out = {}
    for m, pw in KINDS.items():
        cells = set()
        d = dsc(round(net.w / 2 + CLR + MARGIN + pw / 2, 4))
        for s_ in centre_:
            li, k = s_ // NN, s_ % NN
            ix, iy = k % N, k // N
            base = li * NN
            for dx, dy in d:
                jx, jy = ix + dx, iy + dy
                if 0 <= jx < N and 0 <= jy < N:
                    cells.add(base + jy * N + jx)
        dv = dsc(round(VIA_D / 2 + CLR + MARGIN + pw / 2, 4))
        for k in vias:
            ix, iy = k % N, k // N
            for dx, dy in dv:
                jx, jy = ix + dx, iy + dy
                if 0 <= jx < N and 0 <= jy < N:
                    kk = jy * N + jx
                    for li in RL:
                        cells.add(li * NN + kk)
        out[m] = cells
    return out


def add_marks(net, mk, sign):
    for m, cells in mk.items():
        om = occ[m]
        for s_ in cells:
            om[s_ // NN][s_ % NN] += sign


def commit_path(net, path, end_via):
    c_, v_ = geometry(path, end_via)
    mk = marks_of(net, c_, v_)
    new = {m: mk[m] - net.marks[m] for m in KINDS}
    add_marks(net, new, +1)
    for m in KINDS:
        net.marks[m] |= new[m]
    net.centre |= c_
    net.vias |= v_


def rip(net):
    add_marks(net, net.marks, -1)
    net.marks = {m: set() for m in KINDS}
    net.centre, net.vias, net.paths = set(), set(), []


def others(net, m, s_):
    return occ[m][s_ // NN][s_ % NN] - (1 if s_ in net.marks[m] else 0)


MODE = {"hard": True}
SOFT_PEN = 300.0


def cell_cost(net, s_):
    o = others(net, kind(net), s_)
    if o <= 0:
        return 1.0
    if MODE["hard"]:
        return None
    return 1.0 + SOFT_PEN * o


def via_free(net, k):
    for li in RL:
        if others(net, "via", li * NN + k) > 0:
            return False
    return True


def astar(net, starts, goals, via_goal=False, margin=6.0, limit=400000):
    sm = smap[net.w]
    code = net.code
    pts = list(goals) + list(starts)
    xs = [(s % NN) % N for s in pts]
    ys = [(s % NN) // N for s in pts]
    m = int(margin / RES)
    bx0, bx1, by0, by1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    if goals:
        gx = [(s % NN) % N for s in goals]
        gy = [(s % NN) // N for s in goals]
        gx0, gx1, gy0, gy1 = min(gx), max(gx), min(gy), max(gy)
    else:
        gx0 = gx1 = gy0 = gy1 = None

    def h(ix, iy):
        if gx0 is None:
            return 0.0
        dx = max(gx0 - ix, 0, ix - gx1)
        dy = max(gy0 - iy, 0, iy - gy1)
        return HW * (max(dx, dy) + 0.4142 * min(dx, dy))

    def via_ok(k):
        v = vmap[k]
        if not (v == FREE or v == code) or hole_block[k]:
            return False
        if MODE["hard"] and not via_free(net, k):
            return False
        return True

    g = {}
    came = {}
    heap = []
    for s in starts:
        g[s] = 0.0
        heapq.heappush(heap, (h((s % NN) % N, (s % NN) // N), s))
    n = 0
    while heap:
        f, s = heapq.heappop(heap)
        gs = g[s]
        li, k = s // NN, s % NN
        ix, iy = k % N, k // N
        if f - h(ix, iy) > gs + 1e-6:
            continue
        if s not in starts and (s in goals or (via_goal and via_ok(k))):
            path = [s]
            while path[-1] in came:
                path.append(came[path[-1]])
            return path[::-1]
        n += 1
        if n > limit:
            return None
        lm = sm[li]
        for dx, dy, c in PREF[li]:
            jx, jy = ix + dx, iy + dy
            if not (bx0 <= jx <= bx1 and by0 <= jy <= by1 and 0 <= jx < N and 0 <= jy < N):
                continue
            kk = jy * N + jx
            t = li * NN + kk
            v = lm[kk]
            if v != FREE and v != code and t not in goals:
                continue
            cc = cell_cost(net, t)
            if cc is None:
                continue
            ng = gs + c * cc
            if ng < g.get(t, 1e30):
                g[t] = ng
                came[t] = s
                heapq.heappush(heap, (ng + h(jx, jy), t))
        if via_ok(k) and not via_goal:
            for lj in RL:
                if lj == li:
                    continue
                v = sm[lj][k]
                if v != FREE and v != code:
                    continue
                t = lj * NN + k
                cc = cell_cost(net, t)
                if cc is None:
                    continue
                ng = gs + VIA_COST * cc
                if ng < g.get(t, 1e30):
                    g[t] = ng
                    came[t] = s
                    heapq.heappush(heap, (ng + h(ix, iy), t))
    return None


def route_net(net):
    rip(net)
    net.failed = False
    net.open = 0
    if net.fanout:
        for grp in net.groups:
            path = astar(net, grp, set(), via_goal=True, margin=2.5, limit=60000)
            if path is None:
                net.skipped = getattr(net, "skipped", 0) + 1   # left to the GND pours
                continue
            net.paths.append((path, True))
            k = path[-1] % NN
            mark_hole(*centre(k % N, k // N))
            commit_path(net, path, True)
    else:
        tree = set(net.groups[0])
        rest = [set(g) for g in net.groups[1:]]
        while rest:
            goals = set().union(*rest)
            path = astar(net, tree, goals)
            if path is None:
                path = astar(net, tree, goals, margin=15.0, limit=1500000)
            if path is None:
                net.failed = True
                net.open = len(rest)
                break
            net.paths.append((path, False))
            for a_, b_ in zip(path, path[1:]):
                if a_ // NN != b_ // NN:
                    k = a_ % NN
                    mark_hole(*centre(k % N, k // N))
            commit_path(net, path, False)
            end = path[-1]
            for o in [o for o in rest if end in o]:
                rest.remove(o)
                tree |= o
            tree |= set(path)


def conflict_cells(net):
    m = kind(net)
    bad = [s_ for s_ in net.centre if others(net, m, s_) > 0]
    bad += [li * NN + k for k in net.vias for li in RL if others(net, "via", li * NN + k) > 0]
    return bad


def conflicts(net):
    return len(conflict_cells(net))


# hardest first: nets on fine-pitch parts and long nets; GND fan-out last
def difficulty(n):
    return (n.fanout, -len(n.groups), sum(len(g) for g in n.groups))


order = sorted(jobs, key=difficulty)
PASSES = int(next((x.split("=")[1] for x in sys.argv if x.startswith("--passes=")), "1"))
best = None
prio = []
hole_base = bytes(hole_block)
for pno in range(1, PASSES + 1):
    hole_block[:] = hole_base
    for n in order:
        rip(n)
    seq = prio + [n for n in order if n not in prio]
    for n in seq:
        MODE["hard"] = True
        route_net(n)
    opened = sum(n.open for n in order)
    failed_now = [n for n in order if n.failed]
    log("pass %d: %d nets with %d open connections: %s" % (pno, len(failed_now), opened, [n.name for n in failed_now]))
    if best is None or opened < best[0]:
        best = (opened, {n.name: list(n.paths) for n in order}, [n.name for n in failed_now])
    if not failed_now:
        break
    # next pass: failed nets first (in the order they failed), then the rest
    prio = failed_now + [n for n in prio if n not in failed_now]
# restore the best pass
hole_block[:] = hole_base
for n in order:
    rip(n)
    n.paths = best[1][n.name]
    for path, ev in n.paths:
        commit_path(n, path, ev)
        for a_, b_ in zip(path, path[1:]):
            if a_ // NN != b_ // NN:
                mark_hole(*centre((a_ % NN) % N, (a_ % NN) // N))
        if ev:
            mark_hole(*centre((path[-1] % NN) % N, (path[-1] % NN) // N))
    n.failed = n.name in best[2]
log("best pass: %d open connections" % best[0])
over = [n.name for n in order if conflicts(n) > 0]
log("finished: failed %s, still overlapping %s" % ([n.name for n in order if n.failed], over))

# ------------------------------------------------------------------ write result
log("writing tracks")
legal = [n for n in order if conflicts(n) == 0]
skipped = [n.name for n in order if conflicts(n) > 0]
for net in legal:
    ni = netinfo.GetNetItem(net.code)
    for path, end_via in net.paths:
        def add_track(a, b):
            ka, kb = a % NN, b % NN
            x0, y0 = centre(ka % N, ka // N)
            x1, y1 = centre(kb % N, kb // N)
            if abs(x0 - x1) < 1e-9 and abs(y0 - y1) < 1e-9:
                return
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
            t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
            t.SetWidth(MM(net.w))
            t.SetLayer(LAYERS[a // NN])
            t.SetNet(ni)
            board.Add(t)

        def add_via(s):
            k = s % NN
            x, y = centre(k % N, k // N)
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            v.SetWidth(MM(VIA_D))
            v.SetDrill(MM(VIA_DRILL))
            v.SetNet(ni)
            board.Add(v)

        seg, prev, pd = path[0], path[0], None
        for s in path[1:]:
            if s // NN != prev // NN:
                add_track(seg, prev)
                add_via(prev)
                seg, pd = s, None
            else:
                d = ((s % NN) % N - (prev % NN) % N, (s % NN) // N - (prev % NN) // N)
                if pd is not None and d != pd:
                    add_track(seg, prev)
                    seg = prev
                pd = d
            prev = s
        add_track(seg, prev)
        if end_via:
            add_via(prev)
# GND pours on the signal layers (the inner GND planes already exist)
gnd_item = board.FindNet("GND")
plane = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.In1_Cu][0]
have = {z.GetLayer() for z in board.Zones() if not z.GetIsRuleArea()}
for layer in ([] if ONLY_GND else [LAYERS[i] for i in RL]):
    if layer in have:
        continue
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(gnd_item)
    z.SetAssignedPriority(0)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.15))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.2))
    z.SetThermalReliefSpokeWidth(MM(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.Outline().Append(plane.Outline())
    board.Add(z)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
log("saved; nets left with conflicts (not written):", skipped, "failed:", [n.name for n in order if n.failed])
