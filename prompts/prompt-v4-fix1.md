Fix the 6 V power copper. Don't change the pin map, the part choices or the
layer plan except where this says so.

1. Route the open 6V_R connection with pour, not a thin track.
2. Feed each bank from its middle: after the fuse, MOSFET and bulk
   capacitor, bring 6V_L and 6V_R into the centre of their bank, so each
   half of a bank carries about half the current.
3. Keep at least 5 mm of continuous 6 V copper along the whole power
   path on B.Cu (2 oz): terminal, fuse, MOSFET, bulk capacitor and the
   full length of the bank. No neck narrower than that, including
   between through-hole pads.
4. Also pour 6V_L and 6V_R on F.Cu under and beside the servo banks,
   stitched to the B.Cu pour with a row of vias every 5 mm, wherever it
   doesn't block signal routing. (This relaxes "6 V only on B.Cu": 6 V
   may share F.Cu; still no signal tracks on B.Cu.)
5. Use solid zone connections, not thermal reliefs, for every pad on the
   6 V power path: terminal, fuse holder, MOSFET, bulk capacitor and
   every servo V+ pin.
6. Move both servo banks in from the board edge far enough for the 6 V
   pour to run unbroken on the outside of the connector pads (the
   hotspot at (1.3, 51.8) mm is copper squeezed against the edge).
7. Rerun the thermal check at 10 A per rail, then ERC and DRC. Report
   the hottest point on each rail and the new board size.
