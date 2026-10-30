"""Route gb_module.kicad_pcb: a small two-layer grid router, then GND pours.

Run with KiCad's Python after generate.py:
    flatpak run --command=python3 org.kicad.KiCad route.py

Each net is routed with A* on a 0.1 mm grid over both copper layers, keeping
its own track width plus the clearance away from every other net's copper,
the board edge and the holes. Paths are then straightened wherever a direct
line stays clear. KiCad's DRC is the judge of the result.
"""
import heapq
import math
import os

import numpy as np
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "gb_module.kicad_pcb")

GRID = 0.1
# Extra room on the grid, since a line between two free grid points can still
# pass a little closer to copper than either point.
MARGIN = 0.05
CLEARANCE = 0.2
EDGE_CLEARANCE = 0.3
HOLE_CLEARANCE = 0.25
VIA_SIZE, VIA_DRILL = 0.6, 0.3
VIA_COST = 25           # in grid steps, so a via is worth 2.5 mm of track

# Widest first: they need the most room and have the least choice.
NETS = [("VBAT", 1.0), ("+5V", 0.5), ("XCK", 0.25), ("RESET", 0.25), ("LOAD", 0.25),
        ("SIN", 0.25), ("START", 0.25), ("XCK_3V3", 0.25), ("RESET_3V3", 0.25),
        ("LOAD_3V3", 0.25), ("SIN_3V3", 0.25), ("START_3V3", 0.25), ("READ", 0.25),
        ("G36", 0.25), ("VOUT", 0.25), ("G35", 0.25), ("+3V3", 0.3), ("GND", 0.4)]

LAYERS = [pcbnew.F_Cu, pcbnew.B_Cu]

board = pcbnew.LoadBoard(PCB)
for t in list(board.GetTracks()):
    board.Remove(t)
for z in list(board.Zones()):
    board.Remove(z)

# ============== Geometry ==============

outline = []
for d in board.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        outline.append((pcbnew.ToMM(d.GetStart().x), pcbnew.ToMM(d.GetStart().y),
                        pcbnew.ToMM(d.GetEnd().x), pcbnew.ToMM(d.GetEnd().y)))
xs = [v for s in outline for v in (s[0], s[2])]
ys = [v for s in outline for v in (s[1], s[3])]
X0, Y0 = min(xs), min(ys)
NX = int(math.ceil((max(xs) - X0) / GRID)) + 1
NY = int(math.ceil((max(ys) - Y0) / GRID)) + 1
GX, GY = np.meshgrid(X0 + np.arange(NX) * GRID, Y0 + np.arange(NY) * GRID, indexing="ij")


def seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    t = np.clip(((px - x0) * dx + (py - y0) * dy) / L2, 0, 1) if L2 > 0 else 0
    return np.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


edge_dist = np.full((NX, NY), np.inf)
inside = np.zeros((NX, NY), dtype=bool)
for x0, y0, x1, y1 in outline:
    edge_dist = np.minimum(edge_dist, seg_dist(GX, GY, x0, y0, x1, y1))
    # Ray casting along +x for the inside test
    cond = (y0 > GY) != (y1 > GY)
    xint = x0 + (GY - y0) * (x1 - x0) / np.where(y1 != y0, y1 - y0, 1)
    inside ^= cond & (GX < xint)


class Obj:
    """Copper (or a hole) as a shape on some layers, belonging to a net."""

    def __init__(self, net, layers, kind, geom, drilled=False):
        self.net, self.layers, self.kind, self.geom = net, layers, kind, geom
        self.drilled = drilled

    def bbox(self, margin):
        if self.kind == "rect":
            cx, cy, hw, hh = self.geom
            return cx - hw - margin, cy - hh - margin, cx + hw + margin, cy + hh + margin
        if self.kind == "circle":
            cx, cy, r = self.geom
            return cx - r - margin, cy - r - margin, cx + r + margin, cy + r + margin
        x0, y0, x1, y1, hw = self.geom
        return min(x0, x1) - hw - margin, min(y0, y1) - hw - margin, \
            max(x0, x1) + hw + margin, max(y0, y1) + hw + margin

    def dist(self, px, py):
        """Distance from points to the copper edge (0 inside)."""
        if self.kind == "rect":
            cx, cy, hw, hh = self.geom
            return np.hypot(np.maximum(abs(px - cx) - hw, 0), np.maximum(abs(py - cy) - hh, 0))
        if self.kind == "circle":
            cx, cy, r = self.geom
            return np.maximum(np.hypot(px - cx, py - cy) - r, 0)
        x0, y0, x1, y1, hw = self.geom
        return np.maximum(seg_dist(px, py, x0, y0, x1, y1) - hw, 0)


def window(o, margin):
    x0, y0, x1, y1 = o.bbox(margin)
    i0 = max(0, int((x0 - X0) / GRID))
    i1 = min(NX, int((x1 - X0) / GRID) + 2)
    j0 = max(0, int((y0 - Y0) / GRID))
    j1 = min(NY, int((y1 - Y0) / GRID) + 2)
    return slice(i0, i1), slice(j0, j1)


objs = []
pads_by_net = {}
for fp in board.GetFootprints():
    for p in fp.Pads():
        c = p.GetPosition()
        cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            r = pcbnew.ToMM(p.GetDrillSize().x) / 2
            objs.append(Obj("<hole>", (0, 1), "circle", (cx, cy, r)))
            continue
        layers = tuple(i for i, L in enumerate(LAYERS) if p.IsOnLayer(L))
        bb = p.GetBoundingBox()
        if p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:
            o = Obj(p.GetNetname(), layers, "circle", (cx, cy, pcbnew.ToMM(p.GetSize().x) / 2))
        else:
            o = Obj(p.GetNetname(), layers, "rect",
                    (cx, cy, pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2))
        o.drilled = p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
        objs.append(o)
        if p.GetNetname():
            pads_by_net.setdefault(p.GetNetname(), []).append(o)

# ============== Routing ==============

DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]


def masks(net, width):
    """Cells where a track (per layer) and a via of this net may sit."""
    half, via_r = width / 2, VIA_SIZE / 2
    free = [inside & (edge_dist >= EDGE_CLEARANCE + half) for _ in LAYERS]
    via = inside & (edge_dist >= EDGE_CLEARANCE + via_r)
    own = [np.zeros((NX, NY), dtype=bool) for _ in LAYERS]
    for o in objs:
        if o.net == net:
            sl = window(o, via_r + HOLE_CLEARANCE)
            d = o.dist(GX[sl], GY[sl])
            for L in o.layers:
                own[L][sl] |= d <= 0
            # Same net, but drilled holes still need room between them.
            if o.drilled:
                via[sl] &= d >= via_r + HOLE_CLEARANCE
            continue
        clr = HOLE_CLEARANCE if o.net == "<hole>" else CLEARANCE
        sl = window(o, clr + max(half, via_r))
        d = o.dist(GX[sl], GY[sl])
        for L in o.layers:
            free[L][sl] &= d >= clr + half + MARGIN
        via[sl] &= d >= clr + via_r + MARGIN
    via &= free[0] & free[1] | (own[0] & own[1])
    return free, via, own


def astar(free, via, sources, target, goal):
    gx, gy = goal
    dist = {}
    prev = {}
    heap = []
    for s in sources:
        dist[s] = 0.0
        heapq.heappush(heap, (0.0, s))
    while heap:
        _, cur = heapq.heappop(heap)
        if cur in target:
            path = [cur]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return path[::-1]
        i, j, L = cur
        dc = dist[cur]
        steps = []
        for di, dj, c in DIRS:
            ni, nj = i + di, j + dj
            if not (0 <= ni < NX and 0 <= nj < NY) or not free[L][ni, nj]:
                continue
            if di and dj and not (free[L][ni, j] and free[L][i, nj]):
                continue
            steps.append(((ni, nj, L), c))
        if via[i, j]:
            steps.append(((i, j, 1 - L), VIA_COST))
        for nxt, c in steps:
            nd = dc + c
            if nd < dist.get(nxt, math.inf):
                dist[nxt] = nd
                prev[nxt] = cur
                h = math.hypot(nxt[0] - gx, nxt[1] - gy)
                heapq.heappush(heap, (nd + h, nxt))
    return None


def xy(cell):
    return float(X0 + cell[0] * GRID), float(Y0 + cell[1] * GRID)


def segment_clear(net, half, L, a, b):
    """Exact check of a straight track against other nets' copper, holes and the edge."""
    (x0, y0), (x1, y1) = a, b
    n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.05))
    t = np.linspace(0, 1, n + 1)
    px, py = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
    for ex0, ey0, ex1, ey1 in outline:
        if (seg_dist(px, py, ex0, ey0, ex1, ey1) < EDGE_CLEARANCE + half).any():
            return False
    lo_x, hi_x, lo_y, hi_y = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    for o in objs:
        if o.net == net or L not in o.layers:
            continue
        clr = HOLE_CLEARANCE if o.net == "<hole>" else CLEARANCE
        bx0, by0, bx1, by1 = o.bbox(clr + half)
        if bx1 < lo_x or bx0 > hi_x or by1 < lo_y or by0 > hi_y:
            continue
        if (o.dist(px, py) < clr + half).any():
            return False
    return True


def straighten(net, half, path):
    """Split at vias, then pull each layer run tight wherever a line is clear."""
    runs, cur = [], [path[0]]
    for c in path[1:]:
        if c[2] != cur[-1][2]:
            runs.append(cur)
            cur = [c]
        else:
            cur.append(c)
    runs.append(cur)
    out = []
    for run in runs:
        L = run[0][2]
        pts = [run[0]]
        k = 0
        while k < len(run) - 1:
            far = k + 1
            for m in range(len(run) - 1, k + 1, -1):
                if segment_clear(net, half, L, xy(run[k]), xy(run[m])):
                    far = m
                    break
            pts.append(run[far])
            k = far
        out.append(pts)
    return out


def add_track(net, L, a, b, width):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]), pcbnew.FromMM(a[1])))
    t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]), pcbnew.FromMM(b[1])))
    t.SetWidth(pcbnew.FromMM(width))
    t.SetLayer(LAYERS[L])
    t.SetNet(board.FindNet(net))
    board.Add(t)
    objs.append(Obj(net, (L,), "seg", (a[0], a[1], b[0], b[1], width / 2)))


def add_via(net, p):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1])))
    v.SetWidth(pcbnew.FromMM(VIA_SIZE))
    v.SetDrill(pcbnew.FromMM(VIA_DRILL))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetNet(board.FindNet(net))
    board.Add(v)
    objs.append(Obj(net, (0, 1), "circle", (p[0], p[1], VIA_SIZE / 2), drilled=True))


def pad_cells(o):
    sl = window(o, 0)
    d = o.dist(GX[sl], GY[sl])
    ii, jj = np.nonzero(d <= 0)
    return {(sl[0].start + i, sl[1].start + j, L) for i, j in zip(ii, jj) for L in o.layers}


def pad_at(pt, pads):
    """The pad a point sits in, if any. A stub from there to the pad centre
    stays inside the pad, so it can never reach another net."""
    for o in pads:
        if o.dist(np.array(pt[0]), np.array(pt[1])) <= 0:
            return o
    return None


failed = []
for net, width in NETS:
    pads = pads_by_net.get(net, [])
    if len(pads) < 2:
        continue
    free, via, own = masks(net, width)
    tree = pad_cells(pads[0])
    todo = pads[1:]
    while todo:
        # Nearest pad to the tree first
        tx = np.mean([xy(c)[0] for c in tree])
        ty = np.mean([xy(c)[1] for c in tree])
        todo.sort(key=lambda o: math.hypot(o.geom[0] - tx, o.geom[1] - ty))
        o = todo.pop(0)
        target = pad_cells(o)
        goal = ((o.geom[0] - X0) / GRID, (o.geom[1] - Y0) / GRID)
        path = astar(free, via, tree, target, goal)
        if path is None:
            failed.append((net, o.geom[:2]))
            continue
        runs = straighten(net, width / 2, path)
        for k, run in enumerate(runs):
            L = run[0][2]
            pts = [xy(c) for c in run]
            if k == 0:
                p = pad_at(pts[0], pads)
                if p is not None and L in p.layers:
                    pts.insert(0, (float(p.geom[0]), float(p.geom[1])))
            if k == len(runs) - 1:
                p = pad_at(pts[-1], pads)
                if p is not None and L in p.layers:
                    pts.append((float(p.geom[0]), float(p.geom[1])))
            for a, b in zip(pts, pts[1:]):
                if a != b:
                    add_track(net, L, a, b, width)
            if k < len(runs) - 1:
                add_via(net, xy(run[-1]))
        # The new copper joins the tree, and blocks the next nets.
        for c in path:
            tree.add(c)
        tree |= target
    print(f"routed {net}", flush=True)

# ============== GND pours ==============

gnd = board.FindNet("GND")
for L in LAYERS:
    z = pcbnew.ZONE(board)
    z.SetLayer(L)
    z.SetNet(gnd)
    z.SetLocalClearance(pcbnew.FromMM(0.3))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    # A plain rectangle: KiCad clips the fill to the board edge anyway.
    poly = z.Outline()
    poly.NewOutline()
    for x, y in [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]:
        poly.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)

# Stitch the two pours together wherever a GND via fits.
free, via, own = masks("GND", 0.4)
stitched = 0
for x in np.arange(X0 + 4, X0 + (NX - 1) * GRID - 3, 5.0):
    for y in np.arange(Y0 + 4, Y0 + (NY - 1) * GRID - 3, 5.0):
        i, j = int(round((x - X0) / GRID)), int(round((y - Y0) / GRID))
        sl = (slice(max(0, i - 4), i + 5), slice(max(0, j - 4), j + 5))
        if via[sl].all():
            add_via("GND", xy((i, j)))
            stitched += 1
            free, via, own = masks("GND", 0.4)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print(f"stitching vias: {stitched}")
print("FAILED:" if failed else "all nets routed", failed, flush=True)
os._exit(0)
