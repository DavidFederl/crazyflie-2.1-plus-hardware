"""Create crazyflie_2.1_plus.kicad_pcb from the schematic netlist (run with KiCad's bundled python).

usage: build_pcb.py <project_dir> <netlist.kicad_net> <board_geom.json>
"""
import json
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, find1  # noqa: E402

PROJ, NETFILE, GEOM = sys.argv[1:4]
FPDIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
ORIGIN = (100.0, 100.0)            # board centre in KiCad page coordinates (mm)
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(ORIGIN[0] + x), MM(ORIGIN[1] + y))


geom = json.load(open(GEOM))
net = parse(open(NETFILE).read())

board = pcbnew.NewBoard(os.path.join(PROJ, "crazyflie_2.1_plus.kicad_pcb"))
board.SetCopperLayerCount(6)   # F sig / In1 GND / In2 sig / In3 sig / In4 GND / B sig
tb = board.GetTitleBlock()
tb.SetTitle("Crazyflie 2.1+ control board (recreation)")
tb.SetCompany("Bitcraze AB (original design)")
tb.SetRevision("B")
tb.SetComment(0, "Licensed under CC-BY-NC-SA 4.0")
tb.SetComment(1, "Outline and placement from cf2.1_component_placement.pdf; routing is NOT the Bitcraze layout")

# ------------------------------------------------------------------ outline
pts = geom["outline"]
for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
    if abs(x0 - x1) < 1e-6 and abs(y0 - y1) < 1e-6:
        continue
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x0, y0)); s.SetEnd(P(x1, y1))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.05))
    board.Add(s)

# ------------------------------------------------------------------ nets
nets = {}
for n in find(find1(net, "nets"), "net"):
    name = str(find1(n, "name")[1])
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    for nd in find(n, "node"):
        nets[(str(find1(nd, "ref")[1]), str(find1(nd, "pin")[1]))] = ni

# ------------------------------------------------------------------ footprints
missing = []
for c in find(find1(net, "components"), "comp"):
    ref = str(find1(c, "ref")[1])
    fpid = str(find1(c, "footprint")[1]) if find1(c, "footprint") else ""
    if not fpid:
        continue
    lib, name = fpid.split(":")
    path = os.path.join(PROJ, lib + ".pretty") if lib == "Crazyflie" else os.path.join(FPDIR, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref)
    fp.SetValue(str(find1(c, "value")[1]))
    sp = find1(c, "sheetpath")
    tst = str(find1(sp, "tstamps")[1])
    uid = str(find1(c, "tstamps")[1])
    fp.SetPath(pcbnew.KIID_PATH(tst + uid))
    sheetname = str(find1(sp, "names")[1])
    fp.SetSheetname(sheetname.strip("/") or "Root")
    for prop in find(c, "property"):
        if str(prop[1][1]) == "dnp":
            fp.SetDNP(True)
    pl = geom["place"].get(ref)
    if pl is None:
        missing.append(ref)
        pl = dict(side="top", pos=(0, 40), rot=0)
    x, y = pl["pos"]
    board.Add(fp)
    fp.SetPosition(P(x, y))
    if pl["side"] == "bottom":
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(pl["rot"])
    for fld in find(find1(c, "fields") or [], "field"):
        fname = str(find1(fld, "name")[1])
        if fname in ("Datasheet", "Description"):
            fp.SetField(fname, str(fld[-1]) if not isinstance(fld[-1], list) else "")
    fp.SetExcludedFromBOM(False)
    for pad in fp.Pads():
        ni = nets.get((ref, pad.GetNumber()))
        if ni is not None:
            pad.SetNet(ni)
    # smaller reference text on silk
    t = fp.Reference()
    t.SetTextSize(pcbnew.VECTOR2I(MM(0.5), MM(0.5)))
    t.SetTextThickness(MM(0.08))
print("footprints:", len(board.GetFootprints()), "without placement:", missing)
# fab/value text: small
for fp in board.GetFootprints():
    v = fp.Value()
    v.SetTextSize(pcbnew.VECTOR2I(MM(0.4), MM(0.4)))
    v.SetTextThickness(MM(0.06))


# ------------------------------------------------------------------ legalize placement
# raster of the board area (0.05 mm cells) for fast inside-tests
RES = 0.05
NX = NY = int(64 / RES)
OFF = 32.0
_mask = bytearray(NX * NY)
for iy in range(NY):
    yy = iy * RES - OFF + RES / 2
    xs = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > yy) != (y1 > yy):
            xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
    xs.sort()
    for a, b in zip(xs[0::2], xs[1::2]):
        i0 = max(0, int((a + OFF) / RES) + 1); i1 = min(NX - 1, int((b + OFF) / RES))
        _mask[iy * NX + i0: iy * NX + i1 + 1] = b"\x01" * max(0, i1 - i0 + 1)


def inside(x, y, poly=None):
    ix, iy = int((x + OFF) / RES), int((y + OFF) / RES)
    return 0 <= ix < NX and 0 <= iy < NY and _mask[iy * NX + ix] == 1


ANCHOR = {"U2", "U6", "P6", "P11", "P1", "P5", "P7", "P8", "P9", "P10", "U8", "U9",
          "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"}
BOTH = {"P6", "P11", "MH3", "MH4"}
fps = {fp.GetReference(): fp for fp in board.GetFootprints()}


def box(fp, m=0.03):
    fp.BuildCourtyardCaches()
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    if cy.OutlineCount():
        b = cy.BBox()
        return [pcbnew.ToMM(b.GetLeft()) - m - ORIGIN[0], pcbnew.ToMM(b.GetTop()) - m - ORIGIN[1],
                pcbnew.ToMM(b.GetRight()) + m - ORIGIN[0], pcbnew.ToMM(b.GetBottom()) + m - ORIGIN[1]]
    m = 0.15
    xs, ys = [], []
    for pad in fp.Pads():
        b = pad.GetBoundingBox()
        xs += [pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetRight())]
        ys += [pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetBottom())]
    if not xs:
        p = fp.GetPosition(); xs = [pcbnew.ToMM(p.x)]; ys = [pcbnew.ToMM(p.y)]
    return [min(xs) - m - ORIGIN[0], min(ys) - m - ORIGIN[1], max(xs) + m - ORIGIN[0], max(ys) + m - ORIGIN[1]]


def side(ref):
    if ref in BOTH:
        return {"F", "B"}
    return {"B"} if fps[ref].IsFlipped() else {"F"}


def move(ref, dx, dy):
    fps[ref].Move(pcbnew.VECTOR2I(MM(dx), MM(dy)))


refs = sorted(fps)


def pad_corners(fp):
    out = []
    for pad in fp.Pads():
        pb = pad.GetBoundingBox()
        for px, py in ((pb.GetLeft(), pb.GetTop()), (pb.GetRight(), pb.GetTop()),
                       (pb.GetLeft(), pb.GetBottom()), (pb.GetRight(), pb.GetBottom())):
            out.append((pcbnew.ToMM(px) - ORIGIN[0], pcbnew.ToMM(py) - ORIGIN[1]))
    return out


E = 0.3
DIRS = [(0, 0), (E, 0), (-E, 0), (0, E), (0, -E), (E * .7, E * .7), (-E * .7, -E * .7), (E * .7, -E * .7), (-E * .7, E * .7)]


def fits_board(corners, dx, dy):
    return all(inside(x + dx + ex, y + dy + ey) for x, y in corners for ex, ey in DIRS)


def overl(A, B):
    return min(A[2], B[2]) > max(A[0], B[0]) and min(A[3], B[3]) > max(A[1], B[1])


# spiral of candidate offsets, nearest first
cands = sorted(((i * 0.1, j * 0.1) for i in range(-60, 61) for j in range(-60, 61)),
               key=lambda d: (d[0] ** 2 + d[1] ** 2, d))
placed = {"F": [], "B": []}
for r in refs:
    if r in ANCHOR:
        for s in side(r):
            placed[s].append(box(fps[r]))
order = sorted([r for r in refs if r not in ANCHOR],
               key=lambda r: -((box(fps[r])[2] - box(fps[r])[0]) * (box(fps[r])[3] - box(fps[r])[1])))
unplaced = []
for r in order:
    B = box(fps[r])
    corners = pad_corners(fps[r])
    sides = side(r)
    for dx, dy in cands:
        C = [B[0] + dx, B[1] + dy, B[2] + dx, B[3] + dy]
        if any(overl(C, O) for s in sides for O in placed[s]):
            continue
        if not fits_board(corners, dx, dy):
            continue
        if dx or dy:
            move(r, dx, dy)
        for s in sides:
            placed[s].append(C)
        break
    else:
        # second chance: rotate by 90 degrees and search again
        fps[r].SetOrientationDegrees(fps[r].GetOrientationDegrees() + 90)
        B = box(fps[r]); corners = pad_corners(fps[r])
        for dx, dy in cands:
            C = [B[0] + dx, B[1] + dy, B[2] + dx, B[3] + dy]
            if any(overl(C, O) for s in sides for O in placed[s]) or not fits_board(corners, dx, dy):
                continue
            move(r, dx, dy)
            for s in sides:
                placed[s].append(C)
            break
        else:
            unplaced.append(r)
        for s in sides:
            placed[s].append(B)
print("legalized; no free spot found for:", unplaced)


# ------------------------------------------------------------------ zones
def outline_poly(z, poly):
    o = z.Outline()
    o.NewOutline()
    for x, y in poly:
        o.Append(MM(ORIGIN[0] + x), MM(ORIGIN[1] + y))


gnd = board.FindNet("GND")


def gnd_zone(layer, prio):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.15))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.2))
    z.SetThermalReliefSpokeWidth(MM(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    outline_poly(z, [(x, y) for x, y in pts[::4]])
    board.Add(z)
    return z


gnd_zone(pcbnew.In1_Cu, 0)
gnd_zone(pcbnew.In4_Cu, 0)

# keep copper away from the chip antenna (right-hand tab around Y1)
_y1 = board.FindFootprintByReference("Y1").GetPosition()
ax, ay = pcbnew.ToMM(_y1.x) - ORIGIN[0], pcbnew.ToMM(_y1.y) - ORIGIN[1]
ka = pcbnew.ZONE(board)
ka.SetIsRuleArea(True)
ka.SetLayerSet(pcbnew.LSET.AllCuMask())
ka.SetDoNotAllowTracks(True)
ka.SetDoNotAllowVias(True)
ka.SetDoNotAllowZoneFills(True)
ka.SetDoNotAllowPads(False)
ka.SetDoNotAllowFootprints(False)
outline_poly(ka, [(ax - 0.3, ay - 4.0), (ax + 6.0, ay - 4.0), (ax + 6.0, ay + 4.0), (ax - 0.3, ay + 4.0)])
ka.SetZoneName("antenna_keepout")
board.Add(ka)

pcbnew.SaveBoard(os.path.join(PROJ, "crazyflie_2.1_plus.kicad_pcb"), board)
print("saved")
