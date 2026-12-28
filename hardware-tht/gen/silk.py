# シルクの文字。部品を載せる面（表）に、部品の記号と値、端子の名前を書く。文字の高さは 1.0 mm（狭い所は 0.9 mm）。
# 抵抗とダイオード（本体の枠の中）。抵抗は枠に収めるため、字の幅だけ 0.9 mm にする
for i, v in enumerate(("10k", "22", "1k", "1k", "220k", "220k", "120k", "220k", "1M", "10k")):
    text("R%d %s" % (i + 1, v), 15.55, R_Y1 + R_PITCH * i, width=0.9)
# ダイオード。帯の印（3 本の線。フットプリントのシルク）がカソードで、左の四角いランドの側
text("D1", 16.6, PLACE["D1"][1])
text("D2", 16.6, PLACE["D2"][1])
# LED（部品の下。上は U2 の変換基板に隠れるため）。G は緑、R は赤。四角いランド（右の穴）がカソード
text("LED1 G", PLACE["LED1"][0] - 1.27, 24.2, width=0.9)
text("LED2 R", PLACE["LED2"][0] - 1.27, 24.2, width=0.9)
# C1（部品の右）
text("C1", -3.4, 12.1)
# C2、C3（枠の中、2 つの穴の間）
text("C2", PLACE["C2"][0], PLACE["C2"][1] + 2.5)
text("C3", PLACE["C3"][0], PLACE["C3"][1] + 2.5)
# Q1 は端子の働きを書く（向きは端子の働きで合わせる）。下の C3、C2 の枠に近いので高さ 0.8 mm
for s_, x in (("S", -8.3), ("D", -5.76), ("G", -3.22)):
    text(s_, x, 17.035, size=0.8)
# U2（変換基板 AE-SOT23。外形と 1 番ピンの印はフットプリントのシルク）。穴の働きを、穴の内側に書く
u2x, u2y = PLACE["U2"][0], PLACE["U2"][1]
for i, (l_, r_) in enumerate((("STAT", "PROG"), ("GND", "NC"), ("BAT", "5V"))):
    text(l_, u2x + 1.15, u2y + 2.54 * i, size=0.9, width=0.6, justify="left")
    text(r_, u2x + 7.62 - 1.15, u2y + 2.54 * i, size=0.9, width=0.6, justify="right")
text("U2", u2x + 3.81, u2y + 1.27, size=0.9)
# 電線用の穴。左の 5 個は穴の上（隣の字と離すため、字の幅だけ 0.9 mm）、右の 2 個は穴の左に書く
for s_, x in (("XB+", -7.7), ("BAT+", -3.8), ("BAT-", 0.1), ("KEY", 4.0), ("GND", 7.9)):
    text(s_, x, J_Y - 1.74, width=0.9)
text("GND", 11.3, J_Y)
text("CI-V", 18.6, J_Y)
# XIAO の端子の名前
text("XIAO ESP32C3", 0.0, 9.3)
for i, s_ in enumerate(("D0", "D1", "D2", "D3", "D4", "D5", "D6")):
    text(s_, -5.5, -7.62 + 2.54 * i)
for i, s_ in enumerate(("5V", "GND", "3V3", "D10", "D9", "D8", "D7")):
    text(s_, 5.2 if len(s_) == 2 else 4.9, -7.62 + 2.54 * i)   # 3 文字の名前は、穴から離すため少し左へ
text("USB", 0.0, -8.2)
# 裏面の名前
text("IC-7300 CLOCK", 0.0, 3.0, pcbnew.B_SilkS, 1.0, mirror=True)
text("THT C", 0.0, 5.0, pcbnew.B_SilkS, 1.0, mirror=True)
