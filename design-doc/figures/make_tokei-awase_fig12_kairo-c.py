# 図12: 回路（USB Type-C 給電と充電池）。使い方: python3 make_tokei-awase_fig12_kairo-c.py 出力.png
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Rectangle, Polygon, Circle, FancyBboxPatch
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"] = fm.FontProperties(fname=FONT).get_name()

fig, ax = plt.subplots(figsize=(15.5, 14.2), dpi=130)
ax.set_aspect("equal"); ax.axis("off")
K = "#222222"; BLUE = "#0b4f9e"; BROWN = "#8a5a00"

def wire(*pts, c=K, lw=1.6):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=c, lw=lw, solid_capstyle="round", zorder=2)

def dot(x, y):
    ax.add_patch(Circle((x, y), 0.45, fc=K, ec=K, zorder=3))

def res_h(x, y, label, w=7, h=2.6):
    ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc="white", ec=K, lw=1.6, zorder=4))
    ax.text(x, y + h / 2 + 0.6, label, ha="center", va="bottom", fontsize=10.5)

def res_v(x, y, label, w=7, h=2.6, side="right"):
    ax.add_patch(Rectangle((x - h / 2, y - w / 2), h, w, fc="white", ec=K, lw=1.6, zorder=4))
    if side == "right":
        ax.text(x + h / 2 + 0.8, y, label, ha="left", va="center", fontsize=10.5)
    else:
        ax.text(x - h / 2 - 0.8, y, label, ha="right", va="center", fontsize=10.5)

def gnd(x, y):
    wire((x, y), (x, y - 1.5))
    for i, hw in enumerate((1.6, 1.0, 0.4)):
        wire((x - hw, y - 1.5 - i * 0.7), (x + hw, y - 1.5 - i * 0.7))

def cap_v(x, ytop, ybot, label, side="left"):
    # ytop の線から下へ。極板は中ほど。下端は GND の記号
    ym = (ytop + ybot) / 2
    wire((x, ytop), (x, ym + 0.55)); wire((x - 1.8, ym + 0.55), (x + 1.8, ym + 0.55))
    wire((x - 1.8, ym - 0.55), (x + 1.8, ym - 0.55)); wire((x, ym - 0.55), (x, ybot)); gnd(x, ybot)
    if side == "left":
        ax.text(x - 2.4, ym, label, ha="right", va="center", fontsize=10.5)
    else:
        ax.text(x + 2.4, ym, label, ha="left", va="center", fontsize=10.5)

def tag(x, y, s, ha="center", va="center"):
    ax.text(x, y, s, ha=ha, va=va, fontsize=10.5, color=BLUE, weight="bold")

def num(x, y, s):
    ax.add_patch(Circle((x, y), 1.7, fc="#fff0b8", ec=BROWN, lw=1.6, zorder=4))
    ax.text(x, y - 0.1, s, ha="center", va="center", fontsize=11, weight="bold", color=BROWN, zorder=5)

def pad(x, y, s, side="left"):
    ax.add_patch(Circle((x, y), 1.2, fc="#f3d27a", ec=BROWN, lw=1.6, zorder=4))
    ax.add_patch(Circle((x, y), 0.5, fc="white", ec=BROWN, lw=1.0, zorder=5))
    if side == "left":
        ax.text(x - 2.0, y, s, ha="right", va="center", fontsize=11, color=BROWN, weight="bold")
    elif side == "right":
        ax.text(x + 2.0, y, s, ha="left", va="center", fontsize=11, color=BROWN, weight="bold")
    elif side == "above":
        ax.text(x, y + 2.0, s, ha="center", va="bottom", fontsize=11, color=BROWN, weight="bold")
    else:
        ax.text(x, y - 2.2, s, ha="center", va="top", fontsize=11, color=BROWN, weight="bold")

def diode(x, y, name, color, to_right=True, label_dy=2.1):
    # to_right=True: 三角の先が右（アノードが左、カソードの棒が右）。False はその逆
    s = 1 if to_right else -1
    ax.add_patch(Polygon([(x - s * 1.5, y + 1.5), (x - s * 1.5, y - 1.5), (x + s * 1.3, y)], closed=True, fc=color, ec=K, lw=1.4, zorder=4))
    wire((x + s * 1.3, y + 1.5), (x + s * 1.3, y - 1.5))
    if label_dy > 0:
        ax.text(x, y + label_dy, name, ha="center", va="bottom", fontsize=10.5)
    else:
        ax.text(x, y + label_dy, name, ha="center", va="top", fontsize=10.5)

def block(x0, y0, x1, y1, title):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0.3,rounding_size=1.2",
                                fc="#f7f7f2", ec="#b0b0a0", lw=1.0, zorder=0))
    ax.text(x0 + 1.2, y1 - 1.0, title, ha="left", va="top", fontsize=10.5, color="#555544", weight="bold")

# ---- XIAO ----
X0, X1, YT, YB = 72, 114, 94, 24
ax.add_patch(Rectangle((X0, YB), X1 - X0, YT - YB, fc="#e8ecf8", ec="#2a3a8a", lw=2.2, zorder=1))
ax.text((X0 + X1) / 2, YT - 3.4, "U1  XIAO ESP32C3", ha="center", va="center", fontsize=13.5, weight="bold", color="#2a3a8a")
ax.text((X0 + X1) / 2, YT - 7.4, "USB Type-C から給電", ha="center", va="center", fontsize=10.5, color="#2a3a8a")
rows = [78 - i * 7 for i in range(7)]
left = ["D0（使わない）", "D1  電池の電圧", "D2  KEY の電圧", "D3  USB の 5 V", "D4  CI-V 送信", "D5  CI-V 受信", "D6（使わない）"]
right = ["5V", "GND", "3V3", "D10  黄緑の LED", "D9（使わない）", "D8（使わない）", "D7  赤の LED"]
for y, s in zip(rows, left):
    ax.text(X0 + 1.0, y, s, ha="left", va="center", fontsize=10.5)
    if "使わない" not in s:
        wire((X0 - 4, y), (X0, y))
for y, s in zip(rows, right):
    ax.text(X1 - 1.0, y, s, ha="right", va="center", fontsize=10.5)
    if "使わない" not in s:
        wire((X1, y), (X1 + 4, y))
ax.text((X0 + X1) / 2, YB + 6.0, "裏面の電池用パッド BAT+", ha="center", va="center", fontsize=10.5, color="#2a3a8a")
ax.text((X0 + X1) / 2, YB + 2.6, "（BAT− のパッドは GND と共通）", ha="center", va="center", fontsize=9.5, color="#2a3a8a")
y5V, yG, y3V3, yD10, yD7 = rows[0], rows[1], rows[2], rows[3], rows[6]
yD1, yD2, yD3, yD4, yD5 = rows[1], rows[2], rows[3], rows[4], rows[5]

# 左の番号つきの端子
num(X0 - 6, yD1, "①"); num(X0 - 6, yD2, "②"); num(X0 - 6, yD3, "③")

# ---- ① 電池の電圧 ----
block(2, 80, 37, 106, "① 電池の電圧の半分を D1 端子へ")
ya = 97
tag(5.5, ya, "BAT+")
wire((8.5, ya), (9.5, ya)); res_h(13, ya, "R5 220 kΩ"); wire((16.5, ya), (31.3, ya))
num(33, ya, "①")
# 節点（R5 と R6 と C1 と D1 端子）
xr6 = 24
dot(xr6, ya); wire((xr6, ya), (xr6, ya - 2)); res_v(xr6, ya - 5.5, "R6\n220 kΩ"); wire((xr6, ya - 9), (xr6, ya - 10)); gnd(xr6, ya - 10)
# C1 は R6 と並列（節点と GND の間）
xc = 12
dot(xc + 7.5, ya); wire((xc + 7.5, ya), (xc + 7.5, ya - 3.2), (xc, ya - 3.2), (xc, ya - 5.0))
wire((xc - 1.8, ya - 5.0), (xc + 1.8, ya - 5.0)); wire((xc - 1.8, ya - 6.1), (xc + 1.8, ya - 6.1))
wire((xc, ya - 6.1), (xc, ya - 10)); gnd(xc, ya - 10)
ax.text(xc - 2.4, ya - 5.6, "C1\n0.1 μF", ha="right", va="center", fontsize=10.5)

# ---- ③ USB の 5 V の検出 ----
block(40, 80, 70, 106, "③ USB の 5 V を D3 端子へ")
tag(46.5, ya, "USB の 5 V")
wire((52, ya), (52.5, ya)); res_h(56, ya, "R7 120 kΩ"); wire((59.5, ya), (65.3, ya))
dot(62, ya); wire((62, ya), (62, ya - 2)); res_v(62, ya - 5.5, "R8\n220 kΩ", side="left"); wire((62, ya - 9), (62, ya - 10)); gnd(62, ya - 10)
num(67, ya, "③")

# ---- ② KEY の電圧 ----
block(2, 58, 56, 76, "② KEY 端子の電圧を D2 端子へ（つながなくても動く）")
yk = 67
pad(9, yk, "KEY（J3）", side="below")
wire((10.2, yk), (24.5, yk)); res_h(28, yk, "R9 1 MΩ"); wire((31.5, yk), (36.3, yk))
num(38, yk, "②")
pad(48, yk, "GND（J4）", side="below")

# ---- CI-V のレベル変換（D4、D5） ----
block(2, 22, 66, 55.5, "CI-V のレベル変換（REMOTE 端子は 1 本の線で送受信）")
xn = 60
wire((X0 - 4, yD5), (xn, yD5)); dot(xn, yD5)
wire((X0 - 4, yD4), (65.3, yD4))
# D1（ダイオード）: アノードが左（節点側）、カソードが右（D4 端子側）
diode(64, yD4, "D1", "#666666", to_right=True)
wire((62.5, yD4), (xn, yD4), (xn, yD5))
xr1 = 50
wire((xn, yD5), (xr1, yD5)); dot(xr1, yD5)
wire((xr1, yD5), (xr1, yD5 - 2)); res_v(xr1, yD5 - 5.5, "R1\n10 kΩ"); wire((xr1, yD5 - 9), (xr1, yD5 - 10.5)); tag(xr1, yD5 - 12, "3V3")
xq = 38
wire((xr1, yD5), (xq + 3.2, yD5))
ax.add_patch(Rectangle((xq - 3.2, yD5 - 3.2), 6.4, 6.4, fc="white", ec=K, lw=1.6, zorder=4))
ax.text(xq, yD5, "Q1", ha="center", va="center", fontsize=11, weight="bold", zorder=5)
ax.text(xq + 4.2, yD5 + 1.2, "S", fontsize=9.5, ha="center", va="bottom")
ax.text(xq - 4.2, yD5 + 1.2, "D", fontsize=9.5, ha="center", va="bottom")
ax.text(xq + 1.0, yD5 - 4.0, "G", fontsize=9.5, ha="left", va="top")
wire((xq, yD5 - 3.2), (xq, yD5 - 10.5)); tag(xq, yD5 - 12, "3V3")
wire((xq - 3.2, yD5), (27.5, yD5)); res_h(24, yD5, "R2 22 Ω"); wire((20.5, yD5), (10.2, yD5))
pad(9, yD5, "CI-V（J1）", side="below")
pad(9, 28.5, "GND（J2）", side="right")

# ---- LED ----
for y, rn, ln, col, note in ((yD10, "R3 1 kΩ", "LED1 黄緑", "#9bd43a", "USB 給電中に満充電に近いと点灯\n時刻合わせの結果も示す"),
                             (yD7, "R4 1 kΩ", "LED2 赤", "#e04040", "要充電で点灯")):
    wire((X1 + 4, y), (122.5, y)); res_h(126, y, rn); wire((129.5, y), (136.5, y))
    diode(138, y, ln, col); wire((139.3, y), (145, y), (145, y - 1)); gnd(145, y - 1)
    ax.text(148.5, y, note, ha="left", va="center", fontsize=10)

# ---- 5V、GND、3V3 ----
tag(X1 + 5, y5V, "USB の 5 V", ha="left")
wire((X1 + 4, yG), (121, yG), (121, yG - 1)); gnd(121, yG - 1)
tag(X1 + 5, y3V3, "3V3", ha="left")

# ---- 電池と、逆流を止めるダイオード D2 ----
bx = (X0 + X1) / 2
yb = 10
wire((bx, YB), (bx, yb + 1.2))
pad(bx, yb, "XB+（J7）", side="left")
xd2 = 107
wire((bx + 1.2, yb), (xd2 - 1.3, yb))
# D2（ダイオード）: アノードが右（BAT+ 側）、カソードが左（XB+ 側）
diode(xd2, yb, "D2", "#666666", to_right=False)
xj5 = 128
wire((xd2 + 1.5, yb), (xj5 - 1.2, yb))
tag(100, yb + 1.9, "XB+")
tag(117.5, yb + 1.9, "BAT+")
pad(xj5, yb, "BAT+（J5）", side="above")
pad(xj5, yb - 8, "BAT−（J6）", side="below")
wire((xj5 - 1.2, yb - 8), (119, yb - 8), (119, yb - 9)); gnd(119, yb - 9)
ax.add_patch(Rectangle((147, yb - 13), 27, 18, fc="#fff3d6", ec=BROWN, lw=1.8))
ax.text(160.5, yb - 4, "リチウムポリマー電池\n3.7 V 250 mAh、\n保護回路つき", ha="center", va="center", fontsize=10.5, linespacing=1.3)
wire((xj5 + 1.2, yb), (147, yb), c="#c03030", lw=2.0); wire((xj5 + 1.2, yb - 8), (147, yb - 8), c=K, lw=2.0)
ax.text(138, yb + 0.8, "赤（＋）", fontsize=9.5, ha="center", va="bottom", color="#c03030")
ax.text(138, yb - 7.2, "黒（−）", fontsize=9.5, ha="center", va="bottom")
ax.text(xd2, yb - 2.6, "逆流を止める", fontsize=9.5, ha="center", va="top")

# ---- 充電回路 ----
block(2, -34, 96, 4, "充電回路（USB の 5 V から、電池を約 100 mA で充電する）")
yv = -11
tag(11.5, yv, "USB の 5 V")
ux0, ux1, uy0, uy1 = 40, 64, yv - 10, yv + 6
wire((17.5, yv), (ux0, yv))
dot(28, yv); cap_v(28, yv, yv - 11, "C2\n4.7 μF", side="left")
ax.add_patch(Rectangle((ux0, uy0), ux1 - ux0, uy1 - uy0, fc="white", ec=K, lw=1.8, zorder=4))
ax.text((ux0 + ux1) / 2, yv - 3.6, "U2\nMCP73831", ha="center", va="center", fontsize=11, weight="bold", zorder=5, linespacing=1.25)
ax.text(ux0 + 1.0, yv, "VDD", ha="left", va="center", fontsize=9.5, zorder=5)
ax.text(ux1 - 1.0, yv, "VBAT", ha="right", va="center", fontsize=9.5, zorder=5)
xprog, xvss, xstat = 46, 58, 52
ax.text(xprog, uy0 + 0.8, "PROG", ha="center", va="bottom", fontsize=9.5, zorder=5)
ax.text(xvss, uy0 + 0.8, "VSS", ha="center", va="bottom", fontsize=9.5, zorder=5)
# STAT はつながない
wire((xstat, uy1), (xstat, uy1 + 2.2))
ax.text(xstat + 1.2, uy1 + 1.9, "STAT（つながない）", ha="left", va="center", fontsize=9.5)
ax.text(xstat, uy1 - 0.8, "STAT", ha="center", va="top", fontsize=9.5, zorder=5)
# PROG → R10 → GND
wire((xprog, uy0), (xprog, uy0 - 1.5)); res_v(xprog, uy0 - 5, "R10\n10 kΩ"); wire((xprog, uy0 - 8.5), (xprog, uy0 - 9.5)); gnd(xprog, uy0 - 9.5)
# VSS → GND
wire((xvss, uy0), (xvss, uy0 - 1.5)); gnd(xvss, uy0 - 1.5)
# VBAT → BAT+、C3
wire((ux1, yv), (84, yv)); dot(74, yv); cap_v(74, yv, yv - 11, "C3\n4.7 μF", side="right")
tag(88.5, yv, "BAT+")

# ---- 右下の説明 ----
ax.text(101, -12, "電池の充電は U2 が受け持つ（R10 が 10 kΩ で約 100 mA）。", ha="left", va="center", fontsize=10.5)
ax.text(101, -16.5, "D2 は、XIAO 内蔵の充電回路（380 mA）が電池を充電しないように、", ha="left", va="center", fontsize=10.5)
ax.text(101, -20.5, "XIAO の BAT+ パッドから電池へ電流が戻るのを止める。", ha="left", va="center", fontsize=10.5)
ax.text(101, -25, "D1 と D2 はショットキーダイオード 1N5819、Q1 は N チャネル MOSFET。", ha="left", va="center", fontsize=10.5)
ax.text(101, -29.5, "部品の D1、D2 と、XIAO の箱の中の D1、D2（端子の名前）は別のもの。", ha="left", va="center", fontsize=10.5)

ax.text(2, 17.5, "J1 と J2 は REMOTE 端子へ（3.5 mm プラグの先端が CI-V、根元が GND）。", ha="left", va="center", fontsize=10.5, color=BROWN)
ax.text(2, 13.5, "J3 と J4 は KEY 端子へ（先端が KEY、根元が GND）。", ha="left", va="center", fontsize=10.5, color=BROWN)
ax.text(2, 9.5, "GND の穴（J2、J4、J6）は基板の GND につながる。", ha="left", va="center", fontsize=10.5, color=BROWN)

ax.text(0, 122, "図12 回路（USB Type-C 給電と充電池）", fontsize=15, weight="bold", va="top")
ax.text(0, 117.2, "USB Type-C の 5 V で動き、充電 IC の U2 が電池を約 100 mA で充電します。USB を外すと、電池から D2 を通って XIAO の裏面の電池用パッドへ給電します。", fontsize=10.5, va="top")
ax.text(0, 113.2, "青い字（BAT+、XB+、3V3、USB の 5 V）と丸数字は、同じものどうしがつながります。", fontsize=10.5, va="top")
ax.set_xlim(-1, 178); ax.set_ylim(-37, 124)
fig.savefig(sys.argv[1], bbox_inches="tight", facecolor="white")
