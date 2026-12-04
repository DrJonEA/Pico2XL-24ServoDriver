Yes, prune the unlanded stitching vias and close the 22 unconnected items.
In the same pass:

1. Signals off B.Cu: add a KiCad custom rule that disallows signal tracks
   on B.Cu, e.g.
   (rule "No signals on B.Cu" (layer "B.Cu")
     (condition "A.NetClass == 'SIGNAL' || A.NetClass == 'Default'")
     (constraint disallow track))
   then reroute the 18 signal tracks on F.Cu or In2.Cu.
2. Thermal reliefs on the servo headers: this is a hand-soldered,
   all-through-hole board, and solid connections to 2 oz planes make the
   pins very hard to solder. Use thermal reliefs with 4 spokes, each at
   least 0.8 mm wide, on every servo header pin (V+ and GND) and every
   other GND pad. Keep solid connections only on the 6 V screw terminals,
   fuse holders, crowbar diodes and bulk capacitors. Rerun the 10 A
   thermal check after the change.
3. In2.Cu: confirm the 5V and 3V3 pours are still there and connected
   after adding the 6 V helper pours.
4. Confirm the pin map is unchanged (the servo, GPIO, module pin and PWM
   table) and that all 24 servo connectors are driven.
5. Crowbar: tell me why you chose the crowbar over a P-MOSFET, and the
   diode's part number and current rating.
6. Board size: 145 x 140 mm is much larger than rev B. Tell me what
   sets the width and the height, and how small it could go without
   breaking the thermal limits. Don't resize it yet.
7. Then run ERC and DRC (courtyards on) and the thermal check, and report
   all three.
