# 部品実装を頼むときに、注文画面の配置の絵と見比べる図を作る。使い方: python3 assembly.py <kicad_pcb> <cpl.csv> <出力png>
# 裏から見た図。赤いパッドが 1 番端子。ダイオードと LED は 1 番端子がカソード（K）
import csv, sys
import pcbnew
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib import font_manager as fm
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"] = fm.FontProperties(fname=FONT).get_name()

board = pcbnew.LoadBoard(sys.argv[1])
cpl = {r["Designator"]: r for r in csv.DictReader(open(sys.argv[2], encoding="utf-8"))}
OX, OY = 100.0, 100.0
def X(v): return OX - pcbnew.ToMM(v)      # 裏から見るので左右を逆にする
def Y(v): return pcbnew.ToMM(v) - OY

fig, (ax, tx) = plt.subplots(1, 2, figsize=(13, 10.5), dpi=130, gridspec_kw={"width_ratios": [1.55, 1]})
ax.set_aspect("equal")
bb = board.GetBoardEdgesBoundingBox()
x0, x1 = sorted((X(bb.GetLeft()), X(bb.GetRight())))
y0, y1 = Y(bb.GetTop()), Y(bb.GetBottom())
ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f4f1e6", ec="k", lw=1.5))
POLAR = {"D1": "K", "D2": "K", "LED1": "K", "LED2": "K"}
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if ref not in cpl:
        # 実装しない所（XIAO と電線の穴）は、穴だけ薄く描く
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                ax.add_patch(Circle((X(p.GetPosition().x), Y(p.GetPosition().y)), pcbnew.ToMM(p.GetDrillSize().x) / 2, fc="w", ec="#9e9e9e", lw=0.6))
        continue
    cb = fp.GetCourtyard(pcbnew.B_CrtYd).BBox()
    xa, xb = sorted((X(cb.GetLeft()), X(cb.GetRight())))
    ax.add_patch(Rectangle((xa, Y(cb.GetTop())), xb - xa, Y(cb.GetBottom()) - Y(cb.GetTop()), fc="#eceff1", ec="#607d8b", lw=0.8, zorder=2))
    for p in fp.Pads():
        b = p.GetBoundingBox()
        pa, pb = sorted((X(b.GetLeft()), X(b.GetRight())))
        one = p.GetNumber() == "1"
        ax.add_patch(Rectangle((pa, Y(b.GetTop())), pb - pa, Y(b.GetBottom()) - Y(b.GetTop()), fc="#e53935" if one else "#bdbdbd", ec="k", lw=0.5, zorder=4))
        lab = p.GetNumber()
        if ref in POLAR:
            lab = "K" if one else "A"
        ax.text((pa + pb) / 2, (Y(b.GetTop()) + Y(b.GetBottom())) / 2, lab, fontsize=7, color="w" if one else "k", ha="center", va="center", zorder=7)
    cx, cy = X(fp.GetPosition().x), Y(fp.GetPosition().y)
    pads = list(fp.Pads())
    if len(pads) == 3:
        cx += 0.0
    ax.text(cx, cy, ref, fontsize=8 if len(ref) < 4 else 6.2, color="#4a148c", ha="center", va="center", zorder=8,
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.5))
for d in board.GetDrawings():
    if d.GetLayer() != pcbnew.B_SilkS:
        continue
    if d.GetClass() == "PCB_SHAPE":
        ax.plot([X(d.GetStart().x), X(d.GetEnd().x)], [Y(d.GetStart().y), Y(d.GetEnd().y)], color="#212121", lw=2.2, solid_capstyle="round", zorder=9)
    elif d.GetClass() == "PCB_TEXT":
        shape = d.GetEffectiveTextShape()
        subs = shape.GetSubshapes()
        for i in range(len(subs)):
            if subs[i].TypeName() != "SH_SEGMENT":
                continue
            seg = pcbnew.Cast_to_SHAPE_SEGMENT(subs[i]).GetSeg()
            ax.plot([X(seg.A.x), X(seg.B.x)], [Y(seg.A.y), Y(seg.B.y)], color="#212121", lw=1.4, solid_capstyle="round", zorder=9)
ax.set_xlim(x0 - 1, x1 + 1); ax.set_ylim(y1 + 1, y0 - 1)
ax.set_xticks([]); ax.set_yticks([])
ax.set_title("裏面の部品の向き（裏から見た図）\n赤いパッドが 1 番端子。ダイオードと LED は K がカソード\n黒い短い線は、シルクに入れたカソードの印", fontsize=11)
ax.text((x0 + x1) / 2, y0 - 0.45, "USB の口の側", ha="center", va="center", fontsize=9, color="#555")
ax.text((x0 + x1) / 2, y1 + 0.45, "電線の穴の側", ha="center", va="center", fontsize=9, color="#555")

tx.axis("off")
NOTE = {"D1": "K が USB の側", "D2": "K が USB の側", "LED1": "K が図の右", "LED2": "K が図の右",
        "Q1": "1 本足（3 番）が USB の側", "U2": "3 本足の列が図の左"}
def key(r):
    import re
    m = re.match(r"([A-Z]+)(\d+)", r)
    return (m.group(1), int(m.group(2)))
rows = [["記号", "位置の表の角度", "向きの見分け方"]]
for ref in sorted(cpl, key=key):
    if ref in NOTE:
        rows.append([ref, "%g 度" % float(cpl[ref]["Rotation"]), NOTE[ref]])
rows.append(["R1 から R10", "0 度", "向きなし"])
rows.append(["C1", "%g 度" % float(cpl["C1"]["Rotation"]), "向きなし"])
rows.append(["C2、C3", "%g 度" % float(cpl["C2"]["Rotation"]), "向きなし"])
t = tx.table(cellText=rows[1:], colLabels=rows[0], loc="upper center", cellLoc="left", colWidths=[0.24, 0.3, 0.52])
t.auto_set_font_size(False); t.set_fontsize(10); t.scale(1, 1.9)
for (r, c), cell in t.get_celld().items():
    if r == 0:
        cell.set_facecolor("#cfd8dc")
tx.text(0.0, 0.33, "注文画面の配置の絵で見る所\n\n"
        "1. D1、D2、LED1、LED2 のカソードの側が、\n   この図の K の側と同じか\n"
        "2. Q1 と U2 の足が、基板のパッドに重なっているか\n"
        "3. 部品が 19 個とも、裏面（Bottom）に出ているか\n\n"
        "角度は、JLCPCB の案内が勧める変換に合わせた値です。\n"
        "JLCPCB の画面では確かめていません。\n"
        "絵で向きが違って見えたら、画面で回して直します。",
        fontsize=10.5, va="top", ha="left", transform=tx.transAxes, linespacing=1.5)
fig.savefig(sys.argv[3], bbox_inches="tight", facecolor="white")
