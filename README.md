# Crazyflie 2.1+ schematic (KiCad)

This is a KiCad project that recreates the Bitcraze **Crazyflie 2.1+** control board schematic.

## Source

[bitcraze/hardware](https://github.com/bitcraze/hardware) publishes the Crazyflie 2.1+ electronics only as PDFs:

- `src/products/crazyflie-2_1_plus/electronics/crazyflie_2.1_schematics_rev.b.pdf` (3 sheets, exported from KiCad 4)
- `src/products/crazyflie-2_1_plus/electronics/cf2.1_component_placement.pdf`

Both files are byte-identical to the Crazyflie 2.1 files. The 2.1+ datasheet says the board "originates from
Crazyflie 2.1 rev 3 with a few updates" (hardware revision B1). The 2.1+ upgrades are the battery and the propellers.
So this schematic is the **Crazyflie 2.1 rev.B control board**. Copies of the source files are in `reference/`.

The repository has no KiCad source files for this board, and the PDF text is drawn as vector strokes. Each sheet
was transcribed by hand from high-resolution renders of the PDF. KiCad then built this project from that
transcription.

## Contents

| File | Content |
| ---- | ------- |
| `crazyflie_2.1_plus.kicad_pro` | KiCad project (open this in KiCad 9/10) |
| `crazyflie_2.1_plus.kicad_sch` | Root sheet: STM32F405RG, motor drivers, USB, battery, LEDs, SWD, EEPROM, expansion connectors |
| `imu.kicad_sch` | BMI088 IMU and BMP388 barometer |
| `pm_radio.kicad_sch` | BQ24075 charger, regulators, nRF51822, RFX2411N PA/LNA, antenna paths |
| `Crazyflie.kicad_sym` + `sym-lib-table` | Project symbol library (ICs and parts that are not in the KiCad stock libraries) |
| `docs/crazyflie_2.1_plus_schematic.pdf` | PDF export of this project |
| `docs/bom.csv` | BOM export (grouped by value) |
| `reference/` | Original Bitcraze PDFs and the deck connector multiplexing figure |
| `tools/` | Python generator that writes the project from the transcription (`design.py`) and verifies it |

The sheet structure and the hierarchical pins are the same as in the original (`tern.sch`, `imu.sch`, `pm_radio.sch`).
All reference designators, values, pin numbers and connections come from the PDF, including the gaps in the numbering
(C19, C21, C32, C33 and R26 do not exist in the original).

## Verification

- `kicad-cli sch erc`: 0 errors, 0 warnings.
- The connectivity that KiCad extracts (`kicad-cli sch export netlist`) is compared with the transcribed netlist
  (`tools/verify.py`). All 109 multi-pin nets match exactly, and each no-connect pin is isolated.

## Differences from the original PDF

- **Layout.** The drawing is new. Most connections use net labels and power symbols instead of long wires.
  The circuit is the same.
- **Added net names.** Some nets have no name in the original. These were given names: `OSC_IN/OSC_OUT`, `VCAP1/2`,
  `ILIM`, `TMR`, `TS`, `BYPASS`, `XC1/XC2`, `XL1/XL2`, `DEC1/DEC2`, `VDD_PA`, `PA_TXEN`, `NRF_P0.25`,
  `NRF_ANT1/2`, `RF_TXRX`, `RF_ANT_A/B`, `RF_FLT_A`, `RF_IND`. Short local nets (motor gate/drain, LED, MH pads,
  antenna matching) are drawn as wires.
- **Symbols.** The ICs are in the project library `Crazyflie` with the pin numbers and names from the PDF.
  Passives, crystals, connectors, the MOSFETs and the power symbols are KiCad stock symbols. `LED_AK` (D7, D8)
  keeps the original numbering (pin 1 = anode). `RG_LED` (D1, D2) is pin 1 = common anode, pin 2 = green,
  pin 3 = red.
- **ERC power flags.** In the symbols, the regulator outputs are `power_out` pins. Therefore VCC, VCCNRF and VCOM
  need no PWR_FLAG. Flags stay on +BATT, VFILT, VCCA and GND. A flag was added on VUSB (root sheet).
  Pin electrical types were chosen during the transcription. The PDF does not show them.
- **No footprints and no PCB.** The source has no footprint or layout data. All `Footprint` fields are empty.
- Texts from the original are kept, including two discrepancies: the decoupling note says "U1" (the STM32 is U2),
  and the note asks for 4.7u on VDDA while C9 is 1u.

## Regenerating

```sh
cd tools
python3 build.py ..                                        # rewrites the schematic files and the symbol library
python3 verify.py ../crazyflie_2.1_plus.kicad_sch expected.json
```

`stocklib.py` reads the stock symbols from `/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols`
(macOS). Change `SYMDIR` for other installations.

## License

The original design is © Bitcraze AB and is licensed under
[CC-BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). This project is a derivative work of that
design, so the same license applies: give attribution to Bitcraze AB, use it only for non-commercial purposes,
and share derivatives under the same license.
