# 図13: つなぎ方と LED の見方。使い方: python3 make_tokei-awase_fig13_tsunagikata-c.py 出力.png
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Circle, FancyBboxPatch
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"] = fm.FontProperties(fname=FONT).get_name()

fig, ax = plt.subplots(figsize=(14.5, 8.6), dpi=130)
ax.set_aspect("equal"); ax.axis("off")
K = "#222222"

def box(x, y, w, h, text, fc, ec, fs=11.5, weight="normal"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=1.5", fc=fc, ec=ec, lw=2.0))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, weight=weight, linespacing=1.4)

def line(pts, c=K, lw=2.4, ls="-"):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=c, lw=lw, ls=ls, solid_capstyle="round")

def note(x, y, s, ha="center", fs=10, c="#333333"):
    ax.text(x, y, s, ha=ha, va="center", fontsize=fs, color=c, linespacing=1.3)

# 装置
box(52, 30, 40, 34, "", "#e7f3ea", "#2e7d4f")
ax.text(72, 60.5, "時刻合わせ装置", ha="center", va="center", fontsize=13, weight="bold", color="#1b4d30")
box(58, 40, 28, 16, "XIAO ESP32C3\n（USB Type-C の口）", "#e8ecf8", "#2a3a8a", 11)
ax.add_patch(Circle((62, 35), 1.6, fc="#9bd43a", ec=K, lw=1.2)); note(65, 35, "LED1 黄緑", ha="left")
ax.add_patch(Circle((78, 35), 1.6, fc="#e04040", ec=K, lw=1.2)); note(81, 35, "LED2 赤", ha="left")

# USB
box(2, 44, 30, 14, "USB の充電器\nまたはモバイルバッテリー", "#f2f2f2", "#555555", 11)
line([(32, 51), (58, 51)], c="#555555", lw=3.2)
note(42, 53.6, "USB Type-C ケーブル")
note(42, 47.6, "充電は約 100 mA。\n外しても電池で動く", fs=9.5)

# 電池
box(2, 20, 30, 14, "リチウムポリマー電池\n3.7 V 250 mAh、保護回路つき\n（つながなくても USB で動く）", "#fff3d6", "#8a5a00", 10.5)
line([(32, 29.5), (44, 29.5), (44, 37), (52, 37)], c="#c03030")
line([(32, 24.5), (47, 24.5), (47, 33), (52, 33)], c=K)
note(43, 39.2, "BAT+（赤）", fs=9.5, c="#c03030"); note(43, 22.2, "BAT−（黒）", fs=9.5)

# 無線機
box(112, 22, 34, 42, "", "#eef2f7", "#34506e")
ax.text(129, 60.5, "IC-7300 / IC-9700", ha="center", va="center", fontsize=13, weight="bold", color="#34506e")
box(116, 44, 26, 10, "REMOTE 端子\n（CI-V）", "white", "#34506e", 11)
box(116, 27, 26, 10, "KEY 端子\n（電源の合図）", "white", "#34506e", 11)
line([(92, 51), (116, 51)], c="#1565c0"); line([(92, 47), (116, 47)], c=K)
note(102, 53.4, "CI-V（プラグの先端）", fs=9.5, c="#1565c0"); note(102, 44.8, "GND（プラグの根元）", fs=9.5)
line([(92, 34), (116, 34)], c="#ef6c00", ls="--"); line([(92, 30), (116, 30)], c=K, ls="--")
note(102, 36.4, "KEY（プラグの先端）", fs=9.5, c="#ef6c00"); note(102, 27.8, "GND（プラグの根元）", fs=9.5)
note(100, 18.6, "破線は任意。つなぐと、無線機の電源が入るまで眠って待てる", fs=9.5)

# LED の見方
ax.add_patch(FancyBboxPatch((2, -6), 144, 20, boxstyle="round,pad=0.2,rounding_size=1.5", fc="#fafafa", ec="#999999", lw=1.2))
ax.text(5, 11.2, "LED の見方", fontsize=12, weight="bold", va="center")
rows = [("#9bd43a", "黄緑が点灯", "USB で給電中で、電池が満充電に近い（設計値 4.1 V 以上）。時刻合わせを終えた直後も点灯する"),
        ("#e04040", "赤が点灯", "要充電（設計値 3.6 V 以下）。電池だけで動いているときは、眠る前に短く光る"),
        ("#ffffff", "どちらも消灯", "USB で充電中、または電池で眠っている")]
for i, (c, a, b) in enumerate(rows):
    y = 6.4 - i * 4.4
    ax.add_patch(Circle((7, y), 1.3, fc=c, ec=K, lw=1.2))
    ax.text(10, y, a, fontsize=10.5, va="center", weight="bold")
    ax.text(29, y, b, fontsize=10.5, va="center")

ax.text(2, 73, "図13 つなぎ方と LED の見方", fontsize=15, weight="bold", va="center")
ax.text(2, 68.6, "電源は USB Type-C と電池。無線機には REMOTE 端子（必須）と KEY 端子（任意）の 2 本でつなぐ。ACC 端子は使わない。", fontsize=10.5, va="center")
ax.set_xlim(-2, 150); ax.set_ylim(-9, 76)
fig.savefig(sys.argv[1], bbox_inches="tight", facecolor="white")
