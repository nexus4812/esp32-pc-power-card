"""pc-power-card.kicad_pcb を生成する（部品配置、外形、GNDベタ）。

place : 配置して build/board.dsn を書き出す
finish: 自動配線の結果 build/board.ses を取り込み、GNDベタを塗って保存する
座標はJ1のB1パッドの中心を原点とし、単位はmm、上がマイナス。
"""
import os, re, sys
import pcbnew
sys.path.insert(0, os.path.dirname(__file__))
from gen_schematic import NAME, PARTS, uid

OX, OY = 100.0, 120.0
FP = "/usr/share/kicad/footprints/"
mm = pcbnew.FromMM
pt = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))

RIGHT, TOP, STEP = 49.6, -46.8, -10.2   # STEP: スロットの外側に張り出す部分の下端

# 金具用の部分。PCIe CEM 4.0の61図（標準）と66図（ロープロファイル）による。下の穴は共通。
# 図の基準: X = 切り欠きの中心(x=11.5)、W = 端子の下端(y=3.45)
LEFT = 11.5 - 57.15            # カードの左端
HOLE_X = 11.5 - 49.65
HOOK_BOTTOM = 3.45 - 4.5       # 68.90 - 64.40
HOLE_Y1 = HOOK_BOTTOM - 4.85
HOLE_Y2 = HOLE_Y1 - 53.90      # ロープロファイルカード用の金具
HOLE_Y3 = HOLE_Y1 - 85.40      # 標準の金具
HOOK_R = LEFT + 15.0
GAP_Y = HOOK_BOTTOM - 8.25     # 金具部分と端子の間の下端
ARM_TOP = HOLE_Y3 - 5.2        # 全体の高さを100mm以内にする
OUTLINE = [(-0.65, -4.95), (-0.65, GAP_Y), (HOOK_R, GAP_Y), (HOOK_R, HOOK_BOTTOM), (LEFT, HOOK_BOTTOM), (LEFT, ARM_TOP),
           (HOOK_R, ARM_TOP), (HOOK_R, TOP - 12), (HOOK_R + 12, TOP), (RIGHT, TOP), (RIGHT, STEP), (19.65, STEP), (19.65, -4.95)]

PLACE = {  # ref: (x, y, 回転)
    "H1": (HOLE_X, HOLE_Y1, 0), "H2": (HOLE_X, HOLE_Y2, 0), "H3": (HOLE_X, HOLE_Y3, 0),
    "J1": (0, 0, 0), "U1": (9.5, -35.5, 0),
    "R10": (2, -13, 90), "R11": (4.2, -13, 90), "C7": (6.4, -13, 90),
    "JP1": (9.2, -10.5, 180), "C1": (12, -12, 90), "C2": (14.1, -12, 90),
    "U2": (17.4, -12, 0), "R1": (17.4, -15.5, 0), "C4": (21.2, -13, 90), "C3": (28.4, -16.5, 0),
    "U3": (22.5, -24, 90), "R3": (22.5, -28.3, 0), "R2": (22.5, -31.3, 0),
    "C5": (21.5, -36, 90), "C6": (23.7, -36, 90),
    "R6": (27, -41, 90), "R4": (29.2, -41, 90), "R8": (31.4, -41, 90), "U4": (37, -42, 0), "D1": (37, -37.5, 0),
    "R7": (27, -30, 90), "R5": (29.2, -30, 90), "R9": (31.4, -30, 90), "U5": (37, -31, 0), "D2": (37, -26.5, 0),
    "J2": (47.8, -42, 0), "J3": (47.8, -28, 0),
    "TP1": (36, -16, 0), "TP2": (40.5, -16, 0), "TP3": (45, -16, 0),
    "TP4": (36, -12.3, 0), "TP5": (40.5, -12.3, 0), "TP6": (45, -12.3, 0),
}
POWER = ("3V3", "AUX_IN", "AUX_BULK", "SLOT_3V3AUX")


def netlist():
    t = open("build/net.net", encoding="utf-8").read()
    out = {}
    for b in re.split(r"\(net\s", t[t.index("(nets"):])[1:]:
        n = re.search(r'\(name "([^"]*)"', b).group(1)
        for r, p in re.findall(r'\(ref "([^"]*)"\)\s*\(pin "([^"]*)"', b):
            out[r, p] = n
    return out


def line(b, x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(x1, y1)); s.SetEnd(pt(x2, y2))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)


def text(b, t, x, y, size=0.8, rot=0, layer=pcbnew.F_SilkS):
    s = pcbnew.PCB_TEXT(b)
    s.SetText(t); s.SetPosition(pt(x, y)); s.SetLayer(layer)
    s.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); s.SetTextThickness(mm(0.13))
    s.SetMirrored(layer == pcbnew.B_SilkS)
    s.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T)); b.Add(s)


def keepout(b, x1, y1, x2, y2, tracks=True, fill=True, name=""):
    z = pcbnew.ZONE(b)
    z.SetZoneName(name)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(not fill)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        o.Append(pt(x, y))
    b.Add(z)


def place():
    b = pcbnew.CreateEmptyBoard()
    b.GetDesignSettings().SetBoardThickness(mm(1.6))
    ns = b.GetDesignSettings().m_NetSettings
    d = ns.GetDefaultNetclass()
    d.SetClearance(mm(0.2)); d.SetTrackWidth(mm(0.25)); d.SetViaDiameter(mm(0.7)); d.SetViaDrill(mm(0.35))
    nets, objs = netlist(), {}
    for name in sorted(set(nets.values())):
        objs[name] = pcbnew.NETINFO_ITEM(b, name); b.Add(objs[name])
    for ref, _, val, fpid, lcsc, *_ in PARTS:
        if ref.startswith("#"):
            continue
        lib, fpn = fpid.split(":")
        f = pcbnew.FootprintLoad("pcpower.pretty" if lib == NAME else FP + lib + ".pretty", fpn)
        f.SetFPID(pcbnew.LIB_ID(lib, fpn))
        f.SetReference(ref); f.SetValue(val)
        f.SetPath(pcbnew.KIID_PATH("/" + uid(ref)))
        if lcsc:
            f.SetField("LCSC", lcsc); f.GetField("LCSC").SetVisible(False)
        x, y, r = PLACE[ref]
        f.SetPosition(pt(x, y)); f.SetOrientationDegrees(r)
        for p in f.Pads():
            if (ref, p.GetNumber()) in nets:
                p.SetNet(objs[nets[ref, p.GetNumber()]])
        f.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); f.Reference().SetTextThickness(mm(0.13))
        if ref[:2] in ("TP", "J1", "J2", "J3", "U1", "H1", "H2", "H3"):
            f.Reference().SetVisible(False)
        if r == 90 and ref[0] in "RC":
            f.Reference().SetPosition(pt(x, y - 2.1)); f.Reference().SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
            f.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        if ref == "J1":  # 端子の間のレジストは細すぎるので、つなげて開ける
            f.SetAllowSolderMaskBridges(True)
            for p in f.Pads():
                p.SetLocalSolderMaskMargin(mm(0.16))
        b.Add(f)
    # 外形。スロットに入る部分の外形はJ1のフットプリントが持つ
    for p, n in zip(OUTLINE, OUTLINE[1:]):
        line(b, *p, *n)
    # スロットに入る部分: ビアは禁止。配線は端子から真上に出すだけにする
    keepout(b, -0.65, -4.5, 19.65, 3.45, tracks=False)
    keepout(b, -0.65, 2.3, 19.65, 3.45)
    for i in range(19):
        keepout(b, i + 0.45, -2.4, i + 0.55, 2.3)
    keepout(b, 10.2, -5.6, 12.8, -3.0)  # 切り欠きの周り
    # 基板の端
    e = 0.4
    # 金具が触れる所には銅を置かない
    keepout(b, LEFT, HOLE_Y1 - 5.3, HOOK_R, HOOK_BOTTOM, fill=False)
    keepout(b, LEFT, ARM_TOP, HOOK_R, HOLE_Y2 + 5.3, fill=False)
    # 配線は部品のある側だけで行う（自動配線のときだけ使い、finishで消す）
    keepout(b, LEFT, HOLE_Y2 + 5.3, -0.65 + e, HOLE_Y1 - 5.3, name="route-only")
    for a in ((-0.65, GAP_Y - e, -0.65 + e, -4.5), (-0.65, TOP, RIGHT, TOP + e), (RIGHT - e, TOP, RIGHT, STEP),
              (19.65 - e, STEP - e, RIGHT, STEP), (19.65 - e, STEP, 19.65, -4.5)):
        keepout(b, *a)
    for ref, t in (("J2", "MB"), ("J3", "CASE")):
        x, y, _ = PLACE[ref]
        text(b, t, x - 0.6, y - 2.4, 1.0)
        for i, n in enumerate(("PWR", "GND", "RST", "GND")):
            text(b, n, x - 2.9, y + 2.54 * i, 0.8)
    for ref, t in (("TP1", "AUX"), ("TP2", "BULK"), ("TP3", "3V3"), ("TP4", "USB"), ("TP5", "SLOT"), ("TP6", "GND")):
        text(b, t, PLACE[ref][0], PLACE[ref][1] - 1.6, 0.8)
    text(b, "USB", 9.5, -44.9, 0.8)
    text(b, "PC Power Card v0.3", 34, -22, 1.2, 0, pcbnew.B_SilkS)
    b.GetTitleBlock().SetTitle("PC Power Card"); b.GetTitleBlock().SetRevision("0.3")
    b.Save("build/placed.kicad_pcb")
    b = pcbnew.LoadBoard("build/placed.kicad_pcb")
    print("dsn:", pcbnew.ExportSpecctraDSN(b, "build/board.dsn"))
    # 電源は太くする
    t = open("build/board.dsn", encoding="utf-8").read()
    m = re.search(r'\(class kicad_default (.*?)\(circuit(.*?)\)\s*\(rule.*?\)\s*\)\s*\)', t, re.S)
    assert m, "class not found"
    names = re.sub(r'(?<=\s)"?(%s)"?(?=\s)' % "|".join(map(re.escape, POWER)), "", " " + m.group(1))
    rule = '(class %s %s (circuit%s) (rule (width %d) (clearance 200)))'
    t = t.replace(m.group(0), rule % ("kicad_default", names, m.group(2), 250) + "\n" +
                  rule % ("power", " ".join('"%s"' % p for p in POWER), m.group(2), 400))
    open("build/board.dsn", "w", encoding="utf-8").write(t)


def stitch(b, gnd):
    """空いている場所に、表裏のGNDをつなぐビアを置く。"""
    gap, n = mm(0.35 + 0.3), 0
    items = [p for f in b.GetFootprints() for p in f.Pads()] + list(b.GetTracks())
    x = LEFT + 1.65
    while x < RIGHT - 1:
        arm = x < HOOK_R - 1
        y = HOLE_Y2 + 6.5 if arm else TOP + 1.5
        while y < (HOLE_Y1 - 6 if arm else GAP_Y - 1 if x < 0.5 else STEP - 1 if x > 18.5 else -5.5):
            p = pt(x, y)
            box = pcbnew.BOX2I(pcbnew.VECTOR2I(p.x - gap, p.y - gap), pcbnew.VECTOR2I(2 * gap, 2 * gap))
            if not any(i.HitTest(box, False, 0) for i in items):
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(p); v.SetWidth(mm(0.7)); v.SetDrill(mm(0.35)); v.SetNet(gnd); b.Add(v); n += 1
            y += 4.0
        x += 4.0
    return n


def finish():
    b = pcbnew.LoadBoard("build/placed.kicad_pcb")
    assert pcbnew.ImportSpecctraSES(b, "build/board.ses")
    for z in [z for z in b.Zones() if z.GetZoneName() == "route-only"]:
        b.Delete(z)
    gnd = b.FindNet("GND")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer); z.SetNet(gnd); z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.25))
        z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.4))
        o = z.Outline(); o.NewOutline()
        for x, y in ((-0.15, -3.2), (-0.15, GAP_Y - .5), (HOOK_R + .5, GAP_Y - .5), (HOOK_R + .5, HOOK_BOTTOM - .5),
                     (LEFT + .5, HOOK_BOTTOM - .5), (LEFT + .5, ARM_TOP + .5), (HOOK_R - .5, ARM_TOP + .5), (HOOK_R - .5, TOP + .5), (RIGHT - .5, TOP + .5), (RIGHT - .5, STEP - .5), (19.15, STEP - .5), (19.15, -3.2)):
            o.Append(pt(x, y))
        b.Add(z)
    print("stitching vias:", stitch(b, gnd))
    b.GetDesignSettings().m_CopperEdgeClearance = mm(0.5)  # 検査の基準0.4mmより余裕を持たせる
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(NAME + ".kicad_pcb", b, True)  # Trueで.kicad_proを上書きしない
    print("tracks:", len(b.GetTracks()))


if __name__ == "__main__":
    {"place": place, "finish": finish}[sys.argv[1]]()
