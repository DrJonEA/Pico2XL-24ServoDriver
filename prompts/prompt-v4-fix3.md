Final layout pass. Keep the schematic, the pin map, the parts and the
thermal reliefs as they are now.

1. Servo headers: rotate every servo header 90 degrees so its three pins
   run perpendicular to the board edge (along X): signal nearest the
   edge, then V+, then GND. Stack each bank along Y at 2.54 mm pitch, in
   4 groups of 3 with a 2.54 mm gap between groups (about 38 mm per
   bank). Centre each bank on its buffer and resistor networks.
2. 6 V feed: feed each bank in the middle and carry 6 V along the V+ pin
   column on F.Cu and B.Cu, keeping the 5 mm minimum on the trunks.
3. Shrink the board: compact the power column and the DIP buffers and
   aim for about 115 x 95 mm or smaller. Keep the 4 mounting holes at the
   corners.
4. Signals on B.Cu: since the router can't restrict nets to layers, add
   rule areas (keep-outs) on B.Cu that disallow tracks over the 6V_L and
   6V_R trunks and bank spines, then route. Signals may stay on B.Cu
   elsewhere.
5. Remove isolated copper islands from all pours.
6. Module position: the USB-C end must reach a board edge with room to
   plug a cable in, and the RM2 antenna end must have its copper
   keep-out on all layers.
7. Module pinout check: you noted the Pimoroni diagram numbers the pins
   differently from the footprint. Don't change anything yet. Give me a
   table of every footprint pad: pad number, its position (row, and
   count from the USB end), the GPIO or power name on that pad, and the
   label at that position on the attached Pimoroni pinout. Flag any
   mismatch.
8. Rerun the 10 A thermal check, ERC and DRC (courtyards on) and report
   all three, the final board size and the servo, GPIO and PWM table.
