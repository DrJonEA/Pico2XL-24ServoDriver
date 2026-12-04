Design a 24-channel PWM servo controller board for MG996R servos, as a
KiCad 10 project.

**Every component must be through-hole.** No surface-mount parts at all.
If a function below has no suitable through-hole part, say so rather than
using an SMD part.

## Microcontroller

- Pimoroni Pico LiPo 2 XL W (RP2350B), plugged into 2 x 30-pin 2.54 mm
  female headers (include both headers in the BOM). Product page:
  https://shop.pimoroni.com/products/pimoroni-pico-lipo-2-xl-w
  The pinout is attached. Match the module's pinout and row spacing
  exactly. Module pin numbers below: pin 1 is GP0, pin 60 is GP30 (BOOT).
- Keep-out on all copper layers under and around the RM2 wireless
  antenna; place the antenna end of the module at a board edge.
- USB-C end of the module at a board edge, with room to plug a cable in.
- Don't connect these pins: GP30 (BOOT), GP43 (VBAT sense), GP47 (PSRAM
  CS), RUN, ADC_VREF, 3V3_EN.

## Pin map (use exactly this)

Each servo is on a different RP2350B PWM slice and channel. GP0-15 give
slices 0-7 and GP32-39 give slices 8-11. Don't use GP16-31 or GP40-47
for servos: they repeat the same channels.

| Servo | GPIO | Module pin | PWM | Buffer |
|---|---|---|---|---|
| 0 | GP0 | 1 | 0A | U1 |
| 1 | GP1 | 2 | 0B | U1 |
| 2 | GP2 | 4 | 1A | U1 |
| 3 | GP3 | 5 | 1B | U1 |
| 4 | GP4 | 6 | 2A | U1 |
| 5 | GP5 | 7 | 2B | U1 |
| 6 | GP6 | 9 | 3A | U1 |
| 7 | GP7 | 10 | 3B | U1 |
| 8 | GP8 | 11 | 4A | U2 |
| 9 | GP9 | 12 | 4B | U2 |
| 10 | GP10 | 14 | 5A | U2 |
| 11 | GP11 | 15 | 5B | U2 |
| 12 | GP12 | 16 | 6A | U2 |
| 13 | GP13 | 17 | 6B | U2 |
| 14 | GP14 | 19 | 7A | U2 |
| 15 | GP15 | 20 | 7B | U2 |
| 16 | GP32 | 44 | 8A | U3 |
| 17 | GP33 | 45 | 8B | U3 |
| 18 | GP34 | 46 | 9A | U3 |
| 19 | GP35 | 47 | 9B | U3 |
| 20 | GP36 | 49 | 10A | U3 |
| 21 | GP37 | 50 | 10B | U3 |
| 22 | GP38 | 51 | 11A | U3 |
| 23 | GP39 | 52 | 11B | U3 |

| Signal | GPIO | Module pin |
|---|---|---|
| UART0 TX | GP16 | 21 |
| UART0 RX | GP17 | 22 |
| UART1 TX | GP20 | 26 |
| UART1 RX | GP21 | 27 |
| I2C1 SDA | GP18 | 24 |
| I2C1 SCL | GP19 | 25 |
| I2C0 SDA | GP44 | 55 |
| I2C0 SCL | GP45 | 56 |
| OE_N (buffer output enable) | GP22 | 29 |
| VSYS | | 39 |
| VBUS | | 40 |
| 3V3 out | | 36, 41 |
| GND | | 3, 8, 13, 18, 23, 28, 33, 38, 43, 48, 53, 58 |

Spare, leave unconnected: GP26, GP27, GP28, GP31, GP46.

Before routing, check every row against the RP2350 datasheet's GPIO
function table and the attached pinout. Report any row that is wrong;
don't silently change it.

## Servo signal buffers

- Three 74HCT244 in DIP-20 (U1-U3, as in the pin map), powered from the
  5V net, each with a 100 nF through-hole ceramic capacitor.
- Both output-enable pins of every 74HCT244 go to OE_N. OE_N has a 10 k
  pull-up to **3V3** (not 5 V: it goes to an RP2350 pin).
- A 10 k pull-down on every buffer input (use 10 k bussed SIP resistor
  networks).
- A 330 R series resistor on every buffer output (use isolated DIP or SIP
  resistor networks).
- Every one of the 24 servo connectors must be driven. No servo pin may
  be left unconnected.
- No ESD arrays.

## Servo connectors

- 24 x 3-pin, 2.54 mm pitch, vertical male headers, pin order: signal,
  V+ (middle), GND.
- Left bank: servos 0-11 in order, top to bottom. Right bank: servos
  12-23 in order, top to bottom.
- Each connector's pins run along X; connectors stacked along Y at
  2.54 mm pitch, in groups of three connectors with a 2.54 mm gap
  between groups.
- Silkscreen: servo number and GPIO next to each connector; S / + / - at
  the top of each bank.
- Place each bank's buffer and resistor networks beside that bank.

## Servo power

- Separate 6 V inputs for each bank on its own 2-pole 5.08 mm screw
  terminal, rated 15 A or more: left terminal powers servos 0-11, right
  powers 12-23. Put each terminal at its own bank.
- Size each rail for 10 A continuous.
- Per rail, in this order from the terminal:
  - a 10 A mini blade fuse (ATM) in a through-hole fuse holder;
  - reverse-polarity protection: a high-side P-MOSFET in TO-220 with an
    on-resistance of 10 mOhm or less at 4.5 V gate drive, gate to GND
    through 10 k. If no through-hole P-MOSFET meets that, say so and
    instead fit a crowbar: a through-hole Schottky rated 15 A or more,
    reverse-biased across the rail after the fuse, so reverse polarity
    blows the fuse;
  - a 1000 uF / 16 V radial electrolytic capacitor (10 mm diameter),
    at the middle of the bank; check the part number matches the
    footprint;
  - a 100 nF ceramic capacitor per group of three connectors;
  - a 3 mm power LED with resistor.
- Both servo grounds and the logic ground are common.

## Logic power

- The module takes 3-5.5 V only. Never connect a 6 V rail to it.
- Optional 5 V input on a 2-pin 5.08 mm screw terminal, through a
  ferrite bead and a 1N5819 Schottky diode to VSYS (module pin 39).
- 5V net, for the buffers and the UART 5 V option: fed from VBUS
  (module pin 40) and from the 5 V terminal, each through its own 1N5819.
  Never from VSYS or the battery.
- 10 uF electrolytic on the 5V net, and a 3 mm power LED with resistor.

## Other connectors (2.54 mm vertical headers)

- UART0: 4-pin GND, TX, RX, VCC. VCC selected by a 3-pin header and
  jumper shunt: 5V or 3V3.
- UART1: the same as UART0.
- I2C0: 4-pin GND, 3V3, SDA, SCL, with 4.7 k pull-ups to 3V3, enabled by
  a 2-pin header and jumper shunt.
- I2C1: the same as I2C0.
- Put all four on one edge, labelled.

## Layers (4 layers)

| Layer | Use |
|---|---|
| F.Cu, 1 oz | Signal routing |
| In1.Cu | Solid, unbroken GND plane |
| In2.Cu | 5V and 3V3 pours, plus any signals that can't stay on F.Cu |
| B.Cu, 2 oz | 6V_L and 6V_R pours only, split down the middle. No signal tracks |

Stitch GND with vias near every connector and power part.

## Board

- As small as practical without narrowing the 6 V current paths. Report
  the size.
- 4 x M3 mounting holes, one near each corner.

## Checks

- Zero ERC and DRC errors, with the courtyard check switched on.
- Power symbols saved in the project's own symbol library.
- P-MOSFET drain pins set so they don't raise ERC errors.

## Deliverables

- KiCad 10 schematic and PCB, Gerbers and a through-hole-only BOM
  (including the female headers, fuses and jumper shunts).
- A table: servo, GPIO, module pin, PWM slice and channel, buffer chip
  and pin, connector. Confirm no two servos share a PWM channel.
- The UART, I2C and OE_N pins, as built.
- A list of every assumption and every change from this prompt.
