# 設定と較正の操作。無線LANの画面（web.py）と USB（Console）の両方から使う。
import json
import sys

import settings

RESULT = "result.json"
HOUR = 3600000
TAG = "#rigclock "           # USB の要求と返事の行の先頭。ほかの表示の行と見分ける
MAX_LINE = 4000
BUSY = "時刻合わせか測定の最中です。終わってからやり直してください"


def names(scan):
    """無線LANの探索の結果から、名前を電波の強い順に取り出す。"""
    out = []
    for n in sorted(scan, key=lambda n: -n[3]):
        try:
            name = n[0].decode()
        except ValueError:
            continue                   # 文字として読めない名前
        if name and name not in out and len(out) < 12:
            out.append(name)
    return out


class Admin:
    def __init__(self, conf, reset, log):
        self.conf = conf
        self.reset = reset             # 保存の後に再起動する関数
        self.log = log
        self.task = None               # 頼まれた操作。"cal"、"check"、"phone"
        self.phone = None              # スマートフォンの時刻。(UTC のミリ秒, そのときの ticks_ms)
        self.busy = False              # 無線機とやり取りしている間。設定の変更を断る
        self.state = {}
        self.ip = None                 # メーター画面の番号（IP アドレス）。待ち受けていなければ None
        try:
            self.result = settings.read_json(RESULT) or {}
        except ValueError:
            self.result = {}

    def info(self):
        out = settings.public(self.conf)
        out["host"] = self.conf.WEB_HOST
        out["ip"] = self.ip
        out["state"] = self.state
        out["result"] = self.result
        out["task"] = self.task
        out["busy"] = self.busy
        return out

    def save(self, data):
        if self.busy:
            raise ValueError(BUSY)
        settings.save(settings.check(data, self.conf))

    def ask(self, task, phone=None):
        if task not in ("cal", "check") and not (task == "phone" and phone):
            raise ValueError("知らない操作です")
        if self.busy or self.task:
            raise ValueError(BUSY)
        if task != "check" and self.conf.READ_ONLY:
            raise ValueError("無線機に時刻を書き込む操作です。先に「無線機に時刻を書き込む」をオンにして保存してください")
        self.phone = phone
        self.task = task

    def store(self, **k):
        self.result.update(k)
        try:
            settings.write_json(RESULT, self.result)
        except OSError as e:
            self.log("result: " + repr(e))

    def was_set(self, at):
        """時刻を書いた時点を残す。進み遅れの計算の起点にする。"""
        self.store(set=at, ref=None)

    def checked(self, at, off):
        """測ったずれを残し、前に合わせてからの 1 日あたりの進み遅れを出す。正は無線機の遅れ。"""
        start = self.result.get("set")
        ref = self.result.get("ref") or ([start, 0] if start else None)
        out = {"at": at, "off": off, "day": None}
        if start and at - start < HOUR:
            self.store(check=out, ref=[at, off])      # 合わせた直後の実測を、次からの起点にする
            return
        if ref and at - ref[0] >= 6 * HOUR:           # 短い間隔では誤差が大きい
            out["day"] = (off - ref[1]) * 24 * HOUR // (at - ref[0])
        self.store(check=out)


class Console:
    """USB のシリアル通信から設定する。1 行に 1 つ、TAG の後に JSON を置く。

    USB の線をつないだ人だけが使えるので、合言葉は聞かない。パスワードは返さない。
    """

    def __init__(self, admin, scan, stream=None):
        import select
        self.admin = admin
        self.scan = scan
        self.stream = stream or sys.stdin
        self.poller = select.poll()
        self.poller.register(self.stream, select.POLLIN)
        self.buf = ""

    def poll(self):
        while self.poller.poll(0):
            ch = self.stream.read(1)
            if not ch:
                return
            if ch in "\r\n":
                line = self.buf
                self.buf = ""
                if line.startswith(TAG):
                    self.handle(line[len(TAG):])
            elif len(self.buf) < MAX_LINE:
                self.buf += ch

    def handle(self, text):
        a = self.admin
        op = None
        saved = False
        try:
            req = json.loads(text)
            if type(req) is not dict:
                raise ValueError("要求の形式が違います")
            op = req.get("op")
            if op == "get":
                out = a.info()
            elif op == "scan":
                if a.busy:
                    raise ValueError(BUSY)
                out = {"found": self.scan()}
            elif op == "set":
                a.save(req.get("v"))
                saved = True
                out = {}
            elif op == "task":
                a.ask(req.get("task"))
                out = {}
            else:
                raise ValueError("知らない操作です")
        except ValueError as e:
            out = {"error": str(e)}
        out["op"] = op
        print(TAG + json.dumps(out))
        if saved:
            a.reset()
