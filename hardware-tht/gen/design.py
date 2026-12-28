# リード部品だけで作る基板の部品と接続の定義。回路図と基板の両方がこれを使う。
# 電源は XIAO の USB Type-C と充電池。充電 IC（U2、R10、C2、C3）が電池を約 100 mA で充電し、D2 を通して XIAO へ給電する。
PROJECT = "tokei-awase-board-tht"

R_FP = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
WIRE = "tokei:WirePad_1.0mm"
D_FP = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"
# C2、C3（村田 RDEC71H475K2K1H03B、幅 5.5 mm、厚み 3.15 mm、足の間隔 5 mm）。枠 7.0 × 3.5 mm が本体を覆う
C5_FP = "Capacitor_THT:C_Rect_L7.0mm_W3.5mm_P5.00mm"

# ref: (ライブラリ, シンボル, 値, フットプリント, 秋月電子通商の販売コード, 型番)
# LED1 は黄緑（順電圧 2.1 V）。緑（525 nm）は順電圧が約 3.1 V で、3.3 V の端子では暗い。電線用の穴（J1 から J7）は部品の一覧に入れない。
PARTS = {
    "U1": ("tokei", "XIAO_ESP32C3", "XIAO ESP32C3", "tokei:XIAO_ESP32C3_THT", "117454", "XIAO ESP32C3"),
    "Q1": ("Device", "Q_NMOS_SDG", "INK021ABS1", "tokei:TO-92S_Formed_P2.54", "114774", "INK021ABS1-T112"),
    "D1": ("Device", "D_Schottky", "1N5819", D_FP, "117244", "1N5819"),
    "D2": ("Device", "D_Schottky", "1N5819", D_FP, "117244", "1N5819"),
    # U2 は充電 IC（SOT-23-5）を秋月の変換基板 AE-SOT23（販売コード 103659、DIP6）に載せたもの。
    # 基板の穴は DIP の番号: 1 STAT、2 VSS、3 VBAT、4 VDD、5 つながない、6 PROG
    "U2": ("tokei", "MCP73831_AE-SOT23", "MCP73831 on AE-SOT23", "tokei:AE-SOT23_DIP6", "113288", "MCP73831T-2ATI/OT + AE-SOT23 (103659)"),
    "LED1": ("Device", "LED", "YEL-GRN 3mm", "LED_THT:LED_D3.0mm", "111637", "OSG8HA3Z74A"),
    "LED2": ("Device", "LED", "RED 3mm", "LED_THT:LED_D3.0mm", "111577", "OSR5JA3Z74A"),
    "R1": ("Device", "R", "10k", R_FP, "125103", "1/4W 10k"),
    "R2": ("Device", "R", "22R", R_FP, "103821", "1/4W 22R"),
    "R3": ("Device", "R", "1k", R_FP, "125102", "1/4W 1k"),
    "R4": ("Device", "R", "1k", R_FP, "125102", "1/4W 1k"),
    "R5": ("Device", "R", "220k", R_FP, "125224", "1/4W 220k"),
    "R6": ("Device", "R", "220k", R_FP, "125224", "1/4W 220k"),
    "R7": ("Device", "R", "120k", R_FP, "125124", "1/4W 120k"),
    "R8": ("Device", "R", "220k", R_FP, "125224", "1/4W 220k"),
    "R9": ("Device", "R", "1M", R_FP, "125105", "1/4W 1M"),
    "R10": ("Device", "R", "10k", R_FP, "125103", "1/4W 10k"),
    "C1": ("Device", "C", "0.1uF", "Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm", "113582", "RDER71H104K0P1H03B"),
    "C2": ("Device", "C", "4.7uF", C5_FP, "108154", "RDEC71H475K2K1H03B"),
    "C3": ("Device", "C", "4.7uF", C5_FP, "108154", "RDEC71H475K2K1H03B"),
    "J1": ("Connector_Generic", "Conn_01x01", "CI-V", WIRE, "", "cable"),
    "J2": ("Connector_Generic", "Conn_01x01", "GND", WIRE, "", "cable"),
    "J3": ("Connector_Generic", "Conn_01x01", "KEY", WIRE, "", "cable"),
    "J4": ("Connector_Generic", "Conn_01x01", "GND", WIRE, "", "cable"),
    "J5": ("Connector_Generic", "Conn_01x01", "BAT+", WIRE, "", "cable"),
    "J6": ("Connector_Generic", "Conn_01x01", "BAT-", WIRE, "", "cable"),
    "J7": ("Connector_Generic", "Conn_01x01", "XB+", WIRE, "", "cable"),
}

# ネット名: [(ref, ピン番号), ...]
# D1、D2、LED1、LED2 は 1 番がカソード、2 番がアノード。
# Q1（INK021ABS1）は 1 番がソース、2 番がドレイン、3 番がゲート。
NETS = {
    "+5V": [("U1", "14"), ("R7", "1"), ("U2", "4"), ("C2", "1")],
    "VBUS_SENSE": [("R7", "2"), ("R8", "1"), ("U1", "4")],
    "+3V3": [("U1", "12"), ("Q1", "3"), ("R1", "1")],
    "CIV_NODE": [("R1", "2"), ("Q1", "1"), ("D1", "2"), ("U1", "6")],
    "TXD": [("U1", "5"), ("D1", "1")],
    "CIV_D": [("Q1", "2"), ("R2", "1")],
    "CIV": [("R2", "2"), ("J1", "1")],
    "LEDG": [("U1", "11"), ("R3", "1")],
    "LEDG_A": [("R3", "2"), ("LED1", "2")],
    "LEDR": [("U1", "8"), ("R4", "1")],
    "LEDR_A": [("R4", "2"), ("LED2", "2")],
    "BAT+": [("J5", "1"), ("R5", "1"), ("U2", "3"), ("C3", "1"), ("D2", "2")],
    "XBAT": [("D2", "1"), ("J7", "1")],
    "PROG": [("U2", "6"), ("R10", "1")],
    "BAT_SENSE": [("R5", "2"), ("R6", "1"), ("C1", "1"), ("U1", "2")],
    "KEY": [("J3", "1"), ("R9", "1")],
    "KEY_SENSE": [("R9", "2"), ("U1", "3")],
    "GND": [("U1", "13"), ("LED1", "1"), ("LED2", "1"), ("R6", "2"), ("R8", "2"), ("C1", "2"),
            ("J2", "1"), ("J4", "1"), ("J6", "1"), ("U2", "2"), ("R10", "2"), ("C2", "2"), ("C3", "2")],
}
# U1 の 1、7、9、10 番、U2 の 1（STAT）、5 番はどこにもつながない。

XIAO_PINS = [  # (番号, 名前, 側, 上からの順番)
    ("1", "D0/GPIO2", "L", 0), ("2", "D1/GPIO3", "L", 1), ("3", "D2/GPIO4", "L", 2), ("4", "D3/GPIO5", "L", 3),
    ("5", "D4/GPIO6", "L", 4), ("6", "D5/GPIO7", "L", 5), ("7", "D6/GPIO21", "L", 6),
    ("14", "5V", "R", 0), ("13", "GND", "R", 1), ("12", "3V3", "R", 2), ("11", "D10/GPIO10", "R", 3),
    ("10", "D9/GPIO9", "R", 4), ("9", "D8/GPIO8", "R", 5), ("8", "D7/GPIO20", "R", 6),
]


U2_PINS = [  # (番号, 名前, 側, 上からの順番)。変換基板 AE-SOT23 の DIP の番号
    ("1", "STAT", "L", 0), ("2", "VSS", "L", 1), ("3", "VBAT", "L", 2),
    ("6", "PROG", "R", 0), ("5", "NC", "R", 1), ("4", "VDD", "R", 2),
]


def pin_net():
    m = {}
    for net, nodes in NETS.items():
        for ref, pin in nodes:
            assert (ref, pin) not in m, (ref, pin)
            assert ref in PARTS, ref
            m[(ref, pin)] = net
    return m
