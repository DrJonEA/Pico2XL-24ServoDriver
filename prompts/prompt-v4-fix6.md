Yes, nudge those three segments as proposed. Don't route any signal on
In1.Cu (it's the GND plane): move the /PWM_IN_20_GPIO36 segment to
In2.Cu or F.Cu. Don't move any parts or vias. Then rerun DRC and report
from the board file.
