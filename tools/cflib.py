"""Project symbol library 'Crazyflie': ICs and parts not (exactly) in the KiCad stock libs.

Pin numbers/names transcribed from crazyflie_2.1_schematics_rev.b.pdf (Bitcraze, CC-BY-NC-SA 4.0).
"""
import copy
import math

from sexp import Str, find, find1
import stocklib
from kisch import LIB, r, font, CHAR_W

LIBNAME = "Crazyflie"
SYMBOLS = []   # lib_ids in creation order


def _prop(k, v, x, y, hide=False, just=None):
    return ["property", Str(k), Str(v), ["at", r(x), r(y), "0"], font(1.27, just, hide=hide)]


def ceil_grid(v, g=2.54):
    return math.ceil(v / g - 1e-6) * g


def ic(name, left, right, ref="U", desc="", datasheet="", footprint="", value=None):
    """Box symbol. left/right: lists of (number, pin_name, type) or None for a gap."""
    rows = max(len(left), len(right))
    top = math.ceil((rows + 1) / 2) * 2.54
    bot = top - (rows + 1) * 2.54
    ml = max([len(p[1]) for p in left if p] + [0])
    mr = max([len(p[1]) for p in right if p] + [0])
    hw = max(ceil_grid(((ml + mr) * CHAR_W + 4) / 2), 5.08)
    pins = []
    for side, lst in (("L", left), ("R", right)):
        for i, p in enumerate(lst):
            if p is None:
                continue
            num, pname, ptype = p
            y = top - (i + 1) * 2.54
            x = -hw - 2.54 if side == "L" else hw + 2.54
            ang = 0 if side == "L" else 180
            pins.append(["pin", ptype, "line", ["at", r(x), r(y), str(ang)], ["length", "2.54"],
                         ["name", Str(pname), font()], ["number", Str(num), font()]])
    lib_id = LIBNAME + ":" + name
    sym = ["symbol", Str(lib_id), ["pin_names", ["offset", "1.016"]], ["exclude_from_sim", "no"],
           ["in_bom", "yes"], ["on_board", "yes"],
           _prop("Reference", ref, -hw, top + 1.27, just="left bottom"),
           _prop("Value", value or name, -hw, bot - 1.27, just="left top"),
           _prop("Footprint", footprint, 0, 0, hide=True),
           _prop("Datasheet", datasheet, 0, 0, hide=True),
           _prop("Description", desc, 0, 0, hide=True),
           ["symbol", Str(name + "_0_1"),
            ["rectangle", ["start", r(-hw), r(top)], ["end", r(hw), r(bot)],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
           ["symbol", Str(name + "_1_1")] + pins,
           ["embedded_fonts", "no"]]
    LIB.add(lib_id, sym)
    SYMBOLS.append(lib_id)
    return lib_id


def derived(name, base, pin_renumber=None, value=None, desc=None):
    """Copy a stock symbol under a new name, optionally renumbering pins."""
    sym = copy.deepcopy(stocklib.load(base))
    old = base.split(":")[1]
    sym[1] = Str(LIBNAME + ":" + name)
    for u in find(sym, "symbol"):
        u[1] = Str(u[1].replace(old, name, 1))
        for p in find(u, "pin"):
            num = find1(p, "number")
            if pin_renumber and str(num[1]) in pin_renumber:
                num[1] = Str(pin_renumber[str(num[1])])
    for p in find(sym, "property"):
        if p[1] == "Value":
            p[2] = Str(value or name)
        if p[1] == "Description" and desc:
            p[2] = Str(desc)
        if p[1] in ("ki_keywords", "ki_fp_filters") and pin_renumber:
            pass
    LIB.add(sym[1], sym)
    SYMBOLS.append(sym[1])
    return sym[1]


def power(name):
    return derived(name, "power:VCC", value=name,
                   desc='Power symbol creates a global label with name "%s"' % name)


# ---------------------------------------------------------------------------
B, I, O, P, PI, PO, NCp = "bidirectional", "input", "output", "passive", "power_in", "power_out", "no_connect"

STM32F405RG = ic("STM32F405RG", left=[
    ("14", "PA0/ADC123_IN0", B), ("15", "PA1/ADC123_IN1", B), ("16", "PA2/ADC123_IN2", B),
    ("17", "PA3/ADC123_IN3", B), ("20", "PA4/ADC12_IN4", B), ("21", "PA5/ADC12_IN5", B),
    ("22", "PA6/ADC12_IN6", B), ("23", "PA7/ADC12_IN7", B), ("41", "PA8", B),
    ("42", "PA9/OTG_FS_VBUS", B), ("43", "PA10/OTG_FS_ID", B), ("44", "PA11/OTG_FS_DM", B),
    ("45", "PA12/OTG_FS_DP", B), ("46", "PA13/JTMS-SWIO", B), ("49", "PA14/JTCK-SWCLK", B),
    ("50", "PA15/JTDI", B), None,
    ("2", "PC13", B), ("3", "PC14", B), ("4", "PC15", B), None,
    ("54", "PD2", B), None,
    ("5", "PH0/OSC_IN", I), ("6", "PH1/OSC_OUT", O), None,
    ("7", "NRST", I), ("60", "BOOT0", I), None,
    ("31", "VCAP_1", P), ("47", "VCAP_2", P), None,
    ("1", "VBAT", PI), ("32", "VDD", PI), ("48", "VDD", PI), ("64", "VDD", PI), ("19", "VDD", PI),
    ("13", "VDDA", PI)],
    right=[
    ("26", "PB0/ADC12_IN8", B), ("27", "PB1/ADC12_IN9", B), ("28", "PB2/BOOT1", I),
    ("55", "PB3/JDO-SWO", B), ("56", "PB4/NJRST", B), ("57", "PB5", B), ("58", "PB6", B),
    ("59", "PB7", B), ("61", "PB8", B), ("62", "PB9", B), ("29", "PB10", B), ("30", "PB11", B),
    ("33", "PB12", B), ("34", "PB13", B), ("35", "PB14", B), ("36", "PB15", B), None,
    ("8", "PC0/ADC12_IN10", B), ("9", "PC1/ADC12_IN11", B), ("10", "PC2/ADC12_IN12", B),
    ("11", "PC3/ADC12_IN13", B), ("24", "PC4/ADC12_IN14", B), ("25", "PC5/ADC12_IN15", B),
    ("37", "PC6", B), ("38", "PC7", B), ("39", "PC8", B), ("40", "PC9", B), ("51", "PC10", B),
    ("52", "PC11", B), ("53", "PC12", B), None, None, None, None, None, None, None,
    ("18", "VSS", PI), ("63", "VSS", PI), ("12", "VSSA", PI)],
    desc="ARM Cortex-M4 MCU, 1MB flash, 192KB SRAM, 168MHz, LQFP-64",
    datasheet="https://www.st.com/resource/en/datasheet/stm32f405rg.pdf")

NRF51822 = ic("nRF51822", left=[
    ("4", "P0.00/AREF0", B), ("5", "P0.01/AIN2", B), ("6", "P0.02/AIN3", B), ("7", "P0.03/AIN4", B),
    ("8", "P0.04/AIN5", B), ("9", "P0.05/AIN6", B), ("10", "P0.06/AIN7/AREF1", B), ("11", "P0.07", B),
    ("14", "P0.08", B), ("15", "P0.09", B), ("16", "P0.10", B), ("17", "P0.11", B), ("18", "P0.12", B),
    ("19", "P0.13", B), ("20", "P0.14", B), ("21", "P0.15", B), ("22", "P0.16", B), None,
    ("23", "SWDIO/nRESET", B), ("24", "SWDCLK", I), None,
    ("37", "XC1", I), ("38", "XC2", O), None,
    ("2", "DCC", PO), ("35", "AVDD", PI), ("36", "AVDD", PI), ("1", "VDD", PI), ("12", "VDD", PI)],
    right=[
    ("25", "P0.17", B), ("26", "P0.18", B), ("27", "P0.19", B), ("28", "P0.20", B), ("40", "P0.21", B),
    ("41", "P0.22", B), ("42", "P0.23", B), ("43", "P0.24", B), ("44", "P0.25", B),
    ("45", "P0.26/AIN0/XL2", B), ("46", "P0.27/AIN1/XL1", B), ("47", "P0.28", B), ("48", "P0.29", B),
    ("3", "P0.30", B), None,
    ("32", "ANT2", P), ("31", "ANT1", P), ("30", "VDD_PA", PO), None,
    ("39", "DEC1", PO), ("29", "DEC2", PO), None,
    ("13", "VSS", PI), ("34", "VSS", PI), ("33", "VSS", PI), ("49", "EPAD", PI)],
    desc="Multiprotocol BLE/2.4GHz SoC, ARM Cortex-M0, QFN-48",
    datasheet="https://infocenter.nordicsemi.com/pdf/nRF51822_PS_v3.4.pdf")

BMI088 = ic("BMI088", left=[
    ("8", "SCL/SCK", I), ("9", "SDA/SDI", B), ("15", "SDO1", I), ("10", "SDO2", I), None,
    ("14", "CS_ACC", I), ("5", "CS_GYR", I), None, ("7", "PS", I), ("3", "VDD", PI), ("11", "VDD_IO", PI)],
    right=[
    ("16", "INT1", O), ("1", "INT2", B), ("12", "INT3", O), ("13", "INT4", B), None, None, None, None,
    ("2", "NC", NCp), ("6", "GND", PI), ("4", "GND_IO", PI)],
    desc="6-axis IMU (accelerometer + gyroscope), LGA-16",
    datasheet="https://www.bosch-sensortec.com/products/motion-sensors/imus/bmi088/")

BMP388 = ic("BMP388", left=[
    ("2", "SCK/SCL", I), ("4", "SDI/SDA", B), ("5", "SDO/A0", I), ("6", "CSB", I), None,
    ("1", "VDDIO", PI), ("10", "VDD", PI)],
    right=[("7", "INT", O), None, None, None, ("3", "VSS", PI), ("8", "VSS", PI), ("9", "VSS", PI)],
    desc="Barometric pressure sensor, LGA-10",
    datasheet="https://www.bosch-sensortec.com/products/environmental-sensors/pressure-sensors/bmp388/")

BQ24075 = ic("BQ24075", left=[
    ("13", "IN", PI), None, ("12", "ILIM", P), ("14", "TMR", P), ("16", "ISET", P), None,
    ("1", "TS", P), ("2", "BAT", P), ("3", "BAT", P), ("17", "TPAD", PI), ("8", "VSS", PI)],
    right=[
    ("10", "OUT", PO), ("11", "OUT", P), None, ("5", "EN2", I), ("6", "EN1", I), None,
    ("7", "~{PGOOD}", O), ("9", "~{CHG}", O), None, ("4", "~{CE}", I), ("15", "SYSOFF", I)],
    desc="1.5A USB-friendly Li-Ion charger with power path, VQFN-16",
    datasheet="https://www.ti.com/lit/ds/symlink/bq24075.pdf")

NCP702 = ic("NCP702SN30", left=[("1", "IN", PI), None, ("2", "GND", PI), None, ("3", "EN", I)],
            right=[("5", "OUT", PO), None, ("4", "NC", NCp)],
            desc="200mA ultra low Iq LDO 3.0V, TSOP-5",
            datasheet="https://www.onsemi.com/pdf/datasheet/ncp702-d.pdf")

LP2985 = ic("LP2985-30", left=[("1", "IN", PI), None, ("2", "GND", PI), None, ("3", "EN", I)],
            right=[("5", "OUT", PO), None, None, None, ("4", "BYPASS", P)],
            desc="150mA low-noise LDO 3.0V, SOT-23-5",
            datasheet="https://www.ti.com/lit/ds/symlink/lp2985.pdf")

SIP32431 = ic("SiP32431", left=[("3", "IN", PI), None, ("4", "EN", I)],
              right=[("1", "OUT", PO), None, ("2", "GND", PI)],
              desc="Load switch, 10pA standby, 1.5V to 5.5V",
              datasheet="https://www.vishay.com/docs/66597/sip32431.pdf")

EEPROM = ic("24AA64FT-E_OT", value="24AA64FT-E/OT", left=[("1", "SCL", I), ("3", "SDA", B), None, ("5", "WP", I)],
            right=[("4", "VCC", PI), None, None, ("2", "VSS", PI)],
            desc="64Kbit I2C EEPROM, SOT-23-5",
            datasheet="https://ww1.microchip.com/downloads/en/DeviceDoc/21189T.pdf")

RFX2411N = ic("RFX2411N", left=[
    ("5", "TXRX", P), ("6", "TXEN", I), ("7", "RXEN", I), ("9", "MODE", I), ("10", "SW_ANT", I), None,
    ("3", "DNC", NCp), ("16", "DNC", NCp), ("17", "DNC", NCp), None, ("18", "VDD", PI), ("20", "VDD", PI)],
    right=[
    ("14", "ANT_A", P), ("12", "ANT_B", P), ("8", "PDET", O), ("15", "IND", P), None,
    ("2", "NC", P), ("4", "NC", P), ("1", "GND", PI), ("11", "GND", PI), ("13", "GND", PI),
    ("19", "GND", PI), ("21", "GND", PI)],
    desc="2.4GHz ZigBee/ISM front-end module (PA/LNA), QFN-20",
    datasheet="https://www.skyworksinc.com/-/media/SkyWorks/Documents/Products/2401-2500/RFX2411N.pdf")

ADFC = ic("ADFC15-2450.00", left=[("4", "IN", P)], right=[("2", "OUT", P), ("1", "GND", PI), ("3", "GND", PI)],
          ref="FL", desc="2.45GHz band-pass filter")

BALUN = ic("BALUN", left=[("4", "BAL2", P), None, ("5", "DC", P), None, ("6", "GND", PI)],
           right=[("3", "BAL1", P), None, ("2", "GND", PI), None, ("1", "UNBAL", P)],
           desc="2.45GHz balun for nRF51 (e.g. 2450BM14E0003)")

RG_LED = ic("RG_LED", left=[("1", "A", P)], right=[("3", "K_RED", P), ("2", "K_GREEN", P)], ref="D",
            desc="Dual LED red/green, common anode")

USB_MICRO = ic("USB_Micro_B", value="MICRO-B-USB",
               left=[], right=[("1", "VCC", P), ("2", "D-", B), ("3", "D+", B), ("4", "ID", P), ("5", "GND", P)],
               ref="P", desc="Micro USB B receptacle (5 pin)")

LED_AK = derived("LED_AK", "Device:LED", pin_renumber={"1": "2", "2": "1"},
                 desc="LED, pin 1 = anode, pin 2 = cathode (as in Bitcraze library)")

PWR = {n: power(n) for n in ("VCCNRF", "VCCA", "VCOM", "VFILT")}


def library_text():
    from sexp import dump
    root = ["kicad_symbol_lib", ["version", "20251024"], ["generator", Str("crazyflie_gen")],
            ["generator_version", Str("10.0")]]
    for lid in SYMBOLS:
        s = copy.deepcopy(LIB.syms[lid])
        s[1] = Str(lid.split(":")[1])
        root.append(s)
    return dump(root) + "\n"
