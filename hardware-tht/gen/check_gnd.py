# GND の穴ごとに、ベタにつながるサーマルの足を数える（確認用）。使い方: python3 check_gnd.py <kicad_pcb> [-v]
# 足は穴から上下左右の 4 方向（gen_pcb.py で十字にそろえてある）。足があるかどうかは、塗りつぶしたベタの形で調べる:
# 穴のランドの縁からすき間（0.3 mm）の中ほどと、すき間のすぐ外の 2 点がどちらも銅なら、その方向に足がある。
# 足がつながるベタの島ごとに、その島につながる GND の穴の数も数える。島に穴が 1 つだけなら、
# その足はほかの GND へ電気を運ばない（「孤立した島への足」として別に数える）。
import sys
import pcbnew

board = pcbnew.LoadBoard(sys.argv[1])
verbose = "-v" in sys.argv
MM = pcbnew.FromMM
DIRS = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}
layers = [(pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")]

fills = {}
for z in board.Zones():
    if z.GetNetname() != "GND":
        continue
    for lid, ln in layers:
        if z.IsOnLayer(lid):
            fills[ln] = z.GetFilledPolysList(lid)

def island(ps, x, y):
    for i in range(ps.OutlineCount()):
        if ps.Contains(pcbnew.VECTOR2I(x, y), i):
            return i
    return None

pads = []
for fp in board.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() == "GND":
            pads.append((fp.GetReference(), p))

spokes = {}   # (ref.num) -> [(layer, dir, island)]
members = {}  # (layer, island) -> set of pads
for ref, p in pads:
    key = "%s.%s" % (ref, p.GetNumber())
    pos = p.GetPosition()
    half = p.GetSize().x // 2
    gap = MM(0.3)
    lst = []
    for ln, ps in fills.items():
        for d, (dx, dy) in DIRS.items():
            a = island(ps, pos.x + dx * (half + gap // 2), pos.y + dy * (half + gap // 2))
            b = island(ps, pos.x + dx * (half + gap + MM(0.1)), pos.y + dy * (half + gap + MM(0.1)))
            if a is not None and a == b:
                lst.append((ln, d, a))
                members.setdefault((ln, a), set()).add(key)
    spokes[key] = lst

bad = 0
one_layer = 0
lonely_total = 0
for key in sorted(spokes):
    lst = spokes[key]
    good = [s for s in lst if len(members[(s[0], s[2])]) > 1]
    lonely = [s for s in lst if len(members[(s[0], s[2])]) == 1]
    lonely_total += len(lonely)
    per = {ln: len([s for s in good if s[0] == ln]) for ln in fills}
    flag = ""
    if len(good) < 2:
        bad += 1
        flag += "  <-- fewer than 2"
    if 1 in per.values():      # KiCad の検査（starved_thermal）は、層ごとに 1 本だけの穴を指摘する
        one_layer += 1
        flag += "  <-- 1 spoke on a layer"
    if verbose or flag:
        print("%-7s spokes %d (to shared copper %d: %s; to an island of its own %d: %s)%s" % (
            key, len(lst), len(good), " ".join(s[0] + s[1] for s in good), len(lonely), " ".join(s[0] + s[1] for s in lonely), flag))
print("GND pads: %d, thermal spokes in total: %d, minimum per pad (shared copper only): %d, pads with fewer than 2: %d, pads with exactly 1 on a layer: %d, spokes to an island of its own: %d" % (
    len(spokes), sum(len(v) for v in spokes.values()),
    min(len([s for s in v if len(members[(s[0], s[2])]) > 1]) for v in spokes.values()), bad, one_layer, lonely_total))
for (ln, i), m in sorted(members.items()):
    if verbose:
        print("  island %s%d: %s" % (ln, i, " ".join(sorted(m))))
sys.exit(1 if bad or one_layer else 0)
