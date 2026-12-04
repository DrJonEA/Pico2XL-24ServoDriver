# Pico2XL-24ServoDriver

A 24-channel PWM servo controller board for the Pimoroni Pico LiPo 2 XL W
(the "Pico 2 XL", RP2350B), designed by AI with
[Koppar](https://koppar.ai) and reviewed with Claude.

This repo is the companion to the Dr Jon EA video
*I Tested AI PCB Design Again* (published 14 January 2027; link to
follow). It holds the final KiCad project and the
prompts that produced it.

> **Status: design example, not a tested product.** The board has not
> been fabricated or powered up, and there is no firmware. The board
> itself passes the checks below, but the BOM needs a few hand fixes
> before you order parts. See [Before you order](#before-you-order).

## What the board does

- **24 servo outputs**, each on its own RP2350B PWM slice and channel, so
  all 24 can run independently.
- **Two 6 V servo supplies**: left bank (servos 0-11) and right bank
  (servos 12-23), each sized for 10 A, with its own fuse, reverse-polarity
  crowbar, bulk capacitor and power LED.
- **5 V signal buffers**: three 74HCT244s lift the 3.3 V PWM signals to
  5 V, with a shared output enable so the servos stay quiet until the
  firmware is ready.
- **2 x UART and 2 x I2C** headers, with jumper-selectable UART VCC (5 V
  or 3.3 V) and jumper-enabled I2C pull-ups.
- **All through-hole**: every part can be hand-soldered.
- **4 layers, 114 x 92 mm**, 4 x M3 mounting holes.

## How it was designed

1. I wrote a first prompt describing the board and had Claude review it.
   Koppar turned that into a routed KiCad board that passed DRC and ERC,
   but 7 of its 24 servos shared PWM channels with other servos. The
   design checks can't see that; the RP2350 datasheet can. That first
   run is covered in the video, not in this repo.
2. Using what that run taught me, I wrote a new prompt,
   [`prompts/prompt-v4.md`](prompts/prompt-v4.md), with an exact pin map
   (GPIO, module pin, PWM slice and channel for every servo), a layer
   plan and an all-through-hole rule.
3. Koppar designed the board from that prompt. Six short follow-up
   prompts ([`prompt-v4-fix1.md`](prompts/prompt-v4-fix1.md) to
   [`prompt-v4-fix6.md`](prompts/prompt-v4-fix6.md)) steered it to the
   final layout:

   | Prompt | What it asked for |
   |---|---|
   | fix1 | Wider 6 V power copper, fed from the middle of each bank |
   | fix2 | Solderable thermal reliefs; no signals under the 6 V pours |
   | fix3 | Servo headers turned and stacked; board shrunk |
   | fix4 | Power tracks into pours; bulk capacitors clear of the plugs |
   | fix5 | Keep-outs trimmed to the 6 V trunks only |
   | fix6 | Three tracks nudged off the ground plane |

Koppar is in pre-release and runs on your own AI tokens (I used a Claude
API key).

## Pin map

Servos use GP0-15 (PWM slices 0-7) and GP32-39 (slices 8-11). GP16-31
and GP40-47 repeat the same PWM channels, so no servo uses them.

| Servo | GPIO | PWM | Servo | GPIO | PWM |
|---|---|---|---|---|---|
| 0 | GP0 | 0A | 12 | GP12 | 6A |
| 1 | GP1 | 0B | 13 | GP13 | 6B |
| 2 | GP2 | 1A | 14 | GP14 | 7A |
| 3 | GP3 | 1B | 15 | GP15 | 7B |
| 4 | GP4 | 2A | 16 | GP32 | 8A |
| 5 | GP5 | 2B | 17 | GP33 | 8B |
| 6 | GP6 | 3A | 18 | GP34 | 9A |
| 7 | GP7 | 3B | 19 | GP35 | 9B |
| 8 | GP8 | 4A | 20 | GP36 | 10A |
| 9 | GP9 | 4B | 21 | GP37 | 10B |
| 10 | GP10 | 5A | 22 | GP38 | 11A |
| 11 | GP11 | 5B | 23 | GP39 | 11B |

| Signal | GPIO |
|---|---|
| UART0 TX / RX | GP16 / GP17 |
| UART1 TX / RX | GP20 / GP21 |
| I2C1 SDA / SCL | GP18 / GP19 |
| I2C0 SDA / SCL | GP44 / GP45 |
| Buffer output enable (OE_N, active low, pulled high) | GP22 |

The full table, with module pin numbers and buffer chips, is in
[`prompts/prompt-v4.md`](prompts/prompt-v4.md).

## Connectors

| Connector | Pins |
|---|---|
| Servo headers (x 24) | Signal (board edge), V+, GND |
| 6 V left / right | 2-pole 5.08 mm screw terminal per bank |
| 5 V input (optional) | 2-pole 5.08 mm screw terminal; feeds the module's VSYS and the buffers. The module's own USB-C works too |
| UART0, UART1 | GND, TX, RX, VCC; VCC set by a 3-pin jumper (5 V or 3.3 V) |
| I2C0, I2C1 | GND, 3V3, SDA, SCL; 4.7 k pull-ups enabled by a 2-pin jumper |

Never connect a 6 V rail to the module: it takes 3 V to 5.5 V only.

## Layers

| Layer | Use |
|---|---|
| F.Cu, 1 oz | Signals, plus 6 V helper pours by the servo banks |
| In1.Cu | GND plane |
| In2.Cu | 5 V and 3V3 pours, plus some signals |
| B.Cu, 2 oz | 6 V left and right pours |

Koppar's thermal check puts the rise at about 4 °C with 10 A on each
rail.

## Files

```
Koppar-24-Channel-RP2350B-Through-Hole-PWM-Servo-Controller/
  circuit.kicad_pro      KiCad project (open this)
  circuit.kicad_sch      Schematic
  circuit.kicad_pcb      PCB
  circuit.kicad_dru      Custom design rules
  libs/                  Pico 2 XL footprint and project symbols
  gerbers.zip            Gerbers as released by Koppar
  circuit-odbpp.zip      ODB++ export
  circuit-ipc2581.xml    IPC-2581 export
  bom.csv                BOM as generated (see below)
  circuit.drc.json       Koppar's DRC report
  placements.json, routes.json, place_pcb.py
                         Koppar's placement and routing data
prompts/
  prompt-v4.md           The design prompt
  prompt-v4-fix1-6.md    The follow-up prompts, in order
```

Open `circuit.kicad_pro` in KiCad 10.

## Before you order

The copper, pin map and layout are right. These are the known
leftovers, all quick to fix:

**BOM part numbers** (the footprints are correct; only the part numbers
are wrong):

| Part | BOM says | Use instead |
|---|---|---|
| U1-U3 | 74HCT244BQ,115 (surface-mount package) | A DIP-20 74HCT244, such as TI SN74HCT244N |
| RN_SERVO1-3 | MFR50SFTE52-330R (a single resistor) | An 8 x 330 R isolated DIP-16 network, such as Bourns 4116R-1-331LF |
| C_BULK_L/R | ECR1HBK102MLL125025 (looks like a larger 50 V can) | Any 1000 uF 16 V radial, 10 mm diameter, 5 mm pitch |
| L_FB1 | No part found | Any axial ferrite bead |

**Missing from the BOM:** 2 x 30-pin 2.54 mm female headers for the
module, and 4 jumper shunts.

**Also check:**

- **Silkscreen:** about 200 silkscreen warnings. The servo labels are
  0.65 mm high, below the usual 0.8 mm minimum, and some sit over pads or
  off the edge. Tidy them by hand.
- **DRC in KiCad:** 5 errors for the 3V3 tracks on In2.Cu (0.3 mm against
  a 1 A rule). They carry well under 0.5 A, so I accepted them.
- **Ground plane:** a few signal segments still run on In1.Cu and cut
  small slots in the GND plane. That's fine for servo PWM.
- **Screw terminals:** confirm the Phoenix MKDS 1,5 rating covers the
  10 A fuses with margin.
- **Footprint:** if you have a Pico 2 XL to hand, measure it against
  the footprint before ordering.

## Licence

MIT, see [LICENSE](LICENSE). Use it at your own risk: the board is
untested.
