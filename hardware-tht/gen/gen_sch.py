# 回路図（.kicad_sch）を design.py から作る。使い方: python3 gen_sch.py <出力フォルダ>
import math, sys, uuid
import sx
from sx import Sym as S
from probe import load_symbol, pins
import design

out = sys.argv[1]
ROOT = str(uuid.uuid5(uuid.NAMESPACE_DNS, "tokei-awase-board-tht-root"))
_n = [0]
def uid():
    _n[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, "tokei-awase-tht-%d" % _n[0]))

def fx(size=1.27, hide=False, justify=None):
    e = [S("effects"), [S("font"), [S("size"), size, size]]]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify])
    if hide:
        e.append(S("hide"))
    return e

def box_symbol(name, fp, pins, half_w, half_h, power=()):
    # 四角い箱に、左右にピンを並べたシンボル。pins は (番号, 名前, 側, 上からの順番)
    s = [S("symbol"), name, [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
         [S("property"), "Reference", "U", [S("at"), -half_w, half_h + 2.54, 0], fx(justify=["left"])],
         [S("property"), "Value", name, [S("at"), -half_w, -half_h - 2.54, 0], fx(justify=["left"])],
         [S("property"), "Footprint", fp, [S("at"), 0, 0, 0], fx(hide=True)],
         [S("property"), "Datasheet", "", [S("at"), 0, 0, 0], fx(hide=True)]]
    body = [S("symbol"), name + "_0_1",
            [S("rectangle"), [S("start"), -half_w, half_h], [S("end"), half_w, -half_h],
             [S("stroke"), [S("width"), 0.254], [S("type"), S("default")]], [S("fill"), [S("type"), S("background")]]]]
    pn = [S("symbol"), name + "_1_1"]
    for num, pname, side, i in pins:
        y = half_h - 2.54 - 2.54 * i
        typ = power.get(pname, "bidirectional") if isinstance(power, dict) else "bidirectional"
        x, ang = (-half_w - 2.54, 0) if side == "L" else (half_w + 2.54, 180)
        pn.append([S("pin"), S(typ), S("line"), [S("at"), x, y, ang], [S("length"), 2.54],
                   [S("name"), pname, fx(1.0)], [S("number"), num, fx(1.0)]])
    return s + [body, pn]

# この基板用のシンボル（tokei）: 名前 → (シンボル, 箱の高さの半分)
TOKEI = {
    "XIAO_ESP32C3": (box_symbol("XIAO_ESP32C3", "tokei:XIAO_ESP32C3_THT", design.XIAO_PINS, 10.16, 10.16,
                                {"5V": "power_in", "GND": "power_in", "3V3": "power_out"}), 10.16),
    # 充電 IC を載せた変換基板。ピン番号は変換基板の DIP の番号。つながないピン（STAT、NC）は passive にしておく
    "MCP73831_AE-SOT23": (box_symbol("MCP73831_AE-SOT23", "tokei:AE-SOT23_DIP6", design.U2_PINS, 7.62, 5.08,
                                     {"STAT": "passive", "VSS": "power_in", "VBAT": "passive", "VDD": "power_in",
                                      "NC": "passive", "PROG": "passive"}), 5.08),
}

lib_cache = {}
def lib_symbol(lib, name):
    key = lib + ":" + name
    if key not in lib_cache:
        s = TOKEI[name][0] if lib == "tokei" else load_symbol(lib, name)
        lib_cache[key] = s
    return lib_cache[key]

# 置き場所 (x, y)。すべて回転なし
POS = {
    # 電圧の検出（USB の 5 V、電池、KEY）
    "R7": (40.64, 55.88), "R8": (60.96, 55.88), "R5": (93.98, 55.88), "R6": (114.3, 55.88), "C1": (134.62, 55.88),
    "R9": (167.64, 55.88),
    # XIAO と CI-V のレベル変換
    "U1": (63.5, 127.0), "R1": (116.84, 119.38), "Q1": (142.24, 119.38), "D1": (172.72, 119.38), "R2": (200.66, 119.38),
    # LED
    "R3": (40.64, 167.64), "LED1": (66.04, 167.64), "R4": (101.6, 167.64), "LED2": (127.0, 167.64),
    # 充電（5V → U2 → 電池）と、電池から XIAO への道（D2）
    "U2": (213.36, 53.34), "D2": (182.88, 78.74), "C2": (203.2, 78.74), "C3": (213.36, 78.74), "R10": (223.52, 78.74),
    # 電線用の穴
    "J1": (254.0, 60.96), "J2": (254.0, 71.12), "J3": (254.0, 81.28), "J4": (254.0, 91.44),
    "J5": (254.0, 101.6), "J6": (254.0, 111.76), "J7": (254.0, 121.92),
}
NOTES = [
    (30.48, 27.94, "Sensing: USB 5 V detect (R7, R8 -> D3), battery voltage (R5, R6, C1 -> D1), KEY line (R9 -> D2)"),
    (30.48, 96.52, "MCU module (on pin sockets, powered from its USB Type-C or the battery) and CI-V level shifter (Q1 pins: 1 S, 2 D, 3 G)"),
    (30.48, 147.32, "Status LEDs (LED1 green on D10, LED2 red on D7)"),
    (238.76, 50.8, "Cable pads"),
    (180.34, 40.64, "Charger 100 mA (U2, R10); battery -> D2 -> XB+"),
]

pinnet = design.pin_net()
items = []
for ref, (lib, name, value, fp, lcsc, note) in design.PARTS.items():
    x, y = POS[ref]
    sym = lib_symbol(lib, name)
    inst = [S("symbol"), [S("lib_id"), lib + ":" + name], [S("at"), x, y, 0], [S("unit"), 1],
            [S("in_bom"), S("yes")], [S("on_board"), S("yes")], [S("dnp"), S("no")], [S("uuid"), uid()],
            [S("property"), "Reference", ref, [S("at"), x + 2.54, y - 1.27 if lib != "tokei" else y - TOKEI[name][1] - 3.81, 0], fx(justify=["left"])],
            [S("property"), "Value", value, [S("at"), x + 2.54, y + 1.27 if lib != "tokei" else y + TOKEI[name][1] + 3.81, 0], fx(justify=["left"])],
            [S("property"), "Footprint", fp, [S("at"), x, y, 0], fx(hide=True)],
            [S("property"), "Datasheet", "~", [S("at"), x, y, 0], fx(hide=True)],
            [S("property"), "Akizuki", lcsc, [S("at"), x, y, 0], fx(hide=True)],
            [S("property"), "MPN", note, [S("at"), x, y, 0], fx(hide=True)]]
    if name == "Q_NMOS_SDG":
        inst[8][3] = [S("at"), x - 7.62, y - 10.16, 0]
        inst[9][3] = [S("at"), x - 17.78, y + 5.08, 0]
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
       [S("title_block"), [S("title"), "IC-7300 clock setter board, through-hole version (REMOTE / CI-V)"], [S("date"), "2026-12-26"],
        [S("rev"), "C"], [S("comment"), 1, "Generated by gen/gen_sch.py from gen/design.py"]],
       libs] + items + [[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]]]
open("%s/%s.kicad_sch" % (out, design.PROJECT), "w", encoding="utf-8").write(sx.dump(doc) + "\n")
print("parts", len(design.PARTS), "items", len(items))
