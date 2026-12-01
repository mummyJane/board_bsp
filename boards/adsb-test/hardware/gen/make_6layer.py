#!/usr/bin/env python3
"""Make a 6-layer trial copy of the ADSB_Test board (KiCad's Python) to compare with the 4-layer original.

    & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" boards/adsb-test/hardware/gen/make_6layer.py

Copies hardware/kicad/ (project, board, rules, schematic sheets) to hardware/kicad-6layer/; the library tables point
back at ../kicad/lib, so there is one library. The 4-layer board is not touched. In the copy:

  layer   4-layer use              6-layer use
  F.Cu    signals + GND fill       signals + GND fill   (over In1, 0.1195 mm)
  In1.Cu  signals + GND fill       GND plane (new)
  In2.Cu  GND plane                signals + GND fill   (the old In1 copper moves here)
  In3.Cu  -                        signals (new, empty: room for the bridge router / hand routing)
  In4.Cu  -                        GND plane            (the old In2 plane moves here, 0.1195 mm under B.Cu)
  B.Cu    parts + critical routes  parts + critical routes

Stack-up: PCBWay 6-layer standard #1 (1.6 mm): 2116 prepreg 0.1195 mm (Dk 4.45) / core 0.5 mm (4.6) / 7628 prepreg
0.175 mm (4.74) / core 0.5 mm / 2116 0.1195 mm, 1 oz copper (from PCBWay's laminated-structure page via a third-party
table; confirm with PCBWay before ordering). Outer-layer impedance widths from tools/impedance.py --h 0.1195 --er 4.45:
USB 90R 0.16/0.15, MIPI/Ethernet 100R 0.15/0.20, RF 50R CPWG 0.23 with 0.20 gap.
Then: tidy_routing.py --pcb=<copy> --layers=B.Cu,In2.Cu,In3.Cu,F.Cu --planes=In1.Cu,In4.Cu
--rip: also delete the autorouted copper (keeps ground, ROUTED_BY_SCRIPT and AUTO_ groups) for a fresh Freerouting
run on the 6 layers. In1/In4 are typed as power layers so the Specctra export hands them to Freerouting as planes.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import copper  # noqa: E402
import gen_pcb as g  # noqa: E402

SRC = g.KICAD
DST = SRC.parent / "kicad-6layer"

STACKUP = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.1195) (material "2116") (epsilon_r 4.45) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.5) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.175) (material "7628") (epsilon_r 4.74) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.5) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.1195) (material "2116") (epsilon_r 4.45) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints yes)
\t\t)
"""
# class: (track, clearance, diff-pair width, diff-pair gap)
CLASSES = {"USB_90R": (0.16, 0.15, 0.16, 0.15), "MIPI_100R": (0.15, 0.20, 0.15, 0.20),
           "ETH_100R": (0.15, 0.20, 0.15, 0.20), "RF_50R": (0.23, 0.20, None, None)}


def copy_project():
    DST.mkdir(exist_ok=True)
    for f in SRC.iterdir():
        if f.is_file() and (f.suffix == ".kicad_sch" or f.name in ("ADSB_Test.kicad_pro", "ADSB_Test.kicad_pcb", "ADSB_Test.kicad_dru")):
            shutil.copy2(f, DST / f.name)
    for t in ("fp-lib-table", "sym-lib-table"):
        (DST / t).write_text((SRC / t).read_text(encoding="utf-8").replace("${KIPRJMOD}/lib/", "${KIPRJMOD}/../kicad/lib/"),
                             encoding="utf-8", newline="\n")


def remap(b):
    L = {n: b.GetLayerID(n) for n in ("In1.Cu", "In2.Cu")}
    b.SetCopperLayerCount(6)
    for n in ("In3.Cu", "In4.Cu"):
        L[n] = b.GetLayerID(n)
    moves = [(L["In2.Cu"], L["In4.Cu"]), (L["In1.Cu"], L["In2.Cu"])]     # order matters
    for a, c in moves:
        for t in b.GetTracks():
            if t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == a:
                t.SetLayer(c)
        for z in b.Zones():
            ls = z.GetLayerSet()
            if ls.Contains(a) and not ls.Contains(c) and ls.CuStack().size() < 3:
                ls.RemoveLayer(a)
                ls.AddLayer(c)
                z.SetLayerSet(ls)
                if z.GetZoneName().endswith(("_In1", "PLANE")):
                    z.SetZoneName(z.GetZoneName().replace("_In1", "_In2") if "_In1" in z.GetZoneName()
                                  else z.GetZoneName() + "_In4")
    # layer types follow the new roles (the export tells Freerouting which layers are planes)
    for n, t in (("In1.Cu", pcbnew.LT_POWER), ("In2.Cu", pcbnew.LT_SIGNAL), ("In3.Cu", pcbnew.LT_SIGNAL),
                 ("In4.Cu", pcbnew.LT_POWER)):
        b.SetLayerType(L[n], t)
    plane = next(z for z in b.Zones() if z.GetZoneName().startswith("AUTO_GND_PLANE"))
    o = plane.Outline().COutline(0)
    pts = [(pcbnew.ToMM(o.CPoint(i).x), pcbnew.ToMM(o.CPoint(i).y)) for i in range(o.PointCount())]
    copper.add_zone(b, b.FindNet("GND"), "In1.Cu", "AUTO_GND_PLANE_In1", pts, g.ZONE_CLEARANCE)


def patch_text(pcb):
    s = pcb.read_bytes().decode("utf-8").replace("\r\n", "\n")
    i = s.index("\t\t(stackup")
    depth, j = 0, i
    while True:
        if s[j] == "(":
            depth += 1
        elif s[j] == ")":
            depth -= 1
            if depth == 0:
                break
        j += 1
    s = s[:i] + STACKUP.rstrip("\n") + s[j + 1:]
    s = re.sub(r'\(title "([^"]*)"\)', lambda m: f'(title "{m.group(1)} (6-layer trial)")'
               if "6-layer" not in m.group(1) else m.group(0), s, count=1)
    pcb.write_text(s, encoding="utf-8", newline="\n")


def patch_pro(pro):
    d = json.loads(pro.read_text(encoding="utf-8"))
    for c in d["net_settings"]["classes"]:
        if c["name"] in CLASSES:
            tw, cl, dw, dg = CLASSES[c["name"]]
            c["track_width"], c["clearance"] = tw, cl
            c["diff_pair_width"], c["diff_pair_gap"] = dw or tw, dg or cl
    pro.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8", newline="\n")


def rip_autorouted(b):
    """For a fresh Freerouting run: delete every track / via that is not ground, not in ROUTED_BY_SCRIPT (RF, crystal,
    PWR_HI, Ethernet ETH_AVDD) and not in an AUTO_ group from gen_pcb.py (island vias)."""
    keep = set()
    for G in b.Groups():
        if G.GetName() == "ROUTED_BY_SCRIPT" or G.GetName().startswith("AUTO_"):
            keep |= {i.m_Uuid.AsString() for i in G.GetItems()}
    gone = [t for t in b.GetTracks() if t.GetNetname() != "GND" and t.m_Uuid.AsString() not in keep]
    for t in gone:
        b.Delete(t)
    print(f"ripped {len(gone)} autorouted tracks/vias (kept ground, ROUTED_BY_SCRIPT and AUTO_ groups)")


def main():
    copy_project()
    pcb, pro = DST / "ADSB_Test.kicad_pcb", DST / "ADSB_Test.kicad_pro"
    b = pcbnew.LoadBoard(str(pcb))
    remap(b)
    if "--rip" in sys.argv:
        rip_autorouted(b)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    keep = pro.read_bytes()
    pcbnew.SaveBoard(str(pcb), b)
    pro.write_bytes(keep)
    patch_text(pcb)
    patch_pro(pro)
    print("6-layer copy:", DST)
    B2 = pcbnew.LoadBoard(str(pcb))
    for z in B2.Zones():
        print("  zone", z.GetZoneName() or "(rule area)", z.GetNetname(),
              ",".join(B2.GetLayerName(l) for l in z.GetLayerSet().CuStack()))


if __name__ == "__main__":
    main()
