# 電源まわりの判断。計算だけを置き、PC の Python でも試験できる。
# 電圧のしきい値は設計値で、実機では確かめていない。

FULL_MV = 4100       # USB 給電中にこの電圧以上なら「満充電に近い」とみなす
FULL_OFF_MV = 3900   # いちど満充電とみなした後は、この電圧を下回るまで表示を保つ
                     # （充電 IC は充電を止めた後、電池が約 3.95 V に下がるまで再充電しない）
LOW_MV = 3600        # この電圧以下なら「要充電」。電池と XIAO の間のダイオードの分だけ高めにしてある
LOW_HYST_MV = 100    # 要充電の表示を消すのは LOW_MV + この値を超えてから
ABSENT_MV = 2000     # これより低ければ、電池の線がつながっていないとみなす

# 次にすること
ACT_SET = "set"              # 時刻合わせをする
ACT_STAY = "stay"            # 起きたまま待つ（USB 給電中）
ACT_SLEEP_WAIT = "wait"      # 眠って、無線機の電源か USB の合図を待つ
ACT_SLEEP_POLL = "poll"      # 眠って、一定時間ごとに起きて様子を見る


def battery_mv(adc_uv, ratio=2.0):
    """ADC の読み（マイクロボルト）を電池の電圧（ミリボルト）にする。ratio は分圧の逆数。"""
    return int(adc_uv * ratio / 1000)


def is_low(mv, was_low=False):
    """要充電か。境目でちらつかないよう、戻りに幅を持たせる。電池がなければ False。"""
    if mv < ABSENT_MV:
        return False
    if was_low:
        return mv < LOW_MV + LOW_HYST_MV
    return mv <= LOW_MV


def is_full(usb, mv, was_full=False):
    """満充電に近いか。USB 給電中だけ判断する。いちど点いた表示は FULL_OFF_MV まで保つ。"""
    if not usb:
        return False
    if was_full:
        return mv >= FULL_OFF_MV
    return mv >= FULL_MV


def leds(usb, mv, was_low=False, was_full=False, have_battery=True):
    """(緑, 赤) を返す。緑は USB 給電中の満充電、赤は要充電。

    have_battery が False なら、電池の表示は出さない（電池をつながずに使うとき）。
    """
    if not have_battery:
        return (False, False)
    return (is_full(usb, mv, was_full), is_low(mv, was_low))


def plan(usb, rig_on, done, fails=0, max_fails=3, have_key=True):
    """いまの状態から、次にすることを決める。(動作, done, fails) を返す。

    usb: USB の 5 V が来ているか
    rig_on: 無線機の電源が入っているか（KEY 端子の電圧、または CI-V の応答で見る）
    done: いまの電源投入のあいだに、時刻合わせを済ませたか
    fails: 続けて失敗した回数。max_fails 回で、無線機の電源が切れるまであきらめる
    have_key: KEY 端子の線をつないでいるか。なければ眠っているあいだは一定時間ごとに見に行く
    """
    if not rig_on:
        done = False
        fails = 0
    if rig_on and not done and fails < max_fails:
        return (ACT_SET, done, fails)
    if usb:
        return (ACT_STAY, done, fails)
    if rig_on or not have_key:
        return (ACT_SLEEP_POLL, done, fails)
    return (ACT_SLEEP_WAIT, done, fails)


def after_set(ok, done, fails):
    """時刻合わせの結果を状態に入れる。(done, fails) を返す。"""
    if ok:
        return (True, 0)
    return (done, fails + 1)


def pack(done, fails, low):
    """眠っているあいだ覚えておく状態を 4 バイトにする。"""
    return bytes((0xA5, 1 if done else 0, min(fails, 255), 1 if low else 0))


def unpack(data):
    """pack の逆。形が違えば初期値を返す。"""
    if data is None or len(data) != 4 or data[0] != 0xA5:
        return (False, 0, False)
    return (bool(data[1]), data[2], bool(data[3]))
