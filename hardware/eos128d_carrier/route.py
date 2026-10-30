"""Route eos128d_carrier.kicad_pcb: a small two-layer grid router, then GND pours.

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
PCB = os.path.join(HERE, "eos128d_carrier.kicad_pcb")

GRID = 0.1
# Extra room on the grid, since a line between two free grid points can still
# pass a little closer to copper than either point.
MARGIN = 0.05
CLEARANCE = 0.2
EDGE_CLEARANCE = 0.3
HOLE_CLEARANCE = 0.25
VIA_SIZE, VIA_DRILL = 0.6, 0.3
VIA_COST = 25           # in grid steps, so a via is worth 2.5 mm of track
VIA_PAD_GAP = 0.2       # from a via's ring to its own net's SMD pads, room for a mask dam
TURN_45, TURN_90 = 2.0, 6.0     # in grid steps, per bend

# The charge pump's own loop first, then supplies, then the analog path
# (shortest, over the most ground), then the rest. GND last: the pours do
# most of its work. +5V goes before 3V3_HOST, whose ENA-VIN tie would
# otherwise wrap round the VOUT pin and wall it in.
NETS = [("CP_P", 0.3), ("CP_N", 0.3), ("+5V", 0.3), ("3V3_HOST", 0.3), ("XIAO_5V", 0.3),
        ("+5V_SENS", 0.3), ("3V3_X", 0.3), ("VOUT", 0.25), ("VOUT_F", 0.25),
        ("BUF_OUT", 0.25), ("VOUT_ADC", 0.25), ("READ", 0.25), ("READ_IN", 0.25),
        ("XCK", 0.25), ("SIN", 0.25), ("LOAD", 0.25), ("START", 0.25), ("XRST", 0.25),
        ("XCK_M", 0.25), ("SIN_M", 0.25), ("LOAD_M", 0.25), ("START_M", 0.25),
        ("XRST_M", 0.25), ("ESP_TX", 0.25), ("ESP_RX", 0.25), ("XIAO_TX", 0.25),
        ("XIAO_RX", 0.25), ("SW_HALF", 0.25), ("SW_FULL", 0.25), ("SW_PLAY", 0.25),
        ("TOUCH", 0.25), ("TOUCH_EXT", 0.25), ("LED_5V", 0.3), ("BTN_ADC", 0.25), ("GND", 0.3)]

LAYERS = [pcbnew.F_Cu, pcbnew.B_Cu]

# Bottom-layer area kept for ground under the VOUT path: only the analog nets
# may enter it. Board coordinates (mm from the bottom-left corner, y up).
ANALOG = ("VOUT", "VOUT_F", "VOUT_ADC", "BUF_OUT", "3V3_X", "GND")
KEEPOUTS = [((0.0, 4.0, 14.5, 14.2), 1, ANALOG)]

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
# In a fixed order: the file's order follows KiCad's random UUIDs, and the
# order pads are met in decides how each net's tree grows.
for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
    for p in sorted(fp.Pads(), key=lambda p: (p.GetNumber(), pcbnew.ToMM(p.GetPosition().x),
                                              pcbnew.ToMM(p.GetPosition().y))):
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
        # Pads of one footprint sharing a number are one piece of copper
        # (an exposed pad and its vias): they join the tree together.
        o.group = (fp.GetReference(), p.GetNumber())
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
            # No vias in or against an SMD pad: an open hole there wicks the
            # solder away from the joint. The track leaves the pad first.
            elif hasattr(o, "group"):
                via[sl] &= d >= via_r + VIA_PAD_GAP
            continue
        clr = HOLE_CLEARANCE if o.net == "<hole>" else CLEARANCE
        sl = window(o, clr + max(half, via_r))
        d = o.dist(GX[sl], GY[sl])
        for L in o.layers:
            free[L][sl] &= d >= clr + half + MARGIN
        via[sl] &= d >= clr + via_r + MARGIN
    for (bx0, by0, bx1, by1), L, allowed in KEEPOUTS:
        if net in allowed:
            continue
        # Board coordinates (y up) to KiCad's, as generate.py places them
        region = (GX >= 100 + bx0) & (GX <= 100 + bx1) & (GY >= 100 - by1) & (GY <= 100 - by0)
        free[L] &= ~region
        via &= ~region
    via &= free[0] & free[1] | (own[0] & own[1])
    return free, via, own


def turn_cost(d0, d1):
    """Cost of turning from step direction d0 to d1 (indices into DIRS, -1
    before the first step); None for a turn sharper than 90 degrees."""
    if d0 < 0 or d0 == d1:
        return 0.0
    (a, b, _), (c, d, _) = DIRS[d0], DIRS[d1]
    dot = (a * c + b * d) / (math.hypot(a, b) * math.hypot(c, d))
    if dot > 0.5:
        return TURN_45
    if dot > -0.5:
        return TURN_90
    return None


def astar(free, via, sources, target, goal):
    """A* over (cell, layer, direction of arrival), so that turns can cost:
    it keeps tracks from zig-zagging, and makes two 45-degree bends cheaper
    than one right angle."""
    gx, gy = goal
    dist = {}
    prev = {}
    heap = []
    for s in sources:
        st = s + (-1,)
        dist[st] = 0.0
        heapq.heappush(heap, (0.0, 0.0, st))
    while heap:
        _, dc, cur = heapq.heappop(heap)
        if dc > dist[cur]:
            continue
        i, j, L, d = cur
        if (i, j, L) in target:
            path = [cur]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return [c[:3] for c in path[::-1]]
        steps = []
        for k, (di, dj, c) in enumerate(DIRS):
            ni, nj = i + di, j + dj
            if not (0 <= ni < NX and 0 <= nj < NY) or not free[L][ni, nj]:
                continue
            if di and dj and not (free[L][ni, j] and free[L][i, nj]):
                continue
            t = turn_cost(d, k)
            if t is None:
                continue
            steps.append(((ni, nj, L, k), c + t))
        if via[i, j]:
            # After a via the track may leave in any direction.
            steps.append(((i, j, 1 - L, -1), VIA_COST))
        for nxt, c in steps:
            nd = dc + c
            if nd < dist.get(nxt, math.inf):
                dist[nxt] = nd
                prev[nxt] = cur
                # Octile distance: the exact length of an unobstructed path
                dx, dy = abs(nxt[0] - gx), abs(nxt[1] - gy)
                h = max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)
                heapq.heappush(heap, (nd + h, nd, nxt))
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
    for (bx0, by0, bx1, by1), KL, allowed in KEEPOUTS:
        if KL == L and net not in allowed and \
                ((px >= 100 + bx0) & (px <= 100 + bx1) & (py >= 100 - by1) & (py <= 100 - by0)).any():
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


def octilinear(a, b):
    di, dj = b[0] - a[0], b[1] - a[1]
    return di == 0 or dj == 0 or abs(di) == abs(dj)


def direction(a, b):
    di, dj = b[0] - a[0], b[1] - a[1]
    n = math.hypot(di, dj)
    return di / n, dj / n


def bend_ok(a, b, c):
    """The corner a-b-c turns by 90 degrees or less."""
    if a is None or c is None or a == b or b == c:
        return True
    (p, q), (r, t) = direction(a, b), direction(b, c)
    return p * r + q * t > -1e-9


def corners(run):
    """The cells of a run where its direction changes, plus both ends."""
    out = [run[0]]
    for k in range(1, len(run) - 1):
        if direction(run[k - 1], run[k]) != direction(run[k], run[k + 1]):
            out.append(run[k])
    if len(run) > 1:
        out.append(run[-1])
    return out


def straighten(net, half, path):
    """Split at vias, then pull each layer run tight, keeping every segment
    horizontal, vertical or at 45 degrees: a corner is skipped wherever one
    such segment, or a dogleg of two, stays clear of other copper."""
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
        pts = corners(run)
        clear = lambda a, b: segment_clear(net, half, L, xy(a), xy(b))
        res = [pts[0]]
        k = 0
        while k < len(pts) - 1:
            before = res[-2] if len(res) > 1 else None
            after = lambda m: pts[m + 1] if m + 1 < len(pts) else None
            choice = None
            for m in range(len(pts) - 1, k, -1):
                a, b = pts[k], pts[m]
                if m == k + 1 or octilinear(a, b):
                    if bend_ok(before, a, b) and bend_ok(a, b, after(m)) and \
                            (m == k + 1 or clear(a, b)):
                        choice = (m, [])
                        break
                    continue
                # Dogleg: the diagonal part first or last
                di, dj = int(b[0] - a[0]), int(b[1] - a[1])
                n = min(abs(di), abs(dj))
                si, sj = (di > 0) - (di < 0), (dj > 0) - (dj < 0)
                for c in ((a[0] + si * n, a[1] + sj * n, L), (b[0] - si * n, b[1] - sj * n, L)):
                    if bend_ok(before, a, c) and bend_ok(a, c, b) and bend_ok(c, b, after(m)) \
                            and clear(a, c) and clear(c, b):
                        choice = (m, [c])
                        break
                if choice:
                    break
            m, mid = choice
            res += mid + [pts[m]]
            k = m
        out.append(res)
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


def segment_cells(L, a, b):
    """Grid cells along a straight track, for joining later branches to it."""
    n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / (GRID / 2))))
    out = set()
    for k in range(n + 1):
        x = a[0] + (b[0] - a[0]) * k / n
        y = a[1] + (b[1] - a[1]) * k / n
        out.add((int(round((x - X0) / GRID)), int(round((y - Y0) / GRID)), L))
    return out


def pad_cells(o):
    sl = window(o, 0)
    d = o.dist(GX[sl], GY[sl])
    ii, jj = np.nonzero(d <= 0)
    return {(sl[0].start + int(i), sl[1].start + int(j), L) for i, j in zip(ii, jj) for L in o.layers}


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
    def group_cells(o):
        return set().union(*(pad_cells(q) for q in pads if q.group == o.group))

    tree = group_cells(pads[0])
    todo = [q for q in pads if q.group != pads[0].group]
    # A pad that can't be reached yet may be once more of the net is down
    # (a pin walled in next to an exposed pad not yet joined): it gets one
    # more try at the end.
    deferred = set()
    while todo:
        # Nearest pad to the tree first
        tx = np.mean([xy(c)[0] for c in tree])
        ty = np.mean([xy(c)[1] for c in tree])
        todo.sort(key=lambda o: (id(o) in deferred, math.hypot(o.geom[0] - tx, o.geom[1] - ty)))
        o = todo.pop(0)
        todo = [q for q in todo if q.group != o.group]
        target = group_cells(o)
        goal = ((o.geom[0] - X0) / GRID, (o.geom[1] - Y0) / GRID)
        path = astar(free, via, tree, target, goal)
        if path is None:
            if id(o) not in deferred and todo:
                deferred.add(id(o))
                todo.append(o)
            else:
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
                    tree |= segment_cells(L, a, b)
            if k < len(runs) - 1:
                add_via(net, xy(run[-1]))
                i, j, _ = run[-1]
                tree |= {(i, j, 0), (i, j, 1)}
        # The new copper joins the tree (as laid, not as searched: straightening
        # moves it off the search path), and blocks the next nets.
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
