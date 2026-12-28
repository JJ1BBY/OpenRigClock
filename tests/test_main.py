# main.py を、模擬の machine、network、時計、無線機で動かす試験。PC の Python で動かす。
import contextlib
import io
import os
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)
sys.path.insert(0, HERE)

import admin
import config
import settings
import sntp
from sim import FakeClock, FakeUart, RigSim

DEFAULTS = {k: getattr(config, k) for k in dir(config) if k.isupper()}
E3 = (1, 1, 0, 0) * 3 + (0,) * 12
E4 = (1, 1, 0, 0) * 4 + (0,) * 12
E2 = (1, 1, 0, 0) * 2 + (0,) * 12
READ = (1,) * 20 + (0,) * 20
OFF = (0,)


class End(BaseException):
    """模擬の時間切れ、眠り、再起動で試験を終える合図。"""


class Run:
    def __init__(self, usb=True, until_s=100, rig=None, wifi_error=False, crash=False, echo=True, at=None, woke=False, boot=False, **conf):
        for k, v in DEFAULTS.items():
            setattr(config, k, v)
        config.WIFI_SSID = "test"
        for k, v in conf.items():
            setattr(config, k, v)
        self.clock = clock = FakeClock()
        self.rig = RigSim(clock, 1000000000000)
        for k, v in (rig or {}).items():
            setattr(self.rig, k, v)
        self.uart = FakeUart(clock, self.rig)
        self.uart.echo = echo
        tmp = tempfile.mkdtemp()
        admin.RESULT = os.path.join(tmp, "result.json")
        settings.PATH = os.path.join(tmp, "settings.json")
        self.ssids = []
        self.radio = []
        self.ap = None
        self.slept = []
        self.end = None
        run = self

        def sleep_ms(ms):
            run.slept.append(int(ms))
            clock.t += int(ms)
            if at and clock.t >= at[0] * 1000:
                at[1](run)
            if clock.t > until_s * 1000:
                run.finish("timeout")

        class Pin:
            IN, OUT, PULL_UP, IRQ_FALLING = 0, 1, 2, 3

            def __init__(self, n, mode=0, pull=0, value=0):
                self.n, self.v = n, value

            def irq(self, handler, trigger):
                run.press = lambda: handler(self)

            def value(self, *a):
                if a:
                    self.v = a[0]
                    return None
                if self.n == config.PIN_SETUP:
                    return 0 if boot and clock.t > 1000 else 1
                return usb if self.n == config.PIN_USB else self.v

        class ADC:
            ATTN_11DB = 0

            def __init__(self, pin, atten=0):
                pass

            def read_uv(self):
                if crash:
                    raise OSError("adc")
                return 1900000

        class Timer:
            PERIODIC = 1

            def __init__(self, n):
                pass

            def init(self, period, mode, callback):
                run.leds = callback.__self__

            def deinit(self):
                pass

        class RTC:
            data = b""

            def memory(self, *a):
                if a:
                    RTC.data = a[0]
                    return None
                return RTC.data

        class WLAN:
            IF_STA, IF_AP, SEC_WPA2 = 0, 1, 3
            on = {}

            def __init__(self, i):
                self.i = i

            def active(self, *a):
                if a:
                    WLAN.on[self.i] = a[0]
                    run.radio.append((self.i, a[0]))
                return WLAN.on.get(self.i, False)

            def config(self, **k):
                if self.i == 1:
                    run.ap = k

            def ifconfig(self):
                return ("192.168.4.1",)

            def disconnect(self):
                pass

            def scan(self):
                return []

            def connect(self, ssid, pw):
                run.ssids.append(ssid)
                if wifi_error is True or ssid == wifi_error:
                    raise OSError("Wifi Internal Error")

            def isconnected(self):
                return True

        t = types.ModuleType("time")
        t.ticks_ms, t.ticks_add, t.ticks_diff = clock.ticks_ms, clock.ticks_add, clock.ticks_diff
        t.sleep_ms = sleep_ms
        t.sleep = lambda s: sleep_ms(s * 1000)
        m = types.ModuleType("machine")
        m.Pin, m.ADC, m.Timer, m.RTC = Pin, ADC, Timer, RTC
        m.UART = lambda *a, **k: self.uart
        m.DEEPSLEEP_RESET = 4
        m.reset_cause = lambda: 4 if woke else 1
        m.reset = lambda: self.finish("reset")
        m.deepsleep = lambda *a: self.finish(("sleep",) + a)
        n = types.ModuleType("network")
        n.WLAN = WLAN
        saved = {k: sys.modules.get(k) for k in ("time", "machine", "network")}
        query = sntp.query
        out = io.StringIO()
        try:
            sys.modules.update({"time": t, "machine": m, "network": n})
            sntp.query = lambda host: (1798300000000 + clock.t, clock.t)
            with open(os.path.join(FW, "main.py"), encoding="utf-8") as f:
                code = compile(f.read(), "main.py", "exec")
            with contextlib.redirect_stdout(out):
                try:
                    exec(code, {"__name__": "__main__"})
                except End:
                    pass
        finally:
            sntp.query = query
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.log = out.getvalue()

    def finish(self, how):
        self.end = how
        raise End


def once(f):
    done = []

    def g(run):
        if not done:
            done.append(1)
            f(run)
    return g


class MainTest(unittest.TestCase):
    def test_read_only(self):
        r = Run()
        self.assertEqual(r.leds.pg, READ)
        self.assertEqual(r.rig.writes, [])

    def test_write_once(self):
        r = Run(READ_ONLY=False, until_s=300)
        self.assertEqual([b[3] for _, b in r.rig.writes], [0x94, 0x95])

    def test_no_boot_wait_after_deepsleep(self):
        self.assertEqual(Run().slept[:60], [50] * 60)
        self.assertNotEqual(Run(woke=True).slept[:2], [50, 50])

    def task_run(self, reqs, **kw):
        """USB から要求を送る。reqs は [(秒, 要求), ...]。(Run, 返事の一覧) を返す。"""
        import json
        todo = list(reqs)
        real = admin.Console

        class Console(real):
            def __init__(self, adm, scan):
                self.admin, self.scan = adm, scan
                adm.stamp = lambda: sys.modules["time"].ticks_ms()

            def poll(self):
                while todo and self.admin.stamp() >= todo[0][0] * 1000:
                    self.handle(json.dumps(todo.pop(0)[1]))
        admin.Console = Console
        try:
            r = Run(**kw)
        finally:
            admin.Console = real
        return r, [json.loads(ln[len(admin.TAG):]) for ln in r.log.splitlines() if ln.startswith(admin.TAG)]

    def result(self):
        return settings.read_json(admin.RESULT)

    def test_calibrate_by_request(self):
        cal = {"op": "task", "task": "cal"}
        r, out = self.task_run([(150, cal), (200, {"op": "get"}), (250, cal), (1000, {"op": "get"})], READ_ONLY=False, until_s=1100)
        self.assertEqual(out[0], {"op": "task"})
        self.assertEqual((out[1]["task"], out[1]["busy"]), ("cal", True))
        self.assertIn("最中", out[2]["error"])
        c = self.result()["cal"]
        self.assertEqual((c["code"], c["reset"]), (0, True))
        self.assertLess(abs(c["residual"]), 30)
        self.assertEqual((out[3]["task"], out[3]["result"]["cal"]), (None, c))
        r, out = self.task_run([(150, cal)], until_s=400)                 # 書き込みがオフ
        self.assertIn("オン", out[0]["error"])
        self.assertEqual(r.rig.writes, [])

    def test_check_does_not_write(self):
        r, out = self.task_run([(150, {"op": "task", "task": "check"})], until_s=400)
        self.assertEqual(r.rig.writes, [])
        self.assertIn("off", self.result()["check"])

    def test_check_with_rig_off(self):
        r, out = self.task_run([(150, {"op": "task", "task": "check"})], until_s=500, rig={"power_on_at": 10 ** 9})
        self.assertEqual(self.result()["check"], {"code": 3})

    def test_save_is_refused_while_writing(self):
        v = settings.public(config)
        v["wifi"] = [{"s": "a", "p": "12345678"}]
        v["key"] = None
        r, out = self.task_run([(20, {"op": "set", "v": v})], READ_ONLY=False, until_s=100)
        self.assertIn("最中", out[0]["error"])
        r, out = self.task_run([(150, {"op": "set", "v": v})], READ_ONLY=False, until_s=400)
        self.assertEqual((out, r.end), ([{"op": "set"}], "reset"))
        self.assertEqual(settings.read_json(settings.PATH)["WIFI"], [["a", "12345678"]])

    def test_usb_answers_while_wifi_fails(self):
        r, out = self.task_run([(30, {"op": "get"})], wifi_error=True, until_s=100)
        self.assertEqual(out[0]["ntp"], "ntp.nict.jp")

    def test_resync(self):
        r = Run(READ_ONLY=False, until_s=3 * 3600)
        once_ = len(r.rig.writes)
        r = Run(READ_ONLY=False, RESYNC_H=1, until_s=3 * 3600)
        self.assertEqual(r.log.count("resync"), 2)
        self.assertGreater(len(r.rig.writes), once_)
        r = Run(READ_ONLY=False, RESYNC_H=1, until_s=3 * 3600, rig={"meters": {b"\x1c\x00": b"\x01"}})
        self.assertNotIn("resync", r.log)                 # 送信中は延ばす

    def setup_run(self, act=None, **kw):
        """設定モードの待ち受けを、時間だけ進む模擬に替えて動かす。"""
        import web
        real = web.Server.open

        def open_(s):
            s.connect()

            def accept():
                sys.modules["time"].sleep_ms(500)
                if act:
                    act(s)
                raise OSError("timeout")
            s.sock = types.SimpleNamespace(accept=accept, close=lambda: None)
            return True
        web.Server.open = open_
        try:
            return Run(**kw)
        finally:
            web.Server.open = real

    def test_setup_starts_without_wifi(self):
        r = self.setup_run(WIFI_SSID="", until_s=500)
        self.assertEqual(r.ap, {"ssid": "rigclock", "security": 3, "key": "rigclock", "max_clients": 1})
        self.assertEqual(r.leds.pg, (1, 0))
        self.assertEqual(r.uart.sent, [])

    def test_setup_ends_and_does_not_repeat(self):
        r = self.setup_run(WIFI_SSID="", until_s=3000)
        self.assertEqual(r.log.count("setup: join"), 1)
        ap = [on for i, on in r.radio if i == 1]
        self.assertEqual((ap[0], any(ap[1:])), (True, False))        # 終わったら親機を切り、入れ直さない

    def test_setup_by_button(self):
        self.assertNotIn("setup:", self.setup_run().log)
        for conf in ({}, {"WEB_UI": True, "WEB_KEY": "abcdef"}):
            r = self.setup_run(at=(60, once(lambda run: run.press())), until_s=1200, **conf)
            self.assertEqual(r.log.count("setup: join"), 1, conf)
            self.assertIn("setup: end", r.log)
            self.assertNotIn("stopped", r.log)

    def test_no_setup_on_battery(self):
        r = self.setup_run(WIFI_SSID="", usb=False)
        self.assertNotIn("setup:", r.log)
        self.assertEqual(r.end[0], "sleep")

    def phone(self, **kw):
        """設定モードに入って 5 秒後に、スマートフォンの時刻（無線機より 90 秒進んでいる）を送る。"""
        def act(s):
            t = s.clock.ticks_ms()
            if t > 8000 and not sent:
                sent.append(1)
                s.admin.ask("phone", s.phone_time({"task": "phone", "utc": PHONE + t, "at": t}))
        sent = []
        PHONE = 1798400000000
        return self.setup_run(act, **kw), PHONE

    def off(self, r, phone):
        return (phone + r.clock.t + 540 * 60000 - r.rig.local_ms()) % 86400000

    def test_phone_time_on_battery(self):
        r, phone = self.phone(usb=False, boot=True, READ_ONLY=False, WIFI_SSID="", until_s=3000)
        self.assertEqual([b[3] for _, b in r.rig.writes], [0x94, 0x95])
        self.assertIn(self.off(r, phone) // 100, (0, 863999))
        self.assertEqual(r.ssids, [])                          # ほかの無線LANは使わない
        self.assertEqual(r.end[0], "sleep")
        self.assertLess(r.clock.t, 200000)                     # 済んだら早めに眠る
        self.assertEqual([on for i, on in r.radio if i == 1][0], True)
        self.assertFalse(r.radio[-1][1])

    def test_phone_time_on_usb_stays_done(self):
        r, phone = self.phone(READ_ONLY=False, WIFI_SSID="", until_s=2000)
        self.assertEqual(len([1 for _, b in r.rig.writes if b[3] == 0x95]), 1)
        self.assertIn("setup: end", r.log)
        self.assertNotIn("stopped", r.log)
        self.assertIn("done=1", r.log.splitlines()[-1])

    def test_phone_needs_write_enabled(self):
        r = None
        with self.assertRaises(ValueError):
            admin.Admin(types.SimpleNamespace(READ_ONLY=True), None, None).ask("phone", (1, 1))

    def test_battery_setup_ends_by_itself(self):
        r = self.setup_run(usb=False, boot=True, until_s=3000)
        self.assertIn("setup: join", r.log)
        self.assertEqual(r.end[0], "sleep")
        self.assertLess(r.clock.t, 420000)
        self.assertNotIn("setup:", self.setup_run(usb=False, boot=True, woke=True).log)

    def test_other_model(self):
        rig = {"addr": 0x70, "model_id": 0x88}
        kw = dict(READ_ONLY=False, MODEL="IC-7100", RIG_ADDR=0x70, BAUD=9600)
        sub = Run(rig=dict(rig, subs=(0x0120, 0x0121, 0x0123)), **kw)
        self.assertEqual([b[2:4] for _, b in sub.rig.writes], [b"\x01\x20", b"\x01\x21"])
        self.assertIn("done=1", sub.log)
        for wrong in (dict(kw, MODEL="IC-7600"), dict(kw, MODEL="IC-7300")):      # 機種の選び間違いでは書かない
            r = Run(rig=dict(rig, subs=(0x0120, 0x0121, 0x0123)), **wrong)
            self.assertEqual(r.rig.writes, [])

    def test_saved_restarts_and_sets_again(self):
        def act(s):
            s.admin.reset()
        r = self.setup_run(act, WIFI_SSID="", until_s=500)
        self.assertEqual(r.end, "reset")

    def web_run(self, serve=None, **conf):
        import web
        calls = []

        class Server:
            def __init__(self, *a, **k):
                calls.append("new")

            def serve(self, seconds, usb):
                calls.append("serve")
                if serve:
                    serve()
                sys.modules["time"].sleep(seconds)
                return True

            def close(self):
                calls.append("close")

            def stop(self):
                calls.append("stop")

            def arm(self):
                calls.append("arm")
        saved, web.Server = web.Server, Server
        try:
            return Run(until_s=200, **conf), calls
        finally:
            web.Server = saved

    def test_web_only_when_enabled(self):
        r, calls = self.web_run()
        self.assertEqual(calls, [])
        r, calls = self.web_run(WEB_UI=True, WEB_KEY="abc")
        self.assertEqual(calls, [])
        self.assertIn("too short", r.log)
        r, calls = self.web_run(WEB_UI=True, WEB_KEY="abcdef")
        self.assertEqual(calls[:4], ["new", "close", "arm", "serve"])     # 時刻合わせを先に済ませる
        r, calls = self.web_run(WEB_UI=True, WEB_KEY="abcdef", usb=False)
        self.assertEqual(calls, [])                                # 電池では作りもしない
        self.assertEqual(r.end[0], "sleep")

    def test_web_error_does_not_stop(self):
        def bad():
            raise OSError("web")
        r, calls = self.web_run(serve=bad, WEB_UI=True, WEB_KEY="abcdef")
        self.assertNotIn("stopped", r.log)
        self.assertGreater(calls.count("serve"), 2)

    def test_no_reply_is_shown(self):
        # 起動してから一度も応答がない: 3 回点滅。線が抜けていても、送ったものは基板の中で戻る
        for rig in ({"only_e0": True}, {"power_on_at": 10 ** 12}):
            r = Run(rig=rig)
            self.assertEqual(r.leds.pg, E3)
            self.assertIn("no reply", r.log)
            self.assertEqual(r.rig.writes, [])

    def test_no_echo_is_shown(self):
        self.assertEqual(Run(echo=False).leds.pg, E4)

    def test_reply_clears_the_error(self):
        self.assertEqual(Run(rig={"power_on_at": 50000}, until_s=130).leds.pg, READ)

    def test_rig_off_after_reply_is_not_an_error(self):
        def off(run):
            run.rig.power_on_at = 10 ** 12
        r = Run(at=(60, off), until_s=200)
        self.assertIn("no reply", r.log)
        self.assertNotEqual(r.leds.pg, E3)

    def test_wifi_exception_does_not_stop(self):
        r = Run(wifi_error=True, until_s=200)
        self.assertNotIn("stopped", r.log)
        self.assertEqual(len(r.ssids), 3)            # MAX_FAILS 回であきらめる
        self.assertEqual(r.leds.pg, E2)
        r = Run(wifi_error=True, usb=False, until_s=200)
        self.assertEqual(r.end, ("sleep", 300000))   # 電池なら、あきらめて眠る

    def test_wifi_exception_tries_next_network(self):
        r = Run(wifi_error="test", WIFI_MORE=[("second", "")])
        self.assertEqual(r.ssids, ["test", "second"])
        self.assertEqual(r.leds.pg, READ)

    def test_unexpected_exception_recovers(self):
        r = Run(crash=True)
        self.assertIn("stopped", r.log)
        self.assertEqual(r.end, "reset")
        self.assertEqual(Run(crash=True, usb=False).end, ("sleep", 300000))


if __name__ == "__main__":
    unittest.main(verbosity=1)
