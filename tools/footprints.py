"""Footprint assignment and project footprint library (Crazyflie.pretty).

Stock KiCad footprints are used where a matching package exists. Parts whose exact land pattern
is not in the source (balun, BPF, dual LED, load switch, motor/battery pads) get simple
project footprints; these are approximations and must be checked against datasheets
before manufacturing.
"""
import os
import re
import uuid

FPDIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
LIB = "Crazyflie"

R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
L0402 = "Inductor_SMD:L_0402_1005Metric"

FP = {
    "U2": "Package_QFP:LQFP-64_10x10mm_P0.5mm",
    "U6": "Package_DFN_QFN:QFN-48-1EP_6x6mm_P0.4mm_EP4.6x4.6mm",
    "U9": "Package_LGA:Bosch_LGA-16_4.5x3mm_P0.5mm_LayoutBorder7x1y_ClockwisePinNumbering",
    "U10": "Package_LGA:ST_HLGA-10_2x2mm_P0.5mm_LayoutBorder3x2y",
    "U4": "Package_DFN_QFN:QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm",
    "U8": "Package_DFN_QFN:QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm",
    "U3": "Package_TO_SOT_SMD:SOT-23-5",
    "U5": "Package_TO_SOT_SMD:SOT-23-5",
    "U1": "Package_TO_SOT_SMD:SOT-23-5",
    "U11": LIB + ":TDFN-4_1.2x1.6mm_P0.5mm",
    "U7": LIB + ":Balun_0805_6pad",
    "U12": LIB + ":BPF_0603_4pad",
    "U13": LIB + ":BPF_0603_4pad",
    "Q1": "Package_TO_SOT_SMD:SOT-23", "Q2": "Package_TO_SOT_SMD:SOT-23",
    "Q3": "Package_TO_SOT_SMD:SOT-23", "Q4": "Package_TO_SOT_SMD:SOT-23",
    "D3": "Diode_SMD:D_SOD-323", "D4": "Diode_SMD:D_SOD-323",
    "D5": "Diode_SMD:D_SOD-323", "D6": "Diode_SMD:D_SOD-323",
    "D1": LIB + ":LED_Dual_RG_1608", "D2": LIB + ":LED_Dual_RG_1608",
    "D7": LIB + ":LED_0603_AK", "D8": LIB + ":LED_0603_AK",
    "X1": "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",
    "X3": "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",
    "X2": "Crystal:Crystal_SMD_2012-2Pin_2.0x1.2mm",
    "Y1": "RF_Antenna:Johanson_2450AT18x100",
    "P12": "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical",
    "P1": LIB + ":USB_Micro-B_Molex-105017-0001_ShieldGND",
    "P6": "Connector_PinHeader_2.54mm:PinHeader_1x10_P2.54mm_Vertical",
    "P11": "Connector_PinHeader_2.54mm:PinHeader_1x10_P2.54mm_Vertical",
    "P3": LIB + ":Pads_1x06_P1.27mm",
    "P4": LIB + ":Pads_1x04_P1.27mm",
    "P2": LIB + ":Pads_1x02_Charge",
    "P5": LIB + ":Pads_Battery",
    "P7": LIB + ":Pads_Motor", "P8": LIB + ":Pads_Motor", "P9": LIB + ":Pads_Motor", "P10": LIB + ":Pads_Motor",
    "TP1": LIB + ":TestPoint_Pad_D0.8mm", "TP2": LIB + ":TestPoint_Pad_D0.8mm",
    "TP3": LIB + ":TestPoint_Pad_D0.8mm",
    "SW1": "Button_Switch_SMD:SW_Push_SPST_NO_Alps_SKRK",
    "GS1": "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
    "GS2": "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
    "MH1": LIB + ":Pad_D1.5mm", "MH2": LIB + ":Pad_D1.5mm",
    "MH3": LIB + ":Hole_NPTH_D0.8mm", "MH4": LIB + ":Hole_NPTH_D0.8mm",
    "L1": "Inductor_SMD:L_0603_1608Metric", "L2": L0402, "L3": L0402, "L4": L0402,
    "C3": C0603, "C11": C0603, "C38": C0603, "C12": C0805,
}


def footprint_for(ref):
    if ref in FP:
        return FP[ref]
    if ref.startswith("R"):
        return R0402
    if ref.startswith("C"):
        return C0402
    raise KeyError(ref)


# --------------------------------------------------------------- footprint writer
def _u(*k):
    return str(uuid.uuid5(uuid.UUID("0b5f0c1e-2a8c-4c1b-9d35-6f2f0d1c2b3a"), "/".join(map(str, k))))


def _f(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class Fp:
    def __init__(self, name, descr, smd=True):
        self.name, self.descr, self.smd = name, descr, smd
        self.items = []
        self.pads = []

    def pad(self, num, x, y, w, h, shape="roundrect", layers=("F.Cu", "F.Paste", "F.Mask"), drill=None, kind=None):
        k = kind or ("smd" if drill is None else "thru_hole")
        s = '\t(pad "%s" %s %s\n\t\t(at %s %s)\n\t\t(size %s %s)\n' % (num, k, shape, _f(x), _f(y), _f(w), _f(h))
        if drill:
            s += "\t\t(drill %s)\n" % _f(drill)
        s += "\t\t(layers %s)\n" % " ".join('"%s"' % l for l in layers)
        if shape == "roundrect":
            s += "\t\t(roundrect_rratio 0.25)\n"
        s += '\t\t(uuid "%s")\n\t)\n' % _u(self.name, "pad", num, x, y)
        self.pads.append((x, y, w, h))
        self.items.append(s)

    def rect(self, layer, x0, y0, x1, y1, w):
        self.items.append('\t(fp_rect\n\t\t(start %s %s)\n\t\t(end %s %s)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)\n'
                          % (_f(x0), _f(y0), _f(x1), _f(y1), _f(w), layer, _u(self.name, layer, x0, y0)))

    def line(self, layer, x0, y0, x1, y1, w=0.12):
        self.items.append('\t(fp_line\n\t\t(start %s %s)\n\t\t(end %s %s)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)\n'
                          % (_f(x0), _f(y0), _f(x1), _f(y1), _f(w), layer, _u(self.name, layer, "l", x0, y0, x1, y1)))

    def text(self):
        xs = [p[0] - p[2] / 2 for p in self.pads] + [p[0] + p[2] / 2 for p in self.pads] or [0]
        ys = [p[1] - p[3] / 2 for p in self.pads] + [p[1] + p[3] / 2 for p in self.pads] or [0]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        self.rect("F.CrtYd", x0 - 0.2, y0 - 0.2, x1 + 0.2, y1 + 0.2, 0.05)
        self.rect("F.Fab", x0, y0, x1, y1, 0.1)
        attr = "smd" if self.smd else "through_hole"
        head = ('(footprint "%s"\n\t(version 20241229)\n\t(generator "crazyflie_gen")\n\t(generator_version "10.0")\n'
                '\t(layer "F.Cu")\n\t(descr "%s")\n' % (self.name, self.descr))
        props = ''
        for k, v, y, lay, hide in (("Reference", "REF**", y0 - 1.0, "F.SilkS", False),
                                   ("Value", self.name, y1 + 1.0, "F.Fab", False),
                                   ("Datasheet", "", 0, "F.Fab", True), ("Description", self.descr, 0, "F.Fab", True)):
            props += ('\t(property "%s" "%s"\n\t\t(at 0 %s 0)\n\t\t(layer "%s")\n%s\t\t(uuid "%s")\n\t\t(effects\n\t\t\t(font\n'
                      '\t\t\t\t(size 0.6 0.6)\n\t\t\t\t(thickness 0.1)\n\t\t\t)\n\t\t)\n\t)\n'
                      % (k, v, _f(y), lay, "\t\t(hide yes)\n" if hide else "", _u(self.name, k)))
        if self.name.startswith("Hole_NPTH"):
            attr = "exclude_from_pos_files exclude_from_bom"
        return head + props + "\t(attr %s)\n" % attr + "".join(self.items) + "\t(embedded_fonts no)\n)\n"


def custom():
    fps = []
    f = Fp("TDFN-4_1.2x1.6mm_P0.5mm", "Vishay TDFN-4 1.2x1.6mm (SiP32431DNP), approximate land pattern")
    for n, x, y in (("1", -0.5, -0.25), ("2", -0.5, 0.25), ("3", 0.5, 0.25), ("4", 0.5, -0.25)):
        f.pad(n, x, y, 0.45, 0.3)
    fps.append(f)
    f = Fp("Balun_0805_6pad", "2.45GHz balun, 0805 6-terminal (Johanson 2450BM14 style), approximate")
    for n, x, y in (("1", -0.5, 0.6), ("2", 0, 0.6), ("3", 0.5, 0.6), ("4", 0.5, -0.6), ("5", 0, -0.6), ("6", -0.5, -0.6)):
        f.pad(n, x, y, 0.3, 0.5)
    fps.append(f)
    f = Fp("BPF_0603_4pad", "2.45GHz band-pass filter, 0603 4-terminal (IN 4, OUT 2, GND 1/3), approximate")
    for n, x, y, w, h in (("4", -0.75, 0, 0.5, 0.7), ("2", 0.75, 0, 0.5, 0.7), ("1", 0, -0.55, 0.4, 0.35), ("3", 0, 0.55, 0.4, 0.35)):
        f.pad(n, x, y, w, h)
    fps.append(f)
    f = Fp("LED_Dual_RG_1608", "Dual LED red/green, common anode, 1.6x1.5mm 4-pad (1=A, 2=K green, 3=K red)")
    for n, x, y in (("1", -0.65, -0.45), ("1", -0.65, 0.45), ("2", 0.65, 0.45), ("3", 0.65, -0.45)):
        f.pad(n, x, y, 0.6, 0.55)
    fps.append(f)
    f = Fp("Pads_1x06_P1.27mm", "6 SMD pads, 1.27mm pitch (SWD debug)")
    for i in range(6):
        f.pad(str(i + 1), 0, (i - 2.5) * 1.27, 1.6, 0.8)
    fps.append(f)
    f = Fp("Pads_1x04_P1.27mm", "4 SMD pads, 1.27mm pitch (nRF debug, not mounted)")
    for i in range(4):
        f.pad(str(i + 1), 0, (i - 1.5) * 1.27, 1.2, 0.8)
    fps.append(f)
    f = Fp("Pads_1x02_Charge", "2 SMD pads (charge input, not mounted)")
    f.pad("1", -0.9, 0, 1.2, 1.4); f.pad("2", 0.9, 0, 1.2, 1.4)
    fps.append(f)
    f = Fp("Pads_Battery", "Battery wire pads (1 = +, 2 = -)")
    f.pad("1", 0, -1.4, 2.0, 1.6); f.pad("2", 0, 1.4, 2.0, 1.6)
    fps.append(f)
    f = Fp("Pads_Motor", "Motor wire solder pads")
    f.pad("1", -1.1, 0, 1.6, 2.6); f.pad("2", 1.1, 0, 1.6, 2.6)
    fps.append(f)
    f = Fp("Pad_D1.5mm", "Round SMD pad 1.5mm (MH_WITH_PAD)")
    f.pad("1", 0, 0, 1.5, 1.5, shape="circle")
    fps.append(f)
    f = Fp("TestPoint_Pad_D0.8mm", "Round SMD test point pad 0.8mm")
    f.pad("1", 0, 0, 0.8, 0.8, shape="circle", layers=("F.Cu", "F.Mask"))
    fps.append(f)
    f = Fp("Hole_NPTH_D0.8mm", "Non-plated hole 0.8mm (cable relief)", smd=False)
    f.pad("", 0, 0, 0.8, 0.8, shape="circle", drill=0.8, kind="np_thru_hole", layers=("*.Cu", "*.Mask"))
    fps.append(f)
    return fps


def derived():
    """Stock footprints with renumbered pads."""
    out = {}
    s = open(os.path.join(FPDIR, "LED_SMD.pretty/LED_0603_1608Metric.kicad_mod")).read()
    s = s.replace('(pad "1"', '(pad "TMPK"').replace('(pad "2"', '(pad "1"').replace('(pad "TMPK"', '(pad "2"')
    s = s.replace('(footprint "LED_0603_1608Metric"', '(footprint "LED_0603_AK"')
    s = re.sub(r'\(descr "[^"]*"', '(descr "LED 0603, pad 1 = anode, pad 2 = cathode"', s, count=1)
    out["LED_0603_AK"] = s
    s = open(os.path.join(FPDIR, "Connector_USB.pretty/USB_Micro-B_Molex-105017-0001.kicad_mod")).read()
    s = s.replace('(pad "SH"', '(pad "5"')
    # SMD-only variant: drop the through-hole shield pegs (the SWD pads P3 sit right below the jack)
    import sexp
    tree = sexp.parse(s)
    tree[:] = [x for x in tree if not (isinstance(x, list) and x and x[0] == "pad" and x[2] == "thru_hole")]
    s = sexp.dump(tree) + "\n"
    out["USB_Micro-B_Molex-105017-0001_ShieldGND"] = s
    return out


def write_library(outdir):
    d = os.path.join(outdir, LIB + ".pretty")
    os.makedirs(d, exist_ok=True)
    for f in custom():
        open(os.path.join(d, f.name + ".kicad_mod"), "w").write(f.text())
    for name, s in derived().items():
        open(os.path.join(d, name + ".kicad_mod"), "w").write(s)
    open(os.path.join(outdir, "fp-lib-table"), "w").write(
        '(fp_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/%s.pretty") (options "") (descr "Crazyflie 2.1+ project footprints"))\n)\n' % (LIB, LIB))
