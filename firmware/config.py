# 設定の初期値。Wi-Fi などは、装置の設定画面で決めると settings.json に入り、そちらを優先する。
# 設定画面で決められる項目は、settings.py の NUMBERS と check() にある。

WIFI_SSID = ""
WIFI_PASSWORD = ""
# 追加の接続先。移動先で使うスマートフォンのテザリングなど。("SSID", "パスワード") を並べる
WIFI_MORE = []

NTP_HOST = "ntp.nict.jp"
UTC_OFFSET_MIN = 540        # 日本時間は UTC+9:00

MODEL = "IC-7300"           # clockset.py の MODELS にある名前
RIG_ADDR = None             # 無線機の CI-V アドレス。None なら機種の既定値。変えてあるときだけ 0x70 のように書く
MY_ADDR = 0xE1              # 装置のアドレス。応答がなければ 0xE0 を試す
BAUD = 19200                # 4800、9600、19200 のどれか。無線機の設定が Auto ならこのままでよい

READ_ONLY = True            # True の間は読み出しだけで、無線機に何も書かない
WRITE_UTC_OFFSET = False    # UTC オフセットも書くか

RESYNC_H = 0                # USB 給電中で無線機がついたままのとき、この時間ごとに合わせ直す（0 ならしない。最大 72）
WRITE_LEAD_MS = 0           # 分の変わり目より何ミリ秒早く送るか（負の値は遅らせる）。較正の表示の値を入れる

# メーター画面（web.py と index.html）。True にすると、USB 給電中だけ、同じ無線LANのブラウザーから
# http://<WEB_HOST>.local/ で見られる。読み出しだけで、無線機の操作はできない。
# WEB_KEY は 6 文字以上の英数字。空や短いままでは動かない。暗号化されない通信なので、他で使っているものにしない。
WEB_UI = False
WEB_KEY = ""
WEB_HOST = "rigclock"
# 0 なら、USB 給電中は無線LANを入れたままにし、応答の速さを優先する。
# 1 以上なら、合言葉の合った要求がその分数だけないとき無線LANを切る（モバイルバッテリーの節約用）。
# 切れた後は、無線機の電源を 30 秒以上切ってから入れるか、USB を挿し直すと、また開ける。
WEB_IDLE_MIN = 0

# 設定モード。次のどれかで、装置が無線LANの親機になる。
# - USB 給電中に XIAO の BOOT ボタンを押す
# - Wi-Fi が未登録のまま USB につなぐ
# - 電池だけのとき、RESET ボタンを押して離し、LED1 が点いている 3 秒の間に BOOT ボタンを押す
# スマートフォンをこの名前につなぎ、http://192.168.4.1/ を開く。10 分（電池では 5 分）使わなければ終わる。
SETUP_SSID = "rigclock"
SETUP_PASSWORD = "rigclock"    # 8 文字以上
PIN_SETUP = 9                   # XIAO の BOOT ボタン

# 端子の割り当て（基板の版 B）
PIN_TX = 6                  # XIAO の D4。CI-V の送信
PIN_RX = 7                  # XIAO の D5。CI-V の受信
PIN_LED_G = 10              # XIAO の D10。LED1（リード部品の基板は黄緑、表面実装の基板は白）
PIN_LED_R = 20              # XIAO の D7。赤の LED
PIN_BAT = 3                 # XIAO の D1。電池の電圧（半分に分圧）
PIN_KEY = 4                 # XIAO の D2。無線機の KEY 端子の電圧
PIN_USB = 5                 # XIAO の D3。USB の 5 V（分圧）

# KEY 端子の線をつないだら True にする。False の間は KEY 端子を見ない。
# つないでいないのに True にすると、端子が浮いて誤動作する。
USE_KEY = False

# 電池をつながずに USB だけで使うときは False にする。黄緑と赤の LED は電池の状態を示さなくなる。
# True のまま電池をつながなくても動くが、充電 IC の電圧を読んで黄緑が点くことがある。
USE_BATTERY = True

TIME_TIMEOUT_S = 300        # USB 給電中に、時刻を取れないときあきらめるまでの秒数
TIME_TIMEOUT_BATT_S = 60    # 電池で動いているときの同じ秒数
DETECT_TIMEOUT_S = 120      # 無線機の応答を待つ秒数（USB 給電中）
DETECT_TIMEOUT_BATT_S = 20  # 同じ（電池で動いているとき）
MAX_FAILS = 3               # 続けて失敗したら、無線機の電源が切れるまであきらめる回数
POLL_S = 300                # 眠っているあいだ、様子を見に起きる間隔の秒数
SHOW_S = 10                 # 電池で動いているとき、結果を LED で見せる秒数
BAT_RATIO = 2.0             # 電池の分圧の逆数（220 kΩ と 220 kΩ なら 2.0）
