# 基板（.kicad_pcb）を作る。使い方: python3 gen_pcb.py <プロジェクトのフォルダ> [--dump]
# 座標は「部品を載せる面（表）から見た図」で書く: x は右が正、y は下が正、原点は XIAO の中心。
import sys, os
import pcbnew
import design

proj = sys.argv[1]
OX, OY = 100.0, 100.0
SYSLIB = "/usr/share/kicad/footprints/"
MM = pcbnew.FromMM

def P(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))

def apply_rules(board):
    bds = board.GetDesignSettings()
    bds.m_TrackMinWidth = MM(0.2)
    bds.m_MinClearance = MM(0.2)
    bds.m_ViasMinSize = MM(0.6)
    bds.m_MinThroughDrill = MM(0.3)
    bds.m_ViasMinAnnularWidth = MM(0.13)
    bds.m_CopperEdgeClearance = MM(0.3)
    bds.m_HoleClearance = MM(0.25)
    bds.m_HoleToHoleMin = MM(0.5)
    bds.m_SilkClearance = MM(0.15)
    nc = bds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(MM(0.25)); nc.SetTrackWidth(MM(0.3)); nc.SetViaDiameter(MM(0.8)); nc.SetViaDrill(MM(0.4))

board = pcbnew.BOARD()
apply_rules(board)

nets = {}
for name in design.NETS:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni
pinnet = design.pin_net()

# ref: (x, y, 回転)。位置はフットプリントの原点（1 番ピン。U1 は中心）
# 抵抗とダイオードは XIAO の右に 1 列（上から R1 から R10、D1、D2）。左の穴が 1 番、足の間隔 10.16 mm、
# 抵抗の間隔は 3.01 mm（部品の枠どうしのすき間 0.01 mm）、R10 と D1 は 3.11 mm、D1 と D2 は 3.21 mm。
# XIAO の下は 2 列: 左に上から C1、Q1、C3 と C2（縦向き、上の穴が 1 番）、右に U2（変換基板 10 × 8 mm）と LED。
# LED は 180 度回して、四角いランド（カソード）を右にする。
# 電線用の穴は下の辺に 1 列（y = 27.6）。左から XB+、BAT+、BAT-、KEY、GND（3.9 mm 間隔）、少し離して GND、CI-V。
R_X, R_Y1, R_PITCH = 10.47, -9.39, 3.01
D_Y1 = round(R_Y1 + R_PITCH * 9 + 3.11, 2)   # 20.81
J_Y = 27.6
PLACE = {
    "U1": (0, 0, 0),
    "D1": (10.78, D_Y1, 0), "D2": (10.78, round(D_Y1 + 3.21, 2), 0),
    "C1": (-8.0, 12.1, 0), "Q1": (-8.3, 14.8, 0),
    "C3": (-7.31, 18.9, 270), "C2": (-3.3, 18.9, 270),
    "U2": (0.05, 12.46, 0),
    "LED1": (2.5, 21.3, 180), "LED2": (7.85, 21.3, 180),
    "J7": (-7.7, J_Y, 0), "J5": (-3.8, J_Y, 0), "J6": (0.1, J_Y, 0), "J3": (4.0, J_Y, 0), "J4": (7.9, J_Y, 0),
    "J2": (14.0, J_Y, 0), "J1": (21.65, J_Y, 0),
}
for i in range(10):
    PLACE["R%d" % (i + 1)] = (R_X, round(R_Y1 + R_PITCH * i, 2), 0)
fps = {}
for ref, (lib, sym, value, fpid, code, mpn) in design.PARTS.items():
    flib, fname = fpid.split(":")
    path = os.path.join(proj, "tokei.pretty") if flib == "tokei" else SYSLIB + flib + ".pretty"
    fp = pcbnew.FootprintLoad(path, fname)
    fp.SetFPID(pcbnew.LIB_ID(flib, fname))
    fp.SetReference(ref)
    fp.SetValue(value)
    if code:
        fp.SetProperty("Akizuki", code)
        fp.SetProperty("MPN", mpn)
    x, y, rot = PLACE[ref]
    board.Add(fp)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    fp.Value().SetVisible(False)
    fp.Reference().SetVisible(False)          # 部品の記号は silk.py で場所を決めて書く
    for g in fp.GraphicalItems():
        if g.GetClass() == "FP_TEXT":
            g.SetVisible(False)
    for pad in fp.Pads():
        net = pinnet.get((ref, pad.GetNumber()))
        if net:
            pad.SetNet(nets[net])
        if net == "GND":
            # 丸いランドは既定だとサーマルの足が斜め（45 度）に出る。配線のすき間の細いベタでは斜めの足が届かないので、
            # GND のランドはすべて十字（90 度）にそろえる。すき間 0.3 mm、足の幅 0.5 mm は変えない
            pad.SetThermalSpokeAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    fps[ref] = fp

def pad(ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == num:
            pos = p.GetPosition()
            return (pcbnew.ToMM(pos.x) - OX, pcbnew.ToMM(pos.y) - OY)
    raise KeyError((ref, num))

def dump_pads():
    for ref in sorted(fps):
        out = []
        for p in fps[ref].Pads():
            x, y = pad(ref, p.GetNumber())
            bb = p.GetBoundingBox()
            out.append("%s:%s(%.2f,%.2f %0.2fx%0.2f)" % (p.GetNumber(), p.GetNetname(), x, y, pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())))
        cb = fps[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
        print(ref, "crtyd x[%.2f,%.2f] y[%.2f,%.2f]" % (pcbnew.ToMM(cb.GetLeft()) - OX, pcbnew.ToMM(cb.GetRight()) - OX, pcbnew.ToMM(cb.GetTop()) - OY, pcbnew.ToMM(cb.GetBottom()) - OY), " ".join(out))

def track(net, pts, w=0.3, layer="F"):
    pts = [pad(*p) if isinstance(p[0], str) else p for p in pts]
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(MM(w))
        t.SetLayer(pcbnew.B_Cu if layer == "B" else pcbnew.F_Cu)
        t.SetNet(nets[net])
        board.Add(t)

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "routes.py"), encoding="utf-8").read())

# 外形
EDGE = (-9.4, -11.0, 23.0, 28.9)   # x0, y0, x1, y1
def edge_line(a, b):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
    board.Add(s)
x0, y0, x1, y1 = EDGE
for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
    edge_line(a, b)

def zone(layer, pts, net):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        v = P(x, y); o.Append(v.x, v.y)
    z.SetNet(nets[net])
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)   # 手はんだしやすいよう、GND の穴はサーマルでつなぐ
    z.SetMinThickness(MM(0.25)); z.SetLocalClearance(MM(0.3))
    z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.5))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    return z

rect = lambda a, b, c, d: [(a, b), (c, b), (c, d), (a, d)]
zone(pcbnew.F_Cu, rect(x0, y0, x1, y1), "GND")
zone(pcbnew.B_Cu, rect(x0, y0, x1, y1), "GND")

def text(s, x, y, layer=pcbnew.F_SilkS, size=1.0, mirror=False, width=None, justify=None, thickness=0.15):
    # size は文字の高さ。width を指定すると字の幅だけを変える（高さは 1.0 mm のまま細身にするとき）
    # justify は "left" か "right"（x がその端になる）。指定しなければ中央
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(width or size), MM(size))); t.SetTextThickness(MM(thickness))
    if justify:
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT if justify == "left" else pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    if mirror:
        t.SetMirrored(True)
    board.Add(t)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "silk.py"), encoding="utf-8").read())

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
# 検査の集計（種類ごとの件数）
count = {}
for line in open(rpt, encoding="utf-8"):
    if line.startswith("["):
        k = line[1:line.index("]")]
        count[k] = count.get(k, 0) + 1
    elif line.startswith("** Found") and "unconnected" in line:
        count["unconnected pads"] = int(line.split()[2])
print("board %.1f x %.1f mm" % (x1 - x0, y1 - y0))
print("DRC:", ", ".join("%s %d" % kv for kv in sorted(count.items())) or "no items")
