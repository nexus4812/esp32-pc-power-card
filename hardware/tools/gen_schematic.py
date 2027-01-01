"""pc-power-card.kicad_sch を生成する。回路を変えるときはこのファイルを直す。

実行: ../kicad.sh python3 tools/gen_schematic.py
"""
import json, re, uuid

NAME = "pc-power-card"
LIB = "/usr/share/kicad/symbols/"
NS = uuid.UUID("6f0c3c1e-3f5a-4a52-9f3c-0d7e5c1b2a10")
uid = lambda s: str(uuid.uuid5(NS, s))
ROOT = uid("root")


# --- S式の読み書き ---
def parse(t):
    stack = [[]]
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', t):
        k = m.group(0)
        if k == "(":
            stack.append([])
        elif k == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(k)
    return stack[0][0]


def dump(x):
    return x if isinstance(x, str) else "(" + " ".join(map(dump, x)) + ")"


q = lambda s: json.dumps(s, ensure_ascii=False)
_libs = {}


def lib_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib == NAME:
        return CUSTOM[name]
    if lib not in _libs:
        _libs[lib] = parse(open(LIB + lib + ".kicad_sym", encoding="utf-8").read())
    for s in _libs[lib]:
        if isinstance(s, list) and s[0] == "symbol" and s[1] == q(name):
            assert not any(isinstance(c, list) and c[0] == "extends" for c in s), lib_id
            return [s[0], q(lib_id)] + s[2:]
    raise KeyError(lib_id)


def box(name, left, right, w=10.16):
    """左右にピンが並ぶ四角い部品。ピンは (番号, 名前, 種類)。"""
    n = max(len(left), len(right))
    h = (n + 1) * 1.27
    eff = "(effects (font (size 1.27 1.27)))"
    pins = ""
    for side, lst in ((-1, left), (1, right)):
        for i, p in enumerate(lst):
            if p is None:
                continue
            y = (n - 1) * 1.27 - i * 2.54
            pins += (f'(pin {p[2]} line (at {side*(w+2.54):.2f} {y:.2f} {0 if side < 0 else 180})'
                     f' (length 2.54) (name {q(p[1])} {eff}) (number {q(p[0])} {eff}))')
    return parse(
        f'(symbol "{NAME}:{name}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)'
        f'(property "Reference" "U" (at 0 {h+1.5:.2f} 0) {eff})(property "Value" "{name}" (at 0 {-h-1.5:.2f} 0) {eff})'
        f'(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))'
        f'(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))'
        f'(symbol "{name}_0_1" (rectangle (start {-w:.2f} {h:.2f}) (end {w:.2f} {-h:.2f})'
        f' (stroke (width 0.254) (type default)) (fill (type background))))'
        f'(symbol "{name}_1_1" {pins}))')


IO, PI, PO, PA, IN, OC = "bidirectional", "power_in", "power_out", "passive", "input", "open_collector"
# 標準のPCIe記号は12Vのピンが内部でつながっているため、全ピンを独立させた記号を使う
SLOT_A = "PRSNT1# +12V +12V GND TCK TDI TDO TMS +3.3V +3.3V PERST# GND REFCLK+ REFCLK- GND PERp0 PERn0 GND".split()
SLOT_B = "+12V +12V +12V GND SMCLK SMDAT GND +3.3V TRST# 3.3Vaux WAKE# RSVD GND PETp0 PETn0 GND PRSNT2# GND".split()
CUSTOM = {
    "PCIE_X1": box("PCIE_X1", [(f"A{i+1}", n, PA) for i, n in enumerate(SLOT_A)],
                   [(f"B{i+1}", n, PA) for i, n in enumerate(SLOT_B)], 15.24),
    "XIAO_ESP32S3": box("XIAO_ESP32S3",
        [("1", "D0/GPIO1", IO), ("2", "D1/GPIO2", IO), ("3", "D2/GPIO3", IO), ("4", "D3/GPIO4", IO),
         ("5", "D4/GPIO5", IO), ("6", "D5/GPIO6", IO), ("7", "D6/GPIO43", IO)],
        [("14", "5V", PA), ("13", "GND", PI), ("12", "3V3", PI), ("11", "D10/GPIO9", IO),
         ("10", "D9/GPIO8", IO), ("9", "D8/GPIO7", IO), ("8", "D7/GPIO44", IO)], 15.24),
    "TPS2553DBV": box("TPS2553DBV",
        [("1", "IN", PI), ("3", "EN", IN), ("2", "GND", PI)],
        [("6", "OUT", PO), ("4", "~{FAULT}", OC), ("5", "ILIM", PA)]),
    "LM66100DCK": box("LM66100DCK",
        [("1", "VIN", PI), ("3", "~{CE}", IN), ("2", "GND", PI)],
        [("6", "VOUT", PO), ("5", "ST", PA), ("4", "NC", PA)]),
    "LTV-217": box("LTV-217",
        [("1", "A", PA), ("2", "K", PA)], [("4", "C", PA), ("3", "E", PA)], 7.62),
}

R, C = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"
HDR = "Connector_PinHeader_2.54mm:PinHeader_1x0%d_P2.54mm_Vertical"
TP = "TestPoint:TestPoint_Pad_D1.5mm"
OPTO = "Package_SO:SOP-4_4.4x2.6mm_P1.27mm"

# (番号, シンボル, 値, フットプリント, LCSC番号, x, y, {ピン: ネット})。Noneは未接続
PARTS = []


def add(ref, sym, val, fp, lcsc, x, y, nets):
    PARTS.append((ref, sym, val, fp, lcsc, x, y, nets))


def two(ref, kind, val, lcsc, x, y, a, b, fp=None):
    add(ref, "Device:" + kind, val, fp or (R if kind == "R" else C), lcsc, x, y, {"1": a, "2": b})


# PCIeスロット
add("J1", NAME + ":PCIE_X1", "PCIe x1", "Connector_PCBEdge:BUS_PCIexpress_x1", "", 60, 90,
    {"B10": "SLOT_3V3AUX", "B8": "SLOT_3V3", "A9": "SLOT_3V3", "A10": "SLOT_3V3", "GND": "GND"})
# 電源: スロット -> JP1 -> 電流制限 -> 大容量コンデンサ -> 逆流防止 -> XIAO
add("JP1", "Connector_Generic:Conn_01x02", "AUX enable", HDR % 2, "", 125, 40, {"1": "SLOT_3V3AUX", "2": "AUX_IN"})
two("C1", "C", "10uF", "C19702", 145, 45, "AUX_IN", "GND")
two("C2", "C", "100nF", "C1591", 160, 45, "AUX_IN", "GND")
add("U2", NAME + ":TPS2553DBV", "TPS2553DBVR", "Package_TO_SOT_SMD:SOT-23-6", "C55266", 195, 45,
    {"1": "AUX_IN", "3": "AUX_IN", "2": "GND", "6": "AUX_BULK", "4": None, "5": "ILIM"})
two("R1", "R", "80.6k 1%", "C23249", 230, 50, "ILIM", "GND")
two("C3", "C_Polarized", "1000uF 6.3V", "C49256842", 250, 45, "AUX_BULK", "GND", "Capacitor_SMD:CP_Elec_8x10")
two("C4", "C", "10uF", "C19702", 275, 45, "AUX_BULK", "GND")
add("U3", NAME + ":LM66100DCK", "LM66100DCKR", "Package_TO_SOT_SMD:SOT-363_SC-70-6", "C2869734", 305, 45,
    {"1": "AUX_BULK", "3": "AUX_OFF", "2": "GND", "6": "3V3", "5": "GND", "4": "GND"})
two("R2", "R", "10k", "C25804", 345, 35, "USB_5V", "AUX_OFF")
two("R3", "R", "100k", "C25803", 345, 60, "AUX_OFF", "GND")
two("C5", "C", "10uF", "C19702", 365, 45, "3V3", "GND")
two("C6", "C", "100nF", "C1591", 380, 45, "3V3", "GND")
# マイコン
add("U1", NAME + ":XIAO_ESP32S3", "XIAO ESP32S3", NAME + ":XIAO_THT", "", 175, 110,
    {"4": "PC_STATE", "5": "PWR_GPIO", "6": "RST_GPIO", "14": "USB_5V", "13": "GND", "12": "3V3"})
# PC状態の検知
two("R10", "R", "10k", "C25804", 125, 165, "SLOT_3V3", "PC_STATE")
two("R11", "R", "100k", "C25803", 140, 165, "PC_STATE", "GND")
two("C7", "C", "100nF", "C1591", 155, 165, "PC_STATE", "GND")
# ボタン出力（2系統）
for name, n, y in (("PWR", 0, 105), ("RST", 1, 155)):
    g, a, l = name + "_GPIO", name + "_OPTO", name + "_LED"
    two(f"R{6+n}", "R", "10k", "C25804", 230, y, g, "GND")
    two(f"R{4+n}", "R", "330", "C23138", 245, y, g, a)
    two(f"R{8+n}", "R", "1k", "C21190", 260, y, g, l)
    add(f"D{1+n}", "Device:LED", name + " red", "LED_SMD:LED_0603_1608Metric", "C2286", 285, y + 15,
        {"2": l, "1": "GND"})
    add(f"U{4+n}", NAME + ":LTV-217", "LTV-217-B-G", OPTO, "C115450", 290, y,
        {"1": a, "2": "GND", "4": name + "_BTN_P", "3": name + "_BTN_N"})
# マザーボード側とケースのボタン側は並列
for ref, val, y in (("J2", "To PANEL1", 110), ("J3", "From case buttons", 145)):
    add(ref, "Connector_Generic:Conn_01x04", val, HDR % 4, "", 355, y,
        {"1": "PWR_BTN_P", "2": "PWR_BTN_N", "3": "RST_BTN_P", "4": "RST_BTN_N"})
# 測定用の端子
for i, n in enumerate(("SLOT_3V3AUX", "AUX_BULK", "3V3", "USB_5V", "SLOT_3V3", "GND")):
    add(f"TP{i+1}", "Connector:TestPoint", n, TP, "", 130 + i * 22, 210, {"1": n})
# 金具用のねじ穴。電気的にはどこにもつながない
for i in range(3):
    add(f"H{i+1}", "Mechanical:MountingHole", "Bracket", "MountingHole:MountingHole_3.2mm_M3", "", 285 + i * 25, 235, {})
for i, n in enumerate(("SLOT_3V3AUX", "SLOT_3V3", "AUX_IN", "GND")):
    add(f"#FLG0{i+1}", "power:PWR_FLAG", "PWR_FLAG", "", "", 275 + i * 25, 210, {"1": n})

TEXTS = [(105, 20, "電源: 3.3Vaux → 電流制限(最大371mA) → 1000uF → 逆流防止 → XIAO。USBをつなぐとU3が切れる"),
         (105, 145, "PC状態: 通常3.3VがあればON"), (215, 85, "ボタン出力: GPIOがHIGHの間だけ押す"),
         (335, 90, "J2とJ3は並列"), (105, 195, "測定用の端子")]


def pins_of(sym):
    for unit in sym:
        if isinstance(unit, list) and unit[0] == "symbol":
            for p in unit:
                if isinstance(p, list) and p[0] == "pin":
                    d = {c[0]: c for c in p if isinstance(c, list)}
                    yield (d["number"][1].strip('"'), d["name"][1].strip('"'),
                           float(d["at"][1]), float(d["at"][2]), int(float(d["at"][3])))


def build():
    libs, body = {}, []
    for ref, lib_id, val, fp, lcsc, x, y, nets in PARTS:
        x, y = round(x / 1.27) * 1.27, round(y / 1.27) * 1.27
        sym = libs.setdefault(lib_id, lib_symbol(lib_id))
        pins = list(pins_of(sym))
        known = {p[0] for p in pins} | {p[1] for p in pins}
        assert set(nets) <= known, (ref, set(nets) - known)
        ys = [p[3] for p in pins] or [0]
        hide = ref.startswith("#")
        side = lib_id in ("Device:R", "Device:C", "Device:C_Polarized")
        rx, ry = (x + 2.54, y - 1.27) if side else (x, y - max(ys) - 6.35)
        vx, vy = (x + 2.54, y + 1.27) if side else (x, y - max(ys) - 3.81)
        just = "(justify left)" if side else ""
        prop = lambda k, v, px, py, h: (f'(property {q(k)} {q(v)} (at {px:.2f} {py:.2f} 0) (effects (font (size 1.27 1.27))'
                                        f' {just} {"(hide yes)" if h else ""}))')
        body.append(
            f'(symbol (lib_id {q(lib_id)}) (at {x:.2f} {y:.2f} 0) (unit 1) (exclude_from_sim no)'
            f' (in_bom {"no" if hide or ref.startswith("TP") or ref[0] == "H" or ref == "J1" else "yes"}) (on_board {"no" if hide else "yes"}) (dnp no) (uuid {q(uid(ref))})'
            + prop("Reference", ref, rx, ry, hide) + prop("Value", val, vx, vy, hide)
            + prop("Footprint", fp, x, y, True) + prop("Datasheet", "", x, y, True)
            + (prop("LCSC", lcsc, x, y, True) if lcsc else "")
            + "".join(f'(pin {q(p[0])} (uuid {q(uid(ref + "." + p[0]))}))' for p in pins)
            + f'(instances (project {q(NAME)} (path "/{ROOT}" (reference {q(ref)}) (unit 1)))))')
        done = set()
        for num, name, px, py, ang in pins:
            net = nets.get(num, nets.get(name))
            pos = (round(x + px, 2), round(y - py, 2))
            if pos in done:
                continue
            done.add(pos)
            at = f"{pos[0]:.2f} {pos[1]:.2f}"
            if net is None:
                body.append(f'(no_connect (at {at}) (uuid {q(uid(ref + num + "nc"))}))')
                continue
            rot = {0: 180, 180: 0, 90: 270, 270: 90}[ang]
            j = "right" if rot in (180, 270) else "left"
            body.append(f'(global_label {q(net)} (shape passive) (at {at} {rot}) (effects (font (size 1 1)) (justify {j}))'
                        f' (uuid {q(uid(ref + num + "l"))}))')
    for i, (x, y, t) in enumerate(TEXTS):
        body.append(f'(text {q(t)} (exclude_from_sim no) (at {x} {y} 0) (effects (font (size 2 2)) (justify left)) (uuid {q(uid("t%d" % i))}))')
    return (f'(kicad_sch (version 20250114) (generator "gen_schematic") (generator_version "1") (uuid {q(ROOT)}) (paper "A3")'
            f'(title_block (title "PC Power Card") (rev "0.3"))\n(lib_symbols {" ".join(map(dump, libs.values()))})\n'
            + "\n".join(body) + '\n(sheet_instances (path "/" (page "1"))))\n')


if __name__ == "__main__":
    open(NAME + ".kicad_sch", "w", encoding="utf-8").write(build())
    strip = lambda s: [s[0], q(s[1].strip('"').split(":")[1])] + s[2:]
    open(NAME + ".kicad_sym", "w", encoding="utf-8").write(
        '(kicad_symbol_lib (version 20241209) (generator "gen_schematic")\n'
        + "\n".join(dump(strip(s)) for s in CUSTOM.values()) + ")\n")
    print("parts:", len(PARTS))
