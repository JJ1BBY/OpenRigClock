# メーター画面（web.py）の試験。PC の Python で動かす。
import json
import os
import tempfile
import re
import socket
import sys
import threading
import time
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)
sys.path.insert(0, HERE)

import clockset
import admin
import config
import settings
import web
from sim import FakeClock, FakeUart, RigSim

KEY = "himitsu73"
RX = {b"\x1c\x00": b"\x00", b"\x03": b"\x00\x40\x07\x07\x00", b"\x04": b"\x01\x01", b"\x1a\x06": b"\x01\x01",
      b"\x15\x02": b"\x01\x20", b"\x15\x11": b"\x02\x13", b"\x15\x12": b"\x00\x48", b"\x15\x13": b"\x00\x60",
      b"\x15\x14": b"\x01\x30", b"\x15\x15": b"\x01\x58", b"\x15\x16": b"\x00\x97"}


def make(**meters):
    clock = FakeClock()
    rig = RigSim(clock, 1000000000000)
    rig.meters = dict(RX)
    uart = FakeUart(clock, rig)
    bus = clockset.Bus(uart, clock, 0x94, 0xE1, 19200, lambda: 1, lambda m: None)
    return clock, rig, uart, bus


class Net:
    """つながっている無線LANのふり。"""
    class WLAN:
        IF_STA = 0
        PM_NONE = 0

        def __init__(self, i):
            pass

        def active(self, on):
            pass

        def isconnected(self):
            return True

        def config(self, **k):
            pass

        def ifconfig(self):
            return ("127.0.0.1",)

    @staticmethod
    def hostname(n):
        pass


class RealClock:
    ticks_ms = staticmethod(lambda: int(time.monotonic() * 1000))
    ticks_add = staticmethod(lambda a, b: a + b)
    ticks_diff = staticmethod(lambda a, b: a - b)
    sleep_ms = staticmethod(lambda ms: time.sleep(ms / 1000))


class Conn:
    def __init__(self, data):
        self.parts = [data[i:i + 100] for i in range(0, len(data), 100)]
        self.out = b""

    def recv(self, n):
        return self.parts.pop(0) if self.parts else b""

    def sendall(self, d):
        self.out += d

    def settimeout(self, s):
        pass


class MetersTest(unittest.TestCase):
    def test_receive(self):
        clock, rig, uart, bus = make()
        v = web.Meters(bus).snapshot()
        self.assertEqual((v["rig"], v["tx"], v["f"], v["m"], v["d"], v["s"], v["vd"], v["id"]), (1, 0, 7074000, "USB", 1, 120, 158, 97))
        self.assertEqual((v["po"], v["swr"], v["alc"]), (None, None, None))

    def test_transmit(self):
        clock, rig, uart, bus = make()
        rig.meters[b"\x1c\x00"] = b"\x01"
        v = web.Meters(bus).snapshot()
        self.assertEqual((v["tx"], v["s"], v["po"], v["swr"], v["alc"]), (1, None, 213, 48, 60))

    def test_only_listed_reads_are_sent(self):
        clock, rig, uart, bus = make()
        m = web.Meters(bus)
        for i in range(30):
            rig.meters[b"\x1c\x00"] = bytes((i % 2,))
            m.snapshot()
        allowed = set(b"\xfe\xfe\x94\xe1" + sub + b"\xfd" for sub, _ in web.READS.values())
        self.assertEqual(set(uart.sent), allowed)
        self.assertEqual(rig.writes, [])

    def test_rig_off(self):
        clock, rig, uart, bus = make()
        rig.power_on_at = 10 ** 9
        self.assertEqual(web.Meters(bus).snapshot(), {"rig": 0})

    def test_unsupported_item_is_null(self):
        clock, rig, uart, bus = make()
        del rig.meters[b"\x15\x16"]                  # NG が返る
        rig.meters[b"\x15\x15"] = b"\xff\xff"        # BCD でない
        v = web.Meters(bus).snapshot()
        self.assertEqual((v["id"], v["vd"], v["s"]), (None, None, 120))

    def test_one_refresh_is_short(self):
        clock, rig, uart, bus = make()
        m = web.Meters(bus)
        m.snapshot()
        t = clock.t
        m.snapshot()
        self.assertLess(clock.t - t, 100)


class IdleTest(unittest.TestCase):
    """使わないときに無線LANを切る。"""

    def make(self, idle_min=10):
        clock, rig, uart, bus = make()
        state = {"on": False, "pm": None}

        class W(Net.WLAN):
            PM_PERFORMANCE = 1

            def active(self, on):
                state["on"] = on

            def isconnected(self):
                return state["on"]

            def config(self, pm):
                state["pm"] = pm
        net = types.SimpleNamespace(WLAN=W, hostname=lambda n: None)
        s = web.Server(bus, clock, net, [], KEY, "tokei", os.path.join(FW, "index.html"), lambda m: None, 0, idle_min)

        def accept():
            clock.t += 500
            raise OSError("timeout")
        real_open = s.open

        def open_():
            r = real_open()
            s.sock.close()
            s.sock = types.SimpleNamespace(accept=accept, close=lambda: None)
            return r
        s.open = open_
        return clock, uart, s, state

    def minutes(self, clock, s, n):
        end = clock.t + n * 60000
        while clock.t < end:
            t = clock.t
            if not s.serve(30, lambda: True):
                clock.t = t + 30000

    def test_off_when_unused(self):
        clock, uart, s, st = self.make()
        self.minutes(clock, s, 9)
        self.assertEqual((st["on"], st["pm"]), (True, 1))
        self.minutes(clock, s, 2)
        self.assertFalse(st["on"])
        self.minutes(clock, s, 600)
        self.assertFalse(st["on"])                # 勝手に入り直さない
        self.assertEqual(uart.sent, [])
        s.arm()
        self.minutes(clock, s, 1)
        self.assertTrue(st["on"])

    def test_always_on_by_default(self):
        import config
        self.assertEqual(config.WEB_IDLE_MIN, 0)
        clock, uart, s, st = self.make(0)
        self.minutes(clock, s, 24 * 60)
        self.assertEqual((st["on"], st["pm"]), (True, 0))

    def test_use_extends_but_wrong_key_does_not(self):
        clock, uart, s, st = self.make()
        self.minutes(clock, s, 8)
        s.handle(Conn(b"GET /m HTTP/1.1\r\nX-Key: himitsu73\r\n\r\n"))
        self.assertEqual(st["pm"], 0)
        self.minutes(clock, s, 8)
        self.assertTrue(st["on"])
        s.handle(Conn(b"GET /m HTTP/1.1\r\nX-Key: wrong12\r\n\r\n"))
        s.handle(Conn(b"GET / HTTP/1.1\r\n\r\n"))
        self.minutes(clock, s, 3)
        self.assertFalse(st["on"])


class HttpTest(unittest.TestCase):
    def ask(self, req):
        clock, rig, uart, bus = make()
        s = web.Server(bus, clock, Net, [], KEY, "tokei", os.path.join(FW, "index.html"), lambda m: None)
        c = Conn(req)
        s.handle(c)
        return c.out, uart

    def test_key(self):
        for h in ("", "X-Key: \r\n", "X-Key: himitsu7\r\n", "X-Key: himitsu73x\r\n", "X-Key: \xff\r\n"):
            out, uart = self.ask(("GET /m HTTP/1.1\r\n%s\r\n" % h).encode("latin-1"))
            self.assertIn(b" 403 ", out)
            self.assertEqual(uart.sent, [])
        out, uart = self.ask(b"GET /m HTTP/1.1\r\nHost: a\r\nx-key: himitsu73\r\n\r\n")
        self.assertEqual(json.loads(out.split(b"\r\n\r\n")[1])["f"], 7074000)

    def test_other_requests(self):
        self.assertIn(b" 405 ", self.ask(b"POST /m HTTP/1.1\r\n\r\n")[0])
        self.assertIn(b" 404 ", self.ask(b"GET /config.py HTTP/1.1\r\n\r\n")[0])
        self.assertIn(b" 404 ", self.ask(b"GET /../config.py HTTP/1.1\r\n\r\n")[0])
        self.assertEqual(self.ask(b"x" * 5000)[0], b"")
        self.assertEqual(self.ask(b"")[0], b"")

    def test_page_has_no_key(self):
        out, _ = self.ask(b"GET / HTTP/1.1\r\n\r\n")
        head, body = out.split(b"\r\n\r\n", 1)
        self.assertIn(b"Content-Length: %d\r\n" % len(body), head + b"\r\n")
        self.assertNotIn(KEY.encode(), out)
        self.assertIsNone(re.search(rb"(src|href)=.https?:", body))      # 外部のファイルを読まない

    def test_real_socket(self):
        clock, rig, uart, bus = make()
        with socket.socket() as p:
            p.bind(("127.0.0.1", 0))
            port = p.getsockname()[1]
        s = web.Server(bus, RealClock, Net, [], KEY, "tokei", os.path.join(FW, "index.html"), lambda m: None, port)
        on = [True]
        th = threading.Thread(target=s.serve, args=(20, lambda: on[0]))
        th.start()
        try:
            time.sleep(0.3)
            idle = socket.create_connection(("127.0.0.1", port))      # 何も送らない接続に止められない
            import urllib.request
            q = urllib.request.Request("http://127.0.0.1:%d/m" % port, headers={"X-Key": KEY})
            self.assertEqual(json.load(urllib.request.urlopen(q, timeout=5))["rig"], 1)
            idle.close()
        finally:
            on[0] = False                 # USB が抜けた
            th.join(3)
            s.close()
        self.assertFalse(th.is_alive())


def conf(**k):
    c = types.SimpleNamespace(WIFI_SSID="ie", WIFI_PASSWORD="old-pass-1", WIFI_MORE=[("phone", "old-pass-2")], WEB_KEY=KEY,
                              WEB_UI=True, READ_ONLY=True, UTC_OFFSET_MIN=540, POLL_S=300,
                              SETUP_SSID="rigclock", SETUP_PASSWORD="rigclock",
                              WEB_HOST="rigclock", NTP_HOST="ntp.nict.jp", RESYNC_H=0, WRITE_LEAD_MS=0, SHOW_S=10,
                              TIME_TIMEOUT_BATT_S=60, WEB_IDLE_MIN=0, MODEL="IC-7300", RIG_ADDR=None, BAUD=19200)
    c.__dict__.update(k)
    return c


GOOD = {"wifi": [{"s": "ie", "p": None}, {"s": "テスト’s Phone", "p": "new-pass-9"}], "key": None, "web": True,
        "write": True, "utc": 540, "poll": 600, "ntp": "time.example.jp", "resync": 24, "lead": -120, "show": 5, "tmo": 40, "idle": 15,
        "model": "IC-7100", "addr": None, "baud": 9600}


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path, settings.PATH = settings.PATH, os.path.join(self.dir.name, "settings.json")
        admin.RESULT = os.path.join(self.dir.name, "result.json")

    def tearDown(self):
        settings.PATH = self.path
        self.dir.cleanup()

    def server(self, cls=None, c=None):
        clock, rig, uart, bus = make()
        page = os.path.join(FW, "index.html")
        c = admin.Admin(c or conf(), lambda: None, lambda m: None)
        self.admin = c
        if cls is web.Setup:
            s = web.Setup(clock, Net, os.path.join(FW, "setup.html"), lambda m: None, c)
            s.names = ["ie"]
        else:
            s = web.Server(bus, clock, Net, [], KEY, "tokei", page, lambda m: None, admin=c)
            s.wlan = types.SimpleNamespace(scan=lambda: [(b"weak", b"", 1, -80), (b"ie", b"", 1, -40), (b"ie", b"", 6, -60),
                                                         (b"", b"", 1, -30), (b"\xff\xfe", b"", 1, -20)], config=lambda **k: None)
        return s, uart

    def ask(self, s, method="GET", data=None, key=KEY, path="/s"):
        body = b"" if data is None else json.dumps(data).encode()
        k = "" if key is None else "X-Key: %s\r\n" % key
        c = Conn(("%s %s HTTP/1.1\r\n%sContent-Length: %d\r\n\r\n" % (method, path, k, len(body))).encode() + body)
        s.handle(c)
        head, out = c.out.split(b"\r\n\r\n", 1)
        return int(head.split()[1]), out

    def test_read_shows_no_secret(self):
        s, uart = self.server()
        st, out = self.ask(s)
        self.assertEqual(st, 200)
        v = json.loads(out)
        self.assertEqual((v["wifi"], v["key"], v["setup"], v["ntp"]), (["ie", "phone"], True, False, "ntp.nict.jp"))
        self.assertNotIn("found", v)
        self.assertEqual(json.loads(self.ask(s, path="/s?scan")[1])["found"], ["ie", "weak"])
        for secret in (b"old-pass", KEY.encode()):
            self.assertNotIn(secret, out)

    def test_save_and_load(self):
        s, uart = self.server()
        self.assertEqual(self.ask(s, "POST", GOOD)[0], 200)
        self.assertTrue(s.saved)
        c = conf(WIFI_SSID="x", WIFI_PASSWORD="y", WIFI_MORE=[], WEB_KEY="")
        self.assertTrue(settings.load(c, self.fail))
        self.assertEqual(settings.networks(c), [("ie", "old-pass-1"), ("テスト’s Phone", "new-pass-9")])
        self.assertEqual((c.WEB_KEY, c.WEB_UI, c.READ_ONLY, c.UTC_OFFSET_MIN, c.POLL_S), (KEY, True, False, 540, 600))
        self.assertEqual((c.NTP_HOST, c.RESYNC_H, c.WRITE_LEAD_MS, c.SHOW_S, c.TIME_TIMEOUT_BATT_S, c.WEB_IDLE_MIN),
                         ("time.example.jp", 24, -120, 5, 40, 15))
        self.assertEqual(uart.sent, [])

    def test_old_file_without_new_items(self):
        with open(settings.PATH, "w") as f:
            json.dump({"WIFI": [["ie", "12345678"]], "WEB_KEY": "", "WEB_UI": False, "READ_ONLY": True, "UTC_OFFSET_MIN": 540, "POLL_S": 300}, f)
        c = conf(WEB_KEY="")
        self.assertTrue(settings.load(c, self.fail))
        self.assertEqual((c.NTP_HOST, c.SHOW_S), ("ntp.nict.jp", 10))

    def test_task(self):
        s, uart = self.server()
        self.assertEqual(self.ask(s, "POST", {"task": "check"}, key="wrong12", path="/t")[0], 403)
        self.assertEqual(self.ask(s, "POST", {"task": "cal"}, path="/t")[0], 400)      # 書き込みがオフ
        self.assertEqual(self.ask(s, "POST", {"task": "x"}, path="/t")[0], 400)
        self.assertEqual(self.ask(s, "POST", [], path="/t")[0], 400)
        self.assertEqual(self.ask(s, path="/t")[0], 404)
        self.assertEqual(self.ask(s, "POST", {"task": "check"}, path="/t")[0], 200)
        self.assertEqual(self.admin.task, "check")

    def test_drift(self):
        s, _ = self.server()
        a, h = self.admin, 3600000
        a.was_set(1000)
        a.checked(1000 + 2 * h, 50)
        self.assertIsNone(a.result["check"]["day"])            # 短すぎる
        a.checked(1000 + 24 * h, 800)
        self.assertEqual(a.result["check"]["day"], 800)
        a.was_set(1)
        a.checked(h // 2, 300)                                 # 合わせた直後の実測が起点になる
        a.checked(h // 2 + 12 * h, 800)
        self.assertEqual(a.result["check"]["day"], 1000)
        self.assertEqual(admin.Admin(conf(), None, None).result["check"]["day"], 1000)

    def test_console_over_a_pipe(self):
        import contextlib
        import io
        s, _ = self.server()
        rd, wr = os.pipe()
        done = []
        self.admin.reset = lambda: done.append(1)
        with os.fdopen(rd, "r", encoding="utf-8", buffering=1, newline="") as f:
            f = io.TextIOWrapper(io.FileIO(f.fileno(), closefd=False), write_through=True)
            f._CHUNK_SIZE = 1
            con = admin.Console(self.admin, lambda: ["ie"], f)

            def say(text):
                out = io.StringIO()
                os.write(wr, text.encode())
                with contextlib.redirect_stdout(out):
                    con.poll()
                return out.getvalue()
            self.assertEqual(say("help\r\n>>> 1\n"), "")
            half = admin.TAG + '{"op": "scan"}'
            self.assertEqual(say(half[:9]), "")
            self.assertEqual(json.loads(say(half[9:] + "\n")[len(admin.TAG):]), {"op": "scan", "found": ["ie"]})
            out = say(admin.TAG + '{"op": "get"}\n')
            self.assertNotIn("old-pass", out)
            self.assertNotIn(KEY, out)
            for bad in ("{", "1", "null", '{"op": "x"}', '{"op": "set", "v": 1}', '{"op": "task"}'):
                self.assertIn('"error"', say(admin.TAG + bad + "\n"), bad)
            self.assertEqual(done, [])
            self.assertEqual(json.loads(say(admin.TAG + json.dumps({"op": "set", "v": GOOD}) + "\n")[len(admin.TAG):]), {"op": "set"})
            self.assertEqual(done, [1])
        os.close(wr)
        self.assertTrue(os.path.exists(settings.PATH))

    def test_bad_values_are_refused(self):
        s, _ = self.server()
        for change in ({"wifi": [{"s": "new", "p": None}]}, {"wifi": [{"s": "ie", "p": "short"}]},
                       {"wifi": [{"s": "a" * 33, "p": "12345678"}]}, {"wifi": [{"s": "ie", "p": None}] * 2},
                       {"wifi": [{"s": "n%d" % i, "p": "12345678"} for i in range(6)]}, {"wifi": "x"}, {"wifi": [1]},
                       {"key": "abc"}, {"key": "日本語日本語"}, {"key": 1}, {"utc": 9999}, {"ntp": ""}, {"ntp": "a b"}, {"ntp": "http://x/"}, {"resync": 99}, {"lead": 5000}, {"show": 0}, {"utc": "540"}, {"utc": True},
                       {"model": "IC-1"}, {"model": None}, {"model": []}, {"addr": 0}, {"addr": 0xE0}, {"addr": "94"}, {"addr": True}, {"baud": 1200}, {"baud": "9600"}, {"baud": None},
                       {"poll": 1}, {"write": "yes"}, {"web": None}):
            st, out = self.ask(s, "POST", dict(GOOD, **change))
            self.assertEqual(st, 400, change)
            self.assertTrue(out)
        s2, _ = self.server(c=conf(WEB_KEY=""))
        self.assertEqual(self.ask(s2, "POST", GOOD)[0], 400)          # 合言葉なしでメーター画面は使えない
        self.assertFalse(os.path.exists(settings.PATH))
        self.assertFalse(s.saved)

    def test_address_for_meter_page(self):
        for cls, ip in ((None, "127.0.0.1"), (web.Setup, None)):       # 設定モードの番号は、メーター画面の番号ではない
            s, _ = self.server(cls)
            self.assertIsNone(self.admin.info()["ip"])
            s.wlan, s.port, s.connect = Net.WLAN(0), 0, lambda: True
            s.open()
            self.assertEqual(self.admin.info()["ip"], ip)
            s.stop()
            self.assertIsNone(self.admin.info()["ip"])

    def test_needs_key(self):
        s, _ = self.server()
        for key in (None, "", "wrong12"):
            self.assertEqual(self.ask(s, key=key)[0], 403)
            self.assertEqual(self.ask(s, "POST", GOOD, key)[0], 403)
        self.assertFalse(os.path.exists(settings.PATH))

    def test_too_long_or_cut(self):
        s, _ = self.server()
        c = Conn(b"POST /s HTTP/1.1\r\nX-Key: himitsu73\r\nContent-Length: 99999\r\n\r\n{")
        s.handle(c)
        self.assertIn(b" 413 ", c.out)
        c = Conn(b"POST /s HTTP/1.1\r\nX-Key: himitsu73\r\nContent-Length: 500\r\n\r\n{")
        s.handle(c)
        self.assertEqual(c.out, b"")
        self.assertFalse(s.saved)

    def test_setup_mode(self):
        s, _ = self.server(web.Setup, conf(WIFI_SSID="", WIFI_MORE=[], WEB_KEY=""))
        self.assertEqual(self.ask(s, key=None)[0], 403)               # 見出しのない、よそのページからの要求
        st, out = self.ask(s, key="")
        self.assertEqual((st, json.loads(out)["setup"]), (200, True))
        self.assertEqual(self.ask(s, key="", path="/m")[0], 404)
        self.assertIn("RigClock の設定".encode(), self.ask(s, path="/")[1])
        good = dict(GOOD, wifi=[{"s": "ie", "p": "12345678"}], key="abcdef7")
        self.assertEqual(self.ask(s, "POST", good, "")[0], 200)

    def test_phone_time(self):
        s, uart = self.server(web.Setup, conf(READ_ONLY=False))
        st, out = self.ask(s, key="", path="/p")
        at = json.loads(out)["t"]
        good = {"task": "phone", "utc": 1798400000000, "at": at}
        for change in ({"utc": 1}, {"utc": "x"}, {"utc": 5000000000000}, {"at": None}, {"at": at + 99}, {"at": at - 70000}):
            self.assertEqual(self.ask(s, "POST", dict(good, **change), "", "/t")[0], 400, change)
        self.assertEqual(self.ask(s, "POST", good, None, "/t")[0], 403)
        self.assertEqual(self.ask(s, "POST", good, "", "/t")[0], 200)
        self.assertEqual((self.admin.task, self.admin.phone), ("phone", (1798400000000, at)))
        s, _ = self.server(c=conf(READ_ONLY=False))                    # ふだんの画面では使えない
        self.assertEqual(self.ask(s, path="/p")[0], 404)
        self.assertEqual(self.ask(s, "POST", good, path="/t")[0], 400)

    def test_rig(self):
        s, _ = self.server()
        out = json.loads(self.ask(s)[1])
        self.assertEqual((out["model"], out["addr"], out["baud"]), ("IC-7300", 0x94, 19200))
        self.assertEqual(out["models"]["IC-7600"], 0x7A)
        for addr, stored, used in ((None, None, 0x88), (0x88, None, 0x88), (0x70, 0x70, 0x70)):
            self.assertEqual(self.ask(s, "POST", dict(GOOD, addr=addr))[0], 200)
            c = conf()
            self.assertTrue(settings.load(c, self.fail))
            self.assertEqual((c.MODEL, c.RIG_ADDR, c.BAUD, settings.rig_addr(c)), ("IC-7100", stored, 9600, used))

    def test_no_wifi_is_allowed(self):
        s, _ = self.server(web.Setup)
        self.assertEqual(self.ask(s, "POST", dict(GOOD, wifi=[]), "")[0], 200)
        c = conf()
        self.assertTrue(settings.load(c, self.fail))
        self.assertEqual(settings.networks(c), [])

    def test_broken_file_is_ignored(self):
        for text in ("", "{", "[]", "{}", '{"WIFI": [["a", "short"]]}', "null"):
            with open(settings.PATH, "w") as f:
                f.write(text)
            c = conf()
            self.assertFalse(settings.load(c, lambda m: None), text)
            self.assertEqual(c.__dict__, conf().__dict__)
        with open(admin.RESULT, "w") as f:
            f.write("{")
        self.assertEqual(admin.Admin(conf(), None, None).result, {})

    def test_page(self):
        s, _ = self.server()
        out = self.ask(s, path="/setup", key=None)[1]
        self.assertIsNone(re.search(rb"(src|href)=.https?:", out))
        self.assertNotIn(KEY.encode(), out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
