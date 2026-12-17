"""Extract the board outline (top view) from the placement drawing and convert placements to mm.

Writes board_geom.json: outline polygon (mm, board centre = 0,0, y down), scale factors and
component placements in mm.
"""
import json
import math
import sys

import placesvg as P
import placement

SVG, OUT = sys.argv[1], sys.argv[2]
items = P.load(SVG)


def loops(width, tol=0.6):
    segs = [p for it in items if it["w"] == width for p in it["polys"] if len(p) >= 2]
    used = [False] * len(segs)
    result = []
    for i in range(len(segs)):
        if used[i]:
            continue
        used[i] = True
        chain = list(segs[i])
        while True:
            end = chain[-1]
            best, bd, bside = None, tol, 0
            for j, s in enumerate(segs):
                if used[j]:
                    continue
                for side, p in ((0, s[0]), (1, s[-1])):
                    d = math.hypot(p[0] - end[0], p[1] - end[1])
                    if d < bd:
                        best, bd, bside = j, d, side
            if best is None:
                break
            used[best] = True
            s = segs[best] if bside == 0 else segs[best][::-1]
            chain.extend(s[1:])
        result.append(chain)
    return result


def biggest(width):
    best = max(loops(width), key=lambda c: (P.bbox([c])[2] - P.bbox([c])[0]) * (P.bbox([c])[3] - P.bbox([c])[1]))
    return best


top = biggest("1.029743")
bot = biggest("1.024886")
tb, bb = P.bbox([top]), P.bbox([bot])
U6_PT = 41.2 / 6.0                       # U6 QFN-48 body (6 mm) measured in the top view
s_top = U6_PT
s_bot = s_top * (bb[2] - bb[0]) / (tb[2] - tb[0])
ctx, cty = (tb[0] + tb[2]) / 2, (tb[1] + tb[3]) / 2
cbx, cby = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
closed = math.hypot(top[0][0] - top[-1][0], top[0][1] - top[-1][1])
print("outline points", len(top), "closure gap pt", round(closed, 3))
print("board size mm", round((tb[2] - tb[0]) / s_top, 2), round((tb[3] - tb[1]) / s_top, 2))


def t2mm(x, y):
    return ((x - ctx) / s_top, (y - cty) / s_top)


def b2mm(x, y):
    return (-(x - cbx) / s_bot, (y - cby) / s_bot)


outline = [t2mm(x, y) for x, y in top]
# simplify: drop points closer than 0.05 mm
simp = [outline[0]]
for p in outline[1:]:
    if math.hypot(p[0] - simp[-1][0], p[1] - simp[-1][1]) > 0.05:
        simp.append(p)
# remove spikes (direction reversals) left over from joining the drawing segments
changed = True
while changed:
    changed = False
    if math.hypot(simp[0][0] - simp[-1][0], simp[0][1] - simp[-1][1]) < 0.05:
        simp.pop(); changed = True
    for i in range(len(simp)):
        a, b, c = simp[i - 1], simp[i], simp[(i + 1) % len(simp)]
        v1 = (b[0] - a[0], b[1] - a[1]); v2 = (c[0] - b[0], c[1] - b[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-6 or l2 < 1e-6 or (v1[0] * v2[0] + v1[1] * v2[1]) / l1 / l2 < -0.3:
            simp.pop(i); changed = True
            break
place = {}
for ref, (x, y, rot) in placement.TOP.items():
    place[ref] = dict(side="top", pos=t2mm(x, y), rot=rot)
for ref, (x, y, rot) in placement.BOTTOM.items():
    place[ref] = dict(side="bottom", pos=b2mm(x, y), rot=rot)
# parts on the arms: snap onto the arm centre line (board diagonals)
for ref in ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "P7", "P8", "P9", "P10"):
    x, y = place[ref]["pos"]
    if x * y < 0:            # arms along y = -x
        t = (x - y) / 2
        place[ref]["pos"] = (t, -t)
    else:                    # arms along y = x
        t = (x + y) / 2
        place[ref]["pos"] = (t, t)
# move the SOD-323 freewheel diodes a little further out on the arms (clear of the header pads)
for ref, d in (("D3", 1.1), ("D4", 1.1), ("D5", 1.1), ("D6", 1.1), ("D1", 1.4), ("D2", 1.4), ("D7", 1.4), ("D8", 1.4)):
    x, y = place[ref]["pos"]
    l = math.hypot(x, y)
    place[ref]["pos"] = (x * (l + d) / l, y * (l + d) / l)
# solder jumpers / MH pads next to the top and bottom notches: keep them clear of the edge
for ref in ("GS1", "GS2"):
    x, y = place[ref]["pos"]
    place[ref]["pos"] = (x, y - math.copysign(1.8, y))
# cable relief holes beside the battery pads, debug pads in a free spot
px, py = place["P5"]["pos"]
place["MH3"]["pos"] = (px + 0.4, py - 3.1)
place["MH4"]["pos"] = (px + 0.4, py + 3.1)
place["P4"] = dict(side="top", pos=(5.0, 6.9), rot=90)
place["C28"]["rot"] = 90
x, y = place["Y1"]["pos"]
place["Y1"]["pos"] = (x - 1.8, y)
place["SW1"]["rot"] = 90
for g, m in (("GS1", "MH1"), ("GS2", "MH2")):
    gx, gy = place[g]["pos"]
    place[m]["pos"] = (gx + 2.6, gy)
x, y = place["P1"]["pos"]
place["P1"]["pos"] = (x + 0.8, y)          # keep the USB pads off the board edge
for ref, (x, y) in placement.HEADERS_TOP.items():
    cx, cy = t2mm(x, y)
    place[ref] = dict(side="top", pos=(cx + 4.5 * 2.54, cy), rot=270, header=True)
json.dump(dict(outline=simp, place=place, s_top=s_top, s_bot=s_bot), open(OUT, "w"), indent=1)
print("written", OUT, len(simp), "outline pts,", len(place), "placements")
