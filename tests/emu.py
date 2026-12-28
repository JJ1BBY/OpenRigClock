# 本物の MicroPython を ESP32-C3 のエミュレーター（Espressif の esp-emu）で動かす道具。Linux か WSL の Python で使う。
# 無線機の線（UART1）、端子の電圧、NTP と DNS のサーバーを、この中で用意する。
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "firmware"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

import civ
from sim import RigSim

HOME = os.path.join(os.path.expanduser("~"), "rigclock-emu")
EMU = os.environ.get("ESP_EMU", os.path.join(HOME, "esp-emu", "esp-emu-1.6.0-x86_64-unknown-linux-gnu", "esp-emu"))
MPY = os.environ.get("MPY_C3", os.path.join(HOME, "mpy-c3", "c3.bin"))
FILES = ("config.py", "civ.py", "clockset.py", "power.py", "sntp.py", "settings.py", "admin.py", "web.py",
         "index.html", "setup.html")
FLASH = 0x400000
SSID, PASSWORD = "ie-2g", "himitsu-pass"          # エミュレーターの中の親機
START_UTC_MS = 1798426825000                      # 模擬の時刻の始まり。2026-12-28 12:00:25（日本時間）
_mono = time.monotonic()


def utc_ms():
    """模擬の正しい時刻（UTC のミリ秒）。日付や分の変わり目が、いつ動かしても同じになる。"""
    return START_UTC_MS + int((time.monotonic() - _mono) * 1000)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    n = s.getsockname()[1]
    s.close()
    return n


def connect(port, timeout=15):
    end = time.monotonic() + timeout
    while True:
        try:
            return socket.create_connection(("127.0.0.1", port), 2)
        except OSError:
            if time.monotonic() > end:
                raise
            time.sleep(0.05)


def isolate():
    """外へ出られないネットワークの中で、自分を動かし直す。外の NTP サーバーに触れず、123 番も使えるようになる。"""
    if os.environ.get("RIGCLOCK_NETNS"):
        return
    dns = [ln.split()[1] for ln in open("/etc/resolv.conf") if ln.startswith("nameserver") and ":" not in ln]
    env = dict(os.environ, RIGCLOCK_NETNS=dns[0] if dns else "127.0.0.1")
    cmd = 'ip link set lo up; ip addr add "$RIGCLOCK_NETNS/32" dev lo 2>/dev/null; exec "$@"'
    os.execvpe("unshare", ["unshare", "-Urn", "sh", "-c", cmd, "sh", sys.executable] + sys.argv, env)


class Servers:
    """NTP と DNS のサーバー役。DNS は、どの名前にもエミュレーターの出口（こちら側の 127.0.0.1）を答える。"""

    def __init__(self):
        self.ntp_count = 0
        self.names = []
        for port, answer in ((123, self._ntp), (53, self._dns)):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind(("0.0.0.0", port))
            threading.Thread(target=self._loop, args=(s, answer), daemon=True).start()

    def _loop(self, s, answer):
        while True:
            data, frm = s.recvfrom(512)
            out = answer(data)
            if out:
                s.sendto(out, frm)

    def _ntp(self, data):
        self.ntp_count += 1
        ms = utc_ms()
        stamp = struct.pack(">II", ms // 1000 + 2208988800 & 0xFFFFFFFF, ms % 1000 * (1 << 32) // 1000)
        return bytes((0x24, 2, 0, 0xEC)) + bytes(28) + stamp + stamp

    def _dns(self, data):
        i = 12
        labels = []
        while data[i]:
            labels.append(data[i + 1:i + 1 + data[i]].decode())
            i += data[i] + 1
        question = data[12:i + 5]
        self.names.append(".".join(labels))
        if question[-4:-2] != b"\x00\x01":        # A のほかは「なし」と答える
            return data[:2] + b"\x81\x80\x00\x01\x00\x00\x00\x00\x00\x00" + question
        return (data[:2] + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00" + question +
                b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + socket.inet_aton("10.0.2.1"))


class RealTime:
    """RigSim に渡す時計。本当の時間で進む。"""
    @property
    def t(self):
        return int(time.monotonic() * 1000)


class Rig:
    """UART1 につなぐ無線機。1 本線なので、受け取ったものをそのまま返してから応答する。"""

    def __init__(self, port, on=True):
        self.sim = RigSim(RealTime(), 1577836800000)      # 2020-01-01 00:00 で始まる、狂った時計
        self.on = on
        self.sock = connect(port)
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        p = civ.Parser()
        self.sock.settimeout(None)
        try:
            while True:
                data = self.sock.recv(256)
                if not data:
                    return
                self.sock.sendall(data)
                for to, frm, body in p.feed(data):
                    out = self.sim.handle(to, frm, body) if self.on else b""
                    if out:
                        self.sock.sendall(out)
        except OSError:
            pass

    def late_ms(self):
        """無線機の時計の遅れ（ミリ秒）。日本時間と比べる。"""
        return utc_ms() + 540 * 60000 - self.sim.local_ms()


def _varint(n):
    out = b""
    while n > 127:
        out += bytes((n & 127 | 128,))
        n >>= 7
    return out + bytes((n,))


def _num(field, n):
    return _varint(field << 3) + _varint(n)


def _msg(field, body):
    return _varint(field << 3 | 2) + _varint(len(body)) + body


def _fields(data):
    """protobuf の並びを (項目の番号, 値) にして順に返す。"""
    i = 0

    def varint():
        nonlocal i
        n = shift = 0
        while True:
            b = data[i]
            i += 1
            n |= (b & 127) << shift
            shift += 7
            if b < 128:
                return n
    while i < len(data):
        key = varint()
        if key & 7 == 0:
            yield key >> 3, varint()
        elif key & 7 == 2:
            size = varint()
            yield key >> 3, data[i:i + size]
            i += size
        else:
            return


class Pins:
    """基板の役。USB の有無、BOOT ボタン、電池の電圧を与え、LED の動きを見る。番号は esp_cosim.proto による。"""
    USB, KEY, BOOT, BAT, LED1 = 5, 4, 9, 3, 10

    def __init__(self, port):
        self.led = []                  # (時刻, 点いているか)
        self.refused = None
        self.ready = threading.Event()
        self.sock = connect(port)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        threading.Thread(target=self._loop, daemon=True).start()
        gpio = _num(1, 1 << self.USB | 1 << self.KEY | 1 << self.BOOT) + _num(2, 1 << self.LED1)
        self._send(4, _num(1, 1) + _msg(2, b"rigclock-board") + _msg(3, _msg(1, gpio)) +
                   _msg(3, _msg(5, _num(1, self.BAT))))
        if not self.ready.wait(10) or self.refused:
            raise RuntimeError("cosim: " + str(self.refused or "no answer"))

    def _send(self, field, body):
        m = _msg(field, body)
        self.sock.sendall(struct.pack("<I", len(m)) + m)

    def _exact(self, n):
        out = b""
        while len(out) < n:
            part = self.sock.recv(n - len(out))
            if not part:
                raise OSError("closed")
            out += part
        return out

    def _loop(self):
        self.sock.settimeout(None)
        try:
            while True:
                frame = self._exact(struct.unpack("<I", self._exact(4))[0])
                for f, v in _fields(frame[2 + struct.unpack("<H", frame[:2])[0]:]):
                    if f == 5:
                        ack = dict(_fields(v))
                        if not ack.get(5):
                            self.refused = ack.get(6, b"refused").decode()
                        self.ready.set()
                    elif f == 3:
                        level = dict(_fields(v))
                        if level.get(1) == self.LED1:
                            self.led.append((time.monotonic(), bool(level.get(2))))
        except OSError:
            pass

    def drive(self, pin, high):
        self._send(6, _num(1, pin) + _num(2, int(high)))

    def usb(self, on):
        self.drive(self.USB, on)

    def boot_button(self, seconds=0.3):
        self.drive(self.BOOT, False)
        time.sleep(seconds)
        self.drive(self.BOOT, True)

    def battery(self, mv):
        self._send(13, _num(1, self.BAT) + _num(2, mv // 2))     # 基板で半分に分けてから ADC に入る


class Board:
    """エミュレーター 1 台。"""

    def __init__(self, image, web=False):
        self.text = ""
        self.lock = threading.Condition()
        uart0, uart1, cosim, control = (free_port() for _ in range(4))
        self.web_port = free_port() if web else None
        net = "user,net=10.0.2.0/24"
        if web:
            net += ",hostfwd=tcp:127.0.0.1:%d-:80" % self.web_port
        self.control = control
        self.uart1 = uart1
        self.proc = subprocess.Popen(
            [EMU, "--chip", "esp32c3", "--firmware", image, "--net", net, "--wifi-ssid", SSID, "--wifi-password", PASSWORD,
             "--wifi-fw-ap-password", "rigclock", "--uart-tcp", "127.0.0.1:%d" % uart0, "--uart1-tcp", "127.0.0.1:%d" % uart1,
             "--cosim-tcp", "127.0.0.1:%d" % cosim, "--control-tcp", "127.0.0.1:%d" % control],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.con = connect(uart0)
            threading.Thread(target=self._read, daemon=True).start()
            self.pins = Pins(cosim)
        except Exception:
            self.close()
            raise

    def _read(self):
        self.con.settimeout(None)
        try:
            while True:
                data = self.con.recv(4096)
                if not data:
                    return
                with self.lock:
                    self.text += data.decode("utf-8", "replace")
                    self.lock.notify_all()
        except OSError:
            pass

    def wait(self, what, timeout=60, start=0):
        """画面に what が出るまで待ち、その次の位置を返す。出なければ、それまでの表示を付けて AssertionError。"""
        end = time.monotonic() + timeout
        with self.lock:
            while True:
                i = self.text.find(what, start)
                if i >= 0:
                    return i + len(what)
                left = end - time.monotonic()
                if left <= 0 or self.proc.poll() is not None:
                    raise AssertionError("%r が %d 秒たっても出ない。最後の表示:\n%s" % (what, timeout, self.text[start:][-1500:]))
                self.lock.wait(min(left, 0.5))

    def send(self, data):
        self.con.sendall(data)

    def raw(self):
        """MicroPython を、プログラムを送り込める状態にする。"""
        self.wait(">>> ", 30)
        at = len(self.text)
        self.send(b"\r\x03\x01")
        self.wait("raw REPL; CTRL-B to exit\r\n>", 10, at)

    def run(self, code, timeout=30):
        at = len(self.text)
        self.send(code.encode() + b"\x04")
        end = self.wait("\x04>", timeout, at)
        out, err = self.text[at:end - 2].split("OK", 1)[1].split("\x04", 1)
        if err:
            raise AssertionError("装置の中で例外: " + err)
        return out

    def put(self, name, data):
        self.run("f=open(%r,'wb')" % name)
        for i in range(0, len(data), 1024):
            self.run("f.write(%r)" % data[i:i + 1024])
        self.run("f.close()")

    def command(self, line):
        s = connect(self.control)
        s.sendall(line.encode() + b"\n")
        s.settimeout(20)
        out = s.recv(200).decode().strip()
        s.close()
        if not out.startswith("ok"):
            raise RuntimeError(line + ": " + out)

    def start(self, conf):
        """config.py の後ろに conf を足し、プログラムを動かし始める。"""
        self.raw()
        self.run("import os\nos.rename('app.py','main.py')\nf=open('config.py','a')\nf.write(%r)\nf.close()\nos.sync()" % ("\n" + conf))
        self.send(b"import machine\nmachine.reset()\x04")

    def http(self, path, key=None, body=None, timeout=15):
        """(状態の番号, 中身) を返す。"""
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.web_port, timeout=timeout)
        try:
            c.request("GET" if body is None else "POST", path, body, {} if key is None else {"X-Key": key})
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def close(self):
        self.proc.terminate()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()


def build(folder):
    """firmware/ を入れた書き込み用の像を作る。main.py は、試験ごとの設定を足すまで動かないよう app.py という名前にする。"""
    blank = os.path.join(folder, "blank.bin")
    shutil.copy(MPY, blank)
    image = os.path.join(folder, "rigclock.bin")
    b = Board(blank)
    try:
        b.raw()
        for name in FILES + ("main.py",):
            with open(os.path.join(ROOT, "firmware", name), "rb") as f:
                b.put("app.py" if name == "main.py" else name, f.read())
        b.run("import os\nos.sync()")
        b.command("read-region 0 0x%x %s" % (FLASH, image))
    finally:
        b.close()
    return image
