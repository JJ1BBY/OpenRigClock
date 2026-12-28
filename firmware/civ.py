# CI-V のフレームと BCD の扱い。MicroPython と PC の Python の両方で動く。
PRE = 0xFE
END = 0xFD
OK = 0xFB
NG = 0xFA
JAM = 0xFC
MAX_BODY = 64


def to_bcd(n):
    if not 0 <= n <= 99:
        raise ValueError("bcd range")
    return ((n // 10) << 4) | (n % 10)


def from_bcd(b):
    hi = b >> 4
    lo = b & 0x0F
    if hi > 9 or lo > 9:
        raise ValueError("not bcd")
    return hi * 10 + lo


def hexstr(data):
    return " ".join("%02X" % b for b in data)


def build(to, frm, payload):
    return bytes((PRE, PRE, to, frm)) + bytes(payload) + bytes((END,))


class Parser:
    """受信したバイト列からフレームを取り出す。feed() は (宛先, 送信元, 本体) の一覧を返す。"""

    def __init__(self):
        self._state = 0
        self._body = bytearray()
        self.noise = 0

    def feed(self, data):
        frames = []
        for b in data:
            if self._state == 0:
                if b == PRE:
                    self._state = 1
                else:
                    self.noise += 1
            elif self._state == 1:
                if b == PRE:
                    self._state = 2
                    self._body = bytearray()
                else:
                    self._state = 0
                    self.noise += 1
            else:
                if b == PRE:
                    if len(self._body):
                        # フレームの途中で新しい前置きが来た。前の分は捨てる
                        self.noise += 1
                        self._body = bytearray()
                        self._state = 1
                elif b == END:
                    if len(self._body) >= 3:
                        frames.append((self._body[0], self._body[1], bytes(self._body[2:])))
                    else:
                        self.noise += 1
                    self._state = 0
                elif b == JAM:
                    self.noise += 1
                    self._state = 0
                else:
                    self._body.append(b)
                    if len(self._body) > MAX_BODY:
                        self.noise += 1
                        self._state = 0
        return frames


def encode_date(y, m, d):
    return bytes((to_bcd(y // 100), to_bcd(y % 100), to_bcd(m), to_bcd(d)))


def decode_date(data):
    if len(data) != 4:
        raise ValueError("date length")
    y = from_bcd(data[0]) * 100 + from_bcd(data[1])
    m = from_bcd(data[2])
    d = from_bcd(data[3])
    if not (2000 <= y <= 2099 and 1 <= m <= 12 and 1 <= d <= 31):
        raise ValueError("date range")
    return (y, m, d)


def encode_time(h, mi):
    return bytes((to_bcd(h), to_bcd(mi)))


def decode_time(data):
    if len(data) != 2:
        raise ValueError("time length")
    h = from_bcd(data[0])
    mi = from_bcd(data[1])
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        raise ValueError("time range")
    return (h, mi)


def encode_offset(minutes):
    a = -minutes if minutes < 0 else minutes
    return bytes((to_bcd(a // 60), to_bcd(a % 60), 1 if minutes < 0 else 0))


def civil_from_days(z):
    # 1970-01-01 からの日数を (年, 月, 日) にする
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return (y + (1 if m <= 2 else 0), m, d)


def local_fields(unix_ms, offset_min):
    # UTC のミリ秒を、現地時刻の (年, 月, 日, 時, 分, 秒, ミリ秒) にする
    t = unix_ms + offset_min * 60000
    days = t // 86400000
    rem = t - days * 86400000
    y, m, d = civil_from_days(days)
    return (y, m, d, rem // 3600000, (rem // 60000) % 60, (rem // 1000) % 60, rem % 1000)
