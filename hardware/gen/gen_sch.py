# 回路図（.kicad_sch）を design.py から作る。使い方: python3 gen_sch.py <出力フォルダ>
import math, sys, uuid
import sx
from sx import Sym as S
from probe import load_symbol, pins
import design

out = sys.argv[1]
ROOT = str(uuid.uuid5(uuid.NAMESPACE_DNS, "tokei-awase-board-root"))
_n = [0]
def uid():
    _n[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, "tokei-awase-%d" % _n[0]))

def fx(size=1.27, hide=False, justify=None):
    e = [S("effects"), [S("font"), [S("size"), size, size]]]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify])
    if hide:
        e.append(S("hide"))
    return e

def xiao_symbol():
    s = [S("symbol"), "XIAO_ESP32C3", [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
         [S("property"), "Reference", "U", [S("at"), -10.16, 12.7, 0], fx(justify=["left"])],
         [S("property"), "Value", "XIAO_ESP32C3", [S("at"), -10.16, -12.7, 0], fx(justify=["left"])],
         [S("property"), "Footprint", "tokei:XIAO_ESP32C3_SMD", [S("at"), 0, 0, 0], fx(hide=True)],
         [S("property"), "Datasheet", "", [S("at"), 0, 0, 0], fx(hide=True)]]
    body = [S("symbol"), "XIAO_ESP32C3_0_1",
            [S("rectangle"), [S("start"), -10.16, 10.16], [S("end"), 10.16, -10.16],
             [S("stroke"), [S("width"), 0.254], [S("type"), S("default")]], [S("fill"), [S("type"), S("background")]]]]
    pn = [S("symbol"), "XIAO_ESP32C3_1_1"]
    for num, name, side, i in design.XIAO_PINS:
        y = 7.62 - 2.54 * i
        typ = "power_in" if name in ("5V", "GND") else ("power_out" if name == "3V3" else "bidirectional")
        x, ang = (-12.7, 0) if side == "L" else (12.7, 180)
        pn.append([S("pin"), S(typ), S("line"), [S("at"), x, y, ang], [S("length"), 2.54],
                   [S("name"), name, fx(1.0)], [S("number"), num, fx(1.0)]])
    return s + [body, pn]

lib_cache = {}
def lib_symbol(lib, name):
    key = lib + ":" + name
    if key not in lib_cache:
        s = xiao_symbol() if lib == "tokei" else load_symbol(lib, name)
        lib_cache[key] = s
    return lib_cache[key]

# 置き場所 (x, y)。すべて回転なし
POS = {
    # 検出用の分圧: USB の 5 V（R7、R8）、電池（R5、R6、C1）、無線機の KEY（R9）
    "R7": (40.64, 50.8), "R8": (58.42, 50.8), "R5": (86.36, 50.8), "R6": (104.14, 50.8), "C1": (121.92, 50.8),
    "R9": (149.86, 50.8),
    # XIAO と CI-V のレベル変換
    "U1": (63.5, 127.0), "R1": (116.84, 119.38), "Q1": (142.24, 119.38), "D1": (172.72, 119.38),
    "R2": (200.66, 119.38),
    # LED
    "R3": (86.36, 162.56), "LED1": (109.22, 162.56), "R4": (134.62, 162.56), "LED2": (157.48, 162.56),
    # 電線用の穴
    "J1": (248.92, 96.52), "J2": (248.92, 106.68), "J3": (248.92, 116.84), "J4": (248.92, 127.0),
    "J5": (248.92, 137.16), "J6": (248.92, 147.32), "J7": (248.92, 157.48),
    # 充電回路（MCP73831、100 mA）と、電池から XIAO の電池端子へのダイオード
    "C2": (170.18, 50.8), "U2": (208.28, 50.8), "C3": (236.22, 50.8), "R10": (254.0, 50.8), "D2": (269.24, 71.12),
}
NOTES = [
    (30.48, 25.4, "Sense dividers: USB 5 V (R7, R8), battery (R5, R6, C1), radio KEY line (R9)"),
    (30.48, 99.06, "MCU module (hand soldered) and CI-V level shifter"),
    (76.2, 147.32, "Status LEDs: LED1 green, LED2 red"),
    (226.06, 86.36, "Wire holes. XB+: under XIAO BAT+"),
    (165.1, 25.4, "Charger: 100 mA (R10 10k). Cell -> D2 -> XB+"),
]

pinnet = design.pin_net()
items = []
for ref, (lib, name, value, fp, lcsc, note) in design.PARTS.items():
    x, y = POS[ref]
    sym = lib_symbol(lib, name)
    inst = [S("symbol"), [S("lib_id"), lib + ":" + name], [S("at"), x, y, 0], [S("unit"), 1],
            [S("in_bom"), S("yes")], [S("on_board"), S("yes")], [S("dnp"), S("no")], [S("uuid"), uid()],
            [S("property"), "Reference", ref, [S("at"), x + 2.54, y - 1.27 if lib != "tokei" else y - 13.97, 0], fx(justify=["left"])],
            [S("property"), "Value", value, [S("at"), x + 2.54, y + 1.27 if lib != "tokei" else y + 13.97, 0], fx(justify=["left"])],
            [S("property"), "Footprint", fp, [S("at"), x, y, 0], fx(hide=True)],
            [S("property"), "Datasheet", "~", [S("at"), x, y, 0], fx(hide=True)],
            [S("property"), "LCSC", lcsc, [S("at"), x, y, 0], fx(hide=True)],
            [S("property"), "MPN", note, [S("at"), x, y, 0], fx(hide=True)]]
    if name == "BSS138":
        inst[8][3] = [S("at"), x - 7.62, y - 10.16, 0]
        inst[9][3] = [S("at"), x - 7.62, y + 11.43, 0]
    if name.startswith("MCP73831"):
        inst[8][3] = [S("at"), x + 1.27, y - 6.35, 0]
        inst[9][3] = [S("at"), x + 1.27, y + 6.35, 0]
    if name in ("D_Schottky", "LED"):
        inst[8][3] = [S("at"), x - 2.54, y - 3.81, 0]
        inst[9][3] = [S("at"), x - 2.54, y + 3.81, 0]
    for num, pname, px, py, ang, typ in pins(sym):
        inst.append([S("pin"), num, [S("uuid"), uid()]])
        ex, ey = x + px, y - py
        vx, vy = -math.cos(math.radians(ang)), math.sin(math.radians(ang))
        vx, vy = round(vx), round(vy)
        net = pinnet.get((ref, num))
        if net is None:
            items.append([S("no_connect"), [S("at"), round(ex, 4), round(ey, 4)], [S("uuid"), uid()]])
            continue
        sx_, sy_ = ex + 2.54 * vx, ey + 2.54 * vy
        items.append([S("wire"), [S("pts"), [S("xy"), round(ex, 4), round(ey, 4)], [S("xy"), round(sx_, 4), round(sy_, 4)]],
                      [S("stroke"), [S("width"), 0], [S("type"), S("default")]], [S("uuid"), uid()]])
        rot = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(vx, vy)]
        items.append([S("global_label"), net, [S("shape"), S("passive")], [S("at"), round(sx_, 4), round(sy_, 4), rot],
                      fx(justify=["left"] if rot in (0, 90) else ["right"]), [S("uuid"), uid()],
                      [S("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [S("at"), 0, 0, 0], fx(hide=True)]])
    inst.append([S("instances"), [S("project"), design.PROJECT,
                 [S("path"), "/" + ROOT, [S("reference"), ref], [S("unit"), 1]]]])
    items.append(inst)

for x, y, t in NOTES:
    items.append([S("text"), t, [S("at"), x, y, 0], fx(2.0, justify=["left", "bottom"]), [S("uuid"), uid()]])

libs = [S("lib_symbols")]
for key, s in lib_cache.items():
    s2 = list(s)
    s2[1] = key
    libs.append(s2)

doc = [S("kicad_sch"), [S("version"), 20230121], [S("generator"), S("eeschema")], [S("uuid"), ROOT],
       [S("paper"), "A4"],
       [S("title_block"), [S("title"), "IC-7300 clock setter board (REMOTE / CI-V)"], [S("date"), "2026-12-26"],
        [S("rev"), "C"], [S("comment"), 1, "Generated by gen/gen_sch.py from gen/design.py"],
        [S("comment"), 2, "Rev C: USB Type-C power, rechargeable cell, 100 mA charger (MCP73831)"],
        [S("comment"), 3, "Charger added: MCP73831 (100 mA) from the 5V pin, cell to XB+ through D2"]],
       libs] + items + [[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]]]
open("%s/%s.kicad_sch" % (out, design.PROJECT), "w", encoding="utf-8").write(sx.dump(doc) + "\n")
print("parts", len(design.PARTS), "items", len(items))
