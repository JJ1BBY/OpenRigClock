# 図5: 実体配線図（部品面から見た配置と配線の例）。使い方: python3 make_tokei-awase_fig5_jittai-c.py 出力.png
# 穴の位置までは決めない概念図。接続は図12 の回路と同じ。
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle

FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"] = fm.FontProperties(fname=FONT).get_name()
plt.rcParams["axes.unicode_minus"] = False

INK = "#1f2933"; SUB = "#52606d"; LINE = "#334e68"
BOARD = "#f1f8e9"
C_MCU = "#e8f5e9"; C_PLUG = "#fff8e1"; C_BAT = "#fff3d6"
# 線の色（種類ごと）
W_5 = "#ad1457"     # USB の 5 V
W_BAT = "#e53935"   # 電池のプラス（BAT+）
W_XB = "#6d4c41"    # XB+
W_33 = "#ef6c00"    # 3.3 V
W_G = "#111111"     # GND
W_MID = "#78909c"   # 分圧の中点
W_TX = "#2e7d32"    # 送信 D4
W_RX = "#1565c0"    # 受信 D5
W_RM = "#6a1b9a"    # REMOTE 側
W_KEY = "#00acc1"   # KEY
W_LED = "#a08000"   # LED
W_PROG = "#f06292"  # U2 の PROG（R10 へ）
UNDER = (0, (1.2, 1.5))   # XIAO の下（基板の裏側）を通す線
OPT = (0, (4, 2.2))       # 任意（KEY 端子）

fig, ax = plt.subplots(figsize=(15.6, 10.1), dpi=115)
fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.99)
ax.set_aspect("equal"); ax.axis("off")
ax.set_xlim(0, 19.85); ax.set_ylim(-0.55, 12.0)

def cw(pts, c, ls="-", lw=3.0, z=3):
    xs, ys = zip(*pts)
    cap = "round" if ls == "-" else "butt"
    ax.plot(xs, ys, color=c, lw=lw, ls=ls, solid_capstyle="round", solid_joinstyle="round",
            dash_capstyle=cap, zorder=z)

def pad(x, y, c="#ffd54f"):
    ax.add_patch(Circle((x, y), 0.11, fc=c, ec=INK, lw=1.0, zorder=6))

def jdot(x, y):
    # 接続点（黒丸）
    ax.add_patch(Circle((x, y), 0.085, fc="#000000", ec="#000000", zorder=7))

def res_h(x1, x2, y, label, ly=-0.2, fs=9):
    ax.add_patch(FancyBboxPatch((x1, y - 0.12), x2 - x1, 0.24, boxstyle="round,pad=0.0,rounding_size=0.07",
                                fc="#f5e6c8", ec=INK, lw=1.2, zorder=5))
    ax.text((x1 + x2) / 2, y + ly, label, ha="center", va="bottom" if ly > 0 else "top", fontsize=fs, color=INK)

def res_v(x, y1, y2, label, side="right", fs=9):
    ax.add_patch(FancyBboxPatch((x - 0.12, y1), 0.24, y2 - y1, boxstyle="round,pad=0.0,rounding_size=0.07",
                                fc="#f5e6c8", ec=INK, lw=1.2, zorder=5))
    if side == "right":
        ax.text(x + 0.2, (y1 + y2) / 2, label, ha="left", va="center", fontsize=fs, color=INK, linespacing=1.2)
    else:
        ax.text(x - 0.2, (y1 + y2) / 2, label, ha="right", va="center", fontsize=fs, color=INK, linespacing=1.2)

def cap_v(x, yc, label, side="left", fs=9):
    ax.add_patch(FancyBboxPatch((x - 0.13, yc - 0.12), 0.26, 0.24, boxstyle="round,pad=0.0,rounding_size=0.06",
                                fc="#bbdefb", ec=INK, lw=1.1, zorder=5))
    if side == "right":
        ax.text(x + 0.2, yc, label, ha="left", va="center", fontsize=fs, color=INK, linespacing=1.2)
    else:
        ax.text(x - 0.2, yc, label, ha="right", va="center", fontsize=fs, color=INK, linespacing=1.2)

def diode_h(x1, x2, y, cathode="right"):
    ax.add_patch(FancyBboxPatch((x1, y - 0.12), x2 - x1, 0.24, boxstyle="round,pad=0.0,rounding_size=0.06",
                                fc="#ffccbc", ec=INK, lw=1.2, zorder=5))
    sx = x2 - 0.13 if cathode == "right" else x1 + 0.06
    ax.add_patch(Rectangle((sx, y - 0.12), 0.07, 0.24, fc=INK, ec=INK, zorder=6))

def diode_v(x, y1, y2, cathode="bottom"):
    ax.add_patch(FancyBboxPatch((x - 0.12, y1), 0.24, y2 - y1, boxstyle="round,pad=0.0,rounding_size=0.06",
                                fc="#ffccbc", ec=INK, lw=1.2, zorder=5))
    sy = y1 + 0.06 if cathode == "bottom" else y2 - 0.13
    ax.add_patch(Rectangle((x - 0.12, sy), 0.24, 0.07, fc=INK, ec=INK, zorder=6))

def txt(x, y, s, ha="center", va="center", fs=9, c=INK, **kw):
    ax.text(x, y, s, ha=ha, va=va, fontsize=fs, color=c, **kw)

# ---------- 基板（72 × 47.5 mm の縦横比） ----------
BX0, BX1, BY1 = 2.9, 16.7, 11.2
BY0 = BY1 - (BX1 - BX0) * 47.5 / 72.0
ax.add_patch(FancyBboxPatch((BX0, BY0), BX1 - BX0, BY1 - BY0, boxstyle="round,pad=0.0,rounding_size=0.12",
                            fc=BOARD, ec="#7cb342", lw=1.6, zorder=0))
txt(3.6, 2.85, "ユニバーサル基板（72 × 47.5 mm、2.54 mm ピッチ）", ha="left", fs=9.5, c="#558b2f")

# GND の線の位置（基板の外周に沿わせる）
G_TOP, G_BOT, G_L, G_R = 10.85, 2.45, 3.3, 16.4

# ---------- U1 XIAO ESP32C3 ----------
MX1, MX2, MY1, MY2 = 7.5, 10.3, 4.45, 8.35
PL, PR = 7.7, 10.1
ax.add_patch(FancyBboxPatch((MX1, MY1), MX2 - MX1, MY2 - MY1, boxstyle="round,pad=0.0,rounding_size=0.1",
                            fc=C_MCU, ec=LINE, lw=1.6, zorder=1))
ax.add_patch(Rectangle((8.5, 8.2), 0.8, 0.45, fc="#cfd8dc", ec=INK, lw=1.2, zorder=2))
txt(9.3, 8.98, "USB Type-C\n（給電と書き込み）", fs=8.5, c=SUB, linespacing=1.2)
rows = [7.8, 7.3, 6.8, 6.3, 5.8, 5.3, 4.8]
left = ["D0", "D1", "D2", "D3", "D4", "D5", "D6"]; right = ["5V", "GND", "3V3", "D10", "D9", "D8", "D7"]
unused = {"D0", "D6", "D8", "D9"}
Y = {}
for y, n in zip(rows, left):
    Y[n] = y
    pad(PL, y, "#cfd8dc" if n in unused else "#ffd54f")
    txt(PL + 0.2, y, n, ha="left", fs=9, c="#a5adb5" if n in unused else INK)
for y, n in zip(rows, right):
    Y[n] = y
    pad(PR, y, "#cfd8dc" if n in unused else "#ffd54f")
    txt(PR - 0.2, y, n, ha="right", fs=9, c="#a5adb5" if n in unused else INK)
txt(8.6, 5.15, "U1\nXIAO\nESP32C3", fs=8.5, c=LINE, linespacing=1.2)

# ---------- GND（黒）: 外周の線と XIAO の GND 端子 ----------
cw([(G_L, 7.2), (G_L, G_TOP), (G_R, G_TOP), (G_R, G_BOT), (G_L, G_BOT), (G_L, 4.45)], W_G)
cw([(PR, Y["GND"]), (G_R, Y["GND"])], W_G); jdot(G_R, Y["GND"])
txt(13.2, 11.02, "GND", fs=8.5, c=W_G)

# ---------- USB の 5 V（赤紫）: 5V 端子 → U2 の VDD、R7、C2 ----------
Y5 = 9.5
cw([(PR, Y["5V"]), (10.7, Y["5V"]), (10.7, Y5), (13.8, Y5)], W_5)
txt(11.1, Y5 + 0.14, "5 V", fs=8.5, c=W_5)

# ---------- USB の 5 V の検出: R7、R8、中点は XIAO の下を通って D3 端子へ ----------
XN, YN = 11.5, 8.55
# XIAO の下（D3 端子 → 右の辺）
cw([(PL, Y["D3"]), (PL, 6.05), (9.1, 6.05), (9.1, 7.55), (MX2, 7.55)], W_MID, ls=UNDER, lw=2.4)
cw([(MX2, 7.55), (11.0, 7.55), (11.0, YN), (XN, YN)], W_MID)
cw([(XN, 8.2), (XN, 8.75)], W_MID)
cw([(XN, 9.3), (XN, Y5)], W_5); cw([(XN, 7.65), (XN, Y["GND"])], W_G)
res_v(XN, 8.75, 9.3, "R7\n120 kΩ")
res_v(XN, 7.65, 8.2, "R8\n220 kΩ")
jdot(XN, YN); jdot(XN, Y5); jdot(XN, Y["GND"])

# ---------- C2（VDD と GND の間） ----------
XC2 = 12.95
cw([(XC2, Y5), (XC2, 8.4)], W_5); cw([(XC2, 8.4), (XC2, Y["GND"])], W_G)
cap_v(XC2, 8.4, "C2\n4.7 μF", side="left")
jdot(XC2, Y5); jdot(XC2, Y["GND"])

# ---------- U2 充電 IC（変換基板）。上から見た足の並び ----------
UX1, UX2, UY1, UY2 = 13.6, 15.2, 8.25, 9.75
UL, UR = 13.8, 15.0
ax.add_patch(Rectangle((UX1, UY1), UX2 - UX1, UY2 - UY1, fc="#e0e0e0", ec=INK, lw=1.2, zorder=1))
ax.add_patch(Rectangle((14.12, 8.85), 0.2, 0.3, fc="#424242", ec=INK, zorder=2))
for (x, y, n, ha, dx) in [(UL, 9.5, "VDD", "left", 0.15), (UL, 8.5, "PROG", "left", 0.15),
                          (UR, 9.5, "VBAT", "right", -0.15), (UR, 9.0, "VSS", "right", -0.15)]:
    pad(x, y); txt(x + dx, y, n, ha=ha, fs=8, c=INK)
pad(UL, 9.0, "#cfd8dc"); pad(UR, 8.5, "#cfd8dc")
txt(15.3, 9.98, "U2 MCP73831（変換基板に載せる）", ha="right", fs=9)
# PROG → R10 → GND
XR10 = 13.35
cw([(UL, 8.5), (XR10, 8.5), (XR10, 8.15)], W_PROG); cw([(XR10, 7.6), (XR10, Y["GND"])], W_G)
res_v(XR10, 7.6, 8.15, "R10\n10 kΩ")
jdot(XR10, Y["GND"])
# VSS → GND
cw([(UR, 9.0), (G_R, 9.0)], W_G); jdot(G_R, 9.0)

# ---------- 電池のプラス（赤）: U2 の VBAT、C3、R5、D2、電池 ----------
XB, YB = 15.5, 10.5
XC3 = 15.95
cw([(UR, 9.5), (XC3, 9.5)], W_BAT)
cw([(XB, 9.5), (XB, YB), (7.0, YB), (7.0, 9.3)], W_BAT)
jdot(XB, 9.5)
txt(11.6, YB + 0.15, "BAT+", fs=8.5, c=W_BAT)
# C3（BAT+ と GND の間）
cw([(XC3, 9.5), (XC3, 9.25)], W_BAT); cw([(XC3, 9.25), (XC3, 9.0)], W_G)
cap_v(XC3, 9.25, "", side="left")
txt(XC3, 9.63, "C3\n4.7 μF", ha="center", va="bottom", fs=9, linespacing=1.2)
jdot(XC3, 9.5); jdot(XC3, 9.0)
# 電池（基板の外）。プラスの線は GND の線をまたぐ（黒丸なし = つながない）
ax.plot([G_R - 0.14, G_R + 0.14], [9.5, 9.5], color=BOARD, lw=8.0, zorder=3.4, solid_capstyle="butt")
cw([(XC3, 9.5), (17.55, 9.5)], W_BAT, z=3.6)
cw([(G_R, 8.2), (17.55, 8.2)], W_G); jdot(G_R, 8.2)
ax.add_patch(FancyBboxPatch((17.55, 7.7), 2.15, 2.3, boxstyle="round,pad=0.0,rounding_size=0.1", fc=C_BAT, ec="#8a5a00", lw=1.6, zorder=1))
txt(18.62, 8.85, "リチウム\nポリマー電池\n3.7 V 250 mAh\n保護回路つき", fs=9, linespacing=1.3)
txt(17.12, 9.66, "赤（+）", fs=8.5, c=W_BAT, va="bottom")
txt(17.12, 8.36, "黒（−）", fs=8.5, c=W_G, va="bottom")

# ---------- 電池の電圧: R5、R6、C1、中点は D1 端子へ ----------
YM1 = Y["D1"]
cw([(PL, YM1), (5.0, YM1)], W_MID)
cw([(7.0, YM1), (7.0, 8.7)], W_MID); cw([(6.0, YM1), (6.0, 8.7)], W_MID); cw([(5.0, YM1), (5.0, 9.0)], W_MID)
cw([(6.0, 9.3), (6.0, G_TOP)], W_G); cw([(5.0, 9.0), (5.0, G_TOP)], W_G)
res_v(7.0, 8.7, 9.3, "R5\n220 kΩ", side="left")
res_v(6.0, 8.7, 9.3, "R6\n220 kΩ", side="left")
cap_v(5.0, 9.0, "C1\n0.1 μF", side="left")
jdot(7.0, YM1); jdot(6.0, YM1); jdot(6.0, G_TOP); jdot(5.0, G_TOP)

# ---------- D2（逆流を止めるダイオード）と XB+ ----------
XD2 = 8.3
cw([(XD2, YB), (XD2, 9.9)], W_BAT); jdot(XD2, YB)
diode_v(XD2, 9.45, 9.9, cathode="bottom")
cw([(XD2, 9.45), (XD2, MY2)], W_XB)
cw([(XD2, MY2), (XD2, 6.66)], W_XB, ls=UNDER, lw=2.4)
ax.add_patch(Circle((XD2, 6.55), 0.11, fc="white", ec=W_XB, lw=1.6, ls=(0, (1.5, 1.0)), zorder=6))
txt(8.47, 6.55, "裏面の\nBAT+\nパッド", ha="left", fs=8, c=W_XB, linespacing=1.15)
txt(8.14, 9.68, "D2\n1N5819", ha="right", fs=9, linespacing=1.2)
txt(8.16, 8.95, "XB+", ha="right", fs=8.5, c=W_XB)

# ---------- 3.3 V（橙）: 3V3 端子から XIAO の下を通って R1 と Q1 の G へ ----------
Y33 = 4.0
cw([(PR, Y["3V3"]), (PR, 6.55), (9.45, 6.55), (9.45, MY1)], W_33, ls=UNDER, lw=2.4)
cw([(9.45, MY1), (9.45, Y33), (6.15, Y33), (6.15, 4.8), (5.8, 4.8)], W_33)
txt(8.3, Y33 - 0.17, "3.3 V", fs=8.5, c=W_33)

# ---------- CI-V のレベル変換: D1、R1、Q1、R2 ----------
XNODE = 6.55
# 送信 D4（緑）→ D1 のカソード
cw([(PL, Y["D4"]), (7.3, Y["D4"])], W_TX)
diode_h(6.85, 7.3, Y["D4"], cathode="right")
txt(6.95, Y["D4"] + 0.2, "D1 1N5819", fs=9, va="bottom")
# 節点（青）: D1 のアノード、R1、Q1 の S、D5
cw([(6.85, Y["D4"]), (XNODE, Y["D4"]), (XNODE, Y["D5"])], W_RX)
cw([(PL, Y["D5"]), (5.8, Y["D5"])], W_RX)
cw([(XNODE, Y["D5"]), (XNODE, 4.95)], W_RX); cw([(XNODE, 4.4), (XNODE, Y33)], W_33)
res_v(XNODE, 4.4, 4.95, "R1\n10 kΩ")
jdot(XNODE, Y["D5"]); jdot(XNODE, Y33)
# Q1
ax.add_patch(Rectangle((4.6, 4.5), 1.4, 1.1, fc="#e0e0e0", ec=INK, lw=1.2, zorder=1))
pad(5.8, Y["D5"]); txt(5.62, Y["D5"], "S", fs=8.5, ha="right")
pad(5.8, 4.8); txt(5.62, 4.8, "G", fs=8.5, ha="right")
pad(4.8, 5.05); txt(4.98, 5.05, "D", fs=8.5, ha="left")
txt(5.3, 5.72, "Q1 MOSFET INK021ABS1\n（足の並びは資料で確かめる）", fs=9, va="bottom", linespacing=1.2)
# REMOTE 側（紫）: Q1 の D → R2 → プラグの先端
cw([(4.8, 5.05), (2.0, 5.05)], W_RM)
res_h(3.75, 4.35, 5.05, "R2 22 Ω")

# ---------- REMOTE 端子へ行くプラグ（基板の外） ----------
ax.add_patch(FancyBboxPatch((0.15, 4.1), 1.85, 1.3, boxstyle="round,pad=0.0,rounding_size=0.1", fc=C_PLUG, ec=LINE, lw=1.6, zorder=4))
txt(1.07, 5.05, "先端 = CI-V", fs=9, zorder=5); txt(1.07, 4.45, "根元 = GND", fs=9, zorder=5)
txt(1.07, 5.5, "REMOTE 端子へ行く\n3.5 mm プラグ", fs=9.5, va="bottom", linespacing=1.2)
cw([(2.0, 4.45), (G_L, 4.45)], W_G); jdot(G_L, 4.45)

# ---------- KEY 端子へ行くプラグ（任意。破線） ----------
ax.add_patch(FancyBboxPatch((0.15, 6.45), 1.85, 1.1, boxstyle="round,pad=0.0,rounding_size=0.1", fc=C_PLUG, ec=LINE, lw=1.6, ls=(0, (4, 2)), zorder=4))
txt(1.07, 7.2, "根元 = GND", fs=9, zorder=5); txt(1.07, 6.8, "先端 = KEY", fs=9, zorder=5)
txt(1.07, 7.65, "KEY 端子へ行く\n3.5 mm プラグ（任意）", fs=9.5, va="bottom", linespacing=1.2)
cw([(2.0, 7.2), (G_L, 7.2)], W_G, ls=OPT); jdot(G_L, 7.2)
cw([(2.0, Y["D2"]), (3.9, Y["D2"])], W_KEY, ls=OPT)
cw([(4.5, Y["D2"]), (PL, Y["D2"])], W_KEY, ls=OPT)
res_h(3.9, 4.5, Y["D2"], "R9 1 MΩ（任意）", ly=0.2)

# ---------- LED（黄土）: D10 → R3 → LED1、D7 → R4 → LED2 ----------
for pin, rn, ln, col in (("D10", "R3 1 kΩ", "LED1 黄緑", "#9bd43a"), ("D7", "R4 1 kΩ", "LED2 赤", "#ef5350")):
    y = Y[pin]
    cw([(PR, y), (12.6, y)], W_LED)
    res_h(11.2, 11.8, y, rn)
    ax.add_patch(Circle((12.8, y), 0.2, fc=col, ec=INK, lw=1.2, zorder=5))
    txt(12.8, y - 0.3, ln, fs=9, va="top")
    txt(12.5, y + 0.25, "A", fs=8, c=SUB); txt(13.1, y + 0.25, "K", fs=8, c=SUB)
    cw([(13.0, y), (G_R, y)], W_G); jdot(G_R, y)

# ---------- 題名 ----------
txt(0.1, 11.72, "図5 実体配線図（部品面から見た配置と配線の例）", ha="left", fs=14, fontweight="bold")

# ---------- 凡例 ----------
legend = [(W_5, "USB の 5 V"), (W_BAT, "電池のプラス（BAT+）"), (W_XB, "XB+（D2 から XIAO の裏面へ）"), (W_33, "3.3 V"), (W_G, "GND"),
          (W_MID, "分圧の中点（D1 端子、D3 端子へ）"), (W_TX, "送信 D4"), (W_RX, "受信 D5"), (W_RM, "REMOTE 側"), (W_KEY, "KEY"), (W_LED, "LED"), (W_PROG, "U2 の PROG")]
xs1 = [0.3, 2.6, 6.0, 10.6, 12.4, 14.0]
xs2 = [0.3, 2.6, 4.9, 7.5, 9.0, 10.5]
for (c, t), lx in zip(legend[:6], xs1):
    ax.plot([lx, lx + 0.5], [1.75, 1.75], color=c, lw=3.0, solid_capstyle="round")
    txt(lx + 0.62, 1.75, t, ha="left", fs=9.5)
for (c, t), lx in zip(legend[6:], xs2):
    ax.plot([lx, lx + 0.5], [1.35, 1.35], color=c, lw=3.0, solid_capstyle="round")
    txt(lx + 0.62, 1.35, t, ha="left", fs=9.5)
ax.plot([13.0, 13.6], [1.35, 1.35], color=SUB, lw=2.4, ls=UNDER)
txt(13.72, 1.35, "XIAO の下（基板の裏側）を通す", ha="left", fs=9.5)
ax.plot([17.0, 17.6], [1.35, 1.35], color=SUB, lw=3.0, ls=OPT)
txt(17.72, 1.35, "任意（KEY 端子）", ha="left", fs=9.5)
ax.add_patch(Circle((18.2, 1.75), 0.085, fc="#000000", ec="#000000"))
txt(18.37, 1.75, "接続点", ha="left", fs=9.5)

# ---------- 注記 ----------
notes = [
    "穴の位置までは決めていない配置例。部品の向き（ダイオードと LED の向き、Q1 と U2 の足の並び）は各部品の資料で確かめる。",
    "電源は XIAO の USB Type-C と電池。ACC 端子は使わない。D1 と D2 の黒い帯はカソード側。U2 の灰色の足 2 つ（STAT と空き）はつながない。",
    "線が交わるのは、電池の赤い線が GND の線をまたぐ 1 か所だけ（黒丸がないので、つながない）。D3 端子へ行く中点の線、3.3 V、XB+ は XIAO の下を通す。",
    "XIAO の箱の中の D0 から D10 は端子の名前で、部品の D1、D2（ダイオード）とは別のもの。付属の外付けアンテナは図では省略。",
]
for i, s in enumerate(notes):
    txt(0.3, 0.9 - i * 0.36, s, ha="left", fs=9.5, c=SUB)

fig.savefig(sys.argv[1], bbox_inches="tight", facecolor="white")
