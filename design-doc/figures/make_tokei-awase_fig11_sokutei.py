# 図11: REMOTE 端子の電圧を測る場所（3.5 mm ステレオプラグのケーブルを使う場合）
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Rectangle, Polygon, FancyBboxPatch
FONT="/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf"
fm.fontManager.addfont(FONT)
plt.rcParams["font.family"]=fm.FontProperties(fname=FONT).get_name()
fig,ax=plt.subplots(figsize=(11,5.6),dpi=130); ax.set_aspect("equal"); ax.axis("off")
GOLD="#d4a520"; BLK="#222222"
# 無線機
ax.add_patch(FancyBboxPatch((0,2.2),7,5.6,boxstyle="round,pad=0.1",fc="#e8eef5",ec="#44546a",lw=1.5))
ax.text(3.5,6.6,"IC-7300 の背面",ha="center",fontsize=13,weight="bold")
ax.text(3.2,4.45,"REMOTE 端子\n（3.5 mm）",va="center",ha="center",fontsize=12)
ax.add_patch(Rectangle((6.2,4.0),0.9,0.9,fc="#555",ec="black"))
# ケーブル
ax.plot([7.1,13.5],[4.45,4.45],color=BLK,lw=6,solid_capstyle="round")
ax.text(10.3,5.0,"手持ちのケーブル",ha="center",fontsize=11)
# 反対側のプラグ（拡大）
x0=14.0; y=4.45
ax.add_patch(Rectangle((x0,y-0.9),3.2,1.8,fc=BLK,ec="black"))          # 持ち手
ax.add_patch(Rectangle((x0+3.2,y-0.45),2.6,0.9,fc=GOLD,ec="#7a5c00"))  # スリーブ
ax.add_patch(Rectangle((x0+5.8,y-0.45),0.18,0.9,fc=BLK))
ax.add_patch(Rectangle((x0+5.98,y-0.45),0.9,0.9,fc=GOLD,ec="#7a5c00")) # リング
ax.add_patch(Rectangle((x0+6.88,y-0.45),0.18,0.9,fc=BLK))
ax.add_patch(Polygon([(x0+7.06,y-0.45),(x0+8.0,y-0.45),(x0+8.6,y),(x0+8.0,y+0.45),(x0+7.06,y+0.45)],fc=GOLD,ec="#7a5c00")) # チップ
ax.text(x0+1.6,y+1.25,"反対側のプラグ（拡大）",ha="center",fontsize=11)
# 注記
def note(px,py,tx,ty,s,c):
    ax.annotate(s,xy=(px,py),xytext=(tx,ty),ha="center",fontsize=12,color=c,weight="bold",
                arrowprops=dict(arrowstyle="-|>",color=c,lw=2))
note(x0+7.9,y+0.3,x0+8.3,y+3.0,"先端（チップ）\nテスターの赤（＋）","#c62828")
note(x0+4.4,y-0.45,x0+3.6,y-3.2,"根元の長い金属（スリーブ）\nテスターの黒（－）","#1a1a1a")
note(x0+6.4,y+0.45,x0+5.2,y+2.9,"まん中（リング）\n使いません","#777777")
ax.text(0,-0.3,"テスターは直流電圧（DC V）のレンジ。先端と根元の間を、無線機の電源を切った状態と入れた状態で測ります。",fontsize=11.5)
ax.text(0,9.0,"図11 REMOTE 端子の電圧を測る場所",fontsize=14,weight="bold")
ax.set_xlim(-0.5,24.5); ax.set_ylim(-0.8,9.8)
fig.savefig(sys.argv[1],bbox_inches="tight",facecolor="white")
