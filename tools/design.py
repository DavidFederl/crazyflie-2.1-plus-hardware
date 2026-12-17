"""Crazyflie 2.1+ (Crazyflie 2.1 rev.B control board) schematic, transcribed from
bitcraze/hardware: src/products/crazyflie-2_1_plus/electronics/crazyflie_2.1_schematics_rev.b.pdf
"""
import kisch
from kisch import Sheet, POWER_NETS
import cflib as L

POWER_NETS.update({"GND": "power:GND", "VCC": "power:VCC", "+BATT": "power:+BATT",
                   "VCCNRF": L.PWR["VCCNRF"], "VCCA": L.PWR["VCCA"], "VCOM": L.PWR["VCOM"],
                   "VFILT": L.PWR["VFILT"]})

U = 2.54
LICENSE = "Licensed under CC-BY-NC-SA 4.0 (original design: Bitcraze AB)"
SRC = "Recreated in KiCad from crazyflie_2.1_schematics_rev.b.pdf (github.com/bitcraze/hardware)"


# ---------------------------------------------------------------- helpers
def res(sh, ref, val, x, y, n1, n2, horiz=False, dnp=False, lib="Device:R"):
    if horiz:
        sh.place(ref, lib, val, x, y, 90, {"1": n1, "2": n2}, dnp=dnp,
                 ref_at=(x, y - 2.54, None), val_at=(x, y + 2.54, None))
    else:
        sh.place(ref, lib, val, x, y, 0, {"1": n1, "2": n2}, dnp=dnp,
                 ref_at=(x + 2.54, y - 0.635, "left"), val_at=(x + 2.54, y + 1.905, "left"))


def cap(sh, ref, val, x, y, n1, n2, horiz=False, dnp=False):
    if horiz:
        sh.place(ref, "Device:C", val, x, y, 90, {"1": n1, "2": n2}, dnp=dnp,
                 ref_at=(x, y - 3.81, None), val_at=(x, y + 3.81, None))
    else:
        sh.place(ref, "Device:C", val, x, y, 0, {"1": n1, "2": n2}, dnp=dnp,
                 ref_at=(x + 3.048, y - 0.635, "left"), val_at=(x + 3.048, y + 1.905, "left"))


def ind(sh, ref, val, x, y, n1, n2, horiz=False):
    if horiz:
        sh.place(ref, "Device:L", val, x, y, 90, {"1": n1, "2": n2},
                 ref_at=(x, y - 2.54, None), val_at=(x, y + 2.54, None))
    else:
        sh.place(ref, "Device:L", val, x, y, 0, {"1": n1, "2": n2},
                 ref_at=(x + 2.54, y - 0.635, "left"), val_at=(x + 2.54, y + 1.905, "left"))


def ic(sh, ref, lib, val, x, y, nets, **kw):
    sh.place(ref, lib, val, x, y, 0, nets, **kw)


# ======================================================================== sheets
ROOT_UUID = kisch.uid("root")
root = Sheet("root", "crazyflie_2.1_plus.kicad_sch", "Crazyflie 2.1+ - Main CPU, motor control and connectors",
             "A3", (LICENSE, SRC, "Crazyflie 2.1+ = Crazyflie 2.1 rev.B control board, hardware revision B1"))
root.uuid = ROOT_UUID
root.path = "/" + ROOT_UUID
imu = Sheet("imu", "imu.kicad_sch", "Crazyflie 2.1+ - IMU and pressure sensor", "A4",
            (LICENSE, SRC))
pmr = Sheet("pm_radio", "pm_radio.kicad_sch", "Crazyflie 2.1+ - Power management and radio", "A3",
            (LICENSE, SRC))

imu.hier = {"IMU_SCL": "input", "IMU_SDA": "bidirectional", "INT_ACC": "output", "INT_GYR": "output"}
pmr.hier = {"E_OW/WKUP": "input", "E_NRF_IO1": "input", "E_NRF_IO2": "input", "VCOM_EXP": "output",
            "VUSB": "input", "NRF_FLOW_CTRL": "output", "NRF_RX": "input", "NRF_TX": "output",
            "NRF_SWIO": "bidirectional", "NRF_SWCLK": "input", "STM_SWIO": "bidirectional",
            "STM_SWCLK": "output", "STM_NRST": "output", "STM_BOOT0": "output"}

# ------------------------------------------------------------------ root: sheet symbols
root.child(pmr, 40.64, 25.4, 48.26, 35.56, page="3",
           left=[(n, pmr.hier[n]) if n else None for n in
                 ("E_OW/WKUP", "E_NRF_IO1", "E_NRF_IO2", None, "VCOM_EXP", "VUSB")],
           right=[(n, pmr.hier[n]) if n else None for n in
                  ("NRF_FLOW_CTRL", "NRF_RX", "NRF_TX", None, "NRF_SWIO", "NRF_SWCLK", None,
                   "STM_SWIO", "STM_SWCLK", "STM_NRST", "STM_BOOT0")])
root.child(imu, 320.04, 30.48, 40.64, 10.16, page="2",
           left=[("IMU_SCL", "input"), ("IMU_SDA", "bidirectional")],
           right=[("INT_ACC", "output"), ("INT_GYR", "output")])

# ------------------------------------------------------------------ root: STM32
STM_NETS = {
    "14": "NC", "15": "MOTOR1", "16": "E_TX2", "17": "E_RX2", "20": "NRF_FLOW_CTRL", "21": "E_SCK",
    "22": "E_MISO", "23": "E_MOSI", "41": "IMU_SCL", "42": "NC", "43": "USB_ID", "44": "USB_DM",
    "45": "USB_DP", "46": "STM_SWIO", "49": "STM_SWCLK", "50": "MOTOR3",
    "2": "INT_ACC", "3": "INT_GYR", "4": "NC", "54": "LED_BLUE_L",
    "5": "OSC_IN", "6": "OSC_OUT", "7": "STM_NRST", "60": "STM_BOOT0",
    "31": "VCAP1", "47": "VCAP2", "1": "VCCNRF", "32": "VCC", "48": "VCC", "64": "VCC", "19": "VCC",
    "13": "VCC",
    "26": "NC", "27": "NC", "28": "GND", "55": "STM_SWO", "56": "E_CS1", "57": "E_CS2", "58": "E_SCL",
    "59": "E_SDA", "61": "E_CS3", "62": "MOTOR4", "29": "NC", "30": "MOTOR2", "33": "NC",
    "34": "NRF_SWCLK", "35": "NC", "36": "NRF_SWIO",
    "8": "LED_RED_L", "9": "LED_GREEN_L", "10": "LED_GREEN_R", "11": "LED_RED_R", "24": "NC", "25": "NC",
    "37": "NRF_RX", "38": "NRF_TX", "39": "NC", "40": "IMU_SDA", "51": "E_TX1", "52": "E_RX1",
    "53": "E_CS0", "18": "GND", "63": "GND", "12": "GND"}
ic(root, "U2", L.STM32F405RG, "STM32F405RG", 165.1, 129.54, STM_NETS)

# STM32 support
root.place("X1", "Device:Crystal_GND24", "8MHz", 93.98, 86.36, 0,
           {"1": "OSC_IN", "3": "OSC_OUT", "2": "GND", "4": "GND"},
           ref_at=(93.98, 78.74, None), val_at=(93.98, 81.28, None))
cap(root, "C1", "100n", 73.66, 104.14, "STM_NRST", "GND")
res(root, "R3", "10k", 86.36, 104.14, "STM_BOOT0", "GND")
cap(root, "C2", "4.7u", 99.06, 104.14, "VCAP1", "GND")
cap(root, "C3", "4.7u", 111.76, 104.14, "VCAP2", "GND")
for i, (ref, val) in enumerate((("C4", "100n"), ("C5", "100n"), ("C6", "100n"), ("C7", "100n"),
                                ("C8", "10n"), ("C9", "1u"))):
    cap(root, ref, val, 66.04 + i * 10.16, 132.08, "VCC", "GND")
root.text(63.5, 146.05, "U1 decoupling:\n100n on each VDD\n10n and 4.7u on VDDA")

# USB, charge pads, battery, mounting
ic(root, "P1", L.USB_MICRO, "MICRO-B-USB", 20.32, 88.9,
   {"1": "VUSB", "2": "USB_DM", "3": "USB_DP", "4": "USB_ID", "5": "GND"})
root.place("P2", "Connector_Generic:Conn_01x02", "Charge", 43.18, 109.22, 0, {"1": "VUSB", "2": "GND"},
           dnp=True, ref_at=(45.72, 109.22, "left"), val_at=(45.72, 111.76, "left"))
root.place("P5", "Connector_Generic:Conn_01x02", "Battery", 43.18, 124.46, 0, {"1": "+BATT", "2": "GND"},
           ref_at=(45.72, 124.46, "left"), val_at=(45.72, 127.0, "left"))
root.place("#FLGR099", "power:PWR_FLAG", "PWR_FLAG", 63.5, 83.82, 0, {"1": "VUSB"},
           val_at=(63.5, 80.01, None))
root.connect(63.5, 83.82, (0, 1), "VUSB", 2.54)

root.place("MH1", "Mechanical:MountingHole_Pad", "MH_WITH_PAD", 20.32, 142.24, 0, {"1": "~MH1"},
           ref_at=(22.86, 139.7, "left"), val_at=(22.86, 137.16, "left"))
root.place("GS1", "Jumper:SolderJumper_2_Bridged", "GS2", 35.56, 147.32, 0, {"1": "~MH1", "2": "GND"},
           ref_at=(35.56, 144.78, None), val_at=(35.56, 151.13, None))
root.place("MH2", "Mechanical:MountingHole_Pad", "MH_WITH_PAD", 20.32, 160.02, 0, {"1": "~MH2"},
           ref_at=(22.86, 157.48, "left"), val_at=(22.86, 154.94, "left"))
root.place("GS2", "Jumper:SolderJumper_2_Bridged", "GS2", 35.56, 165.1, 0, {"1": "~MH2", "2": "GND"},
           ref_at=(35.56, 162.56, None), val_at=(35.56, 168.91, None))
root.place("MH3", "Mechanical:MountingHole", "CABLE_RELIEF", 20.32, 182.88, 0, {},
           ref_at=(24.13, 182.88, "left"), val_at=(20.32, 179.07, None))
root.place("MH4", "Mechanical:MountingHole", "CABLE_RELIEF", 45.72, 182.88, 0, {},
           ref_at=(49.53, 182.88, "left"), val_at=(45.72, 179.07, None))

# Motor drivers (connector +BATT pin drawn on top; P7/P9 mirrored because their + is pin 2)
MOTOR_CONN = [("P7", "2", "1", True), ("P8", "1", "2", False), ("P9", "2", "1", True), ("P10", "1", "2", False)]
for i in range(4):
    bx, by = 15.24 + i * 50.8, 220.98
    n = i + 1
    neg = "~M%d_NEG" % n
    gate = "~M%d_GATE" % n
    pref, ppos, pneg, mir = MOTOR_CONN[i]
    root.place(pref, "Connector_Generic:Conn_01x02", "CONN_2", bx + 43.18, by - 12.7 + (2.54 if mir else 0), 0,
               {ppos: "+BATT", pneg: neg}, mirror=mir, ref_at=(bx + 45.72, by - 12.7, "left"),
               val_at=(bx + 45.72, by - 10.16, "left"))
    root.place("D%d" % (n + 2), "Device:D_Schottky", "BAT54", bx + 17.78, by - 12.7, 270,
               {"1": "+BATT", "2": neg}, ref_at=(bx + 20.32, by - 13.97, "left"),
               val_at=(bx + 20.32, by - 11.43, "left"))
    root.place("Q%d" % n, "Transistor_FET:Q_NMOS_GSD", "CJ2302", bx + 30.48, by + 7.62, 0,
               {"1": gate, "2": "GND", "3": neg}, ref_at=(bx + 34.29, by + 6.35, "left"),
               val_at=(bx + 34.29, by + 8.89, "left"))
    root.route_mode[neg[1:]] = "hv"
    res(root, "R%d" % (n + 8), "47R", bx + 12.7, by + 7.62, "MOTOR%d" % n, gate, horiz=True)
    res(root, "R%d" % (n + 12), "10k", bx + 20.32, by + 16.51, gate, "GND")
root.text(15.24, 254.0, "Motor drivers: motor connectors P7..P10, BAT54 freewheel diodes, CJ2302 N-MOSFET low-side switches")

# LEDs
for (dref, y, r_r, r_g, net_r, net_g) in (("D1", 152.4, "R5", "R6", "LED_RED_L", "LED_GREEN_L"),
                                          ("D2", 175.26, "R7", "R8", "LED_RED_R", "LED_GREEN_R")):
    ic(root, dref, L.RG_LED, "RG_LED", 241.3, y, {"1": "VCC", "3": "~%s_R" % dref, "2": "~%s_G" % dref})
    res(root, r_r, "100R", 260.35, y - 2.54, "~%s_R" % dref, net_r, horiz=True)
    res(root, r_g, "47R", 260.35, y + 5.08, "~%s_G" % dref, net_g, horiz=True)
res(root, "R4", "47R", 238.76, 195.58, "LED_BLUE_L", "~D7_A", horiz=True)
root.place("D7", L.LED_AK, "BLUE_LED", 251.46, 195.58, 180, {"1": "~D7_A", "2": "GND"},
           ref_at=(251.46, 191.77, None), val_at=(251.46, 199.39, None))
root.text(220.98, 140.97, "Status LEDs")

# Debug connectors / test points
for i, (tp, net) in enumerate((("TP1", "STM_SWCLK"), ("TP2", "STM_SWIO"), ("TP3", "STM_NRST"))):
    root.place(tp, "Connector:TestPoint", "TEST_POINT", 220.98, 27.94 + i * 7.62, 270, {"1": net},
               ref_at=(224.79, 25.4 + i * 7.62, "left"), val_at=(224.79, 29.21 + i * 7.62, "left"), hide_value=True)
root.place("P3", "Connector_Generic:Conn_01x06", "CONN_STM_SWD", 271.78, 35.56, 0,
           {"1": "STM_SWO", "2": "STM_NRST", "3": "STM_SWIO", "4": "GND", "5": "STM_SWCLK", "6": "VCC"},
           ref_at=(274.32, 33.02, "left"), val_at=(274.32, 35.56, "left"))
root.text(256.54, 22.86, "STM debug")
root.place("P4", "Connector_Generic:Conn_01x04", "NRF_DEBUG", 271.78, 62.23, 0,
           {"1": "NRF_SWCLK", "2": "VCCNRF", "3": "GND", "4": "NRF_SWIO"}, dnp=True,
           ref_at=(274.32, 60.96, "left"), val_at=(274.32, 63.5, "left"))
root.text(256.54, 53.34, "NRF debug (do not mount)")

# I2C pull-ups, EEPROM
res(root, "R1", "2.2k", 297.18, 25.4, "VCC", "IMU_SDA")
res(root, "R2", "2.2k", 307.34, 25.4, "VCC", "IMU_SCL")
ic(root, "U1", L.EEPROM, "24AA64FT-E/OT", 345.44, 63.5,
   {"1": "E_SCL", "3": "E_SDA", "5": "GND", "4": "VCC", "2": "GND"})
root.text(330.2, 74.93, "I2C address 1010000b")
res(root, "R29", "2.2k", 297.18, 63.5, "VCC", "E_SCL")
res(root, "R30", "2.2k", 307.34, 63.5, "VCC", "E_SDA")

# Expansion port
root.place("P6", "Connector_Generic:Conn_01x10", "CONN_10_LEFT", 345.44, 104.14, 0,
           {"1": "VCC", "2": "E_RX1", "3": "E_TX1", "4": "E_SDA", "5": "E_SCL", "6": "E_CS3", "7": "E_CS2",
            "8": "E_CS1", "9": "E_CS0", "10": "GND"},
           ref_at=(347.98, 104.14, "left"), val_at=(347.98, 106.68, "left"))
root.place("P11", "Connector_Generic:Conn_01x10", "CONN_10_RIGHT", 345.44, 149.86, 0,
           {"1": "E_TX2", "2": "E_RX2", "3": "E_SCK", "4": "E_MISO", "5": "E_MOSI", "6": "E_NRF_IO2",
            "7": "E_NRF_IO1", "8": "E_OW/WKUP", "9": "VCOM_EXP", "10": "VUSB"},
           ref_at=(347.98, 149.86, "left"), val_at=(347.98, 152.4, "left"))
root.text(322.58, 87.63, "Expansion port")

# ================================================================== IMU sheet
ic(imu, "U9", L.BMI088, "BMI088", 139.7, 66.04,
   {"8": "IMU_SCL", "9": "IMU_SDA", "15": "GND", "10": "VCCA", "14": "NC", "5": "NC", "7": "VCCA",
    "3": "VCCA", "11": "VCCA", "16": "INT_ACC", "1": "INT_GYR", "12": "INT_GYR", "13": "NC", "2": "NC",
    "6": "GND", "4": "GND"})
cap(imu, "C31", "100n", 101.6, 76.2, "VCCA", "GND")
ic(imu, "U10", L.BMP388, "BMP388", 139.7, 119.38,
   {"2": "IMU_SCL", "4": "IMU_SDA", "5": "VCCA", "6": "VCCA", "1": "VCCA", "10": "VCCA", "7": "NC",
    "3": "GND", "8": "GND", "9": "GND"})
cap(imu, "C34", "4.7u", 96.52, 124.46, "VCCA", "GND")
cap(imu, "C35", "100n", 106.68, 124.46, "VCCA", "GND")
imu.text(40.64, 152.4, "Please note the following about the Crazyflie expansion connectors:\n"
         " * VCOM is power directly from the battery/USB and is not regulated\n"
         " * VCC is regulated to 3.0V\n"
         " * VUSB is connected directly to the USB which means this will supply at 4.5-5.5V\n"
         "   when the USB is connected and can be used for charging the battery when the\n"
         "   USB is not connected")
imu.text(165.1, 40.64, "BMI088: accel I2C addr 0x18 (SDO1=GND), gyro 0x69 (SDO2=VCCA)")

# ================================================================== PM / radio sheet
# --- charger
cap(pmr, "C38", "4.7u", 22.86, 45.72, "VUSB", "GND")
res(pmr, "R18", "10k", 38.1, 38.1, "VUSB", "VEN_D")
res(pmr, "R23", "10k", 38.1, 68.58, "VEN_D", "GND")
for i, (ref, val, net) in enumerate((("R19", "1k", "ILIM"), ("R20", "10k", "TMR"), ("R21", "1k", "PM_ISET"),
                                     ("R22", "10k", "TS"))):
    res(pmr, ref, val, 55.88 + i * 10.16, 68.58, net, "GND")
cap(pmr, "C12", "22u", 96.52, 68.58, "+BATT", "GND")
ic(pmr, "U4", L.BQ24075, "BQ24075", 132.08, 45.72,
   {"13": "VUSB", "12": "ILIM", "14": "TMR", "16": "PM_ISET", "1": "TS", "2": "+BATT", "3": "+BATT",
    "17": "GND", "8": "GND", "10": "VCOM", "11": "VCOM", "5": "PM_EN2", "6": "PM_EN1", "7": "PM_PGOOD",
    "9": "PM_CHG", "4": "PM_CHG_EN", "15": "GND"})
pmr.text(50.8, 81.28, "Fast charge: 0.98A\nInput current limit: 1.55A")

# --- nRF always-on supply
res(pmr, "R17", "0R", 190.5, 30.48, "VCOM", "VFILT", horiz=True)
cap(pmr, "C11", "4.7u", 205.74, 43.18, "VFILT", "GND")
ic(pmr, "U3", L.NCP702, "NCP702SN30", 241.3, 33.02, {"1": "VFILT", "2": "GND", "3": "VFILT", "5": "VCCNRF", "4": "NC"})
cap(pmr, "C10", "1u", 271.78, 43.18, "VCCNRF", "GND")
pmr.text(213.36, 17.78, "nrf51822 always-on power supply")

# --- 3.0V system supply + IMU analog supply
cap(pmr, "C13", "1u", 205.74, 76.2, "VCOM", "GND")
ic(pmr, "U5", L.LP2985, "LP2985-30", 241.3, 66.04, {"1": "VCOM", "2": "GND", "3": "VEN_D", "5": "VCC", "4": "BYPASS"})
cap(pmr, "C14", "10n", 266.7, 80.01, "BYPASS", "GND")
cap(pmr, "C15", "4.7u", 279.4, 80.01, "VCC", "GND")
ind(pmr, "L1", "1uH", 300.99, 63.5, "VCC", "VCCA", horiz=True)
cap(pmr, "C16", "4.7u", 320.04, 76.2, "VCCA", "GND")
pmr.text(330.2, 50.8, "Filter the power supply at 73KHz,\nshould filter most of the PWM.\nL1 shall support at least 20mA to\npower the IMU.\n\nAnalog power only used by IMU.\nInductance and capacitor placed\nnear IMU")

# --- VCOM expansion switch
ic(pmr, "U11", L.SIP32431, "SiP32431", 241.3, 101.6, {"3": "VCOM", "4": "VEN_D", "1": "VCOM_EXP", "2": "GND"})

# --- nRF51822
NRF_NETS = {
    "4": "PM_CHG", "5": "VBAT", "6": "VBAT_SINK", "7": "PM_ISET", "8": "PM_PGOOD", "9": "PM_EN1",
    "10": "PM_EN2", "11": "PM_CHG_EN", "14": "E_OW/WKUP", "15": "OW_PU", "16": "VEN_D", "17": "E_NRF_IO2",
    "18": "E_NRF_IO1", "19": "LED_BLUE", "20": "NRF_FLOW_CTRL", "21": "NC", "22": "NC",
    "23": "NRF_SWIO", "24": "NRF_SWCLK", "37": "XC1", "38": "XC2", "2": "NC", "35": "VCCNRF",
    "36": "VCCNRF", "1": "VCCNRF", "12": "VCCNRF",
    "25": "SWITCH", "26": "PA_ANT_SW", "27": "PA_MODE", "28": "PA_RX_EN", "40": "STM_NRST",
    "41": "STM_BOOT0", "42": "NC", "43": "STM_SWIO", "44": "NRF_P0.25", "45": "XL2", "46": "XL1",
    "47": "STM_SWCLK", "48": "NRF_TX", "3": "NRF_RX", "32": "NRF_ANT2", "31": "NRF_ANT1",
    "30": "VDD_PA", "39": "DEC1", "29": "DEC2", "13": "GND", "34": "GND", "33": "GND", "49": "GND"}
ic(pmr, "U6", L.NRF51822, "nRF51822", 172.72, 180.34, NRF_NETS)

res(pmr, "R24", "200k", 83.82, 129.54, "+BATT", "VBAT", horiz=True)
res(pmr, "R25", "100k", 83.82, 139.7, "VBAT", "VBAT_SINK", horiz=True)
cap(pmr, "C37", "100n", 83.82, 149.86, "VBAT", "VBAT_SINK", horiz=True)
res(pmr, "R28", "1k", 83.82, 162.56, "E_OW/WKUP", "OW_PU", horiz=True)
res(pmr, "R27", "1k", 241.3, 134.62, "NRF_P0.25", "STM_SWIO", horiz=True)

pmr.place("X3", "Device:Crystal_GND24", "16MHz", 104.14, 198.12, 0,
          {"1": "XC1", "3": "XC2", "2": "GND", "4": "GND"},
          ref_at=(104.14, 190.5, None), val_at=(104.14, 193.04, None))
cap(pmr, "C26", "12p", 88.9, 213.36, "XC1", "GND")
cap(pmr, "C27", "12p", 119.38, 213.36, "XC2", "GND")
for i, ref in enumerate(("C28", "C29", "C30")):
    cap(pmr, ref, "100n", 35.56 + i * 10.16, 193.04, "VCCNRF", "GND")
cap(pmr, "C24", "100n", 218.44, 228.6, "DEC1", "GND")
cap(pmr, "C23", "47n", 231.14, 228.6, "DEC2", "GND")
cap(pmr, "C25", "2.2n", 243.84, 228.6, "VDD_PA", "GND")

# optional RTC crystal (not mounted)
pmr.place("X2", "Device:Crystal", "32.768kHz", 238.76, 167.64, 0, {"1": "XL2", "2": "XL1"}, dnp=True,
          ref_at=(238.76, 161.29, None), val_at=(238.76, 163.83, None))
cap(pmr, "C17", "DNM", 261.62, 157.48, "XL2", "GND", dnp=True)
cap(pmr, "C18", "DNM", 261.62, 180.34, "XL1", "GND", dnp=True)
pmr.rect(220.98, 142.24, 274.32, 193.04)
pmr.text(223.52, 143.51, "Optional RTC crystal\n(do not mount)")

# switch, LED
pmr.place("SW1", "Switch:SW_Push", "SW_PUSH", 40.64, 236.22, 0, {"1": "GND", "2": "SWITCH"},
          ref_at=(40.64, 231.14, None), val_at=(40.64, 240.03, None))
res(pmr, "R32", "47R", 78.74, 236.22, "LED_BLUE", "~D8_A", horiz=True)
pmr.place("D8", L.LED_AK, "BLUE_LED", 91.44, 236.22, 180, {"1": "~D8_A", "2": "GND"},
          ref_at=(91.44, 232.41, None), val_at=(91.44, 240.03, None))

# --- RF front end
ic(pmr, "U7", L.BALUN, "BALUN", 300.99, 129.54,
   {"4": "NRF_ANT1", "5": "VDD_PA", "6": "GND", "3": "NRF_ANT2", "2": "GND", "1": "RF_TXRX"})
res(pmr, "R31", "10k", 300.99, 147.32, "VDD_PA", "PA_TXEN", horiz=True)
ic(pmr, "U8", L.RFX2411N, "RFX2411N", 307.34, 193.04,
   {"5": "RF_TXRX", "6": "PA_TXEN", "7": "PA_RX_EN", "9": "PA_MODE", "10": "PA_ANT_SW", "3": "NC",
    "16": "NC", "17": "NC", "18": "VCCNRF", "20": "VCCNRF", "14": "RF_ANT_A", "12": "RF_ANT_B",
    "8": "NC", "15": "RF_IND", "2": "GND", "4": "GND", "1": "GND", "11": "GND", "13": "GND",
    "19": "GND", "21": "GND"})
cap(pmr, "C20", "4.7u", 266.7, 220.98, "VCCNRF", "GND")
cap(pmr, "C22", "220p", 276.86, 220.98, "VCCNRF", "GND")
ind(pmr, "L4", "2nH", 345.44, 220.98, "RF_IND", "GND")
ic(pmr, "U12", L.ADFC, "ADFC15-2450.00", 358.14, 129.54, {"4": "RF_ANT_A", "2": "RF_FLT_A", "1": "GND", "3": "GND"})
cap(pmr, "C36", "2.5p", 388.62, 116.84, "RF_FLT_A", "~RF_MATCH", horiz=True)
ind(pmr, "L3", "1nH", 396.24, 132.08, "~RF_MATCH", "GND")
ind(pmr, "L2", "4.7nH", 396.24, 101.6, "~RF_CHIP", "~RF_MATCH")
pmr.place("Y1", "Device:Antenna_Chip", "CHIP_ANTENNA", 393.7, 83.82, 0, {"1": "~RF_CHIP", "2": "NC"},
          ref_at=(398.78, 78.74, "left"), val_at=(398.78, 81.28, "left"))
ic(pmr, "U13", L.ADFC, "ADFC15-2450.00", 358.14, 172.72, {"4": "RF_ANT_B", "2": "~RF_UFL", "1": "GND", "3": "GND"})
pmr.place("P12", "Connector:Conn_Coaxial", "u.FL", 393.7, 170.18, 0, {"1": "~RF_UFL", "2": "GND"},
          ref_at=(393.7, 165.1, None), val_at=(398.78, 170.18, "left"))

# --- PWR_FLAGs for ERC
pmr.rect(287.02, 233.68, 345.44, 254.0)
pmr.text(289.56, 234.95, "For KiCad ERC check")
for i, net in enumerate(("+BATT", "VFILT", "VCCA", "GND")):
    pmr.flag(net, 294.64 + i * 12.7, 243.84)

SHEETS = [root, imu, pmr]
