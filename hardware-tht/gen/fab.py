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
# 1a. 回路図の接続表と design.py の定義
want_nets = design.pin_net()
sch_conn = {k: v for k, v in sch_nets.items() if not v.startswith("unconnected-")}
sch_nc = sorted(k for k, v in sch_nets.items() if v.startswith("unconnected-"))
diff = sorted(k for k in set(want_nets) | set(sch_conn) if want_nets.get(k) != sch_conn.get(k))
for k in diff:
    print("MISMATCH", k, "design.py", want_nets.get(k, ""), "schematic", sch_conn.get(k, ""))
sch_refs = {sx.first(c, "ref")[1] for c in sx.find(sx.first(t, "components"), "comp")}
print("schematic vs design.py: parts %d/%d, nets %d/%d, connected pins %d/%d, mismatches %d, unconnected pins %d %s" % (
    len(sch_refs), len(design.PARTS), len(set(sch_conn.values())), len(design.NETS), len(sch_conn), len(want_nets), len(diff),
    len(sch_nc), ["%s.%s" % k for k in sch_nc]))
if diff or sch_refs != set(design.PARTS):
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
for f in os.listdir(gerb):
    os.remove(os.path.join(gerb, f))
layers = "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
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

# 3. 部品の一覧（自分で買ってはんだ付けする部品）。電線用の穴は部品ではないので入れない。
#    販売コードをまだ確かめていない部品は、コードの欄を空けて載せる
groups = {}
for ref, (lib, sym, value, fpid, code, mpn) in design.PARTS.items():
    if fpid == design.WIRE:
        continue
    groups.setdefault((value, mpn, code, fpid.split(":")[1]), []).append(ref)
with open(os.path.join(fab, name + "_parts.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Quantity", "Value", "Part", "Akizuki code", "Footprint"])
    for (value, mpn, code, fpn), refs in groups.items():
        w.writerow([",".join(refs), len(refs), value, mpn, code, fpn])

# 4. 穴の数（確認用）
holes = {}
for fp in board.GetFootprints():
    for p in fp.Pads():
        d = round(pcbnew.ToMM(p.GetDrillSize().x), 2)
        holes[d] = holes.get(d, 0) + 1
print("holes by diameter:", dict(sorted(holes.items())), "total", sum(holes.values()), "vias", sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA"))
print("gerber files:", sorted(os.listdir(gerb)))
print("zip:", sorted(zipfile.ZipFile(zpath).namelist()))
