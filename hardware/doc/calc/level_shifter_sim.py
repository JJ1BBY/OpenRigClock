# CI-V のレベル変換（Q1、R1、D1）の立ち上がりの遅れを、Q1 の種類ごとに計算で比べる。
# 使い方: python3 level_shifter_sim.py
# 回路: +3V3 -R1- NODE（XIAO の RX、Q1 のソース、D1 のアノード）。D1 のカソードは XIAO の TX。
#       Q1 のゲートは +3V3、ドレインは R2（22 Ω、省略）を通って CI-V の線（BUS）。BUS は無線機の中で Rp により Vp へ引き上げ。
# MOSFET は簡単な 2 乗則の式、容量は一定値で近似。数値はデータシートの値と、低い電圧で増える分を見込んだ仮定（下の表）。
import math

VDD = 3.3
BIT = 1 / 19200.0

def mos(vg, va, vb, vth, k):
    """a から b へ流れるチャネル電流（a が高い側ならドレイン）。"""
    if va >= vb:
        vd, vs, sgn = va, vb, 1.0
    else:
        vd, vs, sgn = vb, va, -1.0
    vov = vg - vs - vth
    if vov <= 0:
        return 0.0
    vds = vd - vs
    i = k * (vov * vds - vds * vds / 2) if vds < vov else k * vov * vov / 2
    return sgn * i

def diode(v, isat, n=1.05):
    x = v / (n * 0.02585)
    if x > 40:
        return isat * math.exp(40) * (1 + x - 40)
    return isat * (math.exp(x) - 1)

def run(q, r1, rp, vp, cb, mode, dt=10e-9):
    # q: dict(vth, k, cgs, cgd, cds)。mode: "tx"（XIAO が送る）か "rx"（無線機が送る）
    cj, cpin = 150e-12, 5e-12          # D1（B5819W）の接合容量と XIAO の端子の容量（仮定）
    n, b = VDD, vp                     # 初期値（アイドル）
    if vp < VDD - 0.2:
        b = vp
    t, tx_prev = 0.0, VDD
    t_low0, t_rel = 20e-6, 20e-6 + BIT # 1 ビット分だけ L にして離す
    out = {}
    hist = []
    def txv(t):
        if mode != "tx":
            return VDD
        ramp = 20e-9
        if t < t_low0: return VDD
        if t < t_low0 + ramp: return VDD * (1 - (t - t_low0) / ramp)
        if t < t_rel: return 0.0
        if t < t_rel + ramp: return VDD * (t - t_rel) / ramp
        return VDD
    def sw(t):
        return mode == "rx" and t_low0 <= t < t_rel
    while t < t_rel + 3 * BIT:
        t += dt
        tx = txv(t)
        closed = sw(t)
        n0, b0 = n, b
        def f(n, b):
            ich = mos(VDD, b, n, q["vth"], q["k"])           # b から n へ
            ibd = diode(n - b, 1e-12, 1.0)                    # ボディダイオード（n から b へ）
            idd = diode(n - tx, 1e-7)                         # D1（n から tx へ）
            f1 = (VDD - n) / r1 - idd + ich - ibd \
                 - cj * ((n - tx) - (n0 - tx_prev)) / dt - (q["cgs"] + cpin) * (n - n0) / dt - q["cds"] * ((n - b) - (n0 - b0)) / dt
            f2 = (vp - b) / rp - ich + ibd - (b / 50.0 if closed else 0.0) \
                 - (q["cgd"] + cb) * (b - b0) / dt - q["cds"] * ((b - n) - (b0 - n0)) / dt
            return f1, f2
        for _ in range(60):                                   # ニュートン法
            f1, f2 = f(n, b)
            e = 1e-6
            a1, a2 = f(n + e, b); c1, c2 = f(n, b + e)
            j11, j21, j12, j22 = (a1 - f1) / e, (a2 - f2) / e, (c1 - f1) / e, (c2 - f2) / e
            det = j11 * j22 - j12 * j21
            dn = (-f1 * j22 + f2 * j12) / det
            db = (-f2 * j11 + f1 * j21) / det
            lim = 0.2
            dn = max(-lim, min(lim, dn)); db = max(-lim, min(lim, db))
            n += dn; b += db
            if abs(dn) < 1e-7 and abs(db) < 1e-7:
                break
        tx_prev = tx
        hist.append((t, n, b))
    lows = [(n, b) for (t, n, b) in hist if t_rel - 5e-6 < t < t_rel]
    out["n_low"] = lows[-1][0]; out["b_low"] = lows[-1][1]
    b_high = hist[-1][2]; n_high = hist[-1][1]
    def cross(idx, level):
        for (t, n, b) in hist:
            if t > t_rel and (n, b)[idx] >= level:
                return (t - t_rel) * 1e6
        return float("nan")
    out["n_50"] = cross(0, 0.5 * VDD)       # RX の端子が VDD の 50 % を超えるまで
    out["n_75"] = cross(0, 0.75 * VDD)      # 75 %（ESP32-C3 の H 入力の最小値 0.75 × VDD）
    out["b_50"] = cross(1, 0.5 * b_high)
    out["b_70"] = cross(1, 0.7 * b_high)
    out["b_high"] = b_high; out["n_high"] = n_high
    return out

# 容量は「データシートの値（Vds = 15 V か 25 V）」と「低い電圧での増加を見込んだ大きめの値」の 2 通り
Q = {
    "BSS138（いま）": [dict(vth=1.5, k=0.09, cgs=21e-12, cgd=6e-12, cds=7e-12), dict(vth=1.5, k=0.09, cgs=40e-12, cgd=20e-12, cds=20e-12)],
    "AO3400A": [dict(vth=1.45, k=29.0, cgs=580e-12, cgd=50e-12, cds=25e-12), dict(vth=1.45, k=29.0, cgs=800e-12, cgd=200e-12, cds=150e-12)],
}
if __name__ == "__main__":
    print("1 ビット = %.1f us（19200 bps）。数値は、L を離してから各しきい値を超えるまでの時間（us）" % (BIT * 1e6))
    for mode in ("tx", "rx"):
        print("\n== %s ==" % ("XIAO が送る（TX が L から H）" if mode == "tx" else "無線機が送る（線を離す）"))
        print("%-16s %-5s R1    Rp    Vp   Cbus   NODE50 NODE75 BUS50  BUS70  NODE_L BUS_L" % ("Q1", "容量"))
        for name, qs in Q.items():
            for ci, q in enumerate(qs):
                for r1 in (10e3, 4.7e3):
                    for rp, vp, cb in ((10e3, 5.0, 220e-12), (47e3, 3.0, 220e-12), (4.7e3, 5.0, 1000e-12), (47e3, 3.0, 1000e-12)):
                        o = run(q, r1, rp, vp, cb, mode)
                        print("%-16s %-5s %4.1fk %4.1fk %.1f %5.0fp %6.1f %6.1f %6.1f %6.1f %6.2f %5.2f" % (
                            name, ("標準", "大きめ")[ci], r1 / 1e3, rp / 1e3, vp, cb * 1e12, o["n_50"], o["n_75"], o["b_50"], o["b_70"], o["n_low"], o["b_low"]))
