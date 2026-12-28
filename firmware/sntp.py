# NTP サーバーから時刻を取る。秒の端数も使う。数回聞いて、往復がいちばん速かった応答を採る。
SAMPLES = 4             # サーバーの負担にならないよう、少なくしてある
GAP_MS = 200
last_rtt = None         # 採った応答の往復の時間（ミリ秒）。誤差はこの半分以内

NTP_DELTA = 2208988800  # 1900 年起点と 1970 年起点の差（秒）


def request_packet():
    p = bytearray(48)
    p[0] = 0x23  # LI=0, VN=4, Mode=3（クライアント）
    return p


def parse(data):
    """応答から UTC のミリ秒（1970 年起点）を取り出す。使えない応答は ValueError。"""
    if len(data) < 48:
        raise ValueError("short ntp reply")
    if (data[0] & 0x07) != 4:
        raise ValueError("not a server reply")
    if (data[0] >> 6) == 3 or data[1] == 0 or data[1] > 15:
        raise ValueError("server not synchronised")
    secs = (data[40] << 24) | (data[41] << 16) | (data[42] << 8) | data[43]
    frac = (data[44] << 24) | (data[45] << 16) | (data[46] << 8) | data[47]
    if secs == 0:
        raise ValueError("zero timestamp")
    if secs < 0x80000000:
        secs += 0x100000000  # 2036 年以降
    return (secs - NTP_DELTA) * 1000 + ((frac * 1000) >> 32)


def query(host, timeout_s=2):
    """(UTC のミリ秒, そのときの ticks_ms) を返す。1 回も取れなければ例外。"""
    global last_rtt
    import socket
    import time
    addr = socket.getaddrinfo(host, 123)[0][-1]
    best = None
    for i in range(SAMPLES):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)   # 遅れて届いた前の応答と混ざらないよう、毎回開く
        try:
            s.settimeout(timeout_s)
            t1 = time.ticks_ms()
            s.sendto(request_packet(), addr)
            data = s.recv(48)
            t4 = time.ticks_ms()
            utc = parse(data)
        except (OSError, ValueError):
            if best is None:
                raise
            break                      # 1 回は取れているので、それを使う
        finally:
            s.close()
        rtt = time.ticks_diff(t4, t1)
        if best is None or rtt < best[0]:
            # 往復にかかった時間の半分を、サーバーの時刻に足す
            best = (rtt, utc + rtt // 2, t4)
        if i < SAMPLES - 1:
            time.sleep_ms(GAP_MS)
    last_rtt = best[0]
    return best[1], best[2]
