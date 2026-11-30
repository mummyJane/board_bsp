"""Placement checks for ADSB_Test: decoupling, switching stages, crystals, ESD, battery area, hand-solder spacing.

Run with KiCad's own Python from the repo root, after gen_pcb.py (or after saving moves in KiCad):
    & "C:\Program Files\KiCad\10.0\bin\python.exe" boards/adsb-test/hardware/gen/placecheck.py
It only reads the board. Distances are pad centre to pad centre in mm.
"""
import math
import re
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_pcb as g  # noqa: E402

b = pcbnew.LoadBoard(str(g.PCB))
FP = {f.GetReference(): f for f in b.GetFootprints()}
GND = {"GND"}
mm = pcbnew.ToMM


def bview(p):
    return (g.OX + g.W - mm(p.x), mm(p.y) - g.OY)


def dist(a, c):
    return math.hypot(mm(a.x - c.x), mm(a.y - c.y))


def pads(ref):
    return list(FP[ref].Pads())


def ic_pads_on(net, exclude, kinds=r"(U|Q|Y)\d"):
    out = []
    for r, f in FP.items():
        if r == exclude or not re.match(kinds, r):
            continue
        for p in f.Pads():
            if p.GetNetname().split("/")[-1] == net:
                out.append((r, p))
    return out


print("== decoupling caps (<= 1uF) further than 5 mm from the nearest active pin on their supply net")
far = []
for r, f in FP.items():
    if not r.startswith("C") or "uF" in f.GetValue() and not f.GetValue().startswith(("1uF", "0.")):
        continue
    nets = [p.GetNetname().split("/")[-1] for p in f.Pads()]
    sup = [n for n in nets if n not in GND]
    if len(sup) != 1 or not GND & set(nets):
        continue
    best = None
    for pad in f.Pads():
        if pad.GetNetname().split("/")[-1] != sup[0]:
            continue
        for ic, ip in ic_pads_on(sup[0], r, r"(U|Q|Y|J|D|L)\d"):  # also connectors and switcher outputs (diode/inductor)
            d = dist(pad.GetPosition(), ip.GetPosition())
            if best is None or d < best[0]:
                best = (d, ic)
    if best and best[0] > 5.0:
        far.append((best[0], r, f.GetValue(), sup[0], best[1]))
for d, r, v, n, ic in sorted(far, reverse=True):
    print(f"  {r:7s} {v:9s} on {n:14s} nearest active pin {ic:6s} {d:5.1f} mm")

print("== crystals: distance from each crystal pad to the IC pin on the same net (want < 5 mm)")
for r in sorted(x for x in FP if x.startswith("Y")):
    for p in pads(r):
        n = p.GetNetname().split("/")[-1]
        ics = [(dist(p.GetPosition(), ip.GetPosition()), ic) for ic, ip in ic_pads_on(n, r) if not ic.startswith("Y")]
        rs = []
        for rr, ff in FP.items():
            if rr.startswith("R") and any(q.GetNetname() == p.GetNetname() for q in ff.Pads()):
                rs.append(rr)
        if ics:
            d, ic = min(ics)
            print(f"  {r} pad {p.GetNumber()} ({n}) -> {ic} {d:4.1f} mm")
        elif rs:
            print(f"  {r} pad {p.GetNumber()} ({n}) -> via {rs}")

print("== ESD / TVS distance to their connector (want < 10 mm)")
for prot, conn in (("D903", "J901"), ("U902", "J901"), ("U1001", "J1001"), ("U1102", "J1101"), ("D1201", "J1201"),
                   ("D1403", "J1403")):
    if prot in FP and conn in FP:
        d = min(dist(p.GetPosition(), q.GetPosition()) for p in pads(prot) for q in pads(conn))
        print(f"  {prot} -> {conn}: {d:5.1f} mm{'   <-- far' if d > 10 else ''}")

print("== tall parts (> 4 mm) inside the battery area (floorplan BATTERY, bottom view)")
import floorplan  # noqa: E402
floorplan.layout(g.W, g.H)
bx0, by0, bx1, by1 = floorplan.BATTERY
TALL = {"J801": 13.5, "J301": 9.8, "J1601": 9.1, "J1101": 7.0, "C1103": 6.0, "SH1401": 5.1, "SH1201": 5.1,
        "SW601": 4.3, "SW602": 4.3, "SW1801": 4.3, "J1801": 8.5, "J1701": 8.5, "J1702": 8.5, "J1402": 8.5, "J1802": 8.5,
        "J1401": 4.5, "Y601": 2.5}
for r, h in TALL.items():
    if r in FP:
        x, y = bview(FP[r].GetPosition())
        if bx0 <= x <= bx1 and by0 <= y <= by1:
            print(f"  {r} ({h} mm) at ({x:.1f}, {y:.1f})")
print(f"  (battery area x {bx0:.0f}-{bx1:.0f}, y {by0:.0f}-{by1:.0f})")

print("== hand-solder spacing: courtyards closer than 0.5 mm (not overlapping)")
boxes = []
for r, f in FP.items():
    cy = f.GetCourtyard(pcbnew.B_CrtYd)
    if cy.OutlineCount():
        boxes.append((r, cy.BBox()))
close = []
for i in range(len(boxes)):
    for j in range(i + 1, len(boxes)):
        (ra, a), (rb, c) = boxes[i], boxes[j]
        dx = max(0, max(a.GetX(), c.GetX()) - min(a.GetRight(), c.GetRight()))
        dy = max(0, max(a.GetY(), c.GetY()) - min(a.GetBottom(), c.GetBottom()))
        gap = mm(int(math.hypot(dx, dy)))
        if 0 < gap < 0.5 and not (ra.startswith("SH") or rb.startswith("SH")):
            close.append((gap, ra, rb))
print(f"  {len(close)} pairs; tightest:", ", ".join(f"{a}/{b} {gp:.2f}" for gp, a, b in sorted(close)[:12]))


def net(p):
    return p.GetNetname().split("/")[-1]


def closest(ic):
    """For each IC pad: the nearest inductor and the nearest uF cap on the same net (not GND)."""
    out = []
    for ip in FP[ic].Pads():
        n = net(ip)
        if n in ("GND", "") or n.startswith("unconnected"):
            continue
        for kind in (("L", "uF") if "SW" in n else ("uF",)):  # inductors only count on switch nodes
            best = None
            for r, f in FP.items():
                if r == ic or not (r.startswith("L") if kind == "L" else r.startswith("C") and "uF" in f.GetValue()):
                    continue
                for p in f.Pads():
                    if p.GetNetname() == ip.GetNetname():
                        d = dist(p.GetPosition(), ip.GetPosition())
                        if best is None or d < best[0]:
                            best = (d, r, f.GetValue())
            if best:
                out.append((best[0], ip.GetNumber(), n, best[1], best[2], kind))
    seen, res = set(), []
    for row in sorted(out):
        if (row[2], row[3]) not in seen:
            seen.add((row[2], row[3]))
            res.append(row)
    return sorted(res, reverse=True)


print("== switching stages: inductor to SW pin (want < 4 mm), uF caps to their pin (want < 5 mm)")
for ic in ("U411", "U421", "U301", "U1301", "U1302", "U1303"):
    if ic not in FP:
        continue
    print(f"  {ic} {FP[ic].GetValue()}")
    for d, pin, n, r, v, kind in closest(ic):
        flag = "   <-- far" if d > (4 if kind == "L" else 5) else ""
        print(f"    pin {pin:3s} {n:14s} {r:6s} {v:12s} {d:5.1f} mm{flag}")
