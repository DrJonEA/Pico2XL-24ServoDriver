Yes, finish this 114 x 92 mm layout. Don't move the servo banks, the
module or the power column, and don't change the schematic or the pin
map.

1. VBUS, 5V_EXT_IN, 5V and 3V3: carry them in the In2.Cu 5V and 3V3
   pours, or route them on F.Cu, rather than as 0.2 mm tracks on In2.Cu.
   These nets only feed the buffers, LEDs and the I2C/UART headers (well
   under 0.5 A), so if a track is still needed, 0.5 mm is enough: move
   them to a 0.5 A net class instead of the 1 A one.
2. Move C_BULK_L and C_BULK_R clear of the servo headers (J_SERVO5/6 and
   J_SERVO17/18) with at least 2 mm between the capacitor body and the
   nearest servo pin, so a servo plug fits next to it. Keep them close
   to the bank's 6 V entry point.
3. Fix the clearance, pth_inside_courtyard, courtyard-overlap and
   tracks-crossing errors and close every open connection.
4. Then rerun the 10 A thermal check, ERC and DRC (courtyards on) and
   report the numbers measured from the board file. Your last reply gave
   two different results (221 errors and 18 open, then 26 errors and 12
   open) and a 145 x 140 mm size that doesn't match the file. Report one
   set, from the file.
