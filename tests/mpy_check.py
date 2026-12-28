# MicroPython（PC 用）で手順の本体を動かす確認。実行: micropython tests/mpy_check.py
import sys
sys.path.insert(0, "firmware")
sys.path.insert(0, "tests")

import civ
import clockset
import power
import sntp
from sim import FakeClock, FakeUart, RigSim, days_from_civil

JST = 540


def ms(y, mo, d, h=0, mi=0, s=0, milli=0):
    return ((days_from_civil(y, mo, d) * 24 + h) * 60 + mi) * 60000 + s * 1000 + milli


def setup(local, my_addr=0xE1, read_only=False):
    clock = FakeClock()
    rig = RigSim(clock, ms(2000, 1, 1, 0, 0, 30))
    uart = FakeUart(clock, rig)
    logs = []
    bus = clockset.Bus(uart, clock, 0x94, my_addr, 19200, lambda: 128, logs.append)
    utc0 = local - JST * 60000
    t0 = clock.t
    cfg = {"model": clockset.MODELS["IC-7300"], "utc_offset_min": JST, "read_only": read_only,
           "write_utc_offset": False, "detect_timeout_s": 120}
    return cfg, bus, rig, uart, logs, (lambda: utc0 + clock.t - t0)


n = 0

def check(cond, what):
    global n
    n += 1
    if not cond:
        raise AssertionError(what)


check(civ.hexstr(civ.build(0x94, 0xE0, b"\x1a\x05\x00\x94" + civ.encode_date(2026, 12, 24)))
      == "FE FE 94 E0 1A 05 00 94 20 26 12 24 FD", "date frame")
check(civ.local_fields(ms(2026, 12, 25, 16, 40, 45), 540)[:6] == (2026, 12, 26, 1, 40, 45), "local time")
check(civ.local_fields(ms(2028, 2, 28, 15, 0, 0), 540)[:3] == (2028, 2, 29), "leap day")

p = bytearray(48)
p[0] = 0x24
p[1] = 1
secs = ms(2026, 12, 25, 16, 40, 45) // 1000 + sntp.NTP_DELTA
p[40] = (secs >> 24) & 0xFF
p[41] = (secs >> 16) & 0xFF
p[42] = (secs >> 8) & 0xFF
p[43] = secs & 0xFF
p[44] = 0x80
check(sntp.parse(bytes(p)) == ms(2026, 12, 25, 16, 40, 45, 500), "ntp parse")

cfg, bus, rig, uart, logs, now = setup(ms(2026, 12, 26, 1, 40, 45, 300))
check(clockset.run(cfg, bus, now) == clockset.DONE, "normal run")
check(rig.fields()[:6] == civ.local_fields(now(), JST)[:6], "rig clock after run")
check([b[3] for _, b in rig.writes] == [0x94, 0x95], "writes")

cfg, bus, rig, uart, logs, now = setup(ms(2026, 12, 26, 1, 40, 45), read_only=True)
check(clockset.run(cfg, bus, now) == clockset.READ_ONLY_OK, "read only")
check(rig.writes == [], "read only writes nothing")

cfg, bus, rig, uart, logs, now = setup(ms(2026, 12, 31, 23, 59, 20))
check(clockset.run(cfg, bus, now) == clockset.DONE, "23:59 run")
check(rig.fields()[:5] == (2027, 1, 1, 0, 1), "new year")

cfg, bus, rig, uart, logs, now = setup(ms(2026, 12, 26, 1, 40, 45))
uart.echo = False
check(clockset.run(cfg, bus, now) == clockset.E_NO_ECHO, "no echo")

cfg, bus, rig, uart, logs, now = setup(ms(2026, 12, 26, 1, 40, 45))
rig.model_id = 0xA2
check(clockset.run(cfg, bus, now) == clockset.E_CHECK and rig.writes == [], "wrong model")

cfg, bus, rig, uart, logs, now = setup(ms(2026, 12, 26, 1, 40, 45))
rig.ng_writes = True
check(clockset.run(cfg, bus, now) == clockset.E_WRITE, "ng")

# 電源まわりの判断
check(power.battery_mv(2050000) == 4100, "battery mv")
check(power.leds(True, 4180) == (True, False), "full on usb")
check(power.leds(False, 3400) == (False, True), "low on battery")
check(power.plan(False, False, False) == (power.ACT_SLEEP_WAIT, False, 0), "wait")
check(power.plan(False, True, False) == (power.ACT_SET, False, 0), "set")
check(power.plan(False, True, True) == (power.ACT_SLEEP_POLL, True, 0), "poll")
check(power.plan(True, True, True) == (power.ACT_STAY, True, 0), "stay")
check(power.plan(False, False, False, have_key=False) == (power.ACT_SLEEP_POLL, False, 0), "no key")
check(power.unpack(power.pack(True, 2, True)) == (True, 2, True), "state bytes")
check(power.unpack(b"") == (False, 0, False), "empty state")

# 設定（MicroPython での json とファイルの扱い）
import json
import os

import admin
import config
import settings
settings.PATH = "/tmp/mpy-settings.json"
admin.RESULT = "/tmp/mpy-result.json"
for path in (settings.PATH, admin.RESULT):
    try:
        os.remove(path)
    except OSError:
        pass
adm = admin.Admin(config, lambda: None, print)
v = settings.public(config)
v["wifi"] = [{"s": "テスト’s Phone", "p": "new-pass-9"}]
v["key"] = "abcdef"
v["lead"] = -50
adm.save(json.loads(json.dumps(v)))
check(settings.load(config, print) and config.WIFI_MORE == [("テスト’s Phone", "new-pass-9")] and settings.rig_addr(config) == 0x94 and config.WRITE_LEAD_MS == -50, "settings")
v["ntp"] = "a b"
try:
    adm.save(v)
    check(False, "bad ntp")
except ValueError:
    check(True, "bad ntp")
adm.was_set(1700000000000)
adm.checked(1700000000000 + 86400000, 640)
check(admin.Admin(config, None, print).result["check"]["day"] == 640, "result file")

print("micropython", sys.version, "checks passed:", n)
