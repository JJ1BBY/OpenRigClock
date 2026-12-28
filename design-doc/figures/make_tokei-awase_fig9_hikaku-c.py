# 図9: 基板の大きさの比較。使い方: python3 make_tokei-awase_fig9_hikaku-c.py 出力.png
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Rectangle, Circle
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"] = fm.FontProperties(fname=FONT).get_name()
fig, ax = plt.subplots(figsize=(13.5, 6.4), dpi=130)
ax.set_aspect("equal"); ax.axis("off")
GREEN = "#2e7d4f"; EDGE = "#1b4d30"

def board(x0, y0, w, h, title, sub):
    ax.add_patch(Rectangle((x0, y0), w, h, fc=GREEN, ec=EDGE, lw=1.5))
    ax.text(x0 + w / 2, y0 - 3.2, title, ha="center", va="bottom", fontsize=12.5, weight="bold")
    ax.text(x0 + w / 2, y0 + h + 2.0, sub, ha="center", va="top", fontsize=10.5)

def part(x, y, w, h, c, label="", tc="white", fs=8.5):
    ax.add_patch(Rectangle((x, y), w, h, fc=c, ec="white", lw=0.8))
    if label:
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=fs, color=tc)

def hole(x, y):
    ax.add_patch(Circle((x, y), 1.0, fc="#d9c27a", ec="#7a6a2a", lw=0.8))
    ax.add_patch(Circle((x, y), 0.5, fc="white", ec="none"))

# D 案
board(0, 0, 72, 47.5, "D 案\nユニバーサル基板（手はんだ）", "72 × 47.5 mm")
for i in range(27):
    for j in range(17):
        ax.add_patch(Circle((3 + i * 2.54, 3.4 + j * 2.54), 0.45, fc="#d9c27a", ec="none"))
# A 案。基板の左上が (-9.4, -11)
x2, y2 = 84, 0
W, H = 32.4, 39.9
board(x2, y2, W, H, "A 案\n専用基板（リード部品）", "32.4 × 39.9 mm（設計済み）")
ox, oy = x2 + 9.4, y2 + 11.0
part(ox - 8.9, oy - 10.5, 17.8, 21.0, "#3f51b5", "XIAO\nESP32C3", fs=10)
for i in range(10):
    part(ox + 10.0, oy - 9.39 - 1.15 + i * 3.01, 11.0, 2.3, "#d7b98e", "R%d" % (i + 1), tc="black")
part(ox + 10.0, oy + 20.81 - 1.15, 11.0, 2.3, "#616161", "D1")
part(ox + 10.0, oy + 24.02 - 1.15, 11.0, 2.3, "#616161", "D2")
part(ox - 9.0, oy + 11.2, 4.6, 1.8, "#c9a227", "C1", tc="black", fs=7.5)
part(ox - 9.0, oy + 13.9, 6.6, 1.9, "#212121", "Q1")
part(ox - 9.06, oy + 18.15, 3.5, 6.5, "#c9a227", "C3", tc="black", fs=7.5)
part(ox - 5.05, oy + 18.15, 3.5, 6.5, "#c9a227", "C2", tc="black", fs=7.5)
part(ox - 1.14, oy + 11.0, 10.0, 8.0, "#37474f", "U2\n充電 IC", fs=8.5)
part(ox + 0.6, oy + 19.5, 3.8, 3.6, "#9bd43a", "LED1", tc="black", fs=7.5)
part(ox + 5.95, oy + 19.5, 3.8, 3.6, "#c62828", "LED2", fs=7.5)
for hx in (-7.7, -3.8, 0.1, 4.0, 7.9, 14.0, 21.65):
    hole(ox + hx, oy + 27.6)
# B 案と C 案
x3, y3 = x2 + W + 14, 0
board(x3, y3, 20.8, 28.5, "B 案と C 案\n専用基板（表面実装）", "20.8 × 28.5 mm（設計済み）")
part(x3 + 1.5, y3 + 0.5, 17.8, 21.0, "#3f51b5", "XIAO\nESP32C3", fs=10)
for i in range(6):
    hole(x3 + 10.4 - 7.62 + i * 2.54 + 1.27, y3 + 26.5)
ax.text(x3 + 10.4, y3 + 23.2, "部品 19 個は裏面", ha="center", va="center", fontsize=8.5, color="white")
sx, sy = x3 - 2, 44
ax.plot([sx, sx + 10], [sy, sy], color="black", lw=2)
ax.plot([sx, sx], [sy - 0.8, sy + 0.8], color="black", lw=2); ax.plot([sx + 10, sx + 10], [sy - 0.8, sy + 0.8], color="black", lw=2)
ax.text(sx + 5, sy + 1.2, "10 mm", ha="center", va="top", fontsize=10)
ax.text(0, 58, "図9 基板の大きさの比較（同じ縮尺、部品を載せる側から見た図）", fontsize=13, weight="bold", va="top")
ax.text(0, 62.5, "A 案と B 案、C 案は、充電回路を足した設計データの寸法です。下の丸は電線用の穴です。", fontsize=10, va="top")
ax.set_xlim(-3, x3 + 20.8 + 4); ax.set_ylim(66, -11)
fig.savefig(sys.argv[1], bbox_inches="tight", facecolor="white")
