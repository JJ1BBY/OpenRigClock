# 専用基板の部品と接続の定義。回路図と基板の両方がこれを使う。
# 電源は XIAO の USB Type-C と充電池。
# 充電 IC（U2、R10、C2、C3）が電池を約 100 mA で充電する。
#     電池（J5）は D2 を通って XIAO の電池端子の穴（J7）へ。充電 IC は 5V 端子から電池を充電する。
PROJECT = "tokei-awase-board"

R0603 = "Resistor_SMD:R_0603_1608Metric"
WIRE = "tokei:WirePad_1.0mm"

# ref: (ライブラリ, シンボル, 値, フットプリント, LCSC 番号, 備考)
# LED1 は白（KT-0603W、C2290、JLCPCB の基本部品。順電圧 2.6 から 3.1 V（5 mA））。
# 3.3 V と 1 kΩ では 0.3 から 0.9 mA の見込み（概算）。暗ければ R3 を小さい値に替える。
PARTS = {
    "U1": ("tokei", "XIAO_ESP32C3", "XIAO ESP32C3", "tokei:XIAO_ESP32C3_SMD", "", "hand solder"),
    # Q1 は AO3400A（JLCPCB の基本部品、C20917）。端子は BSS138 と同じ 1=G、2=S、3=D なので、回路図の記号は BSS138 のものを使う。
    # ゲートの容量が大きい（Ciss 630 pF）ので、R1 を 10 kΩ から 4.7 kΩ にした（doc/calc/level_shifter_sim.py の計算による）。
    "Q1": ("Transistor_FET", "BSS138", "AO3400A", "Package_TO_SOT_SMD:SOT-23", "C20917", "AO3400A"),
    "D1": ("Device", "D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598", "B5819W SL"),
    "D2": ("Device", "D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598", "B5819W SL"),
    "U2": ("Battery_Management", "MCP73831-2-OT", "MCP73831T-2ACI/OT", "Package_TO_SOT_SMD:SOT-23-5", "C424093",
           "MCP73831T-2ACI/OT"),
    "LED1": ("Device", "LED", "WHITE", "LED_SMD:LED_0603_1608Metric", "C2290", "KT-0603W"),
    "LED2": ("Device", "LED", "RED", "LED_SMD:LED_0603_1608Metric", "C2286", "KT-0603R"),
    "R1": ("Device", "R", "4.7k", R0603, "C23162", "0603WAF4701T5E"),
    "R2": ("Device", "R", "22R", R0603, "C23345", "0603WAF220JT5E"),
    "R3": ("Device", "R", "1k", R0603, "C21190", "0603WAF1001T5E"),
    "R4": ("Device", "R", "1k", R0603, "C21190", "0603WAF1001T5E"),
    "R5": ("Device", "R", "220k", R0603, "C22961", "0603WAF2203T5E"),
    "R6": ("Device", "R", "220k", R0603, "C22961", "0603WAF2203T5E"),
    "R7": ("Device", "R", "120k", R0603, "C25808", "0603WAF1203T5E"),
    "R8": ("Device", "R", "220k", R0603, "C22961", "0603WAF2203T5E"),
    "R9": ("Device", "R", "1M", R0603, "C22935", "0603WAF1004T5E"),
    "R10": ("Device", "R", "10k", R0603, "C25804", "0603WAF1002T5E"),
    "C1": ("Device", "C", "100nF 50V", "Capacitor_SMD:C_0603_1608Metric", "C14663", "CC0603KRX7R9BB104"),
    "C2": ("Device", "C", "4.7uF 16V", "Capacitor_SMD:C_0603_1608Metric", "C19666", "CL10A475KO8NNNC"),
    "C3": ("Device", "C", "4.7uF 16V", "Capacitor_SMD:C_0603_1608Metric", "C19666", "CL10A475KO8NNNC"),
    "J1": ("Connector_Generic", "Conn_01x01", "CI-V", WIRE, "", "cable"),
    "J2": ("Connector_Generic", "Conn_01x01", "GND", WIRE, "", "cable"),
    "J3": ("Connector_Generic", "Conn_01x01", "KEY", WIRE, "", "cable"),
    "J4": ("Connector_Generic", "Conn_01x01", "GND", WIRE, "", "cable"),
    "J5": ("Connector_Generic", "Conn_01x01", "BAT+", WIRE, "", "battery"),
    "J6": ("Connector_Generic", "Conn_01x01", "BAT-", WIRE, "", "battery"),
    "J7": ("Connector_Generic", "Conn_01x01", "XB+", "tokei:SolderHole_0.9mm", "", "solder hole under XIAO BAT+ pad"),
}

# ネット名: [(ref, ピン番号), ...]
# ピン番号: Q1 は 1=G、2=S、3=D。D1、D2 と LED は 1=K、2=A。
# U2（MCP73831、SOT-23-5）は 1=STAT（つながない）、2=VSS、3=VBAT、4=VDD、5=PROG。
NETS = {
    "+5V": [("U1", "14"), ("R7", "1"), ("U2", "4"), ("C2", "1")],
    "VBUS_SENSE": [("R7", "2"), ("R8", "1"), ("U1", "4")],
    "+3V3": [("U1", "12"), ("Q1", "1"), ("R1", "1")],
    "CIV_NODE": [("R1", "2"), ("Q1", "2"), ("D1", "2"), ("U1", "6")],
    "TXD": [("U1", "5"), ("D1", "1")],
    "CIV_D": [("Q1", "3"), ("R2", "1")],
    "CIV": [("R2", "2"), ("J1", "1")],
    "LEDG": [("U1", "11"), ("R3", "1")],
    "LEDG_A": [("R3", "2"), ("LED1", "2")],
    "LEDR": [("U1", "8"), ("R4", "1")],
    "LEDR_A": [("R4", "2"), ("LED2", "2")],
    "BAT+": [("J5", "1"), ("R5", "1"), ("U2", "3"), ("C3", "1"), ("D2", "2")],
    "XBAT": [("D2", "1"), ("J7", "1")],
    "PROG": [("U2", "5"), ("R10", "1")],
    "BAT_SENSE": [("R5", "2"), ("R6", "1"), ("C1", "1"), ("U1", "2")],
    "KEY": [("J3", "1"), ("R9", "1")],
    "KEY_SENSE": [("R9", "2"), ("U1", "3")],
    "GND": [("U1", "13"), ("LED1", "1"), ("LED2", "1"), ("R6", "2"), ("R8", "2"), ("C1", "2"),
            ("J2", "1"), ("J4", "1"), ("J6", "1"), ("U2", "2"), ("R10", "2"), ("C2", "2"), ("C3", "2")],
}

# つながない XIAO のピン（回路図では未接続の印を付ける）
XIAO_NC = ["1", "7", "9", "10"]
# つながないピンの全部（ref, ピン番号）。回路図の接続表との照合に使う
NC = [("U1", p) for p in XIAO_NC] + [("U2", "1")]

XIAO_PINS = [  # (番号, 名前, 側, 上からの順番)
    ("1", "D0/GPIO2", "L", 0), ("2", "D1/GPIO3", "L", 1), ("3", "D2/GPIO4", "L", 2), ("4", "D3/GPIO5", "L", 3),
    ("5", "D4/GPIO6", "L", 4), ("6", "D5/GPIO7", "L", 5), ("7", "D6/GPIO21", "L", 6),
    ("14", "5V", "R", 0), ("13", "GND", "R", 1), ("12", "3V3", "R", 2), ("11", "D10/GPIO10", "R", 3),
    ("10", "D9/GPIO9", "R", 4), ("9", "D8/GPIO8", "R", 5), ("8", "D7/GPIO20", "R", 6),
]


def pin_net():
    m = {}
    for net, nodes in NETS.items():
        for ref, pin in nodes:
            assert (ref, pin) not in m, (ref, pin)
            m[(ref, pin)] = net
    return m
