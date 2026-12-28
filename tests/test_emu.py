# 本物の MicroPython で firmware/ を動かす試験。Linux か WSL で: python3 tests/test_emu.py
# 試験どうしは別のエミュレーターなので、同時に動かす。名前を付ければ、その試験だけを動かす。
import json
import os
import sys
import tempfile
import threading
import time
import traceback

import emu

WIFI = 'WIFI_SSID, WIFI_PASSWORD = "%s", "%s"\n' % (emu.SSID, emu.PASSWORD)
servers = None


def board(image, conf, usb=True, mv=3900, rig=True, web=False):
    """エミュレーター、無線機、端子をそろえて、プログラムを動かし始める。rig が None なら線をつながない。"""
    b = emu.Board(image, web)
    try:
        b.pins.drive(b.pins.BOOT, True)
        b.pins.usb(usb)
        b.pins.battery(mv)
        b.rig = None if rig is None else emu.Rig(b.uart1, rig)
        b.start(conf)
    except Exception:
        b.close()
        raise
    return b


def near(b, want, tol=60):
    """表示された電池の電圧が、与えた値に近いか。"""
    i = b.wait("bat=")
    b.wait("mV", 5, i)
    got = int(b.text[i:b.text.index("mV", i)])
    assert abs(got - want) <= tol, "bat=%d、与えたのは %d" % (got, want)
    return got


def test_write_and_meter(image):
    """USB 給電: Wi-Fi、NTP、分の変わり目の書き込み、読み戻し。続けてメーター画面。"""
    b = board(image, WIFI + 'READ_ONLY = False\nWEB_UI = True\nWEB_KEY = "himitsu73"\nSHOW_S = 1\n', web=True)
    try:
        b.wait("[tokei] usb=1 rig=1", 40)
        mv = near(b, 3900)
        b.wait("[tokei] done", 110)
        late = b.rig.late_ms()
        assert abs(late) < 300, "無線機の時計のずれ %d ms" % late
        assert "ntp.nict.jp" in servers.names, servers.names
        b.rig.sim.meters = {b"\x1c\x00": b"\x00", b"\x03": b"\x00\x40\x07\x07\x00", b"\x04": b"\x01\x01", b"\x15\x02": b"\x01\x20"}
        b.wait("web: http://10.0.2.2/", 40)
        assert b.http("/")[0] == 200
        assert b.http("/m", "chigau-kagi")[0] == 403
        st, body = b.http("/m", "himitsu73")
        v = json.loads(body)
        assert st == 200 and v["rig"] == 1 and v["f"] == 7074000 and v["m"] == "USB" and v["s"] == 120, v
        return "書いた後のずれ %d ms、bat=%d mV（与えたのは 3900）" % (late, mv)
    finally:
        b.close()


def test_read_only_and_console(image):
    """初期設定: 検査まで通り、何も書かない。USB の口の返事に、パスワードと合言葉が入らない。"""
    b = board(image, WIFI + 'WEB_KEY = "himitsu73"\nSHOW_S = 1\n')
    try:
        b.wait("read only: nothing written", 60)
        at = b.wait("act=stay", 40)
        assert b.rig.sim.writes == [], b.rig.sim.writes
        b.send(b'#rigclock {"op": "get"}\n')
        i = b.wait('#rigclock {', 15, b.wait('#rigclock {"op": "get"}', 5, at) if '"op": "get"}' in b.text[at:] else at)
        b.wait("\n", 5, i)
        line = b.text[i - 1:b.text.index("\n", i)]
        v = json.loads(line)
        assert v["wifi"] == [emu.SSID] and v["key"] is True and v["write"] is False, v
        assert emu.PASSWORD not in line and "himitsu73" not in line
        led = [on for t, on in b.pins.led]
        assert True in led and False in led, "LED1 が動いていない"
        return "書き込み 0 回、LED1 の変化 %d 回" % len(led)
    finally:
        b.close()


def test_setup_mode(image):
    """Wi-Fi が未登録: 装置が親機になり、設定画面から保存すると、再起動してその Wi-Fi につながる。"""
    b = board(image, "SHOW_S = 1\n", web=True)
    try:
        b.wait("setup: join wifi rigclock", 30)
        b.wait("web: http://192.168.4.1/", 30)
        page = None
        end = time.monotonic() + 40
        while page is None:                        # 親機につながるまで、つなぎ直す
            try:
                page = b.http("/", timeout=5)
            except OSError:
                if time.monotonic() > end:
                    raise AssertionError("設定画面を開けない\n" + b.text[-800:])
                time.sleep(0.5)
        with open(os.path.join(emu.ROOT, "firmware", "setup.html"), "rb") as f:
            assert page == (200, f.read()), "設定画面の中身が違う"
        assert b.http("/s")[0] == 403              # 見出しのない要求は断る
        st, body = b.http("/s?scan", "")
        v = json.loads(body)
        assert st == 200 and emu.SSID in v["found"], v.get("found")
        new = {k: v[k] for k in ("utc", "resync", "lead", "poll", "show", "tmo", "idle", "web", "write", "ntp", "model", "baud")}
        new.update(wifi=[{"s": emu.SSID, "p": emu.PASSWORD}], addr=None, key=None)
        assert b.http("/s", "", json.dumps(dict(new, baud=1)))[0] == 400
        st, body = b.http("/s", "", json.dumps(new))
        assert st == 200, (st, body.decode())
        at = b.wait("settings saved, restarting", 10)
        b.wait("[tokei] wifi: " + emu.SSID, 40, at)
        b.wait("read only: nothing written", 60, at)
        return "親機、画面、探索、検査、保存、再起動、接続"
    finally:
        b.close()


def test_phone_time(image):
    """インターネットなし: 設定モードで、スマートフォンの時刻を無線機に書く。"""
    b = board(image, "READ_ONLY = False\n", web=True)
    try:
        b.wait("web: http://192.168.4.1/", 40)
        end = time.monotonic() + 40
        while True:
            try:
                best = None
                for _ in range(8):                 # 画面と同じく、往復がいちばん速かった回を使う
                    a = emu.utc_ms()
                    t = json.loads(b.http("/p", "", timeout=5)[1])["t"]
                    z = emu.utc_ms()
                    if best is None or z - a < best[0]:
                        best = (z - a, (a + z) // 2, t)
                break
            except OSError:
                if time.monotonic() > end:
                    raise AssertionError("時刻のやり取りができない\n" + b.text[-800:])
                time.sleep(0.5)
        st, body = b.http("/t", "", json.dumps({"task": "phone", "utc": best[1], "at": best[2]}))
        assert st == 200, (st, body.decode())
        b.wait("[tokei] done", 100)
        late = b.rig.late_ms()
        assert abs(late) < 400, "無線機の時計のずれ %d ms" % late
        return "書いた後のずれ %d ms（往復 %d ms）" % (late, best[0])
    finally:
        b.close()


def test_battery_sleep(image):
    """電池だけ: 無線機が切れていれば眠る。時間で起き、無線機が入っていれば合わせ、USB を挿すと USB 給電の動きになる。"""
    b = board(image, WIFI + "POLL_S = 6\nSHOW_S = 1\n", usb=False, mv=3500, rig=False)
    try:
        at = b.wait("usb=0 rig=0", 40)
        near(b, 3500)
        b.wait("act=poll", 5, at - 5)
        at = b.wait("usb=0 rig=0", 40, at)         # 時間で起きて、もう一度見に行った
        assert "DSLEEP" in b.text, "ディープスリープからの起動ではない"
        b.rig.on = True
        at = b.wait("read only: nothing written", 60, at)
        at = b.wait("done=1", 40, at)              # 眠っても、済んだ印を覚えている
        assert "web:" not in b.text and "setup:" not in b.text
        b.pins.usb(True)
        b.wait("usb=1 rig=1", 40, at)
        return "時間で起きる、済んだ印を覚える、USB に気づく"
    finally:
        b.close()


def _wakes(image, pin):
    # エミュレーターは、時間を決めた眠りを早送りする（3600 秒が 1 秒ほど）。
    # ここでは KEY 端子を使う設定にして、端子だけで起きる眠り（時間の指定なし）を試す
    b = emu.Board(image)
    try:
        b.pins.drive(b.pins.BOOT, True)
        b.pins.usb(False)
        b.pins.drive(b.pins.KEY, False)
        b.pins.battery(3900)
        b.rig = emu.Rig(b.uart1)
        b.start(WIFI + "USE_KEY = True\nSHOW_S = 1\n")
        at = b.wait("usb=0 rig=0", 40)
        at = b.wait("act=wait", 5, at)
        time.sleep(4)
        assert "ESP-ROM" not in b.text[at:], "眠らずに起き直した"
        t = time.monotonic()
        b.pins.drive(pin, True)
        b.wait("DSLEEP", 10, at)
        b.wait("usb=1 rig=0" if pin == b.pins.USB else "usb=0 rig=1", 20, at)
        assert "gpio wake not available" not in b.text
        return "眠り続け、端子が High になってから %.1f 秒で動いた" % (time.monotonic() - t)
    finally:
        b.close()


def test_usb_wakes(image):
    """電池だけ: 眠っているときに USB を挿すと起きる。"""
    return _wakes(image, emu.Pins.USB)


def test_key_wakes(image):
    """電池だけ: 眠っているときに無線機の電源が入る（KEY 端子が High になる）と起きる。"""
    return _wakes(image, emu.Pins.KEY)


def test_boot_button(image):
    """USB 給電中に BOOT ボタンを押すと、設定モードになる。"""
    b = board(image, WIFI + "SHOW_S = 1\n", rig=False)
    try:
        at = b.wait("act=stay", 40)
        b.pins.boot_button()
        b.wait("setup: join wifi rigclock", 20, at)
        return "ボタンで設定モード"
    finally:
        b.close()


def test_no_wire(image):
    """無線機の線が外れている: 送ったものが戻らないことを見分ける。"""
    b = board(image, WIFI, rig=None)
    try:
        b.wait("probe: no echo", 40)
        b.wait("rig=0", 10)
        return "no echo を表示"
    finally:
        b.close()


def main():
    global servers
    emu.isolate()
    names = sys.argv[1:]
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and (not names or n in names)]
    if not tests:
        print("その名前の試験はありません:", *names)
        return 1
    began = time.monotonic()
    servers = emu.Servers()
    bad = []
    with tempfile.TemporaryDirectory() as folder:
        image = emu.build(folder)
        print("像を作った: %.0f 秒" % (time.monotonic() - began), flush=True)
        slots = threading.Semaphore(max(1, min(4, (os.cpu_count() or 2) - 2)))

        def one(name, fn):
            with slots:
                t = time.monotonic()
                try:
                    note = fn(image)
                    print("ok   %s (%.0f 秒) %s" % (name, time.monotonic() - t, note), flush=True)
                except Exception:
                    bad.append(name)
                    print("NG   %s (%.0f 秒)\n%s" % (name, time.monotonic() - t, traceback.format_exc()), flush=True)

        threads = [threading.Thread(target=one, args=t) for t in tests]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    print("%d 件のうち %d 件合格（%.0f 秒）" % (len(tests), len(tests) - len(bad), time.monotonic() - began))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
