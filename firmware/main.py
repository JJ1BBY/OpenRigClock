# RigClock: IC-7300 などの時刻合わせ装置（XIAO ESP32C3、MicroPython）。基板の版 B（USB Type-C 給電と充電池）
import time
import machine
import network
import random

import admin
import config
import civ
import clockset
import power
import settings
import sntp

STEP_MS = 100
PAT_OFF = (0,)
PAT_ON = (1,)
PAT_WORK = (1, 1, 1, 1, 1, 0, 0, 0, 0, 0)        # 動作中: 1 秒周期の点滅
PAT_READ = (1,) * 20 + (0,) * 20                 # 読み出しだけ成功: 2 秒ついて 2 秒消える
PAT_SETUP = (1, 0)                               # 設定モード: 速い点滅
PAT_LOW = (1, 0, 0, 0, 0, 0, 0, 0, 0, 0) * 2     # 要充電（電池で動いているとき）: 短く光る


def error_pat(n):
    # n 回光って休む
    return (1, 1, 0, 0) * n + (0,) * 12


class Leds:
    """緑と赤の LED。タイマーで点滅させる。"""

    def __init__(self):
        self.g = machine.Pin(config.PIN_LED_G, machine.Pin.OUT, value=0)
        self.r = machine.Pin(config.PIN_LED_R, machine.Pin.OUT, value=0)
        self.pg = PAT_OFF
        self.pr = PAT_OFF
        self.i = 0
        self.timer = machine.Timer(0)
        self.timer.init(period=STEP_MS, mode=machine.Timer.PERIODIC, callback=self._tick)

    def _tick(self, t):
        self.i += 1
        self.g.value(self.pg[self.i % len(self.pg)])
        self.r.value(self.pr[self.i % len(self.pr)])

    def green(self, pat):
        self.pg = pat

    def red(self, pat):
        self.pr = pat

    def off(self):
        self.timer.deinit()
        self.g.value(0)
        self.r.value(0)


console = None           # USB からの設定。USB 給電中だけ用意する


def sleep_ms(ms):
    """待つ。USB 給電中は、待つ間も USB からの要求に答える。"""
    if console is None:
        time.sleep_ms(ms)
        return
    end = time.ticks_add(time.ticks_ms(), ms)
    while True:
        console.poll()
        left = time.ticks_diff(end, time.ticks_ms())
        if left <= 0:
            return
        time.sleep_ms(min(left, 200))


class Clock:
    ticks_ms = staticmethod(time.ticks_ms)
    ticks_add = staticmethod(time.ticks_add)
    ticks_diff = staticmethod(time.ticks_diff)
    sleep_ms = staticmethod(sleep_ms)


def log(msg):
    print("[tokei]", msg)


class Inputs:
    """電池の電圧、USB の 5 V、KEY 端子を読む。"""

    def __init__(self):
        self.adc = machine.ADC(machine.Pin(config.PIN_BAT), atten=machine.ADC.ATTN_11DB)
        self.usb_pin = machine.Pin(config.PIN_USB, machine.Pin.IN)
        self.key_pin = machine.Pin(config.PIN_KEY, machine.Pin.IN) if config.USE_KEY else None
        self.asked = False               # BOOT ボタンが押された（設定モードにする）
        button = machine.Pin(config.PIN_SETUP, machine.Pin.IN, machine.Pin.PULL_UP)
        button.irq(self._pressed, machine.Pin.IRQ_FALLING)

    def _pressed(self, pin):
        self.asked = True

    def battery_mv(self):
        total = 0
        for _ in range(16):          # 無線LAN の動作中は読みが乱れるので平均する
            total += self.adc.read_uv()
        return power.battery_mv(total // 16, config.BAT_RATIO)

    def usb(self):
        return bool(self.usb_pin.value())

    def key(self):
        return bool(self.key_pin.value())


def make_bus():
    uart = machine.UART(1, baudrate=config.BAUD, tx=config.PIN_TX, rx=config.PIN_RX)
    return clockset.Bus(uart, Clock, settings.rig_addr(config), config.MY_ADDR, config.BAUD,
                        lambda: random.getrandbits(8), log)


def probe_rig(bus):
    """CI-V で無線機に問い合わせ、clockset の状態を返す（KEY 端子の線がないときの、電源の見分け）。"""
    for _ in range(2):
        st, body = bus.transact(clockset.MODELS[config.MODEL]["date"])
        if st == clockset.ST_OK:
            break
        time.sleep_ms(100)
    if st == clockset.ST_NO_ECHO:
        log("probe: no echo (check the board, D1 and XIAO D4/D5)")
    elif st == clockset.ST_COLLISION:
        log("probe: broken data on the bus")
    elif st == clockset.ST_NO_RESP:
        log("probe: no reply (rig off, cable, model %s, address %02X, own address %02X or baud %d)" %
            (config.MODEL, settings.rig_addr(config), config.MY_ADDR, config.BAUD))
    return st


def get_time(timeout_s):
    """時刻を取る。無線LANの処理で例外が出ても止まらず、取れなかったもの（None）として扱う。"""
    try:
        return _get_time(timeout_s)
    except Exception as e:
        log("time source: " + repr(e))
        return None


def networks():
    return settings.networks(config)


def restart():
    """設定を変えた後の再起動。すぐ時刻合わせをやり直すよう、済んだ印を消す。"""
    machine.RTC().memory(power.pack(False, 0, False))
    machine.reset()


def scan():
    """まわりの無線LANの名前（USB からの設定用）。"""
    w = network.WLAN(network.WLAN.IF_STA)
    was = w.active()
    try:
        if not was:
            w.active(True)
        return admin.names(w.scan())
    except Exception as e:
        log("scan: " + repr(e))
        return []
    finally:
        if not was:
            w.active(False)


def run_setup(leds, inp, adm, bus):
    """設定モード。保存されれば再起動する。使われないまま 10 分（電池では 5 分）たつか、USB が抜けたら戻る。

    スマートフォンの時刻で合わせたときは、その結果の番号を返す。
    """
    battery = not inp.usb()          # 電池だけで入ったときは、USB がなくても続ける

    def usb():
        if console is not None:
            console.poll()
        return (battery or inp.usb()) and not adm.task

    leds.green(PAT_SETUP)
    leds.red(PAT_OFF)
    log("setup: join wifi %s and open http://192.168.4.1/" % config.SETUP_SSID)
    s = None
    result = None
    try:
        import web
        s = web.Setup(Clock, network, "setup.html", log, adm, idle_min=5 if battery else 10)
        while True:
            if adm.task == "phone":
                # 親機のまま合わせる。スマートフォンはつながったまま結果を待てる
                result = run_task(bus, leds, adm)
                adm.state = {"rig": result not in (clockset.E_NO_RIG, clockset.E_NO_ECHO), "mv": inp.battery_mv(), "code": result}
                leds.green(result_pat(result))
                if battery and result == clockset.DONE:
                    s.idle_ms = 60000          # 結果を見たら用は済むので、早めに眠る
                s.arm()
            if not usb() or not s.serve(30, usb):
                if adm.task != "phone":
                    break
    except Exception as e:
        log("setup: " + repr(e))
    if s is not None:
        s.stop()
    log("setup: end")
    return result


def make_web(bus, adm):
    """メーター画面のサーバーを用意する。使わない設定や、合言葉が短いときは None。"""
    if not config.WEB_UI:
        return None
    try:
        import web
        if len(config.WEB_KEY) < web.MIN_KEY:
            log("web: WEB_KEY is too short, not started")
            return None
        return web.Server(bus, Clock, network, networks(), config.WEB_KEY, config.WEB_HOST, "index.html", log,
                          idle_min=config.WEB_IDLE_MIN, admin=adm)
    except Exception as e:
        log("web: " + repr(e))
        return None


def idle(web, seconds, inp, adm):
    """待つ。メーター画面を使うなら、そのあいだ要求に答える。画面の異常で時刻合わせを止めない。
    BOOT ボタンが押されるか、測定を頼まれたら、すぐ戻る。"""
    def usb():
        if console is not None:
            console.poll()
        return inp.usb() and not inp.asked and not adm.task

    if web is not None:
        try:
            served = web.serve(seconds, usb)
            if not inp.usb():
                web.stop()             # 電池に替わったら、すぐ無線LANを切る
            if served:
                return
        except Exception as e:
            log("web: " + repr(e))
            web.stop()
    for _ in range(seconds * 2):
        if inp.asked or adm.task:
            break
        sleep_ms(500)


def _get_time(timeout_s):
    """無線LANにつないで NTP の時刻を取る。(UTC のミリ秒, ticks_ms) か None を返す。"""
    nets = networks()
    if not nets:
        log("no wifi setting")
        return None
    wlan = network.WLAN(network.WLAN.IF_STA)
    wlan.active(True)
    deadline = time.ticks_add(time.ticks_ms(), timeout_s * 1000)
    base = None
    try:
        if len(nets) > 1:
            # 見えている接続先を先に試す
            try:
                seen = set(s[0].decode() for s in wlan.scan())
                nets.sort(key=lambda n: 0 if n[0] in seen else 1)
            except Exception as e:
                log("scan: " + repr(e))
        per = max(15, timeout_s // len(nets))
        for ssid, pw in nets:
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                break
            log("wifi: " + ssid)
            try:
                wlan.disconnect()
                wlan.connect(ssid, pw)
            except Exception as e:
                log("wifi: " + repr(e))      # この接続先はあきらめて、次を試す
                continue
            end = time.ticks_add(time.ticks_ms(), per * 1000)
            while base is None and time.ticks_diff(end, time.ticks_ms()) > 0:
                if not wlan.isconnected():
                    sleep_ms(200)
                    continue
                try:
                    base = sntp.query(config.NTP_HOST)
                except Exception as e:
                    log("ntp: " + repr(e))
                    sleep_ms(2000)
            if base is not None:
                break
    finally:
        wlan.active(False)   # 時刻が取れたら無線LANは止める
    return base


def set_clock(bus, leds, on_battery, adm, task=None):
    """時刻合わせを 1 回する。task が "cal" なら較正、"check" ならずれの測定、"phone" ならスマートフォンの時刻で合わせる。
    clockset の結果の番号を返す。"""
    leds.green(PAT_WORK)
    base = adm.phone if task == "phone" else get_time(config.TIME_TIMEOUT_BATT_S if on_battery else config.TIME_TIMEOUT_S)
    if base is None:
        log("no time source: nothing written")
        return clockset.E_NO_TIME
    base_ms, base_ticks = base

    def now_ms():
        return base_ms + time.ticks_diff(time.ticks_ms(), base_ticks)

    log("utc ms: %d (%s)" % (now_ms(), "phone" if task == "phone" else "round trip %s ms" % sntp.last_rtt))
    cfg = {
        "model": clockset.MODELS[config.MODEL],
        "utc_offset_min": config.UTC_OFFSET_MIN,
        "read_only": config.READ_ONLY,
        "write_utc_offset": config.WRITE_UTC_OFFSET,
        "detect_timeout_s": config.DETECT_TIMEOUT_BATT_S if on_battery else config.DETECT_TIMEOUT_S,
        "write_lead_ms": config.WRITE_LEAD_MS,
    }
    adm.busy = True              # 書き込みの途中で設定の保存と再起動をさせない
    try:
        if task == "check":
            off = clockset.clock_offset(cfg, bus, now_ms)
            if off is None:
                return clockset.E_NO_RIG
            log("check: offset %d ms (plus = rig is late)" % off)
            adm.checked(now_ms(), off)
            return clockset.DONE
        if task == "cal":
            out = {}
            result = clockset.calibrate(cfg, bus, now_ms, out)
            out["at"] = now_ms()
            out["code"] = result
            adm.store(cal=out)
        else:
            result = clockset.run(cfg, bus, now_ms)
        if result == clockset.DONE:
            adm.was_set(now_ms())
        return result
    finally:
        adm.busy = False


def result_pat(result):
    if result == clockset.DONE:
        return PAT_ON
    if result == clockset.READ_ONLY_OK:
        return PAT_READ
    if result is None:
        return PAT_OFF
    return error_pat(result)


def deep_sleep(wake_pins, seconds):
    """眠る。wake_pins のどれかが High になるか、seconds 秒たつと最初から動き直す。"""
    try:
        import esp32
        if wake_pins:
            esp32.wake_on_gpio(wake_pins, esp32.WAKEUP_ANY_HIGH)
    except Exception as e:
        # この機能がないファームウェアでは、一定時間ごとに起きて見に行く
        log("gpio wake not available: " + repr(e))
        seconds = seconds or config.POLL_S
    if seconds:
        machine.deepsleep(seconds * 1000)
    machine.deepsleep()


def run_task(bus, leds, adm):
    """画面から頼まれた操作（較正、ずれの測定、スマートフォンの時刻での時刻合わせ）をする。"""
    task = adm.task
    log("task: " + task)
    result = None
    try:
        result = set_clock(bus, leds, False, adm, task)
        if result != clockset.DONE and task != "phone":
            adm.store(**{task: {"code": result}})
    finally:
        adm.task = None
    return result


def main(want_setup=False):
    """want_setup は、起動のときに BOOT ボタンが押されたか。電池だけでも設定モードにする。"""
    global console
    adm = admin.Admin(config, restart, log)
    set_ticks = None             # 最後に合わせた時点（合わせ直しの間隔を計る）
    rtc = machine.RTC()
    done, fails, was_low = power.unpack(rtc.memory())
    was_full = False
    inp = Inputs()
    leds = Leds()
    bus = make_bus()
    web = None
    web_tried = False
    setup_tried = False
    result = None
    seen = False         # 起動してから、無線機の応答を一度でも得たか
    trouble = None       # 待機中の問い合わせで見つけた異常
    while True:
        usb = inp.usb()
        if usb and console is None:
            try:
                console = admin.Console(adm, scan)
            except Exception as e:
                log("console: " + repr(e))
        if usb and adm.task:
            if web is not None:
                web.close()
            result = run_task(bus, leds, adm)
            if web is not None:
                web.arm()
            continue
        if want_setup or usb and (inp.asked or not networks() and not setup_tried):
            want_setup = False
            setup_tried = True
            if web is not None:
                web.stop()
            result = run_setup(leds, inp, adm, bus)
            inp.asked = False
            if result == clockset.DONE:        # スマートフォンの時刻で合わせた。無線機の電源が切れるまで、やり直さない
                set_ticks = time.ticks_ms()
                done, fails = power.after_set(True, done, fails)
                rtc.memory(power.pack(done, fails, was_low))
            continue
        if not usb:
            inp.asked = False                  # 電池のときは設定モードにしない
        mv = inp.battery_mv()
        if usb and not web_tried:              # 電池のときは読み込みもしない
            web_tried = True
            web = make_web(bus, adm)
        # 無線機の電源: KEY の線があればその電圧、なければ CI-V に応答するかで見る
        if config.USE_KEY:
            rig_on = inp.key()
        else:
            st = probe_rig(bus)
            rig_on = st == clockset.ST_OK
            seen = seen or rig_on
            trouble = clockset.probe_error(st, seen)
        if usb and done and config.RESYNC_H and set_ticks is not None and \
                time.ticks_diff(time.ticks_ms(), set_ticks) >= config.RESYNC_H * 3600000:
            if bus.transact(b"\x1c\x00")[1] != b"\x1c\x00\x01":     # 送信中なら、終わるまで延ばす
                log("resync")
                done = False
        act, done, fails = power.plan(usb, rig_on, done, fails, config.MAX_FAILS, config.USE_KEY)
        full, low = power.leds(usb, mv, was_low, was_full, config.USE_BATTERY)
        was_low = low
        was_full = full
        rtc.memory(power.pack(done, fails, low))
        adm.state = {"rig": bool(rig_on), "mv": mv, "code": result}
        log("usb=%d rig=%d bat=%dmV act=%s done=%d fails=%d" % (usb, rig_on, mv, act, done, fails))

        if act == power.ACT_SET:
            if web is not None:
                web.close()                    # 時刻合わせが無線LANを使い、終わると切る
            result = set_clock(bus, leds, not usb, adm)
            set_ticks = time.ticks_ms()
            if web is not None:
                web.arm()
            ok = result in (clockset.DONE, clockset.READ_ONLY_OK)
            done, fails = power.after_set(ok, done, fails)
            rtc.memory(power.pack(done, fails, low))
            leds.green(result_pat(result))
            leds.red((PAT_ON if usb else PAT_LOW) if low else PAT_OFF)
            idle(web if usb else None, config.SHOW_S, inp, adm)     # 結果をしばらく見せる。電池で動いているときは、このあと眠る
            continue

        if act == power.ACT_STAY:
            # USB 給電中。緑は満充電で点灯。直前の結果が異常なら、その点滅を優先する
            if result is not None and result >= clockset.E_NO_TIME:
                leds.green(error_pat(result))
            elif trouble is not None:
                leds.green(error_pat(trouble))
            elif result == clockset.READ_ONLY_OK and not full:
                leds.green(PAT_READ)
            else:
                leds.green(PAT_ON if full else PAT_OFF)
            leds.red(PAT_ON if low else PAT_OFF)
            idle(web, 5 if config.USE_KEY else 30, inp, adm)
            continue

        # 電池で動いていて、することがない: 眠る
        if low:
            leds.green(PAT_OFF)
            leds.red(PAT_LOW)
            time.sleep(2)
        leds.off()
        pins = [machine.Pin(config.PIN_USB, machine.Pin.IN)]
        if act == power.ACT_SLEEP_WAIT:
            pins.append(machine.Pin(config.PIN_KEY, machine.Pin.IN))
            deep_sleep(pins, 0)
        deep_sleep(pins, config.POLL_S)


def recover():
    """思わぬ例外で止まったときの後始末。USB 給電中は 30 秒待って再起動し、電池なら眠ってやり直す。"""
    try:
        usb = bool(machine.Pin(config.PIN_USB, machine.Pin.IN).value())
    except Exception:
        usb = True
    if usb:
        time.sleep(30)       # この間に Ctrl-C を押せば、止めて調べられる
        machine.reset()
    machine.deepsleep(config.POLL_S * 1000)


def boot_wait():
    """LED1 を点けて 3 秒待つ。この間に BOOT ボタンが押されたら True を返す。

    この間に Ctrl-C を押せば、プログラムを止めて書き直せる。
    """
    led = machine.Pin(config.PIN_LED_G, machine.Pin.OUT, value=1)
    button = machine.Pin(config.PIN_SETUP, machine.Pin.IN, machine.Pin.PULL_UP)
    pressed = False
    for _ in range(60):
        time.sleep_ms(50)
        if not button.value():
            pressed = True
            break
    led.value(0)
    return pressed


settings.load(config, log)
want = False
# 眠りから起きたときは、電池を節約するため待たない
if machine.reset_cause() != machine.DEEPSLEEP_RESET:
    want = boot_wait()
try:
    main(want)
except Exception as e:
    print("[tokei] stopped:", repr(e))
    recover()
