#!/usr/bin/env python3
"""Tidy the ADSB_Test board after a Freerouting import (KiCad's Python, numpy).

    & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" boards/adsb-test/hardware/gen/tidy_routing.py [--dry-run]

Close KiCad first (or reload without saving afterwards). Items in ROUTED_BY_SCRIPT are never touched.
1. Rip up: autorouted tracks/vias of the differential-pair classes (USB_90R, MIPI_100R, ETH_100R; route those
   by hand with the diff-pair router), copper closer than the edge clearance to the board edge / slots / corner
   holes, vias connected on fewer than two layers, then (repeatedly) tracks with a loose end.
2. Widen: PWR_HI tracks to 0.8 mm and PWR tracks to 0.3 mm, else the widest of a few steps that keeps clearance.
3. Bridge: per net, copper islands are joined by a 3-layer grid router (B.Cu, In1.Cu, F.Cu; In2 stays a plane)
   that may add vias. New items go in the group BRIDGED_BY_SCRIPT. Ground is left to the fills and fan-out vias.
Then zones are refilled and the board saved; run DRC afterwards.

Options: net names (bridge only those), --dry-run, --drc=report.json (first delete the tracks/vias a kicad-cli DRC
report flags), --lane="x0,y0,x1,y1;..." (page mm: keep B.Cu and vias out of these rects, e.g. a diff-pair lane
that is routed by hand; the bridge router may still cross under it on In1/F.Cu), --pcb=other.kicad_pcb,
--layers=B.Cu,In2.Cu,In3.Cu,F.Cu (routing layers, B.Cu first) and --planes=In1.Cu,In4.Cu for a 6-layer copy.
"""
import heapq
import math
import sys
import time
from pathlib import Path

import numpy as np
import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_pcb as g  # noqa: E402
import router as rt  # noqa: E402

FM, TM = pcbnew.FromMM, pcbnew.ToMM
PAIR_CLASSES = {"USB_90R", "MIPI_100R", "ETH_100R"}
WIDTH = {"PWR_HI": [0.8, 0.6, 0.5, 0.4, 0.3, 0.25, 0.2, 0.15], "PWR": [0.3, 0.25, 0.2, 0.15]}
BRIDGE_W = {"PWR_HI": [0.8, 0.5, 0.3, 0.15], "PWR": [0.3, 0.15], "RF_50R": [], "Default": [0.15]}
CLEAR, EDGE, VIA, VIA_COST = 0.15, 0.5, (0.6, 0.3), 40.0   # via cost in 0.1 mm grid cells: a via pair must save ~8 mm
MARGIN = 0.01        # routed with CLEAR + MARGIN so grid rounding stays inside the rule
LAYERS = ["B.Cu", "In1.Cu", "F.Cu"]   # routing layers, B.Cu first (--layers=)
PLANES = ["In2.Cu"]                   # plane layers: a via touching them counts as connected (--planes=)
PCB = g.PCB                           # --pcb=
SCRIPT_GROUPS = ("ROUTED_BY_SCRIPT",)
NEW_GROUP = "BRIDGED_BY_SCRIPT"


def short(n):
    return n.split("/")[-1]


def pt_seg(px, py, x0, y0, x1, y1):
    vx, vy = x1 - x0, y1 - y0
    L2 = vx * vx + vy * vy
    t = 0 if L2 == 0 else max(0, min(1, ((px - x0) * vx + (py - y0) * vy) / L2))
    return math.hypot(px - (x0 + t * vx), py - (y0 + t * vy))


def seg_rect(s, r):
    x0, y0, x1, y1 = r
    if any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in ((s[0], s[1]), (s[2], s[3]))):
        return 0.0
    edges = [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    return min(rt.seg_dist(s, e) for e in edges)


def tseg(t):
    return TM(t.GetStart().x), TM(t.GetStart().y), TM(t.GetEnd().x), TM(t.GetEnd().y)


class Board:
    def __init__(self):
        self.b = pcbnew.LoadBoard(str(PCB))
        self.lid = {n: self.b.GetLayerID(n) for n in LAYERS}
        self.protected = set()
        for G in self.b.Groups():
            if G.GetName() in SCRIPT_GROUPS:
                self.protected |= {i.m_Uuid.AsString() for i in G.GetItems()}
        self.box = (g.OX, g.OY, g.OX + g.W, g.OY + g.H)
        self.keep = g.board_keepouts()                # slots (+0.5 already) and corner holes
        self.lane = []                                # --lane= rects: B.Cu and vias kept free (hand-routed pairs)
        self.pads = [p for f in self.b.GetFootprints() for p in f.Pads()]
        self.group = next((G for G in self.b.Groups() if G.GetName() == NEW_GROUP), None)
        if self.group is None:
            self.group = pcbnew.PCB_GROUP(self.b)
            self.group.SetName(NEW_GROUP)
            self.b.Add(self.group)

    def cls(self, item):
        return item.GetNetClassName().split(",")[0]

    def free_items(self):
        return [t for t in self.b.GetTracks() if t.m_Uuid.AsString() not in self.protected]

    def delete(self, items):
        for t in items:
            self.b.Delete(t)

    # ---------- connectivity ----------
    def touches(self, net, layer, x, y, skip=None, tol=0.02):
        """Is (x, y) on `layer` on some other copper of `net` (pad, via, track, zone fill)?"""
        P = pcbnew.VECTOR2I(FM(x), FM(y))
        skip = skip.m_Uuid.AsString() if skip is not None else None
        for p in self.pads_by_net.get(net, ()):
            if p.IsOnLayer(layer) and p.HitTest(P, FM(tol)):
                return True
        for t in self.tracks_by_net.get(net, ()):
            if t.m_Uuid.AsString() == skip:
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                if math.hypot(TM(t.GetPosition().x) - x, TM(t.GetPosition().y) - y) <= TM(t.GetWidth(layer)) / 2 + tol:
                    return True
            elif t.GetLayer() == layer and pt_seg(x, y, *tseg(t)) <= TM(t.GetWidth()) / 2 + tol:
                return True
        for z in self.zones_by_net.get(net, ()):
            if z.IsOnLayer(layer) and z.HitTestFilledArea(layer, P, 0):
                return True
        return False

    def index(self):
        self.pads_by_net, self.tracks_by_net, self.zones_by_net = {}, {}, {}
        for p in self.pads:
            self.pads_by_net.setdefault(p.GetNetname(), []).append(p)
        for t in self.b.GetTracks():
            self.tracks_by_net.setdefault(t.GetNetname(), []).append(t)
        for z in self.b.Zones():
            if not z.GetIsRuleArea():
                self.zones_by_net.setdefault(z.GetNetname(), []).append(z)

    def fill(self):
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())


# ---------------- 1. rip up ----------------
def rip(B):
    pair = [t for t in B.free_items() if B.cls(t) in PAIR_CLASSES]
    B.delete(pair)
    edge = []
    x0, y0, x1, y1 = B.box
    for t in B.free_items():
        if t.Type() == pcbnew.PCB_VIA_T:
            c = (TM(t.GetPosition().x), TM(t.GetPosition().y))
            s, hw = (*c, *c), TM(t.GetWidth(pcbnew.F_Cu)) / 2
        else:
            s, hw = tseg(t), TM(t.GetWidth()) / 2
        near_edge = min(min(s[0], s[2]) - x0, x1 - max(s[0], s[2]), min(s[1], s[3]) - y0, y1 - max(s[1], s[3]))
        if near_edge < EDGE + hw - 1e-3 or any(seg_rect(s, k) < hw - 1e-3 for k in B.keep):
            edge.append(t)
    B.delete(edge)
    dangling, loose = clean(B)
    print(f"rip: {len(pair)} pair-class items, {len(edge)} too near an edge/slot, {dangling} dangling vias, "
          f"{loose} loose tracks")


def clean(B):
    """Delete vias connected on fewer than two layers and tracks with a loose end (repeatedly). Ground is left
    alone (its vias and stubs hang on the fills). Returns (vias, tracks) deleted."""
    nv = nt = 0
    while True:
        B.fill()
        B.index()
        gone = []
        for t in B.b.GetTracks():
            if t.Type() != pcbnew.PCB_VIA_T or t.GetNetname() in ("GND", ""):
                continue
            x, y = TM(t.GetPosition().x), TM(t.GetPosition().y)
            if sum(B.touches(t.GetNetname(), B.b.GetLayerID(L), x, y, skip=t) for L in LAYERS + PLANES) < 2:
                gone.append(t)
        B.delete(gone)
        nv += len(gone)
        B.index()
        k = prune(B)
        nt += k
        if not gone and not k:
            return nv, nt


def prune(B):
    """Tracks with a loose end (script ones too: a dead end is never wanted)."""
    total = 0
    while True:
        gone = []
        for t in B.b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() in ("GND", ""):
                continue
            s = tseg(t)
            if not (B.touches(t.GetNetname(), t.GetLayer(), s[0], s[1], skip=t)
                    and B.touches(t.GetNetname(), t.GetLayer(), s[2], s[3], skip=t)):
                gone.append(t)
        if not gone:
            return total
        B.delete(gone)
        total += len(gone)
        B.index()


# ---------------- 2. widen ----------------
def widen(B):
    """Widen autorouted power tracks; one that cannot even reach the smallest step is deleted (re-bridged later)."""
    done, kept, dropped = 0, 0, []
    obs_cache = {}
    for t in B.free_items():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        steps = WIDTH.get(B.cls(t))
        w0 = TM(t.GetWidth())
        if not steps or w0 >= steps[0] - 1e-6:
            continue
        key = (t.GetNetname(), t.GetLayer())
        if key not in obs_cache:
            obs_cache[key] = rt.obstacles(B.b, t.GetLayer(), t.GetNetname(), None, [])
        s = tseg(t)
        for w in steps:
            if w <= w0 + 1e-6:
                kept += 1
                break
            if fits(B, s, w / 2, obs_cache[key]):
                t.SetWidth(FM(w))
                # other items of this net on this layer now see the wider track; other nets' caches are stale
                for k in [k for k in obs_cache if k[1] == t.GetLayer() and k[0] != t.GetNetname()]:
                    del obs_cache[k]
                done += 1
                break
        else:
            dropped.append(t)
    B.delete(dropped)
    print(f"widen: {done} power tracks widened, {kept} left as they were, {len(dropped)} too thin and no room "
          "(deleted, re-bridged)")


def fits(B, s, hw, obs):
    x0, y0, x1, y1 = B.box
    if min(min(s[0], s[2]) - x0, x1 - max(s[0], s[2]), min(s[1], s[3]) - y0, y1 - max(s[1], s[3])) < EDGE + hw:
        return False
    if any(seg_rect(s, k) < hw for k in B.keep):
        return False
    for item in obs:
        kind, geo = item[0], item[1]
        c = max(CLEAR, item[2] if len(item) > 2 else 0)
        if kind == "rect":
            d = seg_rect(s, geo)
        elif kind == "circle":
            d = pt_seg(geo[0], geo[1], *s) - geo[2]
        else:
            d = rt.seg_dist(s, geo[:4]) - geo[4]
        if d < hw + c - 1e-4:
            return False
    return True


# ---------------- 3. bridge ----------------
def islands(B, net):
    """Union-find over the net's pads / tracks / vias / zones -> list of item lists."""
    items = B.pads_by_net.get(net, []) + B.tracks_by_net.get(net, []) + B.zones_by_net.get(net, [])
    parent = list(range(len(items)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def pts(it):
        if isinstance(it, pcbnew.PAD):
            c = it.GetPosition()
            return [(TM(c.x), TM(c.y), L) for L in LAYERS if it.IsOnLayer(B.lid[L])]
        if it.Type() == pcbnew.PCB_VIA_T:
            c = it.GetPosition()
            return [(TM(c.x), TM(c.y), L) for L in LAYERS + PLANES]
        if isinstance(it, pcbnew.ZONE):
            return []
        s = tseg(it)
        L = B.b.GetLayerName(it.GetLayer())
        return [(s[0], s[1], L), (s[2], s[3], L)]

    def hit(it, x, y, L):
        lid = B.b.GetLayerID(L)
        P = pcbnew.VECTOR2I(FM(x), FM(y))
        if isinstance(it, pcbnew.PAD):
            return it.IsOnLayer(lid) and it.HitTest(P, FM(0.02))
        if isinstance(it, pcbnew.ZONE):
            return it.IsOnLayer(lid) and it.HitTestFilledArea(lid, P, 0)
        if it.Type() == pcbnew.PCB_VIA_T:
            return math.hypot(TM(it.GetPosition().x) - x, TM(it.GetPosition().y) - y) <= TM(it.GetWidth(lid)) / 2 + .02
        return it.GetLayer() == lid and pt_seg(x, y, *tseg(it)) <= TM(it.GetWidth()) / 2 + 0.02

    P = [pts(it) for it in items]
    for a in range(len(items)):
        for x, y, L in P[a]:
            for c in range(len(items)):
                if c != a and find(a) != find(c) and hit(items[c], x, y, L):
                    parent[find(a)] = find(c)
    groups = {}
    for a in range(len(items)):
        groups.setdefault(find(a), []).append(items[a])
    # zones without anything on them are not islands to connect
    return [v for v in groups.values() if not all(isinstance(i, pcbnew.ZONE) for i in v)]


def paint(win, items, L, lid):
    """Cells of `win` covered by the copper of `items` on layer L."""
    m = np.zeros((win.ny, win.nx), dtype=bool)
    X, Y = win.X[None, :], win.Y[:, None]
    for it in items:
        if isinstance(it, pcbnew.ZONE):
            continue
        if isinstance(it, pcbnew.PAD):
            if not it.IsOnLayer(lid):
                continue
            r = rt.pad_rect(it)
            i0, i1, j0, j1 = win.sl(*r)
            for j in range(j0, j1):
                for i in range(i0, i1):
                    x, y = win.xy(i, j)
                    if it.HitTest(pcbnew.VECTOR2I(FM(x), FM(y)), -FM(0.03)):
                        m[j, i] = True
            continue
        if it.Type() == pcbnew.PCB_VIA_T:
            cx, cy, r = TM(it.GetPosition().x), TM(it.GetPosition().y), TM(it.GetWidth(lid)) / 2 - 0.03
            m |= (X - cx) ** 2 + (Y - cy) ** 2 <= r * r
            continue
        if it.GetLayer() != lid:
            continue
        ax, ay, bx, by = tseg(it)
        r = TM(it.GetWidth()) / 2 - 0.03
        vx, vy = bx - ax, by - ay
        L2 = vx * vx + vy * vy or 1e-9
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / L2, 0, 1)
        m |= (X - (ax + t * vx)) ** 2 + (Y - (ay + t * vy)) ** 2 <= max(r, 0.02) ** 2
    return m


def astar3(free, viafree, src, tgt, turn=0.6, pen=None, vpen=None):
    """free[k]: bool maps per layer; viafree: bool map; src/tgt[k]: bool maps; pen[k] / vpen: extra cost per cell
    (crossing copper that may be ripped up). Returns [(k, i, j)] or None."""
    K = len(free)
    ny, nx = free[0].shape
    tj, ti = np.nonzero(np.any(np.stack(tgt), axis=0))
    if len(ti) == 0:
        return None
    # heuristic: distance to the target bbox
    tx0, tx1, ty0, ty1 = ti.min(), ti.max(), tj.min(), tj.max()

    def h(i, j):
        dx = max(tx0 - i, 0, i - tx1)
        dy = max(ty0 - j, 0, j - ty1)
        return max(dx, dy) + 0.4142 * min(dx, dy)

    INF = 1e18
    gcost, prev, heap = {}, {}, []
    for k in range(K):
        for j, i in zip(*np.nonzero(src[k] & free[k])):
            s = (k, int(i), int(j), 8)
            gcost[s] = 0.0
            prev[s] = None
            heapq.heappush(heap, (h(i, j), 0.0, s))
    pops = 0
    while heap:
        f, gc, s = heapq.heappop(heap)
        if gc > gcost.get(s, INF):
            continue
        k, i, j, d = s
        if tgt[k][j, i] and prev[s] is not None:
            path = []
            while s is not None:
                path.append(s[:3])
                s = prev[s]
            return path[::-1]
        pops += 1
        if pops > 3_000_000:
            return None
        moves = []
        for nd, (di, dj) in enumerate(rt.DIRS):
            ni, nj = i + di, j + dj
            if not (0 <= ni < nx and 0 <= nj < ny) or not free[k][nj, ni]:
                continue
            if di and dj and not (free[k][j, ni] and free[k][nj, i]):
                continue
            ts = 0 if d == 8 else min((nd - d) % 8, (d - nd) % 8)
            if ts > 2:
                continue
            extra = pen[k][nj, ni] if pen is not None else 0.0
            moves.append(((k, ni, nj, nd), (1.4142 if di and dj else 1.0) + turn * ts + extra))
        if viafree[j, i]:
            for nk in range(K):
                if nk != k and free[nk][j, i]:
                    moves.append(((nk, i, j, 8), VIA_COST + (vpen[j, i] if vpen is not None else 0.0)))
        for ns, c in moves:
            ng = gc + c
            if ng < gcost.get(ns, INF):
                gcost[ns] = ng
                prev[ns] = s
                heapq.heappush(heap, (ng + h(ns[1], ns[2]), ng, ns))
    return None


def bridge_pair(B, net, A, Bi, widths, margin=6.0, rip=False):
    """Join island A (list of items) to island Bi on the 3 layers. Returns None if it failed, else the set of
    other nets whose autorouted copper had to be ripped up for it (empty unless rip=True)."""
    # closest points between the islands decide the window
    ida = {i.m_Uuid.AsString() for i in A}
    pa = [(TM(i.GetPosition().x), TM(i.GetPosition().y)) for i in A if not isinstance(i, pcbnew.ZONE)]
    pb = [(TM(i.GetPosition().x), TM(i.GetPosition().y)) for i in Bi if not isinstance(i, pcbnew.ZONE)]
    for it in A + Bi:
        if not isinstance(it, (pcbnew.PAD, pcbnew.ZONE)) and it.Type() != pcbnew.PCB_VIA_T:
            s = tseg(it)
            (pa if it.m_Uuid.AsString() in ida else pb).extend([(s[0], s[1]), (s[2], s[3])])
    a, b = min(((p, q) for p in pa for q in pb), key=lambda pq: math.hypot(pq[0][0] - pq[1][0], pq[0][1] - pq[1][1]))
    x0 = max(B.box[0], min(a[0], b[0]) - margin)
    y0 = max(B.box[1], min(a[1], b[1]) - margin)
    x1 = min(B.box[2], max(a[0], b[0]) + margin)
    y1 = min(B.box[3], max(a[1], b[1]) + margin)
    win = rt.Window(x0, y0, x1, y1)
    lids = [B.lid[L] for L in LAYERS]
    # copper that may be ripped up: autorouted tracks / vias of other nets (not script, not ground, not bridged
    # by this tool) within 3 mm of the stranded island
    soft_items = []
    if rip:
        bpads = [i for i in Bi if isinstance(i, pcbnew.PAD)] or [i for i in Bi if not isinstance(i, pcbnew.ZONE)]
        bp = [(TM(i.GetPosition().x), TM(i.GetPosition().y)) for i in bpads]
        mine = {i.m_Uuid.AsString() for i in B.group.GetItems()}
        for t in B.b.GetTracks():
            u = t.m_Uuid.AsString()
            if t.GetNetname() in (net, "GND", "") or u in mine:
                continue
            # script routing stays, except thin power fall-backs (0.15-0.3 mm detours that can wall pins in)
            if u in B.protected and not (t.Type() != pcbnew.PCB_VIA_T and B.cls(t) == "PWR_HI"
                                         and TM(t.GetWidth()) < 0.5):
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                c = [(TM(t.GetPosition().x), TM(t.GetPosition().y))]
            else:
                q = tseg(t)
                c = [(q[0], q[1]), (q[2], q[3]), ((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)]
            if any(math.hypot(cx - px, cy - py) < 3.0 for cx, cy in c for px, py in bp):
                soft_items.append(t)
    soft = frozenset(t.m_Uuid.AsString() for t in soft_items)
    obs = [rt.obstacles(B.b, lid, net, win, [], ignore=soft) for lid in lids]
    sobs = []
    for lid in lids:
        o = []
        for t in soft_items:
            if t.Type() == pcbnew.PCB_VIA_T:
                o.append(("circle", (TM(t.GetPosition().x), TM(t.GetPosition().y), TM(t.GetWidth(lid)) / 2)))
            elif t.GetLayer() == lid:
                o.append(("seg", (*tseg(t), TM(t.GetWidth()) / 2)))
        sobs.append(o)
    keep = [("rect", k, 0.0) for k in B.keep]
    src = [paint(win, A, L, lid) for L, lid in zip(LAYERS, lids)]
    tgt = [paint(win, Bi, L, lid) for L, lid in zip(LAYERS, lids)]
    own = [s | t for s, t in zip(src, tgt)]
    vblk = rt.board_edge_block(win, B.box, EDGE + VIA[0] / 2) | rt.blocked(win, keep, 0.0, VIA[0] / 2)
    own_vias = [("circle", (TM(t.GetPosition().x), TM(t.GetPosition().y), VIA[0] / 2))
                for t in B.tracks_by_net.get(net, []) if t.Type() == pcbnew.PCB_VIA_T]
    vblk |= rt.blocked(win, own_vias, 0.15, VIA[0] / 2)
    lane = [("rect", k, 0.0) for k in B.lane]
    if lane:
        vblk |= rt.blocked(win, lane, CLEAR + MARGIN, VIA[0] / 2)
    vsoft = np.zeros_like(vblk)
    for o, so in zip(obs, sobs):
        vblk |= rt.blocked(win, o, CLEAR + MARGIN, VIA[0] / 2)
        if so:
            vsoft |= rt.blocked(win, so, CLEAR, VIA[0] / 2)
    own_pads = np.zeros_like(vblk)
    smd = [p for p in B.pads_by_net.get(net, []) if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    for k, lid in enumerate(lids):
        own_pads |= paint(win, smd, LAYERS[k], lid)
    viafree = ~vblk & ~own_pads
    for w in widths:
        free, pen = [], []
        for k in range(len(LAYERS)):
            blk = rt.blocked(win, obs[k] + keep + (lane if k == 0 else []), CLEAR + MARGIN, w / 2) | \
                rt.board_edge_block(win, B.box, EDGE + w / 2)
            free.append(~blk)            # own copper too: a track along a pin edge must still clear its neighbours
            if rip:
                pen.append(np.where(rt.blocked(win, sobs[k], CLEAR, w / 2) & ~own[k], 25.0, 0.0))
        path = astar3(free, viafree, src, tgt, pen=pen if rip else None,
                      vpen=np.where(vsoft, 60.0, 0.0) if rip else None)
        if path is None:
            continue
        made = add_path(B, net, path, win, w)
        victims = set()
        for t in soft_items:                 # rip up only what the new copper actually clashes with
            if clashes(t, made):
                victims.add(t.GetNetname())
                B.b.Delete(t)
        return victims
    return None


def clashes(t, made):
    if t.Type() == pcbnew.PCB_VIA_T:
        c = (TM(t.GetPosition().x), TM(t.GetPosition().y))
        tg, thw, tl = (*c, *c), TM(t.GetWidth(pcbnew.F_Cu)) / 2, None
    else:
        tg, thw, tl = tseg(t), TM(t.GetWidth()) / 2, t.GetLayer()
    for kind, geo, hw, lid in made:
        if tl is not None and kind == "seg" and lid != tl:
            continue
        if rt.seg_dist(tg, geo) < thw + hw + CLEAR - 1e-3:
            return True
    return False


def add_path(B, net, path, win, w):
    """Add the path's tracks and vias (group BRIDGED_BY_SCRIPT). Returns [(kind, (x0, y0, x1, y1), half w, layer)]."""
    netinfo = B.b.FindNet(net)
    made = []
    runs, cur = [], [path[0]]
    for p in path[1:]:
        if p[0] != cur[-1][0]:
            runs.append(cur)
            v = pcbnew.PCB_VIA(B.b)
            x, y = win.xy(p[1], p[2])
            v.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
            v.SetWidth(FM(VIA[0]))
            v.SetDrill(FM(VIA[1]))
            v.SetNet(netinfo)
            B.b.Add(v)
            B.group.AddItem(v)
            made.append(("via", (x, y, x, y), VIA[0] / 2, None))
            cur = [p]
        else:
            cur.append(p)
    runs.append(cur)
    for run in runs:
        if len(run) < 2:
            continue
        lid = B.lid[LAYERS[run[0][0]]]
        pts = [run[0]]
        for a, b, c in zip(run, run[1:], run[2:]):
            if (b[1] - a[1], b[2] - a[2]) != (c[1] - b[1], c[2] - b[2]):
                pts.append(b)
        pts.append(run[-1])
        segs = [(*win.xy(a[1], a[2]), *win.xy(b[1], b[2]), w) for a, b in zip(pts, pts[1:]) if a != b]
        for t in rt.add_segments(B.b, netinfo, lid, segs, B.group):
            t.SetLocked(False)
        made += [("seg", sg[:4], w / 2, lid) for sg in segs]
    return made


def bridge(B, only=None, rounds=4):
    """Join copper islands net by net. Rounds before the last may rip up autorouted copper of other nets that is in
    the way; those nets are bridged again in the next round. The last round only routes round things."""
    B.index()
    nets = sorted(n for n in B.pads_by_net if n not in ("", "GND") and not n.startswith("unconnected"))
    todo = [n for n in nets if not only or short(n) in only]
    fixed = 0
    left = []
    for rnd in range(1, rounds + 1):
        rip = rnd < rounds
        victims, left = set(), []
        for net in todo:
            cls = B.cls(B.pads_by_net[net][0])
            if cls in PAIR_CLASSES or cls == "RF_50R":
                continue
            isl = islands(B, net)
            if len(isl) < 2:
                continue
            widths = BRIDGE_W.get(cls, [0.15])
            t0, n0, failed = time.time(), len(isl) - 1, set()

            def key(I):
                return frozenset(i.m_Uuid.AsString() for i in I)

            def gap(J, I):
                pa = [it.GetPosition() for it in J if not isinstance(it, pcbnew.ZONE)]
                pb = [it.GetPosition() for it in I if not isinstance(it, pcbnew.ZONE)]
                return min((p - q).EuclideanNorm() for p in pa for q in pb) if pa and pb else 1e12

            while True:
                isl = sorted(islands(B, net), key=len, reverse=True)
                rest = [I for I in isl[1:] if key(I) not in failed]
                if not rest:
                    break
                I = min(rest, key=lambda I: gap(isl[0], I))        # nearest island to the main one first
                res = bridge_pair(B, net, isl[0], I, widths)
                if res is None and rip:
                    res = bridge_pair(B, net, isl[0], I, widths, margin=8.0, rip=True)
                if res is not None:
                    fixed += 1
                    victims |= res
                    B.index()
                else:
                    failed.add(key(I))
                    where = [f"{i.GetParentFootprint().GetReference()}.{i.GetNumber()}" for i in I
                             if isinstance(i, pcbnew.PAD)]
                    left.append((net, f"{short(net)} ({' '.join(where) or 'track/via'})"))
            print(f"  r{rnd} {short(net):22s} {n0} gap(s)  {time.time() - t0:5.1f} s")
        B.fill()
        B.index()
        print(f"round {rnd}: {fixed} gaps joined so far; ripped up for room: "
              + (" ".join(sorted(short(v) for v in victims)) or "nothing"))
        todo = sorted(victims | {n for n, _ in left})
        if not victims and not left:
            break
    print("bridge: left for hand routing: " + ("; ".join(t for _, t in left) or "none"))


def drc_rip(B, path):
    """Delete the tracks / vias a kicad-cli DRC report (--format json) flags: clearance (the track or via side, never
    script RF / crystal routing), dangling tracks and vias. The bridge step then reconnects their nets."""
    import json
    rep = json.load(open(path, encoding="utf-8"))
    kinds = {"clearance", "track_dangling", "via_dangling", "shorting_items", "hole_clearance"}
    want = set()
    for v in rep.get("violations", []):
        if v["type"] in kinds:
            want |= {i["uuid"] for i in v["items"]}
    gone = [t for t in B.b.GetTracks() if t.m_Uuid.AsString() in want
            and not (t.m_Uuid.AsString() in B.protected and B.cls(t) != "PWR_HI")]
    B.delete(gone)
    B.index()
    print(f"drc: {len(gone)} flagged tracks/vias deleted")


def main():
    global PCB, LAYERS, PLANES
    dry = "--dry-run" in sys.argv
    opt = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    if "--pcb" in opt:
        PCB = Path(opt["--pcb"]).resolve()
    if "--layers" in opt:
        LAYERS = opt["--layers"].split(",")
    if "--planes" in opt:
        PLANES = opt["--planes"].split(",")
    only = {a for a in sys.argv[1:] if not a.startswith("--")}
    B = Board()
    B.index()
    drc = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--drc=")), None)
    lane = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--lane=")), "")
    B.lane = [tuple(map(float, r.split(","))) for r in lane.split(";") if r.strip()]
    if drc:
        drc_rip(B, drc)
    if not only:
        rip(B)
        widen(B)
    B.fill()
    B.index()
    bridge(B, only)
    nv, nt = clean(B)                                # leftovers of ripped-up copper
    print(f"clean: {nv} dangling vias, {nt} loose tracks")
    if nv or nt:
        bridge(B, only, rounds=1)
        nv, nt = clean(B)
        print(f"clean: {nv} dangling vias, {nt} loose tracks")
    B.fill()
    if dry:
        print("dry run: not saved")
        return
    pro = PCB.with_suffix(".kicad_pro")
    keep = pro.read_text(encoding="utf-8")
    pcbnew.SaveBoard(str(PCB), B.b)
    pro.write_text(keep, encoding="utf-8", newline="\n")
    print("saved", PCB)


if __name__ == "__main__":
    main()
