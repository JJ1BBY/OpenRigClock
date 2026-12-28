# 製造用のデータを書き出し、回路図と基板の接続を照合する。使い方: python3 fab.py <プロジェクトのフォルダ>
import csv, os, subprocess, sys, zipfile
import pcbnew
import sx, design

proj = os.path.abspath(sys.argv[1])
name = design.PROJECT
sch = os.path.join(proj, name + ".kicad_sch")
pcb = os.path.join(proj, name + ".kicad_pcb")
fab = os.path.join(proj, "fab")
gerb = os.path.join(fab, "gerber")
os.makedirs(gerb, exist_ok=True)

def run(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("failed: %s\n%s%s" % (" ".join(a), r.stdout, r.stderr))

# 1. 回路図の接続表と基板のパッドを照合する
net = os.path.join(proj, "netlist.net")
run("kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", net, sch)
t = sx.parse(open(net, encoding="utf-8").read())[0]
sch_nets = {}
for n in sx.find(sx.first(t, "nets"), "net"):
    nm = sx.first(n, "name")[1]
    for x in sx.find(n, "node"):
        sch_nets[(sx.first(x, "ref")[1], sx.first(x, "pin")[1])] = nm
# 1a. 回路図の接続表と design.py
want = design.pin_net()
got = {k: v for k, v in sch_nets.items() if not v.startswith("unconnected-")}
diff = sorted(k for k in set(want) | set(got) if want.get(k) != got.get(k))
for k in diff:
    print("MISMATCH", k, "design.py", want.get(k, ""), "schematic", got.get(k, ""))
nc = sorted((k for k, v in sch_nets.items() if v.startswith("unconnected-")), key=lambda k: (k[0], int(k[1])))
nc_want = sorted(design.NC, key=lambda k: (k[0], int(k[1])))
print("schematic vs design.py: nets %d, connected pins %d, mismatches %d, unconnected pins: %s (%s)" % (
    len(set(got.values())), len(got), len(diff), " ".join("%s.%s" % k for k in nc) or "none",
    "as designed" if nc == nc_want else "NOT as designed"))
if diff or nc != nc_want:
    raise SystemExit(1)
# 1b. 回路図の接続表と基板のパッド
board = pcbnew.LoadBoard(pcb)
bad = 0
seen = set()
for fp in board.GetFootprints():
    for p in fp.Pads():
        key = (fp.GetReference(), p.GetNumber())
        seen.add(key)
        want = sch_nets.get(key, "")
        got = p.GetNetname()
        if want.startswith("unconnected-"):
            want = ""
        if want != got:
            bad += 1
            print("MISMATCH", key, "schematic", want, "board", got)
missing = set(sch_nets) - seen
print("pads compared: %d, mismatches: %d, pins missing on board: %d" % (len(seen), bad, len(missing)))
if bad or missing:
    raise SystemExit(1)

# 2. ガーバーと穴あけ
layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
run("kicad-cli", "pcb", "export", "gerbers", "-o", gerb + "/", "--layers", layers, "--no-x2", "--subtract-soldermask", pcb)
run("kicad-cli", "pcb", "export", "drill", "-o", gerb + "/", "--format", "excellon", "--excellon-units", "mm",
    "--excellon-zeros-format", "decimal", "--excellon-separate-th", pcb)
zpath = os.path.join(fab, name + "_gerber.zip")
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(gerb)):
        p = os.path.join(gerb, f)
        empty_drill = f.endswith(".drl") and not any(l.startswith("X") for l in open(p))
        if not f.endswith(".gbrjob") and not empty_drill:
            z.write(p, f)

# 3. 部品表（実装を頼む裏面の部品だけ）。LCSC 番号が "TBD" の行は、番号を入れてから注文する
groups = {}
for ref, (lib, sym, value, fpid, lcsc, mpn) in design.PARTS.items():
    if not lcsc:
        continue
    groups.setdefault((value, fpid.split(":")[1], lcsc, mpn), []).append(ref)
with open(os.path.join(fab, name + "_bom.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "MPN"])
    for (value, fpn, lcsc, mpn), refs in groups.items():
        w.writerow([value, ",".join(refs), fpn, lcsc, mpn])

# 4. 部品の位置の表
# 角度は JLCPCB 向けに直す。裏面の部品は、部品の側（裏）から見た角度にする（180 − KiCad の角度）。
# SOT-23 系は、JLCPCB の部品の 0 度の向きが KiCad と 180 度違うので 180 を足す。
# この変換は、JLCPCB の案内（How to generate the BOM and Centroid file from KiCAD）が勧める
# KiCad 用の Fabrication Toolkit の変換（process.py と transformations.csv、2026年12月26日に読んだもの）と同じ。
# 部品ごとの補正。JLCPCB の注文画面の 3D の絵で確かめた分だけ入れる。
# U2（C424093、SOT-23-5）: 180 度のままだと、注文画面の絵で 3 本足の列がパッドの列と 90 度ずれて出た。
# 絵では 1 番端子の印が USB の側の右にあり、正しい位置（USB の側の左）へは部品の側から見て左回りに 90 度。
JLC_FIX = {"U2": 90.0}
import re
def jlc_rot(r):
    a = float(r["Rot"])
    if r["Side"] == "bottom":
        a = 180.0 - a
    if re.match(r"^SOT-23", r["Package"]):
        a += 180.0
    a += JLC_FIX.get(r["Ref"], 0.0)
    return a % 360.0
pos = os.path.join(fab, "pos_kicad.csv")
run("kicad-cli", "pcb", "export", "pos", "-o", pos, "--side", "back", "--format", "csv", "--units", "mm", pcb)
rows = list(csv.DictReader(open(pos, encoding="utf-8")))
with open(os.path.join(fab, name + "_cpl.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in rows:
        w.writerow([r["Ref"], r["PosX"] + "mm", r["PosY"] + "mm", "Bottom" if r["Side"] == "bottom" else "Top", "%.6f" % jlc_rot(r)])
os.remove(pos)
tbd = [ref for ref, v in design.PARTS.items() if v[4] == "TBD"]
print("BOM lines: %d, LCSC number still TBD: %s" % (len(groups), ",".join(tbd) or "none"))
placed = sorted(r["Ref"] for r in rows)
want = sorted(ref for ref, v in design.PARTS.items() if v[4])
print("parts in position file: %d, parts with LCSC number: %d, same set: %s" % (len(placed), len(want), placed == want))
print("gerber files:", sorted(os.listdir(gerb)))
