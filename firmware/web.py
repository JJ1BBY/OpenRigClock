# メーター画面と設定画面の Web サーバー。USB 給電中だけ動く。無線機へは読み出しのコマンドしか送らない。
import json
import os
import socket

import clockset
import admin as adm
import settings

# 送ってよいコマンドはこの表にあるものだけ。どれもデータを付けない読み出し
READS = {
    "tx": (b"\x1c\x00", 1),        # 0=受信、1=送信
    "f": (b"\x03", 5),             # 表示周波数
    "m": (b"\x04", 2),             # 運用モードとフィルター
    "d": (b"\x1a\x06", 2),         # DATA モード
    "s": (b"\x15\x02", 2),
    "po": (b"\x15\x11", 2),
    "swr": (b"\x15\x12", 2),
    "alc": (b"\x15\x13", 2),
    "comp": (b"\x15\x14", 2),
    "vd": (b"\x15\x15", 2),
    "id": (b"\x15\x16", 2),
}
FAST_RX = ("s",)
FAST_TX = ("po", "swr", "alc")
SLOW = ("f", "m", "vd", "id", "d", "comp")     # 1 回の要求につき 1 つずつ順に読む
MODES = ("LSB", "USB", "AM", "CW", "RTTY", "FM", "", "CW-R", "RTTY-R")
READ_TIMEOUT_MS = 100
MIN_KEY = settings.MIN_KEY
MAX_BODY = 3000
SETUP_PAGE = "setup.html"


def bcd(data):
    n = 0
    for b in data:
        if b >> 4 > 9 or b & 15 > 9:
            raise ValueError("not bcd")
        n = n * 100 + (b >> 4) * 10 + (b & 15)
    return n


class Meters:
    def __init__(self, bus):
        self.bus = bus
        self.v = {}
        self.i = 0

    def read(self, name):
        """1 項目を読んで self.v に入れる。読めなければその項目を None にする。"""
        sub, size = READS[name]
        st, body = self.bus.transact(sub, READ_TIMEOUT_MS)
        val = None
        if st == clockset.ST_OK and body[:len(sub)] == sub and len(body) == len(sub) + size:
            data = body[len(sub):]
            try:
                if name == "f":
                    val = bcd(bytes(reversed(data)))
                elif name == "m":
                    val = MODES[data[0]] if data[0] < len(MODES) else ""
                elif name in ("tx", "d"):
                    val = data[0]
                else:
                    val = bcd(data)
            except ValueError:
                pass
        self.v[name] = val
        return val

    def snapshot(self):
        tx = self.read("tx")
        if tx is None:
            tx = self.read("tx")           # 衝突などで 1 回落ちただけなら、読み直す
        if tx is None:
            self.v = {}
            return {"rig": 0}
        for name in (FAST_TX if tx else FAST_RX):
            self.read(name)
        for name in (FAST_RX if tx else FAST_TX):
            self.v[name] = None        # 送信中の S、受信中の Po などは測っていない
        todo = SLOW if "comp" not in self.v else (SLOW[self.i % len(SLOW)],)   # 最初の 1 回は全部読む
        self.i += 1
        for name in todo:
            self.read(name)
        out = {"rig": 1}
        out.update(self.v)
        return out


def same(a, b):
    """合言葉の比較。違う位置で処理時間が変わらないようにする。"""
    a = a.encode()
    b = b.encode()
    diff = len(a) ^ len(b)
    for i in range(len(a)):
        diff |= a[i] ^ b[i % len(b)]
    return diff == 0


class Server:
    def __init__(self, bus, clock, network, nets, key, host, page, log, port=80, idle_min=0,
                 admin=None):
        self.meters = Meters(bus)
        self.clock = clock
        self.network = network
        self.nets = nets
        self.key = key
        self.host = host
        self.page = page
        self.log = log
        self.port = port
        self.wlan = None
        self.sock = None
        self.idle_ms = idle_min * 60000
        self.off_at = None             # 無線LANを切る時刻
        self.done = False              # 使われないので切った
        self.admin = admin             # None なら設定画面を出さない
        self.saved = False

    def arm(self):
        """また開けるようにする（時刻合わせの後）。"""
        self.done = False
        self.off_at = None

    def stop(self):
        """待ち受けをやめ、無線LANを切る。"""
        self.close()
        if self.admin is not None:
            self.admin.ip = None
        if self.wlan is not None:
            self.wlan.active(False)

    def power_save(self, on):
        try:
            self.wlan.config(pm=self.wlan.PM_PERFORMANCE if on else self.wlan.PM_NONE)
        except Exception:
            pass

    def connect(self):
        """無線LANにつなぐ。つながれば True。"""
        if self.wlan is None:
            try:
                self.network.hostname(self.host)       # 接続の前に決めると <名前>.local で呼べる
            except Exception as e:
                self.log("web: hostname " + repr(e))
            self.wlan = self.network.WLAN(self.network.WLAN.IF_STA)
        w = self.wlan
        w.active(True)
        if w.isconnected():
            return True
        for ssid, pw in self.nets:
            try:
                w.disconnect()
                w.connect(ssid, pw)
            except Exception as e:
                self.log("web: " + repr(e))
                continue
            for _ in range(75):
                if w.isconnected():
                    return True
                self.clock.sleep_ms(200)
        return False

    def ready(self):
        return self.wlan.isconnected()

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None

    def open(self):
        self.close()
        if not self.connect():
            self.log("web: no wifi")
            return False
        self.power_save(self.idle_ms > 0)  # 節約する設定なら、見られ始めるまでは省電力で待つ
        s = socket.socket()
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(socket.getaddrinfo("0.0.0.0", self.port)[0][-1])
            s.listen(2)
            s.settimeout(0.5)
        except Exception:
            s.close()
            raise
        self.sock = s
        ip = self.wlan.ifconfig()[0]
        if self.admin is not None:
            self.admin.ip = None if self.setup else ip     # 設定画面に、メーター画面の開き方として出す
        self.log("web: http://%s/" % ip + (" or http://%s.local/" % self.host if self.host else ""))
        return True

    def serve(self, seconds, usb):
        """seconds 秒のあいだ要求に答える。USB が抜けたらすぐ戻る。

        節約する設定で、しばらく使われなければ無線LANを切り、そのことを False で返す（呼んだ側が残りを待つ）。
        """
        if self.done:
            return False
        c = self.clock
        if self.off_at is None:
            self.off_at = c.ticks_add(c.ticks_ms(), self.idle_ms)
        end = c.ticks_add(c.ticks_ms(), seconds * 1000)
        if self.sock is None or not self.ready():
            self.open()
        while c.ticks_diff(end, c.ticks_ms()) > 0 and usb():
            if self.idle_ms and c.ticks_diff(self.off_at, c.ticks_ms()) <= 0:
                self.log("web: not used, wifi off")
                self.stop()
                self.done = True
                return False
            if self.sock is None:
                c.sleep_ms(500)
                continue
            try:
                conn = self.sock.accept()[0]
            except OSError:
                continue                   # 0.5 秒のあいだ要求がなかった
            try:
                conn.settimeout(0.5)
                self.handle(conn)
            except OSError:
                pass                       # 相手が切った、または何も送ってこない
            finally:
                conn.close()
            if self.saved:
                self.saved = False
                self.log("web: settings saved, restarting")
                c.sleep_ms(1000)           # 返事が相手に届くのを待つ
                self.stop()
                self.admin.reset()
                return True
        return True

    def handle(self, conn):
        req = b""
        while b"\r\n\r\n" not in req:
            part = conn.recv(512)
            if not part or len(req) > 2048:
                return
            req += part
        cut = req.index(b"\r\n\r\n")
        body = req[cut + 4:]
        lines = req[:cut].split(b"\r\n")
        first = lines[0].split(b" ")
        if len(first) != 3:
            return self.reply(conn, "400 Bad Request", b"")
        method = first[0]
        path = first[1].split(b"?")[0]
        if method != b"GET" and not (method == b"POST" and path in (b"/s", b"/t")):
            return self.reply(conn, "405 Method Not Allowed", b"")
        page = self.page_for(path)
        if page:
            return self.send_page(conn, page)
        if path not in (b"/s", b"/m", b"/t", b"/p") or method == b"GET" and path == b"/t" or not self.has(path):
            return self.reply(conn, "404 Not Found", b"")
        key = None
        size = 0
        for ln in lines[1:]:
            name = ln.split(b":")[0].lower()
            try:
                if name == b"x-key":
                    key = ln[6:].strip().decode()
                elif name == b"content-length":
                    size = int(ln[15:].strip())
            except ValueError:
                pass
        if not self.allowed(key):
            self.clock.sleep_ms(1000)      # 総当たりを遅くする
            return self.reply(conn, "403 Forbidden", b"")
        self.off_at = self.clock.ticks_add(self.clock.ticks_ms(), self.idle_ms)
        if path == b"/m":
            self.power_save(False)         # 見ているあいだは、応答の速さを優先する
            return self.reply(conn, "200 OK", json.dumps(self.meters.snapshot()).encode(), "application/json")
        if path == b"/p":                  # 時刻のやり取り。返事の直前の時点を返す
            return self.reply(conn, "200 OK", b'{"t": %d}' % self.clock.ticks_ms(), "application/json")
        conn.settimeout(3)
        if method == b"GET":
            out = self.admin.info()
            out["setup"] = self.setup
            if first[1] == b"/s?scan":
                out["found"] = self.found()
            return self.reply(conn, "200 OK", json.dumps(out).encode(), "application/json")
        if size > MAX_BODY:
            return self.reply(conn, "413 Payload Too Large", "設定が長すぎます".encode())
        while len(body) < size:
            part = conn.recv(512)
            if not part:
                return
            body += part
        try:
            data = json.loads(body[:size].decode())
            if path == b"/t":
                data = data if type(data) is dict else {}
                self.admin.ask(data.get("task"), self.phone_time(data))
            else:
                self.admin.save(data)
                self.saved = True
        except ValueError as e:
            return self.reply(conn, "400 Bad Request", str(e).encode())
        self.reply(conn, "200 OK", b"")

    setup = False

    def phone_time(self, data):
        return None                        # 設定モードのときだけ使える

    def page_for(self, path):
        if path == b"/":
            return self.page
        if path == b"/setup" and self.admin is not None:
            return self.page.replace("index.html", SETUP_PAGE)
        return None

    def has(self, path):
        return path == b"/m" or self.admin is not None and path != b"/p"

    def allowed(self, key):
        return key is not None and same(key, self.key)

    def found(self):
        """見つかった無線LANの名前を、電波の強い順に返す。"""
        try:
            return adm.names(self.wlan.scan())
        except Exception as e:
            self.log("web: scan " + repr(e))
            return []

    def head(self, conn, status, size, kind):
        conn.sendall(("HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n"
                      "Cache-Control: no-store\r\nX-Frame-Options: DENY\r\nConnection: close\r\n\r\n"
                      % (status, kind, size)).encode())

    def reply(self, conn, status, body, kind="text/plain"):
        self.head(conn, status, len(body), kind)
        if body:
            conn.sendall(body)

    def send_page(self, conn, page):
        conn.settimeout(3)
        self.head(conn, "200 OK", os.stat(page)[6], "text/html; charset=utf-8")
        with open(page, "rb") as f:
            while True:
                part = f.read(1024)
                if not part:
                    break
                conn.sendall(part)


class Setup(Server):
    """設定モード。装置が無線LANの親機になり、http://192.168.4.1/ で設定画面だけを出す。

    合言葉は聞かない。親機のパスワードを知っていて、装置のボタンを押せる（または未設定の）人だけが使える。
    """
    setup = True

    def __init__(self, clock, network, page, log, admin, port=80, idle_min=10):
        Server.__init__(self, None, clock, network, [], "", "", page, log, port, idle_min, admin)
        self.names = None

    def found(self):
        return Server.found(self) if self.names is None else self.names

    def connect(self):
        if self.wlan is not None and self.wlan.active():
            return True
        W = self.network.WLAN
        sta = W(W.IF_STA)                  # 親機になる前に、まわりの無線LANを探しておく
        sta.active(True)
        self.wlan = sta
        self.names = self.found()
        sta.active(False)
        self.wlan = W(W.IF_AP)
        self.wlan.active(True)
        conf = self.admin.conf
        self.wlan.config(ssid=conf.SETUP_SSID, security=W.SEC_WPA2, key=conf.SETUP_PASSWORD, max_clients=1)
        return True

    def ready(self):
        return self.wlan.active()

    def page_for(self, path):
        return self.page if path in (b"/", b"/setup") else None

    def has(self, path):
        return path != b"/m"

    def phone_time(self, data):
        """スマートフォンの時刻を調べて、(UTC のミリ秒, そのときの ticks_ms) にする。頼まれていなければ None。"""
        if data.get("task") != "phone":
            return None
        utc = data.get("utc")
        at = data.get("at")
        # 2026 年から 2099 年まで。無線機の日付の範囲と、時計が狂ったスマートフォンを考えて絞る
        if type(utc) is not int or not 1767225600000 <= utc < 4102444800000:
            raise ValueError("スマートフォンの日付が正しくないようです")
        if type(at) is not int or not 0 <= self.clock.ticks_diff(self.clock.ticks_ms(), at) <= 60000:
            raise ValueError("時刻の受け取りに失敗しました。もう一度押してください")
        return utc, at

    def allowed(self, key):
        # 見出しがあることだけ見る。よそのページから送られた要求には付けられない
        return key is not None
