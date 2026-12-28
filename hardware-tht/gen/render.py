# 保存した基板を絵にする（確認用）。使い方: python3 render.py <kicad_pcb> <出力png>
# 部品を載せる面（表）から見た図。左は部品の枠とシルク（基板に刷られる形そのまま）、右は配線。
# 表の銅箔は赤、裏の銅箔は青（透かして見た向き）。
import math, sys
import pcbnew
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, PathPatch, Arc
from matplotlib.path import Path
from matplotlib.collections import LineCollection
from matplotlib import font_manager as fm
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"] = fm.FontProperties(fname=FONT).get_name()

board = pcbnew.LoadBoard(sys.argv[1])
OX, OY = 100.0, 100.0
def X(v): return pcbnew.ToMM(v) - OX
def Y(v): return pcbnew.ToMM(v) - OY

# 右の図でパッドの上に書くネット名の略し方（長い名前は隣の名前と重なるため）
SHORT = {"CIV_NODE": "NODE", "BAT_SENSE": "BAT_S", "KEY_SENSE": "KEY_S", "VBUS_SENSE": "VBUS_S"}

fig, axes = plt.subplots(1, 2, figsize=(15, 10.3), dpi=120)
bb = board.GetBoardEdgesBoundingBox()
x0, x1, y0, y1 = X(bb.GetLeft()), X(bb.GetRight()), Y(bb.GetTop()), Y(bb.GetBottom())
for ax in axes:
    ax.set_aspect("equal")
    ax.set_xlim(x0 - 1, x1 + 1); ax.set_ylim(y1 + 1, y0 - 1)
fig.subplots_adjust(left=0.04, right=0.99, top=0.95, bottom=0.15, wspace=0.12)
fig.canvas.draw()
# 1 mm が何ポイントか（線の太さを実寸で描くため）
PT = abs(axes[0].transData.transform((1, 0))[0] - axes[0].transData.transform((0, 0))[0]) * 72 / fig.dpi


def zone_patches(ax, ps, **kw):
    # 島ごとに、外周と穴を 1 つの図形にして塗る（穴の塗りつぶしでほかの島を隠さないため）
    for i in range(ps.OutlineCount()):
        verts, codes = [], []
        for chain in [ps.Outline(i)] + [ps.Hole(i, h) for h in range(ps.HoleCount(i))]:
            pts = [(X(chain.CPoint(k).x), Y(chain.CPoint(k).y)) for k in range(chain.PointCount())]
            verts += pts + [pts[0]]
            codes += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts, codes), **kw))


def silk(ax, layer, color):
    # シルクの線と文字を、基板のデータのとおりの形と太さで描く
    segs, widths = [], []
    def seg(a, b, w):
        segs.append([(X(a.x), Y(a.y)), (X(b.x), Y(b.y))]); widths.append(max(pcbnew.ToMM(w), 0.1) * PT)
    def shape(g):
        t = g.SHAPE_T_asString()
        w = g.GetWidth()
        if t == "S_SEGMENT":
            seg(g.GetStart(), g.GetEnd(), w)
        elif t == "S_RECT":
            a, b = g.GetStart(), g.GetEnd()
            c = [pcbnew.VECTOR2I(a.x, a.y), pcbnew.VECTOR2I(b.x, a.y), pcbnew.VECTOR2I(b.x, b.y), pcbnew.VECTOR2I(a.x, b.y)]
            for i in range(4):
                seg(c[i], c[(i + 1) % 4], w)
        elif t == "S_CIRCLE":
            ax.add_patch(Circle((X(g.GetCenter().x), Y(g.GetCenter().y)), pcbnew.ToMM(g.GetRadius()), fill=False, ec=color, lw=pcbnew.ToMM(w) * PT, zorder=7))
        elif t == "S_ARC":
            c, r = g.GetCenter(), pcbnew.ToMM(g.GetRadius())
            a0 = math.degrees(math.atan2(g.GetStart().y - c.y, g.GetStart().x - c.x))
            am = math.degrees(math.atan2(g.GetArcMid().y - c.y, g.GetArcMid().x - c.x))
            a1 = math.degrees(math.atan2(g.GetEnd().y - c.y, g.GetEnd().x - c.x))
            # 始点から中点を通って終点へ。向きは中点で決める
            d1, dm = (a1 - a0) % 360, (am - a0) % 360
            sweep = d1 if dm <= d1 else d1 - 360
            n = max(8, int(abs(sweep) / 5))
            pts = [(X(c.x) + r * math.cos(math.radians(a0 + sweep * k / n)), Y(c.y) + r * math.sin(math.radians(a0 + sweep * k / n))) for k in range(n + 1)]
            for p, q in zip(pts, pts[1:]):
                segs.append([p, q]); widths.append(max(pcbnew.ToMM(w), 0.1) * PT)
    def text(d):
        sh = d.GetEffectiveTextShape()    # 字の線の集まり。変数に持っておかないと、読んでいる途中で消える
        subs = sh.GetSubshapes()
        for i in range(len(subs)):
            s = subs[i].Cast()
            seg(s.GetSeg().A, s.GetSeg().B, s.GetWidth())
    for d in board.GetDrawings():
        if d.GetLayer() != layer:
            continue
        text(d) if d.GetClass() == "PCB_TEXT" else shape(d)
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() != layer:
                continue
            if g.GetClass() == "FP_TEXT":
                if g.IsVisible():
                    text(g)
            else:
                shape(g)
    ax.add_collection(LineCollection(segs, colors=color, linewidths=widths, capstyle="round", zorder=7))


for ax, mode in zip(axes, ("parts", "copper")):
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f4f1e6" if mode == "copper" else "#2e7d4f", ec="k", lw=1.5))
    if mode == "copper":
        for z in board.Zones():
            if z.IsOnLayer(pcbnew.B_Cu):
                zone_patches(ax, z.GetFilledPolysList(pcbnew.B_Cu), fc="#bbdefb", ec="#64b5f6", lw=0.4, alpha=0.7, zorder=1)
        for t in board.GetTracks():
            c = "#c62828" if t.GetLayer() == pcbnew.F_Cu else "#1565c0"
            ax.plot([X(t.GetStart().x), X(t.GetEnd().x)], [Y(t.GetStart().y), Y(t.GetEnd().y)], color=c,
                    lw=pcbnew.ToMM(t.GetWidth()) * PT, solid_capstyle="round", zorder=3 if t.GetLayer() == pcbnew.F_Cu else 2, alpha=0.9)
    for fp in board.GetFootprints():
        if mode == "parts":
            cb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            if cb.GetWidth() > 0:   # 部品の枠（部品どうしが重ならない範囲）
                ax.add_patch(Rectangle((X(cb.GetLeft()), Y(cb.GetTop())), pcbnew.ToMM(cb.GetWidth()), pcbnew.ToMM(cb.GetHeight()),
                                       fc="#ffffff", ec="#c8e6c9", lw=0.6, ls=(0, (3, 2)), alpha=0.13, zorder=2))
                ax.add_patch(Rectangle((X(cb.GetLeft()), Y(cb.GetTop())), pcbnew.ToMM(cb.GetWidth()), pcbnew.ToMM(cb.GetHeight()),
                                       fill=False, ec="#c8e6c9", lw=0.6, ls=(0, (3, 2)), zorder=2))
        for p in fp.Pads():
            pos = p.GetPosition()
            w, h = pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)
            gnd = p.GetNetname() == "GND"
            fc = "#a5d6a7" if gnd else "#ffcc80"
            if p.GetShape() == pcbnew.PAD_SHAPE_RECT:
                ax.add_patch(Rectangle((X(pos.x) - w / 2, Y(pos.y) - h / 2), w, h, fc=fc, ec="k", lw=0.5, zorder=4))
            else:
                ax.add_patch(Circle((X(pos.x), Y(pos.y)), min(w, h) / 2, fc=fc, ec="k", lw=0.5, zorder=4))
            ax.add_patch(Circle((X(pos.x), Y(pos.y)), pcbnew.ToMM(p.GetDrillSize().x) / 2, fc="w", ec="k", lw=0.3, zorder=5))
            if mode == "copper" and p.GetNetname():
                n = p.GetNetname()
                ax.text(X(pos.x), Y(pos.y) - h / 2 - 0.12, SHORT.get(n, n), fontsize=4.6, ha="center", va="bottom", zorder=8)
    if mode == "parts":
        silk(ax, pcbnew.F_SilkS, "white")
    ax.set_title("部品の枠（点線）とシルク（白。基板に刷られる形）" if mode == "parts"
                 else "配線（赤は表、青は裏の銅箔。水色は裏の GND のベタ。緑のランドは GND）", fontsize=11)
    ax.set_xlabel("mm")

# 図の下に、部品の値と、右の図で使った略した名前を書く
vals = {}
for fp in sorted(board.GetFootprints(), key=lambda f: (f.GetReference().rstrip("0123456789"), int("".join(c for c in f.GetReference() if c.isdigit()) or 0))):
    if fp.GetReference().startswith("J"):
        continue
    vals.setdefault(fp.GetValue(), []).append(fp.GetReference())
items = ["%s: %s" % ("、".join(r), v) for v, r in vals.items()]
lines, cur = [], ""
for it in items:
    if len(cur) + len(it) > 62:
        lines.append(cur); cur = ""
    cur += ("　" if cur else "") + it
lines.append(cur)
axes[0].text(0.0, -0.11, "部品の値　" + "\n　　　　　".join(lines), transform=axes[0].transAxes, fontsize=9, va="top", ha="left")
axes[1].text(0.0, -0.11, "パッドの上の字はネット名。\n" + "、".join("%s は %s" % (v, k) for k, v in SHORT.items())
             + "\nGND のランドどうしは、表と裏のベタでつながる（表のベタは描いていない）",
             transform=axes[1].transAxes, fontsize=9, va="top", ha="left")
fig.savefig(sys.argv[2], facecolor="white")
