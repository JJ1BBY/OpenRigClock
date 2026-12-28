# 保存した基板を絵にする（確認用）。使い方: python3 render.py <kicad_pcb> <出力png> [front|back]
import sys
import pcbnew
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon
from matplotlib import font_manager as fm
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"] = fm.FontProperties(fname=FONT).get_name()

board = pcbnew.LoadBoard(sys.argv[1])
side = sys.argv[3] if len(sys.argv) > 3 else "back"
OX, OY = 100.0, 100.0
layer = pcbnew.B_Cu if side == "back" else pcbnew.F_Cu
sgn = 1 if side == "back" else -1     # back: u = OX - x、front: x - OX
def X(v): return sgn * (OX - pcbnew.ToMM(v))
def Y(v): return pcbnew.ToMM(v) - OY

fig, ax = plt.subplots(figsize=(9, 11), dpi=130)
ax.set_aspect("equal")
bb = board.GetBoardEdgesBoundingBox()
x0, x1 = sorted((X(bb.GetLeft()), X(bb.GetRight())))
y0, y1 = Y(bb.GetTop()), Y(bb.GetBottom())
ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f4f1e6", ec="k", lw=1.5))
for z in board.Zones():
    if z.GetIsRuleArea():
        if z.IsOnLayer(layer):
            o = z.Outline().Outline(0)
            pts = [(X(o.CPoint(i).x), Y(o.CPoint(i).y)) for i in range(o.PointCount())]
            ax.add_patch(Polygon(pts, fc="none", ec="#d32f2f", ls="--", lw=1))
        continue
    if not z.IsOnLayer(layer):
        continue
    ps = z.GetFilledPolysList(layer)
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        pts = [(X(o.CPoint(k).x), Y(o.CPoint(k).y)) for k in range(o.PointCount())]
        ax.add_patch(Polygon(pts, fc="#c8e6c9", ec="#66bb6a", lw=0.4))
        for h in range(ps.HoleCount(i)):
            ho = ps.Hole(i, h)
            pts = [(X(ho.CPoint(k).x), Y(ho.CPoint(k).y)) for k in range(ho.PointCount())]
            ax.add_patch(Polygon(pts, fc="#f4f1e6", ec="#66bb6a", lw=0.4))
COL = {"GND": "#2e7d32"}
def col(n):
    return COL.get(n, "#1565c0")
for t in board.GetTracks():
    if t.GetClass() == "PCB_VIA":
        ax.add_patch(Circle((X(t.GetPosition().x), Y(t.GetPosition().y)), pcbnew.ToMM(t.GetWidth()) / 2, fc="#fbc02d", ec="k", lw=0.5, zorder=5))
        ax.add_patch(Circle((X(t.GetPosition().x), Y(t.GetPosition().y)), pcbnew.ToMM(t.GetDrill()) / 2, fc="w", ec="k", lw=0.3, zorder=6))
    elif t.GetLayer() == layer:
        ax.plot([X(t.GetStart().x), X(t.GetEnd().x)], [Y(t.GetStart().y), Y(t.GetEnd().y)], color=col(t.GetNetname()),
                lw=pcbnew.ToMM(t.GetWidth()) * 16, solid_capstyle="round", zorder=3, alpha=0.85)
SHORT = {"CIV_NODE": "NODE", "VBUS_SENSE": "VBUS_S", "BAT_SENSE": "BAT_S", "KEY_SENSE": "KEY_S"}   # 図の中だけの短い名前
silk = pcbnew.B_SilkS if side == "back" else pcbnew.F_SilkS
crtyd = pcbnew.B_CrtYd if side == "back" else pcbnew.F_CrtYd
for fp in board.GetFootprints():
    on = (fp.GetLayer() == layer)
    wire = fp.GetPadCount() == 1
    for p in fp.Pads():
        if not p.IsOnLayer(layer):
            continue
        b = p.GetBoundingBox()
        xa, xb = sorted((X(b.GetLeft()), X(b.GetRight())))
        ya, yb = Y(b.GetTop()), Y(b.GetBottom())
        ax.add_patch(Rectangle((xa, ya), xb - xa, yb - ya, fc="#ef9a9a" if p.GetNetname() != "GND" else "#a5d6a7", ec="k", lw=0.5, zorder=4))
        name = SHORT.get(p.GetNetname(), p.GetNetname())
        ax.text((xa + xb) / 2, (ya + yb) / 2 - (0.35 if wire and on else 0), name, fontsize=4.2 if len(name) < 6 else 3.5, ha="center", va="center", zorder=7)
    if not on:
        continue
    # 部品枠（コートヤード）と、部品のシルクの線
    cb = fp.GetCourtyard(crtyd).BBox()
    if cb.GetWidth() > 0:
        xa, xb = sorted((X(cb.GetLeft()), X(cb.GetRight())))
        ax.add_patch(Rectangle((xa, Y(cb.GetTop())), xb - xa, Y(cb.GetBottom()) - Y(cb.GetTop()), fc="none", ec="#8d6e63", ls=":", lw=0.6, zorder=2))
    for g in fp.GraphicalItems():
        if g.GetLayer() == silk and g.GetClass() in ("MGRAPHIC", "FP_SHAPE"):
            ax.plot([X(g.GetStart().x), X(g.GetEnd().x)], [Y(g.GetStart().y), Y(g.GetEnd().y)], color="#212121", lw=1.2, zorder=6)
    # 部品の記号。パッドの文字に重ならない場所に書く
    pads = list(fp.Pads())
    cx, cy = X(fp.GetPosition().x), Y(fp.GetPosition().y)
    if wire:
        cy += 0.45
    elif len(pads) == 3:      # SOT-23: 1 番と 2 番のパッドの間
        cx = (X(pads[0].GetPosition().x) + X(pads[1].GetPosition().x)) / 2
        cy = (Y(pads[0].GetPosition().y) + Y(pads[1].GetPosition().y)) / 2
    ref = fp.GetReference()
    ax.text(cx, cy, ref, fontsize=7 if len(ref) < 4 else 4.6, color="#6a1b9a", ha="center", va="center", zorder=8,
            bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.4))
# シルクの文字。KiCad の文字の形（線）をそのまま描くので、大きさと位置は実物どおり
for d in board.GetDrawings():
    if d.GetClass() == "PCB_TEXT" and d.GetLayer() == silk:
        shape = d.GetEffectiveTextShape()      # 変数に持っておく（使っている途中で消えないように）
        subs = shape.GetSubshapes()
        for i in range(len(subs)):
            if subs[i].TypeName() != "SH_SEGMENT":
                continue
            ss = pcbnew.Cast_to_SHAPE_SEGMENT(subs[i])
            seg = ss.GetSeg()
            xs, ys = [X(seg.A.x), X(seg.B.x)], [Y(seg.A.y), Y(seg.B.y)]
            ax.plot(xs, ys, color="#212121", lw=1.6, solid_capstyle="round", zorder=9)
    elif d.GetClass() == "PCB_SHAPE" and d.GetLayer() == silk:      # 極性の印などの線
        ax.plot([X(d.GetStart().x), X(d.GetEnd().x)], [Y(d.GetStart().y), Y(d.GetEnd().y)], color="#212121", lw=1.6, solid_capstyle="round", zorder=9)
ax.set_xlim(x0 - 1, x1 + 1); ax.set_ylim(y1 + 1, y0 - 1)
ax.set_title(("裏面" if side == "back" else "表面") + "の銅箔（" + ("裏から見た図" if side == "back" else "表から見た図") + "）。黒い線はシルク、点線は部品枠", fontsize=11)
ax.grid(True, lw=0.2, color="#999")
fig.savefig(sys.argv[2], bbox_inches="tight", facecolor="white")
