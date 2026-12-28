import datetime
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
sys.path.insert(0, HERE)

import civ
import clockset
import power
import sntp
from sim import FakeClock, FakeUart, RigSim

JST = 540


def ms(y, mo, d, h=0, mi=0, s=0, milli=0):
    """暦の値を 1970 年起点のミリ秒にする（時差は考えない）。"""
    dt = datetime.datetime(y, mo, d, h, mi, s) - datetime.datetime(1970, 1, 1)
    return (dt.days * 86400 + dt.seconds) * 1000 + milli


class Rigged:
    """試験 1 回ぶんの組み立て。local は装置が知る正しい現地時刻。"""

    def __init__(self, local, rig_local=None, my_addr=0xE1, **cfg):
        self.clock = FakeClock()
        self.rig = RigSim(self.clock, ms(2000, 1, 1, 0, 0, 30) if rig_local is None else rig_local)
        self.uart = FakeUart(self.clock, self.rig)
        self.logs = []
        self.bus = clockset.Bus(self.uart, self.clock, 0x94, my_addr, 19200,
                                lambda: 128, self.logs.append)
        self._utc0 = local - JST * 60000
        self._t0 = self.clock.t
        self.cfg = {
            "model": clockset.MODELS["IC-7300"],
            "utc_offset_min": JST,
            "read_only": False,
            "write_utc_offset": False,
            "detect_timeout_s": 120,
        }
        self.cfg.update(cfg)

    def now_ms(self):
        return self._utc0 + (self.clock.t - self._t0)

    def true_local(self):
        return civ.local_fields(self.now_ms(), JST)

    def run(self):
        return clockset.run(self.cfg, self.bus, self.now_ms)

    def write_kinds(self):
        return [body[3] for _, body in self.rig.writes]


class CivTest(unittest.TestCase):
    def test_bcd(self):
        for n in range(100):
            self.assertEqual(civ.from_bcd(civ.to_bcd(n)), n)
        self.assertEqual(civ.to_bcd(26), 0x26)
        self.assertRaises(ValueError, civ.from_bcd, 0x9A)
        self.assertRaises(ValueError, civ.to_bcd, 100)

    def test_frames_match_design_doc(self):
        self.assertEqual(civ.hexstr(civ.build(0x94, 0xE0, b"\x19\x00")), "FE FE 94 E0 19 00 FD")
        self.assertEqual(civ.hexstr(civ.build(0x94, 0xE0, b"\x1a\x05\x00\x94" + civ.encode_date(2026, 12, 24))),
                         "FE FE 94 E0 1A 05 00 94 20 26 12 24 FD")
        self.assertEqual(civ.hexstr(civ.build(0x94, 0xE0, b"\x1a\x05\x00\x95" + civ.encode_time(21, 37))),
                         "FE FE 94 E0 1A 05 00 95 21 37 FD")
        self.assertEqual(civ.hexstr(b"\x1a\x05\x00\x96" + civ.encode_offset(540)), "1A 05 00 96 09 00 00")
        self.assertEqual(civ.hexstr(civ.encode_offset(-210)), "03 30 01")

    def test_decode_checks(self):
        self.assertEqual(civ.decode_date(b"\x20\x26\x12\x24"), (2026, 12, 24))
        for bad in (b"\x19\x99\x12\x24", b"\x21\x00\x01\x01", b"\x20\x26\x13\x01", b"\x20\x26\x00\x10",
                    b"\x20\x26\x12\x32", b"\x20\x26\x12", b"\x20\x2a\x12\x24"):
            self.assertRaises(ValueError, civ.decode_date, bad)
        self.assertEqual(civ.decode_time(b"\x23\x59"), (23, 59))
        for bad in (b"\x24\x00", b"\x12\x60", b"\x12", b"\x1a\x00"):
            self.assertRaises(ValueError, civ.decode_time, bad)

    def test_parser(self):
        p = civ.Parser()
        a = civ.build(0xE1, 0x94, b"\xfb")
        b = civ.build(0x00, 0x94, b"\x00\x00\x00\x07\x00\x00")
        stream = b"\x00\x12" + a + b"\xfe" + b + a[:3]
        got = []
        for i in range(len(stream)):          # 1 バイトずつ届いても同じ結果になる
            got += p.feed(stream[i:i + 1])
        got += p.feed(a[3:])
        self.assertEqual(got, [(0xE1, 0x94, b"\xfb"), (0x00, 0x94, b"\x00\x00\x00\x07\x00\x00"),
                               (0xE1, 0x94, b"\xfb")])
        # 衝突の合図（FC）が入ったフレームは捨てる
        self.assertEqual(civ.Parser().feed(b"\xfe\xfe\xe1\x94\xfc\xfd"), [])
        # 長すぎる並びは捨てる
        self.assertEqual(civ.Parser().feed(b"\xfe\xfe" + bytes(200) + b"\xfd"), [])

    def test_local_fields_against_datetime(self):
        rnd = random.Random(1)
        for _ in range(2000):
            t = rnd.randrange(ms(2000, 1, 1), ms(2100, 1, 1))
            off = rnd.choice((0, 540, -300, 345))
            dt = datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=t + off * 60000)
            self.assertEqual(civ.local_fields(t, off),
                             (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, dt.microsecond // 1000))
        self.assertEqual(civ.local_fields(ms(2026, 12, 25, 16, 40, 45), 540)[:6], (2026, 12, 26, 1, 40, 45))
        self.assertEqual(civ.local_fields(ms(2028, 2, 28, 15, 0, 0), 540)[:3], (2028, 2, 29))


class SntpTest(unittest.TestCase):
    def query(self, trips):
        """往復の時間（行き、帰り）を並べて query を動かす。None は応答なし。サーバーの時刻は ticks + 10**12。"""
        import socket
        import time
        from unittest import mock
        t = [5000]
        left = list(trips)

        class Sock:
            def settimeout(self, s):
                pass

            def sendto(self, p, a):
                pass

            def close(self):
                pass

            def recv(sock, n):
                trip = left.pop(0)
                if trip is None:
                    raise OSError("timeout")
                t[0] += trip[0]
                data = self.reply(10 ** 12 + t[0])
                t[0] += trip[1]
                return data
        with mock.patch.object(socket, "socket", lambda *a: Sock()), \
                mock.patch.object(socket, "getaddrinfo", lambda *a: [(0, 0, 0, 0, ("x", 123))]), \
                mock.patch.object(time, "ticks_ms", lambda: t[0], create=True), \
                mock.patch.object(time, "ticks_diff", lambda a, b: a - b, create=True), \
                mock.patch.object(time, "sleep_ms", lambda ms: t.__setitem__(0, t[0] + ms), create=True):
            utc, at = sntp.query("x")
        return utc - (10 ** 12 + at)

    def test_fastest_reply_is_used(self):
        self.assertLessEqual(abs(self.query([(300, 20), (5, 5), (10, 200), (40, 10)])), 1)
        self.assertEqual(sntp.last_rtt, 10)
        self.assertLessEqual(abs(self.query([(8, 8), None])), 1)
        self.assertRaises(OSError, self.query, [None])

    def reply(self, unix_ms, li_vn_mode=0x24, stratum=1):
        p = bytearray(48)
        p[0] = li_vn_mode
        p[1] = stratum
        secs = unix_ms // 1000 + sntp.NTP_DELTA
        frac = ((unix_ms % 1000) << 32) // 1000
        p[40:44] = (secs & 0xFFFFFFFF).to_bytes(4, "big")
        p[44:48] = frac.to_bytes(4, "big")
        return bytes(p)

    def test_parse(self):
        t = ms(2026, 12, 25, 16, 40, 45, 678)
        self.assertLessEqual(abs(sntp.parse(self.reply(t)) - t), 1)
        t = ms(2040, 6, 1, 0, 0, 0, 5)       # 2036 年の桁あふれの後
        self.assertLessEqual(abs(sntp.parse(self.reply(t)) - t), 1)
        self.assertEqual(sntp.request_packet()[0], 0x23)
        self.assertEqual(len(sntp.request_packet()), 48)

    def test_reject(self):
        t = ms(2026, 12, 25)
        self.assertRaises(ValueError, sntp.parse, self.reply(t)[:40])
        self.assertRaises(ValueError, sntp.parse, self.reply(t, li_vn_mode=0x23))   # サーバーの応答でない
        self.assertRaises(ValueError, sntp.parse, self.reply(t, li_vn_mode=0xE4))   # 同期していない
        self.assertRaises(ValueError, sntp.parse, self.reply(t, stratum=0))
        self.assertRaises(ValueError, sntp.parse, bytes(48))


class RunTest(unittest.TestCase):
    def test_normal(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45, 300))
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.write_kinds(), [0x94, 0x95])
        self.assertEqual(r.rig.writes[0][1], b"\x1a\x05\x00\x94\x20\x26\x12\x26")
        self.assertEqual(r.rig.writes[1][1], b"\x1a\x05\x00\x95\x01\x41")
        # 無線機の時計と正しい時刻の差
        y, mo, d, h, mi, s, milli = r.true_local()
        diff = r.rig.local_ms() - ms(y, mo, d, h, mi, s, milli)
        self.assertLess(abs(diff), 50, diff)
        # 最初のフレームは日付の読み出し
        self.assertEqual(civ.hexstr(r.uart.sent[0]), "FE FE 94 E1 1A 05 00 94 FD")

    def test_read_only_writes_nothing(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45), read_only=True)
        self.assertEqual(r.run(), clockset.READ_ONLY_OK)
        self.assertEqual(r.rig.writes, [])
        self.assertTrue(all(len(f) <= 9 for f in r.uart.sent))   # 読み出しのフレームだけ

    def test_rig_powers_on_late(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.power_on_at = r.clock.t + 15000
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.rig.fields()[:3], (2026, 12, 26))

    def test_no_echo_stops_without_writing(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.uart.echo = False
        self.assertEqual(r.run(), clockset.E_NO_ECHO)
        self.assertEqual(r.rig.writes, [])
        self.assertEqual(len(r.uart.sent), 5)

    def test_rig_never_answers(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.power_on_at = 10 ** 12
        self.assertEqual(r.run(), clockset.E_NO_RIG)
        self.assertEqual(r.rig.writes, [])
        self.assertLess(r.clock.t, 130000)

    def test_rig_ignores_address_e1(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.only_e0 = True
        self.assertEqual(r.run(), clockset.E_NO_RIG)
        r = Rigged(ms(2026, 12, 26, 1, 40, 45), my_addr=0xE0)
        r.rig.only_e0 = True
        self.assertEqual(r.run(), clockset.DONE)

    def test_wrong_model_is_not_written(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.model_id = 0xA2
        self.assertEqual(r.run(), clockset.E_CHECK)
        self.assertEqual(r.rig.writes, [])

    def test_bad_date_reply_is_not_written(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.bad_date = True
        self.assertEqual(r.run(), clockset.E_CHECK)
        self.assertEqual(r.rig.writes, [])

    def test_ng_stops_after_three_tries(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.ng_writes = True
        self.assertEqual(r.run(), clockset.E_WRITE)
        self.assertEqual(r.write_kinds(), [0x94, 0x94, 0x94])

    def test_no_reply_to_write_stops(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.silent_writes = True
        self.assertEqual(r.run(), clockset.E_WRITE)
        self.assertEqual(r.write_kinds(), [0x94, 0x94, 0x94])

    def test_date_already_right(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45), rig_local=ms(2026, 12, 26, 1, 33, 0))
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.write_kinds(), [0x95])

    def test_collision_is_retried(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.uart.corrupt_echo = 2
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.rig.fields()[:5], r.true_local()[:5])

    def test_other_frames_are_ignored(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45))
        r.rig.transceive = True
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.rig.fields()[:5], r.true_local()[:5])

    def test_started_at_2359_waits_for_new_day(self):
        r = Rigged(ms(2026, 12, 31, 23, 59, 20))
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.rig.writes[0][1], b"\x1a\x05\x00\x94\x20\x27\x01\x01")
        self.assertEqual(r.rig.writes[1][1], b"\x1a\x05\x00\x95\x00\x01")
        self.assertEqual(r.rig.fields()[:5], r.true_local()[:5])

    def test_midnight_between_date_and_time(self):
        # 23:58:59.95 に始まると、時刻の書き込みは 00:00 になる。日付は読み戻しで直る
        r = Rigged(ms(2026, 12, 26, 23, 58, 59, 950))
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.write_kinds(), [0x94, 0x95, 0x94])
        self.assertEqual(r.rig.fields()[:5], r.true_local()[:5])
        self.assertEqual(r.rig.fields()[:3], (2026, 12, 27))

    def test_utc_offset_option(self):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45), write_utc_offset=True)
        self.assertEqual(r.run(), clockset.DONE)
        self.assertEqual(r.rig.writes[-1][1], b"\x1a\x05\x00\x96\x09\x00\x00")

    def test_many_start_times(self):
        rnd = random.Random(7)
        worst = 0
        for _ in range(300):
            start = rnd.randrange(ms(2026, 1, 1), ms(2030, 1, 1))
            rig_start = rnd.randrange(ms(2000, 1, 1), ms(2099, 12, 1))
            r = Rigged(start, rig_local=rig_start)
            self.assertEqual(r.run(), clockset.DONE, r.logs)
            y, mo, d, h, mi, s, milli = r.true_local()
            diff = r.rig.local_ms() - ms(y, mo, d, h, mi, s, milli)
            worst = max(worst, abs(diff))
            self.assertLess(abs(diff), 50, (start, diff))
        print("worst clock error in simulation: %d ms" % worst)



class CalibrateTest(unittest.TestCase):
    """秒の較正。"""

    def make(self, keep=False, delay=0, rig_local=None, lead=0, start=None):
        r = Rigged(ms(2026, 12, 26, 1, 40, 45, 300) if start is None else start,
                   rig_local=rig_local, write_lead_ms=lead)
        r.rig.keep_seconds = keep
        r.rig.apply_delay_ms = delay
        return r

    def true_diff(self, r):
        y, mo, d, h, mi, s, milli = r.true_local()
        return ms(y, mo, d, h, mi, s, milli) - r.rig.local_ms()

    def test_edge_offset(self):
        for late in (-20000, -300, 0, 300, 12345):
            r = self.make(rig_local=ms(2026, 12, 26, 1, 40, 45, 300) - late)
            got = clockset.minute_edge_offset(r.cfg, r.bus, r.now_ms)
            self.assertLess(abs(got - late), 50, (late, got))

    def test_seconds_reset(self):
        for start in (0, 7, 29, 31, 55):
            r = self.make(start=ms(2026, 12, 26, 1, 40, start))
            self.assertEqual(clockset.calibrate(r.cfg, r.bus, r.now_ms), clockset.DONE, r.logs)
            self.assertIn("calibrate: seconds are reset by a time write", r.logs)
            self.assertLess(abs(self.true_diff(r)), 50)

    def test_seconds_kept(self):
        r = self.make(keep=True, rig_local=ms(2026, 12, 26, 1, 40, 32))
        self.assertEqual(clockset.calibrate(r.cfg, r.bus, r.now_ms), clockset.DONE, r.logs)
        self.assertIn("calibrate: seconds are NOT reset by a time write", r.logs)
        self.assertFalse([x for x in r.logs if "WRITE_LEAD_MS" in x])

    def test_values_for_the_page(self):
        r = self.make(delay=400)
        out = {}
        clockset.calibrate(r.cfg, r.bus, r.now_ms, out)
        self.assertEqual((out["reset"], out["lead"]), (True, out["residual"]))
        self.assertLess(abs(out["residual"] - 400), 20)

    def test_whole_offset(self):
        for late in (-3 * 3600000, -90000, -700, 0, 700, 45000, 5 * 3600000):
            r = self.make(rig_local=ms(2026, 12, 26, 1, 40, 45, 300) - late)
            self.assertLess(abs(clockset.clock_offset(r.cfg, r.bus, r.now_ms) - late), 20, late)
            self.assertEqual(r.rig.writes, [])

    def test_lead_corrects_delay(self):
        r = self.make(delay=400)
        clockset.calibrate(r.cfg, r.bus, r.now_ms)
        line = [x for x in r.logs if "WRITE_LEAD_MS" in x][0]
        lead = int(line.split("=")[1])
        self.assertLess(abs(lead - 400), 50, lead)
        r = self.make(delay=400, lead=lead)
        self.assertEqual(r.run(), clockset.DONE)
        self.assertLess(abs(self.true_diff(r)), 50)


class PowerTest(unittest.TestCase):
    """電源まわりの判断（power.py）。"""

    def test_battery_voltage(self):
        # 220 kΩ と 220 kΩ で半分にした 2.05 V は、電池の 4.1 V
        self.assertEqual(power.battery_mv(2050000), 4100)
        self.assertEqual(power.battery_mv(1750000, 2.0), 3500)

    def test_leds_on_usb(self):
        self.assertEqual(power.leds(True, 4180), (True, False))     # 満充電: 緑
        self.assertEqual(power.leds(True, 3900), (False, False))    # 充電中: どちらも消灯
        self.assertEqual(power.leds(True, 3400), (False, True))     # 要充電: 赤

    def test_leds_on_battery(self):
        self.assertEqual(power.leds(False, 4180), (False, False))   # 電池だけのときは緑を点けない
        self.assertEqual(power.leds(False, 3600), (False, True))
        self.assertEqual(power.leds(False, 3650), (False, False))
        self.assertEqual(power.leds(False, 3650, was_low=True), (False, True))    # 戻りの幅の内側
        self.assertEqual(power.leds(False, 3750, was_low=True), (False, False))

    def test_full_is_kept_until_recharge(self):
        # 充電 IC は充電を止めた後、電池が約 3.95 V に下がるまで再充電しない。そのあいだ緑を保つ
        self.assertEqual(power.leds(True, 4100), (True, False))
        self.assertEqual(power.leds(True, 4000), (False, False))
        self.assertEqual(power.leds(True, 4000, was_full=True), (True, False))
        self.assertEqual(power.leds(True, 3850, was_full=True), (False, False))
        self.assertEqual(power.leds(False, 4000, was_full=True), (False, False))  # USB を外すと消える

    def test_leds_off_without_battery_setting(self):
        # 電池をつながずに使う設定では、充電 IC の電圧（約 4.2 V）を読んでも緑を点けない
        self.assertEqual(power.leds(True, 4200, have_battery=False), (False, False))
        self.assertEqual(power.leds(True, 3000, have_battery=False), (False, False))

    def test_no_battery_is_not_low(self):
        self.assertEqual(power.leds(True, 0), (False, False))
        self.assertEqual(power.leds(False, 1500), (False, False))

    def test_plan_with_key(self):
        P = power.plan
        # 電池で待機中、無線機は切れている: 眠って合図を待つ
        self.assertEqual(P(False, False, False), (power.ACT_SLEEP_WAIT, False, 0))
        # 無線機の電源が入った: 時刻合わせ
        self.assertEqual(P(False, True, False), (power.ACT_SET, False, 0))
        # 合わせ終えて、まだ電源が入っている: ときどき起きて、切れるのを待つ
        self.assertEqual(P(False, True, True), (power.ACT_SLEEP_POLL, True, 0))
        # 電源が切れた: 済みの印を消して、次の合図を待つ
        self.assertEqual(P(False, False, True), (power.ACT_SLEEP_WAIT, False, 0))
        # USB 給電中は眠らない
        self.assertEqual(P(True, False, False), (power.ACT_STAY, False, 0))
        self.assertEqual(P(True, True, True), (power.ACT_STAY, True, 0))
        self.assertEqual(P(True, True, False), (power.ACT_SET, False, 0))

    def test_plan_without_key(self):
        P = power.plan
        # KEY の線がないと、切れているあいだも一定時間ごとに見に行く
        self.assertEqual(P(False, False, False, have_key=False), (power.ACT_SLEEP_POLL, False, 0))
        self.assertEqual(P(False, True, False, have_key=False), (power.ACT_SET, False, 0))
        self.assertEqual(P(False, True, True, have_key=False), (power.ACT_SLEEP_POLL, True, 0))

    def test_give_up_after_failures(self):
        done, fails = False, 0
        for _ in range(3):
            act, done, fails = power.plan(False, True, done, fails, 3)
            self.assertEqual(act, power.ACT_SET)
            done, fails = power.after_set(False, done, fails)
        # 3 回続けて失敗したら、無線機の電源が切れるまでやめる
        self.assertEqual(power.plan(False, True, done, fails, 3), (power.ACT_SLEEP_POLL, False, 3))
        # 電源が切れると数え直す
        self.assertEqual(power.plan(False, False, done, fails, 3), (power.ACT_SLEEP_WAIT, False, 0))
        self.assertEqual(power.after_set(True, False, 2), (True, 0))

    def test_one_power_cycle(self):
        # 電源を入れて 1 回合わせ、切って、もう一度入れると、また 1 回だけ合わせる
        done, fails, sets = False, 0, 0
        for rig_on in [False, True, True, True, False, False, True, True]:
            act, done, fails = power.plan(False, rig_on, done, fails)
            if act == power.ACT_SET:
                sets += 1
                done, fails = power.after_set(True, done, fails)
        self.assertEqual(sets, 2)

    def test_state_bytes(self):
        for state in [(False, 0, False), (True, 0, True), (False, 3, False), (True, 2, True)]:
            self.assertEqual(power.unpack(power.pack(*state)), state)
        self.assertEqual(power.unpack(b""), (False, 0, False))        # 電源を入れた直後
        self.assertEqual(power.unpack(b"\x00\x01\x02\x03"), (False, 0, False))
        self.assertEqual(power.unpack(None), (False, 0, False))


if __name__ == "__main__":
    unittest.main(verbosity=1)
