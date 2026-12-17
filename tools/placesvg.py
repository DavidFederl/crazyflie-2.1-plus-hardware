"""Parse the cairo SVG of cf2.1_component_placement.pdf into absolute polylines (pt units)."""
import re
import math

NUM = r'-?\d+(?:\.\d+)?(?:e-?\d+)?'


def bezier(p0, p1, p2, p3, n=12):
    pts = []
    for i in range(1, n + 1):
        t = i / n
        a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t * t; d = t ** 3
        pts.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return pts


def parse_d(d):
    toks = re.findall(r'[MLCZ]|' + NUM, d)
    polys, cur, i, cmd = [], [], 0, None
    start = None
    while i < len(toks):
        t = toks[i]
        if t in "MLCZ":
            cmd = t; i += 1
            if cmd == "Z":
                if cur and start:
                    cur.append(start)
                continue
        if cmd == "M":
            if cur:
                polys.append(cur)
            p = (float(toks[i]), float(toks[i + 1])); i += 2
            cur = [p]; start = p; cmd = "L"
        elif cmd == "L":
            cur.append((float(toks[i]), float(toks[i + 1]))); i += 2
        elif cmd == "C":
            p1 = (float(toks[i]), float(toks[i + 1])); p2 = (float(toks[i + 2]), float(toks[i + 3]))
            p3 = (float(toks[i + 4]), float(toks[i + 5])); i += 6
            cur.extend(bezier(cur[-1], p1, p2, p3))
        else:
            i += 1
    if cur:
        polys.append(cur)
    return polys


def load(path):
    s = open(path).read()
    body = s[s.index('</defs>'):]
    out = []
    for p in re.findall(r'<path ([^>]*)/>', body):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', p))
        w = attrs.get("stroke-width")
        m = (1, 0, 0, 1, 0, 0)
        if "transform" in attrs:
            m = tuple(float(v) for v in re.findall(NUM, attrs["transform"]))
        polys = []
        for poly in parse_d(attrs["d"]):
            polys.append([(m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]) for x, y in poly])
        out.append(dict(w=w, polys=polys, fill=attrs.get("fill")))
    return out


def bbox(polys):
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    return min(xs), min(ys), max(xs), max(ys)
