# 試験用の模擬の時計、UART、無線機。PC の Python で動かす。
import civ


def days_from_civil(y, m, d):
    # (年, 月, 日) を 1970-01-01 からの日数にする
    y -= 1 if m <= 2 else 0
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


class FakeClock:
    def __init__(self):
        self.t = 1000

    def ticks_ms(self):
        return self.t

    def ticks_add(self, a, b):
        return a + b

    def ticks_diff(self, a, b):
        return a - b

    def sleep_ms(self, ms):
        self.t += max(0, ms)


class RigSim:
    """IC-7300 のふりをする。時計は模擬の時間で進む。"""

    def __init__(self, clock, local_ms, addr=0x94, model_id=0x94):
        self.clock = clock
        self.addr = addr
        self.model_id = model_id
        self._base = local_ms          # 無線機の時計（現地時刻のミリ秒）
        self._at = clock.t
        self.subs = (0x0094, 0x0095, 0x0096)   # 日付、時刻、UTC オフセットの番号（BCD の並びのまま）
        self.power_on_at = 0           # この時刻までは応答しない
        self.ng_writes = False         # 書き込みを NG で返す
        self.silent_writes = False     # 書き込みに応答しない
        self.bad_date = False          # BCD でない日付を返す
        self.only_e0 = False           # 送信元が E0 のときだけ応答する
        self.transceive = False        # 応答の前に、無関係なフレームを流す
        self.keep_seconds = False      # 時刻を書いても秒が戻らない無線機
        self.apply_delay_ms = 0        # 時刻の書き込みが反映されるまでの遅れ
        self.meters = {}               # メーターなどの読み出し: 本体 → 応答のデータ
        self.writes = []               # (模擬の時刻, 本体)
        self.requests = []

    def local_ms(self):
        return self._base + (self.clock.t - self._at)

    def fields(self):
        return civ.local_fields(self.local_ms(), 0)

    def _set(self, local_ms):
        self._base = local_ms
        self._at = self.clock.t

    def handle(self, to, frm, body):
        """受け取ったフレームへの応答（バイト列）を返す。応答しないときは b""。"""
        if to != self.addr or self.clock.t < self.power_on_at:
            return b""
        if self.only_e0 and frm != 0xE0:
            return b""
        self.requests.append(body)
        out = b""
        if self.transceive:
            out += civ.build(0x00, self.addr, b"\x00\x00\x00\x07\x00\x00")
        y, mo, d, h, mi, s, ms = self.fields()
        day_ms = 86400000
        now = self.local_ms()
        if body in self.meters:
            return out + civ.build(frm, self.addr, body + self.meters[body])
        if body == b"\x19\x00":
            return out + civ.build(frm, self.addr, b"\x19\x00" + bytes((self.model_id,)))
        if body[:2] == b"\x1a\x05" and len(body) >= 4:
            sub = body[2] << 8 | body[3]
            data = body[4:]
            if sub == self.subs[0]:
                if not data:
                    payload = b"\x99\xff\x12\x24" if self.bad_date else civ.encode_date(y, mo, d)
                    return out + civ.build(frm, self.addr, body[:4] + payload)
                return out + self._write(frm, body, lambda: self._set_date(data, now))
            if sub == self.subs[1]:
                if not data:
                    return out + civ.build(frm, self.addr, body[:4] + civ.encode_time(h, mi))
                return out + self._write(frm, body, lambda: self._set_time(data, now))
            if sub == self.subs[2] and data:
                return out + self._write(frm, body, lambda: None)
        return out + civ.build(frm, self.addr, bytes((civ.NG,)))

    def _write(self, frm, body, apply):
        self.writes.append((self.clock.t, body))
        if self.silent_writes:
            return b""
        if self.ng_writes:
            return civ.build(frm, self.addr, bytes((civ.NG,)))
        try:
            apply()
        except ValueError:
            return civ.build(frm, self.addr, bytes((civ.NG,)))
        return civ.build(frm, self.addr, bytes((civ.OK,)))

    def _set_date(self, data, now):
        y, mo, d = civ.decode_date(data)
        days = days_from_civil(y, mo, d)
        self._set(days * 86400000 + now % 86400000)

    def _set_time(self, data, now):
        h, mi = civ.decode_time(data)
        # 秒が 0 に戻るかは実機で未確認なので、両方の動きを試せるようにする
        keep = now % 60000 if self.keep_seconds else 0
        self._set(now - now % 86400000 + h * 3600000 + mi * 60000 + keep - self.apply_delay_ms)


class FakeUart:
    """1 本線のバス。送ったものが自分に戻り、無線機の応答が少し遅れて届く。"""

    def __init__(self, clock, rig, baud=19200):
        self.clock = clock
        self.rig = rig
        self.baud = baud
        self.echo = True
        self.corrupt_echo = 0      # 最初の n 回は送信がこわれる（衝突）
        self._q = []               # (届く時刻, バイト)
        self.sent = []

    def _push(self, at, data):
        for i, b in enumerate(data):
            self._q.append((at + i * 10000 // self.baud, b))

    def write(self, frame):
        self.sent.append(bytes(frame))
        t = self.clock.t
        if not self.echo:
            return len(frame)   # 配線が外れている: 何も戻らず、無線機にも届かない
        if self.corrupt_echo > 0:
            self.corrupt_echo -= 1
            bad = bytearray(frame)
            bad[3] ^= 0x55
            bad[-1] = 0xFC
            self._push(t, bad)
            return len(frame)
        self._push(t, frame)
        p = civ.Parser()
        for to, frm, body in p.feed(frame):
            resp = self.rig.handle(to, frm, body)
            if resp:
                self._push(t + len(frame) * 10000 // self.baud + 5, resp)
        return len(frame)

    def any(self):
        return sum(1 for at, _ in self._q if at <= self.clock.t)

    def read(self, n=None):
        ready = [b for at, b in self._q if at <= self.clock.t]
        if n is not None:
            ready = ready[:n]
        self._q = self._q[len(ready):]
        return bytes(ready) if ready else None
