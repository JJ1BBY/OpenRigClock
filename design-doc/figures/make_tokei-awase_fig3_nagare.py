import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle, Circle

FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
JP = fm.FontProperties(fname=FONT).get_name()
plt.rcParams["font.family"] = JP
plt.rcParams["axes.unicode_minus"] = False
out = sys.argv[1]

INK = "#1f2933"; SUB = "#52606d"; LINE = "#334e68"
C_SRC = "#e3f2fd"; C_MCU = "#e8f5e9"; C_LVL = "#fff8e1"; C_RIG = "#f3e5f5"; C_PWR = "#eceff1"

def box(ax, x, y, w, h, text, fc, fs=11, ls="-", bold=False):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                       fc=fc, ec=LINE, lw=1.4, ls=ls)
    ax.add_patch(p)
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs, color=INK,
            fontweight="bold" if bold else "normal", linespacing=1.5)

def arrow(ax, x1, y1, x2, y2, text=None, ls="-", both=False, tx=0, ty=0.14, fs=9.5):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="<->" if both else "->", color=LINE, lw=1.5, ls=ls))
    if text:
        ax.text((x1+x2)/2 + tx, (y1+y2)/2 + ty, text, ha="center", va="bottom", fontsize=fs, color=SUB)

# ---------- 図3 ソフトの流れ ----------
fig, ax = plt.subplots(figsize=(10.8, 11.2), dpi=170)
ax.set_xlim(0, 10.8); ax.set_ylim(0, 11.2); ax.axis("off")
ax.text(0.2, 10.9, "図3 ソフトウェアの流れ", fontsize=14, color=INK, fontweight="bold", va="center")
X, W, H = 3.2, 4.2, 0.72
steps = [
    ("1. 設定を読み込む", C_PWR),
    ("2. 時刻源から時刻を得る", C_SRC),
    ("3. 日付の読み出しを送る（2 秒おき）", C_MCU),
    ("4. 送信が受信側に戻るかを確かめる", C_MCU),
    ("5. 応答を検査する\n（宛先、番号、日付の形、機種 ID）", C_LVL),
    ("6. 日付が違えば日付を書く", C_MCU),
    ("7. 分の変わり目を待って時刻を書く", C_MCU),
    ("8. 読み戻して時刻源と照合する", C_MCU),
    ("9. 無線LANを止めて待つ", C_PWR),
]
ys = [10.0 - i*1.12 for i in range(len(steps))]
for (t, c), y in zip(steps, ys):
    box(ax, X, y - H/2, W, H, t, c, 10.5)
for y1, y2 in zip(ys[:-1], ys[1:]):
    arrow(ax, X + W/2, y1 - H/2, X + W/2, y2 + H/2)
SX, SW = 8.1, 2.5
def side(y, text, fc="#ffebee"):
    box(ax, SX, y - 0.36, SW, 0.72, text, fc, 9.5)
    arrow(ax, X + W, y, SX, y)
side(ys[1], "取れない間は\n無線機に書かない", "#fff3e0")
side(ys[3], "戻らない: 配線の異常\nとして止まる")
side(ys[4], "不合格: 書き込まず\nLED で知らせる")
side(ys[6], "NG か無応答が 3 回:\n書き込みをやめる")
# 応答なしのループ（左側）
ax.annotate("", xy=(X, ys[2] + 0.12), xytext=(X, ys[2] - 0.12),
            arrowprops=dict(arrowstyle="->", color=LINE, lw=1.5, connectionstyle="arc3,rad=-2.2"))
ax.text(X - 0.55, ys[2], "応答なし\nなら繰り返す", ha="right", va="center", fontsize=9.5, color=SUB)
side(ys[8], "電池だけのときは眠る。次の\n電源投入でまた合わせる", "#eceff1")
fig.savefig(f"{out}/tokei-awase_fig3_soft-nagare.png", bbox_inches="tight", facecolor="white")
plt.close(fig)
