# メーター画面を PC で試す。模擬の無線機の値が動く。無線機も装置も要らない。
# 実行: python3 tests/web_demo.py → http://localhost:8073/ を開き、合言葉 himitsu73
# 設定モードの画面は python3 tests/web_demo.py setup
import os
import sys
import tempfile
import time
sys.path.insert(0, "firmware")
sys.path.insert(0, "tests")
import math

import admin
import clockset
import config
import settings
import web
from sim import FakeClock, FakeUart, RigSim


def b4(n):
    n = max(0, min(255, int(n)))
    return bytes((n // 100, (n // 10 % 10) << 4 | n % 10))


class Rig(RigSim):
    def handle(self, to, frm, body):
        t = time.time() % 1000
        tx = int(t / 8) % 2
        w = math.sin(t * 2)
        self.meters = {
            b"\x1c\x00": bytes((tx,)), b"\x03": b"\x00\x40\x07\x07\x00", b"\x04": b"\x01\x01", b"\x1a\x06": b"\x01\x01",
            b"\x15\x02": b4(120 + 60 * w), b"\x15\x11": b4(180 + 20 * w), b"\x15\x12": b4(35 + 10 * w),
            b"\x15\x13": b4(45 + 20 * w), b"\x15\x14": b4(50 * tx), b"\x15\x15": b4(154), b"\x15\x16": b4(136 if tx else 9)}
        return RigSim.handle(self, to, frm, body)


class RealClock:
    ticks_ms = staticmethod(lambda: int(time.monotonic() * 1000))
    ticks_add = staticmethod(lambda a, b: a + b)
    ticks_diff = staticmethod(lambda a, b: a - b)
    sleep_ms = staticmethod(lambda ms: time.sleep(ms / 1000))


class WLAN:
    IF_STA, IF_AP, SEC_WPA2 = 0, 1, 3

    def __init__(self, i):
        pass

    def active(self, *a):
        return True

    def config(self, **k):
        pass

    def scan(self):
        return [(b"ie-2g", b"", 1, -40), (b"sample-2g", b"", 6, -70)]

    def isconnected(self):
        return True

    def ifconfig(self):
        return ("localhost:8073",)


class Net:
    WLAN = WLAN
    hostname = staticmethod(lambda name: None)


fake = FakeClock()
bus = clockset.Bus(FakeUart(fake, Rig(fake, 1000000000000)), fake, 0x94, 0xE1, 19200, lambda: 1, print)
settings.PATH = os.path.join(tempfile.mkdtemp(), "settings.json")
config.WIFI_SSID, config.WIFI_PASSWORD, config.WEB_KEY, config.WEB_UI = "ie-5g", "himitsu-pass", "himitsu73", True
seconds = [int(a) for a in sys.argv[1:] if a.isdigit()]


def reset():
    with open(settings.PATH) as f:
        print("saved:", f.read())


admin.RESULT = os.path.join(os.path.dirname(settings.PATH), "result.json")
adm = admin.Admin(config, reset, print)
now = int(time.time() * 1000)
adm.state = {"rig": True, "mv": 3950, "code": 0}
adm.result = {"set": now - 86400000, "check": {"at": now - 60000, "off": 640, "day": 640},
              "cal": {"at": now - 3600000, "code": 0, "reset": True, "residual": 85, "lead": 85}}


def usb():
    """頼まれた測定を、すぐ終わったことにする。"""
    if adm.task == "check":
        adm.checked(int(time.time() * 1000), 700)
        adm.task = None
    if adm.task == "phone":
        print("phone minus pc: %d ms" % (adm.phone[0] - (time.time() * 1000 - (RealClock.ticks_ms() - adm.phone[1]))))
        adm.state["code"] = 0
        adm.task = None
    return True


if "setup" in sys.argv:
    config.READ_ONLY = "write" not in sys.argv
    s = web.Setup(RealClock, Net, "firmware/setup.html", print, adm, 8073)
else:
    s = web.Server(bus, RealClock, Net, [], "himitsu73", "rigclock", "firmware/index.html", print, 8073, admin=adm)
s.serve(seconds[0] if seconds else 3600, usb)
