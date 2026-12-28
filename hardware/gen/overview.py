# 表と裏の図を横に並べて 1 枚にする。使い方: python3 overview.py <表の png> <裏の png> <出力 png>
import sys
from PIL import Image

front, back = Image.open(sys.argv[1]).convert("RGB"), Image.open(sys.argv[2]).convert("RGB")
gap = 20
out = Image.new("RGB", (front.width + gap + back.width, max(front.height, back.height)), "white")
out.paste(front, (0, 0))
out.paste(back, (front.width + gap, 0))
out.save(sys.argv[3])
