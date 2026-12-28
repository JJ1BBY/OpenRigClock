# 基板（.kicad_pcb）を作る。使い方: python3 gen_pcb.py <プロジェクトのフォルダ>
# 座標は「裏面から見た図」で書く: u は右が正、y は下が正、原点は XIAO の中心。基板上の x は -u。
import sys, os
import pcbnew
import design

proj = sys.argv[1]
OX, OY = 100.0, 100.0
SYSLIB = "/usr/share/kicad/footprints/"
MM = pcbnew.FromMM

def P(u, y):
    return pcbnew.VECTOR2I(MM(OX - u), MM(OY + y))

def apply_rules(board):
    bds = board.GetDesignSettings()
    bds.m_TrackMinWidth = MM(0.15)
    bds.m_MinClearance = MM(0.15)
    bds.m_ViasMinSize = MM(0.5)
    bds.m_MinThroughDrill = MM(0.3)
    bds.m_ViasMinAnnularWidth = MM(0.13)
    bds.m_CopperEdgeClearance = MM(0.3)
    bds.m_HoleClearance = MM(0.25)
    bds.m_HoleToHoleMin = MM(0.5)
    bds.m_SilkClearance = MM(0.15)
    nc = bds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(MM(0.2)); nc.SetTrackWidth(MM(0.25)); nc.SetViaDiameter(MM(0.6)); nc.SetViaDrill(MM(0.3))

board = pcbnew.BOARD()
apply_rules(board)

nets = {}
for name in design.NETS:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni
pinnet = design.pin_net()

# 外形（裏面から見た図の u0, y0, u1, y1）。幅 20.8 mm、長さ 28.5 mm
EDGE = (-10.4, -10.5, 10.4, 18.0)

# 電線用の穴: 下の辺に 2.54 mm 間隔で 1 列。表から見て左から CI-V GND KEY GND BAT+ BAT-
WIRE_Y = 16.0
WIRE_PITCH = 2.54
WIRES = ["J1", "J2", "J3", "J4", "J5", "J6"]
# XB+（J7）: XIAO の裏面の BAT+ パッドの真下にあける、はんだ用のめっき穴。
# Seeed の推奨ランド図（Package and PCB Design 6 ページ）では、BAT+ パッドの中心は
# 表から見て左へ 4.5 mm、上へ 0.4 mm。裏から見た図では u = +4.5、y = -0.4。
XB_U, XB_Y = 4.5, -0.4
WIRE_U = {ref: (3 - i) * WIRE_PITCH for i, ref in enumerate(WIRES)}

# 抵抗 R1 から R10 は、基板の中央に同じ向きで 1 列（裏から見て下から上へ R1, R2, ... R10）。
# 向きはすべて「1 番ピンが左、2 番ピンが右」。
COL_U = 0.0        # 列の中心
R1_Y = 8.5         # R1 の位置
R_PITCH = 1.8      # 列の間隔
def r_y(n):
    return R1_Y - R_PITCH * (n - 1)

# 充電 IC（U2）は列の左上、5V 端子のビアの近く。裏から見てライブラリの絵と同じ向き
# （左の列が上から 1=STAT、2=VSS、3=VBAT、右の列が上から 5=PROG、4=VDD）。5 番ピンは R10 の 1 番ピンの真横。
U2_U, U2_Y = COL_U - 3.7, r_y(10) + 0.95
# ダイオード D1、D2 は LED の下に並べる（どちらも K が上）。中心の高さ
D_Y = 8.4
D1_U, D2_U = 6.4, 3.9
# 電池から XIAO の電池端子へ行く線（XBAT）を表面へ移すビア。D2 の K のパッドの右隣
XV_U, XV_Y = 5.1, D_Y - 1.65

# ref: (u, y, 裏面から見た回転, 面)
PLACE = {
    "U1": (0, 0, 0, "F"),
    "Q1": (COL_U, R1_Y + 2.8, 90, "B"),            # R1 のすぐ下。D（3 番）が上、G と S が下
    "LED2": (COL_U + 3.1, r_y(4), 180, "B"),       # 赤。R4 の右隣
    "LED1": (COL_U + 3.1, r_y(3), 180, "B"),       # 緑。R3 の右隣
    "J7": (XB_U, XB_Y, 0, "F"),
    "D1": (D1_U, D_Y, 270, "B"),                   # K（1 番）が上。パッドの間を CIV_NODE の線が通る
    "D2": (D2_U, D_Y, 270, "B"),                   # D1 の左隣、同じ向き。K（XBAT）が上、A（BAT+）が下
    "U2": (U2_U, U2_Y, 0, "B"),
    "C3": (U2_U - 1.1375, U2_Y + 3.3, 270, "B"),   # U2 の 3 番（VBAT）の真下。1 番ピン（BAT+）が上
    "C2": (U2_U + 1.1375, U2_Y + 3.3, 270, "B"),   # U2 の 4 番（VDD）の真下。1 番ピン（+5V）が上
    "C1": (COL_U - 3.15, r_y(6), 180, "B"),        # R6 の左隣。1 番ピン（BAT_SENSE）が右。XB+ の穴から離した
}
for n in range(1, 11):
    PLACE["R%d" % n] = (COL_U, r_y(n), 0, "B")
for ref in WIRES:
    PLACE[ref] = (WIRE_U[ref], WIRE_Y, 0, "F")
fps = {}
for ref, (lib, sym, value, fpid, lcsc, mpn) in design.PARTS.items():
    flib, fname = fpid.split(":")
    path = os.path.join(proj, "tokei.pretty") if flib == "tokei" else SYSLIB + flib + ".pretty"
    fp = pcbnew.FootprintLoad(path, fname)
    fp.SetFPID(pcbnew.LIB_ID(flib, fname))
    fp.SetReference(ref)
    fp.SetValue(value)
    if lcsc:
        fp.SetProperty("LCSC", lcsc)
        fp.SetProperty("MPN", mpn)
    u, y, rot, side = PLACE[ref]
    board.Add(fp)
    fp.SetPosition(P(u, y))
    if side == "B":
        fp.Flip(fp.GetPosition(), True)
        fp.SetOrientationDegrees(180 - rot)
        fp.Reference().SetVisible(False)
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.B_SilkS:
                g.SetLayer(pcbnew.B_Fab)   # 裏面は部品が密なので、シルクには描かない
    else:
        fp.SetOrientationDegrees(rot)
    fp.Value().SetVisible(False)
    for pad in fp.Pads():
        net = pinnet.get((ref, pad.GetNumber()))
        if net:
            pad.SetNet(nets[net])
    fps[ref] = fp

def pad(ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == num:
            pos = p.GetPosition()
            return (OX - pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y) - OY)
    raise KeyError((ref, num))

def dump_pads():
    for ref in sorted(fps):
        out = []
        for p in fps[ref].Pads():
            u, y = pad(ref, p.GetNumber())
            bb = p.GetBoundingBox()
            out.append("%s:%s(%.2f,%.2f %0.2fx%0.2f)" % (p.GetNumber(), p.GetNetname(), u, y, pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())))
        print(ref, " ".join(out))

TRACKS = []
def track(net, pts, w=0.25, layer="B"):
    pts = [pad(*p) if isinstance(p[0], str) else p for p in pts]
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(MM(w))
        t.SetLayer(pcbnew.B_Cu if layer == "B" else pcbnew.F_Cu)
        t.SetNet(nets[net])
        board.Add(t)
        TRACKS.append((net, a, b, w, layer))

VIAS = []
def via(net, u, y):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(u, y)); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(nets[net])
    board.Add(v)
    VIAS.append((net, u, y))

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "routes.py"), encoding="utf-8").read())

# 外形
def edge_line(a, b):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
    board.Add(s)
u0, y0, u1, y1 = EDGE
for a, b in (((u0, y0), (u1, y0)), ((u1, y0), (u1, y1)), ((u1, y1), (u0, y1)), ((u0, y1), (u0, y0))):
    edge_line(a, b)

def zone(layer, pts, net=None, keepout=False, tracks_ok=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    o = z.Outline(); o.NewOutline()
    for u, y in pts:
        v = P(u, y); o.Append(v.x, v.y)
    if keepout:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(not tracks_ok); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(nets[net])
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetMinThickness(MM(0.2)); z.SetLocalClearance(MM(0.25))
        z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    return z

rect = lambda a, b, c, d: [(a, b), (c, b), (c, d), (a, d)]
zone(pcbnew.F_Cu, rect(u0, y0, u1, y1), "GND")
zone(pcbnew.B_Cu, rect(u0, y0, u1, y1), "GND")
# XIAO の裏面にある端子の下には、表面の銅を置かない（Seeed の図から読んだ位置に余裕を足した範囲）
KEEPOUT = [rect(-2.4, -9.7, 2.4, -2.5), rect(3.0, -3.4, 6.4, 0.7), rect(-4.4, -1.5, -0.1, 2.7)]
for i, k in enumerate(KEEPOUT):
    # 電池のパッドの範囲（2 番目）だけは、電池端子の穴への線（XBAT）を表面で引き出せるようにする
    zone(pcbnew.F_Cu, k, keepout=True, tracks_ok=(i == 1))

def text(s, u, y, layer, size=1.0, mirror=False, angle=0, justify=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(P(u, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(0.15))
    if angle:
        t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
    if justify is not None:
        t.SetHorizJustify(justify)
    if mirror:
        t.SetMirrored(True)
    board.Add(t)
# 穴の名前（表面）。穴の間隔が 2.54 mm なので、文字は縦向きにして各穴の真上に置く。文字の高さ 1.0 mm
for ref in WIRES:
    text(design.PARTS[ref][2], WIRE_U[ref], WIRE_Y - 1.3, pcbnew.F_SilkS, angle=90, justify=pcbnew.GR_TEXT_H_ALIGN_LEFT)
# 裏面の文字は左下の空いた所（+3V3 の線と BAT+ の線の間、Q1 の左）。下に線もパッドもない
text("IC-7300", -5.1, 11.45, pcbnew.B_SilkS, 1.0, mirror=True)
text("CLOCK C", -5.1, 13.05, pcbnew.B_SilkS, 1.0, mirror=True)

# 裏面の極性の印。ダイオードと LED のカソード（1 番ピン）の外側に、短い線を 1 本ずつ描く。
# 部品実装を頼むとき、製造会社がシルクの印で向きを確かめられるようにするため（JLCPCB の案内は、印がなければ問い合わせになるとしている）
def kmark(ref):
    fp = fps[ref]
    c = fp.GetPosition()
    p1 = [q for q in fp.Pads() if q.GetNumber() == "1"][0]
    pp = p1.GetPosition()
    bb = p1.GetBoundingBox()
    hx, hy = bb.GetWidth() // 2, bb.GetHeight() // 2
    gap = MM(0.3)                      # パッドの端から線の中心まで
    dx, dy = pp.x - c.x, pp.y - c.y
    if abs(dx) > abs(dy):
        x = pp.x + (hx + gap) * (1 if dx > 0 else -1)
        a, b = pcbnew.VECTOR2I(x, pp.y - hy), pcbnew.VECTOR2I(x, pp.y + hy)
    else:
        y = pp.y + (hy + gap) * (1 if dy > 0 else -1)
        a, b = pcbnew.VECTOR2I(pp.x - hx, y), pcbnew.VECTOR2I(pp.x + hx, y)
    g = pcbnew.PCB_SHAPE(board)
    g.SetShape(pcbnew.SHAPE_T_SEGMENT)
    g.SetStart(a); g.SetEnd(b); g.SetLayer(pcbnew.B_SilkS); g.SetWidth(MM(0.15))
    board.Add(g)
for ref in ("D1", "D2", "LED1", "LED2"):
    kmark(ref)
for ref in WIRES:
    if pinnet[(ref, "1")] == "GND":
        for p in fps[ref].Pads():
            p.SetZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)   # ケーブルを手はんだしやすくする

if "--dump" in sys.argv:
    dump_pads()
out = os.path.join(proj, design.PROJECT + ".kicad_pcb")
pcbnew.SaveBoard(out, board)
# 何もないところから作った基板ではベタの塗りつぶしが落ちるので、保存して読み直してから塗る
board = pcbnew.LoadBoard(out)
apply_rules(board)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(out, board)
rpt = os.path.join(proj, "drc.rpt")
pcbnew.WriteDRCReport(board, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
print("saved", out)
# 設計規則の検査の集計
import re
counts = {}
head = []
for line in open(rpt, encoding="utf-8"):
    m = re.match(r"\[(\w+)\]", line)
    if m:
        counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    elif line.startswith("** Found"):
        head.append(line.strip(" *\n"))
print("DRC:", "; ".join(head))
print("DRC by type:", ", ".join("%s=%d" % kv for kv in sorted(counts.items())) or "none")
