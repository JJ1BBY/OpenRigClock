# 設定画面で決めた値の保存と読み出し。config.py は初期値で、settings.json があればそちらを優先する。
import json
import os

import clockset

PATH = "settings.json"
MAX_WIFI = 5
MIN_KEY = 6
BAUDS = (4800, 9600, 19200)     # これより遅いと、応答の待ち時間に収まらない
HOST_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-"
# 画面での名前、config の名前、下限、上限、表示名
NUMBERS = (
    ("utc", "UTC_OFFSET_MIN", -720, 840, "時差（分）"),
    ("resync", "RESYNC_H", 0, 72, "合わせ直す間隔（時間）"),
    ("lead", "WRITE_LEAD_MS", -2000, 2000, "書き込みの補正（ミリ秒）"),
    ("poll", "POLL_S", 60, 3600, "確認の間隔（秒）"),
    ("show", "SHOW_S", 1, 120, "眠るまでの時間（秒）"),
    ("tmo", "TIME_TIMEOUT_BATT_S", 20, 300, "時刻をあきらめるまでの時間（秒）"),
    ("idle", "WEB_IDLE_MIN", 0, 120, "Wi-Fi を切るまでの時間（分）"),
)
KEY_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def networks(conf):
    """接続先を [(SSID, パスワード), ...] で返す。"""
    nets = []
    if conf.WIFI_SSID:
        nets.append((conf.WIFI_SSID, conf.WIFI_PASSWORD))
    nets.extend(conf.WIFI_MORE)
    return nets


def rig_addr(conf):
    """無線機の CI-V アドレス。決めていなければ機種の既定値。"""
    return conf.RIG_ADDR or clockset.MODELS[conf.MODEL]["id"]


def number(data, name, low, high, label):
    v = data.get(name)
    if type(v) is not int or not low <= v <= high:
        raise ValueError("%sは %d から %d の整数にしてください" % (label, low, high))
    return v


def flag(data, name):
    v = data.get(name)
    if type(v) is not bool:
        raise ValueError("設定の形式が違います: " + name)
    return v


def check(data, conf):
    """画面から届いた値を調べ、保存する形にして返す。おかしければ ValueError。

    パスワードと合言葉は、省略（None）なら今の値を残す。
    """
    if type(data) is not dict or type(data.get("wifi")) is not list:
        raise ValueError("設定の形式が違います")
    old = dict(networks(conf))
    wifi = []
    for item in data["wifi"]:
        if type(item) is not dict or type(item.get("s")) is not str:
            raise ValueError("設定の形式が違います: wifi")
        ssid = item["s"]
        pw = item.get("p")
        if not 1 <= len(ssid.encode()) <= 32:
            raise ValueError("Wi-Fi の名前は 1 から 32 バイトにしてください（日本語は 1 文字 3 バイト）")
        if ssid in [n[0] for n in wifi]:
            raise ValueError("同じ Wi-Fi の名前が 2 つあります: " + ssid)
        if pw is None:
            if ssid not in old:
                raise ValueError("パスワードを入れてください: " + ssid)
            pw = old[ssid]
        elif type(pw) is not str or not (pw == "" or 8 <= len(pw.encode()) <= 63):
            raise ValueError("Wi-Fi のパスワードは 8 から 63 文字にしてください: " + ssid)
        wifi.append([ssid, pw])
    if len(wifi) > MAX_WIFI:           # スマートフォンの時刻だけで使うなら、0 個でもよい
        raise ValueError("Wi-Fi の接続先は %d 個までにしてください" % MAX_WIFI)
    key = data.get("key")
    if key is None:
        key = conf.WEB_KEY
    elif type(key) is not str or not MIN_KEY <= len(key) <= 32 or [c for c in key if c not in KEY_CHARS]:
        raise ValueError("合言葉は %d から 32 文字の英数字にしてください" % MIN_KEY)
    web_ui = flag(data, "web")
    if web_ui and len(key) < MIN_KEY:
        raise ValueError("メーター画面を使うには、合言葉を決めてください")
    host = data.get("ntp")
    if type(host) is not str or not 1 <= len(host) <= 64 or [c for c in host if c not in HOST_CHARS]:
        raise ValueError("NTP サーバーの名前が正しくありません")
    model = data.get("model")
    if type(model) is not str or model not in clockset.MODELS:
        raise ValueError("対応していない機種です")
    addr = data.get("addr")
    if addr is not None and (type(addr) is not int or not 1 <= addr <= 0xDF):
        raise ValueError("CI-V アドレスは 01 から DF にしてください")
    if addr == clockset.MODELS[model]["id"]:
        addr = None                    # 既定値のままなら、機種に合わせて変わるようにしておく
    if type(data.get("baud")) is not int or data["baud"] not in BAUDS:
        raise ValueError("ボーレートは 4800、9600、19200 から選んでください")
    out = {"WIFI": wifi, "WEB_KEY": key, "WEB_UI": web_ui, "READ_ONLY": not flag(data, "write"), "NTP_HOST": host,
           "MODEL": model, "RIG_ADDR": addr, "BAUD": data["baud"]}
    for name, attr, low, high, label in NUMBERS:
        out[attr] = number(data, name, low, high, label)
    return out


def public(conf):
    """画面に渡す値。パスワードと合言葉は、あるかどうかだけを渡す。"""
    out = {
        "wifi": [n[0] for n in networks(conf)],
        "key": len(conf.WEB_KEY) >= MIN_KEY,
        "web": conf.WEB_UI,
        "write": not conf.READ_ONLY,
        "ntp": conf.NTP_HOST,
        "model": conf.MODEL,
        "addr": rig_addr(conf),
        "baud": conf.BAUD,
        "models": {m: clockset.MODELS[m]["id"] for m in clockset.MODELS},
    }
    for name, attr, low, high, label in NUMBERS:
        out[name] = getattr(conf, attr)
    return out


def write_json(path, values):
    # 途中で電源が切れても前の内容が残るよう、別の名前で書いてから置き換える
    with open(path + ".new", "w") as f:
        f.write(json.dumps(values))
    os.rename(path + ".new", path)


def read_json(path):
    """辞書を返す。ファイルがなければ None、壊れていれば ValueError。"""
    try:
        with open(path) as f:
            v = json.loads(f.read())
    except OSError:
        return None
    if type(v) is not dict:
        raise ValueError("not a dict")
    return v


def save(values):
    write_json(PATH, values)


def load(conf, log=print):
    """settings.json があれば conf に反映する。読めなければ config.py の値のまま動かす。"""
    try:
        v = read_json(PATH)
        if v is None:
            return False
        # 壊れた値で動かないよう、画面からの値と同じ検査を通す。前の版にない項目は config.py の値を使う
        data = {"wifi": [{"s": s, "p": p} for s, p in v["WIFI"]], "key": v["WEB_KEY"] or None, "web": v["WEB_UI"],
                "write": not v["READ_ONLY"], "ntp": v.get("NTP_HOST", conf.NTP_HOST),
                "model": v.get("MODEL", conf.MODEL), "addr": v.get("RIG_ADDR", conf.RIG_ADDR), "baud": v.get("BAUD", conf.BAUD)}
        for name, attr, low, high, label in NUMBERS:
            data[name] = v.get(attr, getattr(conf, attr))
        v = check(data, conf)
    except (ValueError, KeyError, TypeError) as e:
        log("settings.json ignored: " + repr(e))
        return False
    conf.WIFI_SSID = ""
    conf.WIFI_PASSWORD = ""
    conf.WIFI_MORE = [tuple(n) for n in v.pop("WIFI")]
    for name in v:
        setattr(conf, name, v[name])
    return True
