# 時刻合わせの手順。UART と時計は外から渡すので、PC の Python でも試験できる。
import civ

# 結果。2 以上は異常で、LED の点滅回数にも使う
DONE = 0
READ_ONLY_OK = 1
E_NO_TIME = 2      # 時刻源から時刻を取れない
E_NO_RIG = 3       # 無線機が応答しない
E_NO_ECHO = 4      # 送ったものが受信側に戻らない（配線）
E_CHECK = 5        # 書き込み前の検査で不合格
E_WRITE = 6        # 書き込みが拒否された、または応答がない
E_VERIFY = 7       # 読み戻した値が合わない

ST_OK = 0
ST_NO_ECHO = 1
ST_COLLISION = 2
ST_NO_RESP = 3

MODELS = {
    # id は CI-V の既定アドレスで、機種 ID の読み出し（19 00）への応答でもある。番号はアイコムの説明書による。
    # offset は UTC オフセット。IC-7600 には項目がない（0056 は 2 つ目の時計の時差）。
    # IC-7300MK2 は、資料の中で番号が 0136 と 0134 に食い違っているので、書かない。
    "IC-7300": {"id": 0x94, "date": b"\x1a\x05\x00\x94", "time": b"\x1a\x05\x00\x95", "offset": b"\x1a\x05\x00\x96"},
    "IC-7300MK2": {"id": 0xB6, "date": b"\x1a\x05\x01\x32", "time": b"\x1a\x05\x01\x33", "offset": None},
    "IC-7100": {"id": 0x88, "date": b"\x1a\x05\x01\x20", "time": b"\x1a\x05\x01\x21", "offset": b"\x1a\x05\x01\x23"},
    "IC-7600": {"id": 0x7A, "date": b"\x1a\x05\x00\x53", "time": b"\x1a\x05\x00\x54", "offset": None},
    "IC-7610": {"id": 0x98, "date": b"\x1a\x05\x01\x58", "time": b"\x1a\x05\x01\x59", "offset": b"\x1a\x05\x01\x62"},
    "IC-7850/7851": {"id": 0x8E, "date": b"\x1a\x05\x00\x95", "time": b"\x1a\x05\x00\x96", "offset": b"\x1a\x05\x00\x99"},
    "IC-9700": {"id": 0xA2, "date": b"\x1a\x05\x01\x79", "time": b"\x1a\x05\x01\x80", "offset": b"\x1a\x05\x01\x84"},
}


def probe_error(st, seen):
    """待機中の問い合わせの状態から、LED で知らせる異常の番号を決める。なければ None。

    seen: 起動してから、無線機の応答を一度でも得たか。
    応答がないだけでは「無線機の電源が切れている」と「線、アドレス、通信速度の異常」を
    見分けられない。一度も応答を得ていないあいだだけ E_NO_RIG とし、得た後は電源が切れたとみなす。
    """
    if st == ST_NO_ECHO:
        return E_NO_ECHO
    if st != ST_OK and not seen:
        return E_NO_RIG
    return None


class CheckError(Exception):
    pass


class Bus:
    def __init__(self, uart, clock, rig_addr, my_addr, baud, rand8, log):
        self.uart = uart
        self.clock = clock
        self.rig = rig_addr
        self.me = my_addr
        self.baud = baud
        self.rand8 = rand8
        self.log = log

    def transact(self, payload, timeout_ms=300):
        """1 回送って応答を待つ。(状態, 応答の本体) を返す。"""
        c = self.clock
        while self.uart.any():
            self.uart.read()
        frame = civ.build(self.rig, self.me, payload)
        parser = civ.Parser()
        self.uart.write(frame)
        tx_ms = len(frame) * 10000 // self.baud + 1
        end = c.ticks_add(c.ticks_ms(), tx_ms + timeout_ms)
        echo = False
        got = False
        while c.ticks_diff(end, c.ticks_ms()) > 0:
            n = self.uart.any()
            if not n:
                c.sleep_ms(2)
                continue
            data = self.uart.read(n)
            if not data:
                continue
            got = True
            for to, frm, body in parser.feed(data):
                if to == self.rig and frm == self.me and body == bytes(payload):
                    echo = True
                elif to == self.me and frm == self.rig:
                    return ST_OK, body
                # それ以外（トランシーブなど）は読み捨てる
        if echo:
            return ST_NO_RESP, None
        if got:
            return ST_COLLISION, None
        return ST_NO_ECHO, None

    def backoff(self):
        self.clock.sleep_ms(20 + self.rand8() * 180 // 255)

    def retry(self, payload, tries=3):
        """応答が得られるまで最大 tries 回送る。応答の本体か None を返す。"""
        for _ in range(tries):
            st, body = self.transact(payload)
            if st == ST_OK:
                return body
            if st == ST_COLLISION:
                self.backoff()
            else:
                self.clock.sleep_ms(200)
        return None


def _read(bus, sub, size, decode, what):
    body = bus.retry(sub)
    if body is None:
        raise CheckError(what + ": no response")
    if body[:len(sub)] != sub or len(body) != len(sub) + size:
        raise CheckError(what + ": unexpected " + civ.hexstr(body))
    try:
        return decode(body[len(sub):])
    except ValueError as e:
        raise CheckError(what + ": " + str(e) + " " + civ.hexstr(body))


def _write(bus, payload, what, tries=3):
    """書き込みを送る。OK が返れば True。NG や無応答は tries 回までやり直す。"""
    last = "no response"
    for _ in range(tries):
        st, body = bus.transact(payload)
        if st == ST_OK and body == bytes((civ.OK,)):
            return True
        if st == ST_OK:
            last = civ.hexstr(body)
        if st == ST_COLLISION:
            bus.backoff()
        else:
            bus.clock.sleep_ms(200)
    bus.log(what + ": write failed " + last)
    return False


def _wait(clock, ms):
    end = clock.ticks_add(clock.ticks_ms(), ms)
    while True:
        left = clock.ticks_diff(end, clock.ticks_ms())
        if left <= 0:
            return
        clock.sleep_ms(left - 5 if left > 10 else 1)


POLL_GAP_MS = 2           # 分の変わり目を探すときの、読み出しの間隔（応答の待ちは別）
EDGE_TIMEOUT_MS = 65000


def minute_edge(cfg, bus, now_ms):
    """無線機の分が変わる瞬間を捉え、(正しい現地時刻のミリ秒, 変わった後の時と分のバイト) を返す。読めなければ None。"""
    m = cfg["model"]
    clock = bus.clock
    tx_ms = 9 * 10000 // bus.baud     # 読み出しの 9 バイトが無線機に届くまで
    start = clock.ticks_ms()
    prev = None
    prev_at = 0
    while clock.ticks_diff(clock.ticks_ms(), start) < EDGE_TIMEOUT_MS:
        at = now_ms() + tx_ms
        st, body = bus.transact(m["time"])
        sub = m["time"]
        if st == ST_OK and body[:len(sub)] == sub and len(body) == len(sub) + 2:
            value = body[len(sub):]
            if prev is not None and value != prev:
                return (prev_at + at) // 2 + cfg["utc_offset_min"] * 60000, value
            prev = value
            prev_at = at
        clock.sleep_ms(POLL_GAP_MS)
    return None


def minute_edge_offset(cfg, bus, now_ms):
    """分の変わり目の差をミリ秒で返す。正なら無線機が遅れている。範囲は -30000 から 29999。読めなければ None。"""
    e = minute_edge(cfg, bus, now_ms)
    return None if e is None else (e[0] + 30000) % 60000 - 30000


def clock_offset(cfg, bus, now_ms):
    """無線機の時計のずれ全体をミリ秒で返す（日付は見ない）。正なら遅れ。何も書かない。読めなければ None。"""
    e = minute_edge(cfg, bus, now_ms)
    if e is None:
        return None
    try:
        h, mi = civ.decode_time(e[1])
    except ValueError:
        return None
    return (e[0] - (h * 60 + mi) * 60000 + 43200000) % 86400000 - 43200000


RESIDUAL_TIMES = 3        # 残ったずれは、この回数だけ測って平均する


def calibrate(cfg, bus, now_ms, out=None):
    """秒の扱いを測る。5 から 8 分かかり、最後は正しい時刻を書いて終わる。結果の番号を返す。
    out に辞書を渡すと、測った値を入れる。

    1. 書く前の差 before を測る。
    2. before から 30 秒ずらした時点で時刻を書き、差 probe を測る。
       秒が 0 に戻る無線機なら probe は書いた秒に一致し、戻らなければ before のまま。
    3. いつもの手順で分の変わり目に書き、残った差 residual を測る。
    """
    log = bus.log
    if out is None:
        out = {}
    off = cfg["utc_offset_min"]
    result = run(cfg, bus, now_ms)          # 検査を通し、日付と時刻を合わせる
    if result != DONE:
        return result
    y, mo, d, h, mi, s, ms = civ.local_fields(now_ms(), off)
    if h == 23 and mi >= 50:
        log("calibrate: too close to midnight, try later")
        out["late"] = True
        return DONE

    before = minute_edge_offset(cfg, bus, now_ms)
    if before is None:
        log("calibrate: could not read the minute change")
        return E_VERIFY
    log("calibrate: before %d ms" % before)

    second_ms = (before + 30000) % 60000
    if second_ms < 2000 or second_ms > 58000:
        second_ms = 30000
    local = now_ms() + off * 60000
    _wait(bus.clock, (second_ms - local % 60000) % 60000)
    t = (now_ms() + off * 60000) % 86400000
    if not _write(bus, cfg["model"]["time"] + civ.encode_time(t // 3600000, (t // 60000) % 60), "probe", 1):
        return E_WRITE
    probe = minute_edge_offset(cfg, bus, now_ms)
    if probe is None:
        log("calibrate: could not read the minute change")
        return E_VERIFY

    def apart(a, b):
        return abs((a - b + 30000) % 60000 - 30000)

    reset = apart(probe, second_ms) < 2000
    kept = apart(probe, before) < 2000
    log("calibrate: probe written at second %d, offset %d ms" % (second_ms // 1000, probe))
    out["reset"] = None if reset == kept else reset
    if reset == kept:
        log("calibrate: unclear")
    else:
        log("calibrate: seconds %s by a time write" % ("are reset" if reset else "are NOT reset"))

    result = run(cfg, bus, now_ms)          # 正しい時刻に戻す
    if result != DONE:
        return result
    total = 0
    for _ in range(RESIDUAL_TIMES):
        one = minute_edge_offset(cfg, bus, now_ms)
        if one is None:
            log("calibrate: could not read the minute change")
            return E_VERIFY
        total += one
        bus.clock.sleep_ms(1000)
    residual = total // RESIDUAL_TIMES
    out["residual"] = residual
    log("calibrate: residual %d ms (plus = rig is late)" % residual)
    if reset and not kept and abs(residual) < 2000:
        out["lead"] = cfg["write_lead_ms"] + residual
        log("calibrate: set WRITE_LEAD_MS = %d" % out["lead"])
    return DONE


def run(cfg, bus, now_ms):
    """cfg は辞書。now_ms() は UTC のミリ秒（1970 年起点）を返す関数。結果の番号を返す。"""
    log = bus.log
    clock = bus.clock
    m = cfg["model"]
    off = cfg["utc_offset_min"]

    # 無線機が応答するまで日付の読み出しを送る
    start = clock.ticks_ms()
    no_echo = 0
    while True:
        st, body = bus.transact(m["date"])
        if st == ST_OK:
            break
        if st == ST_NO_ECHO:
            no_echo += 1
            if no_echo >= 5:
                log("no echo: check wiring")
                return E_NO_ECHO
        else:
            no_echo = 0
        if clock.ticks_diff(clock.ticks_ms(), start) > cfg["detect_timeout_s"] * 1000:
            log("rig does not answer")
            return E_NO_RIG
        if st == ST_COLLISION:
            bus.backoff()
        else:
            clock.sleep_ms(2000)

    # 書き込み前の検査
    try:
        sub = m["date"]
        if body[:len(sub)] != sub or len(body) != len(sub) + 4:
            raise CheckError("date: unexpected " + civ.hexstr(body))
        try:
            rig_date = civ.decode_date(body[len(sub):])
        except ValueError as e:
            raise CheckError("date: " + str(e) + " " + civ.hexstr(body))
        idb = bus.retry(b"\x19\x00")
        if idb != b"\x19\x00" + bytes((m["id"],)):
            raise CheckError("id: unexpected " + ("no response" if idb is None else civ.hexstr(idb)))
        rig_time = _read(bus, m["time"], 2, civ.decode_time, "time")
    except CheckError as e:
        log("check failed: " + str(e))
        return E_CHECK
    log("rig clock: %04d-%02d-%02d %02d:%02d" % (rig_date + rig_time))

    if cfg["read_only"]:
        log("read only: nothing written")
        return READ_ONLY_OK

    # 23時59分台は、日付が変わるまで待つ
    y, mo, d, h, mi, s, ms = civ.local_fields(now_ms(), off)
    if h == 23 and mi == 59:
        _wait(clock, (60 - s) * 1000 - ms + 1000)
        y, mo, d, h, mi, s, ms = civ.local_fields(now_ms(), off)

    # 日付
    if rig_date != (y, mo, d):
        if not _write(bus, m["date"] + civ.encode_date(y, mo, d), "date"):
            return E_WRITE
        log("date written: %04d-%02d-%02d" % (y, mo, d))

    # 時刻は分の変わり目に書く。失敗したら次の変わり目でやり直す
    written = False
    lead = cfg.get("write_lead_ms", 0)     # 変わり目より早く送る時間（較正で決める）
    for _ in range(3):
        local = now_ms() + off * 60000
        rem = 60000 - ((local + lead) % 60000)
        if rem < 200:
            rem += 60000
        _wait(clock, rem)
        t = (local + rem + lead) % 86400000
        th = t // 3600000
        tm = (t // 60000) % 60
        st, body = bus.transact(m["time"] + civ.encode_time(th, tm))
        if st == ST_OK and body == bytes((civ.OK,)):
            log("time written: %02d:%02d" % (th, tm))
            written = True
            break
        log("time: write failed " + ("status %d" % st if body is None else civ.hexstr(body)))
    if not written:
        return E_WRITE

    # 読み戻して照合する。日付がずれていたら 1 回だけ書き直す
    for attempt in range(2):
        try:
            rd = _read(bus, m["date"], 4, civ.decode_date, "date")
            rt = _read(bus, m["time"], 2, civ.decode_time, "time")
        except CheckError as e:
            log("verify failed: " + str(e))
            return E_VERIFY
        y, mo, d, h, mi, s, ms = civ.local_fields(now_ms(), off)
        if rd != (y, mo, d):
            if attempt == 0 and _write(bus, m["date"] + civ.encode_date(y, mo, d), "date"):
                continue
            log("verify failed: date %04d-%02d-%02d" % rd)
            return E_VERIFY
        diff = abs((rt[0] * 60 + rt[1]) - (h * 60 + mi))
        if min(diff, 1440 - diff) > 1:
            log("verify failed: time %02d:%02d" % rt)
            return E_VERIFY
        break

    if cfg["write_utc_offset"] and m["offset"]:
        if not _write(bus, m["offset"] + civ.encode_offset(off), "utc offset"):
            return E_WRITE
    log("done")
    return DONE
