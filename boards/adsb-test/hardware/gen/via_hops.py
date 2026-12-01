#!/usr/bin/env python3
r"""Find via 'hops' on a board (KiCad's Python): a net goes down a via, runs a short way on another layer and comes
back up to B.Cu. Says whether a straight B.Cu track between the two vias would have been clear, and lists the
crystal nets that have any via.

    & "C:\Program Files\KiCad\10.0\bin\python.exe" boards/adsb-test/hardware/gen/via_hops.py BOARD [max_mm]
          [--rip [--skip=NET,...]]

--rip deletes each hop (its tracks and both vias) and saves; then re-join those nets with
tidy_routing.py NET... (its via cost keeps them on B.Cu where a detour of up to ~8 mm exists). Check DRC after:
skip nets whose islands join through zone fills (3V3_DEV) and hops that are the only way through.
"""
import collections
import math
import sys

import pcbnew

from pathlib import Path  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import router as rt  # noqa: E402
import tidy_routing as tr  # noqa: E402

TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
MAXL = float(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else 6.0
BCU = b.GetLayerID("B.Cu")
grp = {}
for G in b.Groups():
    for i in G.GetItems():
        grp[i.m_Uuid.AsString()] = G.GetName()

K = lambda x, y: (round(x, 2), round(y, 2))
by_net = collections.defaultdict(list)
for t in b.GetTracks():
    by_net[t.GetNetname()].append(t)

CRYSTALS = ["ETH_XI", "ETH_XO", "HUB_XI", "HUB_XO", "FT_XI", "FT_XO", "RP_XI", "RP_XO", "RP_XO_R", "XTAL32_P", "XTAL32_N"]
print("crystal nets with vias:")
for n, items in by_net.items():
    if n.split("/")[-1] in CRYSTALS:
        v = [t for t in items if t.Type() == pcbnew.PCB_VIA_T]
        if v:
            print(f"  {n.split('/')[-1]}: {len(v)} via(s) " + " ".join(f"({TM(x.GetPosition().x):.1f},{TM(x.GetPosition().y):.1f})" for x in v))

hops = []
RIP = []
SKIP = set(next((a.split('=',1)[1] for a in sys.argv if a.startswith('--skip=')), '').split(','))
for n, items in by_net.items():
    if n in ("", "GND"):
        continue
    vias = {K(TM(t.GetPosition().x), TM(t.GetPosition().y)): t for t in items if t.Type() == pcbnew.PCB_VIA_T}
    segs = [t for t in items if t.Type() != pcbnew.PCB_VIA_T]
    ends = collections.defaultdict(list)            # (x, y, layer) -> tracks
    for s in segs:
        for p in (s.GetStart(), s.GetEnd()):
            ends[(*K(TM(p.x), TM(p.y)), s.GetLayer())].append(s)
    bends = {k[:2] for k in ends if k[2] == BCU}
    seen = set()
    for vk, v in vias.items():
        for L in {k[2] for k in ends if k[:2] == vk and k[2] != BCU}:
            # walk the chain on layer L from this via
            chain, cur, prev_t, length = [], vk, None, 0.0
            while True:
                nxt = [s for s in ends.get((*cur, L), []) if s is not prev_t]
                if len(nxt) != 1:
                    break
                s = nxt[0]
                a, c = K(TM(s.GetStart().x), TM(s.GetStart().y)), K(TM(s.GetEnd().x), TM(s.GetEnd().y))
                cur = c if a == cur else a
                chain.append(s)
                length += TM(s.GetLength())
                prev_t = s
                if cur in vias or length > MAXL:
                    break
            if not chain or cur not in vias or cur == vk or length > MAXL:
                continue
            key = frozenset((vk, cur))
            if key in seen:
                continue
            seen.add(key)
            if vk not in bends or cur not in bends:          # not B.Cu at both ends: not a hop
                continue
            # would a straight B.Cu track between the two vias fit?
            w = max(TM(s.GetWidth()) for s in chain)
            x0, y0, x1, y1 = *vk, *cur
            win = rt.Window(min(x0, x1) - 2, min(y0, y1) - 2, max(x0, x1) + 2, max(y0, y1) + 2)
            obs = rt.obstacles(b, BCU, n, win, [])
            seg = (x0, y0, x1, y1)
            need = w / 2 + 0.15
            clash = False
            for o in obs:
                kind, geo = o[0], o[1]
                if kind == "rect":
                    d = tr.seg_rect(seg, geo)
                    extra = o[2] if len(o) > 2 else 0
                    clash |= d < need + max(0, extra - 0.15)
                elif kind == "circle":
                    clash |= rt.seg_dist(seg, (geo[0], geo[1], geo[0], geo[1])) < need + geo[2]
                else:
                    clash |= rt.seg_dist(seg, geo[:4]) < need + geo[4]
                if clash:
                    break
            g_ = grp.get(chain[0].m_Uuid.AsString(), "free (Freerouting)")
            hops.append((not clash, n.split("/")[-1], vk, cur, length, b.GetLayerName(L), g_,
                         math.hypot(x1 - x0, y1 - y0)))
            if n.split("/")[-1] not in SKIP:
                RIP.append((n, chain + [vias[vk], vias[cur]]))
hops.sort(key=lambda h: (not h[0], h[1]))
print(f"\nvia hops (down and back up to B.Cu within {MAXL} mm): {len(hops)}; "
      f"{sum(h[0] for h in hops)} where a straight B.Cu track would have fitted")
for ok, n, a, c, L, layer, g_, d in hops:
    print(f"  {'POINTLESS' if ok else 'needed?  '} {n:18s} ({a[0]:.1f},{a[1]:.1f})->({c[0]:.1f},{c[1]:.1f}) "
          f"{L:4.1f} mm on {layer:6s} (vias {d:4.1f} mm apart)  {g_}")

if "--rip" in sys.argv:
    from pathlib import Path
    todo, nets = {}, set()
    for n, its in RIP:
        for t in its:
            todo.setdefault(t.m_Uuid.AsString(), t)
        nets.add(n.split("/")[-1])
    done = list(todo)
    for t in todo.values():
        b.Delete(t)
    pcb = Path(sys.argv[1]); pro = pcb.with_suffix(".kicad_pro"); k = pro.read_bytes()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(str(pcb), b); pro.write_bytes(k)
    print(f"ripped {len(done)} items; nets: " + " ".join(sorted(nets)))
