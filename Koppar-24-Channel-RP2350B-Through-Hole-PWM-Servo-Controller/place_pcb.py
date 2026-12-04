#!/usr/bin/env python3
"""Auto-generated: build a PCB from a SKiDL netlist and apply placements.json.

Board 135x140 mm. Positions are computed ahead of time by the deterministic
placer (pcb/layout.ts); this script only realizes them with pcbnew.
Usage: <kicad-python> place_pcb.py <out.kicad_pcb> [<netlist.net>]
(KiCad's bundled Python has the pcbnew module; the system Python does not.)
"""
import json
import os
import re
import sys
import time
import pcbnew

W, H = 135, 140
# [[x_mm, y_mm], ...] around a shaped board; empty = the W x H rectangle.
OUTLINE = []
FP_ROOTS = ["/app/data/api_runs/gemini/3f2c53e8-d5af-4936-9ab9-287d559f4da0/footprints","/usr/share/kicad/footprints","/app/resources/00_kicad_libs/footprints"]
# [x_mm, y_mm, diameter_mm] per hole — LLM board design; empty = none to add.
MOUNTING_HOLES = [[4,4,3.2],[131,4,3.2],[4,136,3.2],[131,136,3.2]]


def mm(v):
    return pcbnew.FromMM(v)


def vec(x, y):
    try:
        return pcbnew.VECTOR2I(mm(x), mm(y))
    except Exception:
        return pcbnew.wxPointMM(x, y)


def parse_netlist(text):
    comps = {}  # ref -> (footprint_id, value)
    for m in re.finditer(r'\(comp\s+\(ref "([^"]+)"\)(.*?)(?=\(comp\s|\(libparts|\(nets|\Z)', text, re.S):
        ref, body = m.group(1), m.group(2)
        val = (re.search(r'\(value "([^"]*)"\)', body) or [None, ""])[1]
        fp = (re.search(r'\(footprint "([^"]*)"\)', body) or [None, ""])[1]
        comps[ref] = (fp, val)
    nets = []  # (name, [(ref, pad), ...])
    for m in re.finditer(r'\(net\b.*?\(name "([^"]*)"(.*?)(?=\(net\b|\Z)', text, re.S):
        nodes = re.findall(r'\(node\s+\(ref "([^"]+)"\)\s*\(pin "([^"]+)"', m.group(2))
        nets.append((m.group(1), nodes))
    return comps, nets


def find_pretty(lib):
    # lib comes from the (untrusted) netlist; never let it climb out of a
    # footprint root. Reject path separators and parent refs.
    if "/" in lib or "\\" in lib or ".." in lib:
        return None
    for root in FP_ROOTS:
        p = os.path.join(root, lib + ".pretty")
        if os.path.isdir(p):
            return p
    return None


# "d*", not a digit class: as shipped, the template literal this script is written from always read
# a lone backslash-d as a plain d. The ref alternatives match only a bare TP/H/FID/JP/LOGO; the
# footprint names (TestPoint, MountingHole, ...) are what catch the parts.
NON_BOM_RE = re.compile(r"^(TP|H|FID|JP|LOGO)d* |TestPoint|MountingHole|Fiducial|SolderJumper|Logo|Symbol_", re.I)


def build(board, comps, nets):
    fps, missing = {}, []
    for ref, (fpid, val) in comps.items():
        if ":" not in fpid:
            missing.append(ref); continue
        lib, name = fpid.split(":", 1)
        pretty = find_pretty(lib)
        fp = pcbnew.FootprintLoad(pretty, name) if pretty else None
        if fp is None:
            missing.append(ref); continue
        # FootprintLoad from a .pretty path leaves the FPID without its library
        # nickname; the board then says (footprint "Name") and the schematic
        # parity check wants "lib:Name" (219/219 on the CM5 carrier, issue #41)
        try:
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
        except Exception:
            pass
        if NON_BOM_RE.search(ref + " " + fpid):
            # test points, holes, jumpers, fiducials: on the board, not on
            # the BOM — the schematic symbol says in_bom no for the same parts
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM)
        fp.SetReference(ref)
        fp.SetValue(val)
        board.Add(fp)
        fps[ref] = fp
    netmap = {}
    for name, _ in nets:
        if not name or name in netmap:
            continue
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netmap[name] = ni
    for name, nodes in nets:
        ni = netmap.get(name)
        if ni is None:
            continue
        for ref, padnum in nodes:
            fp = fps.get(ref)
            if not fp:
                continue
            for pad in fp.Pads():
                if pad.GetNumber() == padnum:
                    pad.SetNet(ni)
    net_footprint_copper(fps)
    return fps, missing


def slot_pads(fps):
    """Two round plated pads of one number whose holes overlap are one slot, as the fab drills it: prod 0cd064de's
    RCA jacks (fab:Conn_RCA_Jack_CUI_RCJ-011-SMT-TR) draw pin 1 as two 1.4 mm pads on 0.8 mm drills 0.6 mm apart,
    and KiCad read each ring as 0.027 mm against JLCPCB's 0.15 (2 annular-width errors per jack). The pair becomes
    one oval pad over both, its oblong drill over both holes. Returns how many were joined."""
    joined = 0
    for fp in fps.values():
        pads = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE
                and p.GetDrillShape() == pcbnew.PAD_DRILL_SHAPE_CIRCLE]
        gone = set()
        for i, a in enumerate(pads):
            if id(a) in gone:
                continue
            for b in pads[i + 1:]:
                if id(b) in gone or b.GetNumber() != a.GetNumber() or b.GetNetCode() != a.GetNetCode():
                    continue
                pa, pb = a.GetPosition(), b.GetPosition()
                dx, dy = pb.x - pa.x, pb.y - pa.y
                d = max(a.GetDrillSize().x, b.GetDrillSize().x)
                s = max(a.GetSize().x, b.GetSize().x)
                if (dx * dx + dy * dy) ** 0.5 >= (a.GetDrillSize().x + b.GetDrillSize().x) / 2 or (dx and dy):
                    continue                     # holes apart, or off the board's axes: two pads as drawn
                span = abs(dx) + abs(dy)
                a.SetShape(pcbnew.PAD_SHAPE_OVAL)
                a.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG)
                a.SetOrientation(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
                a.SetPosition(pcbnew.VECTOR2I((pa.x + pb.x) // 2, (pa.y + pb.y) // 2))
                a.SetSize(pcbnew.VECTOR2I(s + span, s) if dx else pcbnew.VECTOR2I(s, s + span))
                a.SetDrillSize(pcbnew.VECTOR2I(d + span, d) if dx else pcbnew.VECTOR2I(d, d + span))
                fp.Remove(b)
                gone.add(id(b))
                joined += 1
                break
    return joined


def fab_pads(fps, ring, hole_clr, clearance, foreign=None, own_gap=0.15):
    """A library footprint's own pads brought to the fab's limits before anything routes to them.

    A plated pad's ring under the fab's (a WSON's 0.5 mm thermal-via pads on 0.2 mm drills ring
    0.15 mm; 2 oz copper needs 0.254) grows to it, as far as the footprint's other pads and holes
    leave room. A surface pad nearer than the hole clearance to one of the footprint's own unplated
    holes (USB-C GND pins beside the locating pegs, 0.19 mm) gives up the edge facing the hole, at
    most a quarter of its length. A thermal via inside its own pad that cannot reach the ring is
    dropped. `foreign(pad)`: on a routed board, the other nets' tracks and vias near a pad, which a
    grown ring keeps the clearance from too. A plated pad grows to `own_gap` from its own footprint's
    other plated pads (JLCPCB's pad-to-pad spacing; jlc.ts writes the same rule for KiCad): KiCad's
    TO-92_Inline rings its 0.75 mm holes 0.15 mm at a 1.27 mm pitch, and the 0.18 mm ring a two-layer
    board needs fits only 0.16 mm from the next pad, under a 0.2 mm board clearance (prod e26b7885 and
    the benchmark's cc64d8c4 released with 6 and 3 annular-width errors). Returns (grown, trimmed, dropped)."""
    grown, trimmed = 0, 0
    drop = []
    slot_pads(fps)

    def faces(a):
        # every copper layer the item is on (a plated pad's ring is on the inner ones too)
        try:
            return list(a.GetLayerSet().CuStack())
        except Exception:
            return [L for L in (pcbnew.F_Cu, pcbnew.B_Cu) if a.IsOnLayer(L)]

    def near(a, b, gap):
        return any(b.IsOnLayer(L) and a.GetEffectiveShape(L).Collide(b.GetEffectiveShape(L), mm(gap) - 1) for L in faces(a))

    def near_hole(a, h):
        return any(h.GetEffectiveHoleShape().Collide(a.GetEffectiveShape(L), mm(hole_clr) - 1) for L in faces(a))

    for ref, fp in fps.items():
        pads = list(fp.Pads())
        holes = [p for p in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
        for p in pads:
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or p.GetShape() == pcbnew.PAD_SHAPE_CUSTOM:
                continue
            turn = round(p.GetOrientation().AsDegrees()) % 180
            if turn not in (0, 90):
                continue
            for h in holes:
                if not near_hole(p, h):
                    continue
                s, pos0, c = p.GetSize(), p.GetPosition(), h.GetPosition()
                # the pad's own axes on the board (a quarter turn swaps them): the pad gives up the
                # side the hole lies beyond, and its centre moves away from the hole by half of it
                hx, hy = (s.x, s.y) if turn == 0 else (s.y, s.x)
                bx, by = abs(c.x - pos0.x) - hx / 2, abs(c.y - pos0.y) - hy / 2
                along_y = by >= bx
                local_y = along_y if turn == 0 else not along_y
                full = s.y if local_y else s.x
                away = (1 if pos0.y > c.y else -1) if along_y else (1 if pos0.x > c.x else -1)
                t = 0
                while t < full * 0.25 and near_hole(p, h):
                    t += mm(0.01)
                    p.SetSize(pcbnew.VECTOR2I(s.x, s.y - t) if local_y else pcbnew.VECTOR2I(s.x - t, s.y))
                    p.SetPosition(pcbnew.VECTOR2I(pos0.x, int(pos0.y + away * t / 2)) if along_y else pcbnew.VECTOR2I(int(pos0.x + away * t / 2), pos0.y))
                trimmed += t > 0
        for p in pads:
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH or p.GetShape() == pcbnew.PAD_SHAPE_CUSTOM:
                continue
            s, d = p.GetSize(), p.GetDrillSize()
            want = (max(s.x, d.x + mm(2 * ring)), max(s.y, d.y + mm(2 * ring)))
            if want == (s.x, s.y):
                continue
            others = [q for q in pads if q.GetNumber() != p.GetNumber() and q.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]
            own = set(id(q) for q in others if q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
            others = others + (foreign(p) if foreign else [])

            def gap(q):
                return min(clearance, own_gap) if id(q) in own else clearance

            blocked = [q for q in others if near(p, q, gap(q))] + [h for h in holes if near_hole(p, h)]

            def size(f):
                return pcbnew.VECTOR2I(int(s.x + (want[0] - s.x) * f), int(s.y + (want[1] - s.y) * f))

            def fits(f):
                p.SetSize(size(f))
                return not any(near(p, q, gap(q)) for q in others if q not in blocked) and not any(near_hole(p, h) for h in holes if h not in blocked)

            best = 1.0
            if not fits(1.0):
                lo, hi = 0.0, 1.0
                for _ in range(10):
                    mid = (lo + hi) / 2
                    if fits(mid):
                        lo = mid
                    else:
                        hi = mid
                best = lo
            p.SetSize(size(best))
            if best < 1 and any(q.GetNumber() == p.GetNumber() and q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and q.HitTest(p.GetPosition()) for q in pads):
                # a thermal via inside its own pad that cannot reach the ring: not built at all (the
                # pad's other vias, and the board's own, carry the heat)
                drop.append((fp, p))
                continue
            grown += best > 0
    # removed last: a pad taken out of its footprint leaves the footprint's pad list behind it stale
    for fp, p in drop:
        fp.Remove(p)
    return grown, trimmed, len(drop)


def net_footprint_copper(fps):
    """Copper a footprint draws itself takes the net of the pad it sits on.

    A printed antenna (RF_Antenna:Texas_SWRA117D_2.4GHz_Left) is a polygon on
    F.Cu inside the footprint, and KiCad gives it no net. Its feed pad sits
    INSIDE that polygon, so every track leaving the pad starts at 0.000 mm from
    foreign copper: run 84930c43 shipped ANTENNA_FEED with no track at all, and
    the board's only two DRC errors were the antenna against itself. The
    polygon is not foreign — it is the pad's own copper, drawn rather than
    padded — so it gets the pad's net."""
    for ref, fp in fps.items():
        pads = [p for p in fp.Pads() if p.GetNetname()]
        if not pads:
            continue
        for it in fp.GraphicalItems():
            if not isinstance(it, pcbnew.PCB_SHAPE):
                continue
            try:
                if not fp.GetBoard().GetLayerName(it.GetLayer()).endswith(".Cu") or it.GetNetname():
                    continue
                for pad in pads:
                    if it.HitTest(pad.GetPosition(), 0):
                        it.SetNet(pad.GetNet())
                        print(f"[place] {ref}: {it.GetShapeStr()} on copper takes {pad.GetNetname()} from pad {pad.GetNumber()}")
                        break
            except Exception:
                continue


def outline(board):
    for d in list(board.GetDrawings()):
        if d.GetLayer() == pcbnew.Edge_Cuts:
            board.Remove(d)
    if len(OUTLINE) >= 3:
        # one segment per side: every fab and every reader of the file takes plain lines
        for i in range(len(OUTLINE)):
            a, b = OUTLINE[i], OUTLINE[(i + 1) % len(OUTLINE)]
            seg = pcbnew.PCB_SHAPE(board)
            seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
            seg.SetStart(vec(a[0], a[1]))
            seg.SetEnd(vec(b[0], b[1]))
            seg.SetLayer(pcbnew.Edge_Cuts)
            seg.SetWidth(mm(0.15))
            board.Add(seg)
        return
    rect = pcbnew.PCB_SHAPE(board)
    rect.SetShape(pcbnew.SHAPE_T_RECT)
    rect.SetStart(vec(0, 0))
    rect.SetEnd(vec(W, H))
    rect.SetLayer(pcbnew.Edge_Cuts)
    rect.SetWidth(mm(0.15))
    board.Add(rect)


def set_title_block(board, out):
    tb = board.GetTitleBlock()
    tb.SetTitle(os.path.splitext(os.path.basename(out))[0])
    tb.SetDate(time.strftime("%Y-%m-%d"))
    tb.SetRevision("A")
    tb.SetCompany("Koppar")
    tb.SetComment(0, "Generated by Koppar - https://koppar.ai")
    try:
        board.SetTitleBlock(tb)
    except Exception:
        pass  # older pcbnew returns a live reference; Set is redundant there


def design_title(out):
    """The design's name for the silk: the session title the run wrote (projectExport.ts stampDesignTitle) when
    KiCad's stroke font can draw it (Latin scripts), else the board file's name."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(out)), "design_title.txt"), encoding="utf-8") as f:
            name = " ".join(f.read().split())[:60]
        if name and all(ord(ch) < 0x250 for ch in name):
            return name
    except OSError:
        pass
    return os.path.splitext(os.path.basename(out))[0]


def add_branding(board, fps, title):
    """Board name + brand on silk where nothing collides; attribution on F.Fab.

    Runs after legalize_real so footprint bboxes are final. Silk is
    best-effort: candidates are scanned against every footprint bbox and the
    text is dropped entirely if no spot is clear (fab text still carries the
    attribution for the fab drawing).
    """
    def make_text(s, x, y, layer, size):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetPosition(vec(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(max(0.15, size * 0.15)))
        return t

    # Fab attribution: never DRC-relevant, always emitted.
    fab = make_text("%s rev A - Koppar - https://koppar.ai" % title,
                    W / 2.0, H - 0.9, pcbnew.F_Fab, 0.8)
    board.Add(fab)

    # A title block on the silk: name, revision and date, degrading to the
    # name alone and then the brand when the board is too small (issue #55
    # item 20). The fab layer above always carries the full line.
    size = 1.0
    label = None
    for cand in ("%s rev A %s - Koppar" % (title, time.strftime("%Y-%m-%d")),
                 "%s - Koppar" % title,
                 "Koppar"):
        est_w = 0.95 * size * len(cand)
        if est_w <= W - 8:
            label = cand
            break
    if label is None:
        return
    boxes = [fp_courtyard_bbox(fp) for fp in fps.values()]
    margin = mm(0.4)
    for x, y in ((W / 2.0, H - 2.0), (W / 2.0, 2.0), (est_w / 2.0 + 3, H - 2.0),
                 (W - est_w / 2.0 - 3, H - 2.0), (est_w / 2.0 + 3, 2.0),
                 (W - est_w / 2.0 - 3, 2.0)):
        t = make_text(label, x, y, pcbnew.F_SilkS, size)
        bb = t.GetBoundingBox()
        if bb.GetLeft() < mm(1) or bb.GetTop() < mm(1) or bb.GetRight() > mm(W - 1) or bb.GetBottom() > mm(H - 1):
            continue
        clear = True
        for other in boxes:
            if (bb.GetLeft() < other.GetRight() + margin and other.GetLeft() < bb.GetRight() + margin
                    and bb.GetTop() < other.GetBottom() + margin and other.GetTop() < bb.GetBottom() + margin):
                clear = False
                break
        if clear:
            board.Add(t)
            return


def apply_placements(board, fps, placements):
    applied, fixed = set(), set()
    for p in placements:
        fp = fps.get(p.get("ref"))
        if not fp:
            continue
        fp.SetPosition(vec(p.get("x_mm", 0), p.get("y_mm", 0)))
        rot = p.get("rot_deg", 0)
        # rot 0 is a rotation too: skipping it left a part extracted at 90 standing at 90
        if "rot_deg" in p:
            try:
                fp.SetOrientationDegrees(rot)
            except Exception:
                fp.SetOrientation(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        if p.get("side") == "B":
            fp.Flip(fp.GetPosition(), True)
        applied.add(p.get("ref"))
        if p.get("fixed"):
            fixed.add(p.get("ref"))
        if p.get("edge"):
            # edge intent (a mating USB-C, a header on the outline): its
            # overhang is the point; legalize_real must not drag it inboard
            # (issue #41 A4 — a LOCKED overhanging J3 was spiralled to the
            # middle of the board)
            fixed.add(p.get("ref"))
    return applied, fixed


def add_mounting_holes(board, fps, fixed):
    """Synthesize mounting holes at the designed positions.

    Only when the netlist itself has none — a schematic that includes H* parts
    already owns that decision (the placer pins them via intent.fixed instead).
    Synthesized holes join fps+fixed so legalize_real treats them as obstacles.
    """
    if not MOUNTING_HOLES:
        return 0
    for ref, fp in fps.items():
        # the schematic's own holes, by ref or by footprint (P101.. with MountingHole_4.3mm_M4):
        # synthesizing four more on top of them stacked holes in the corners
        if re.match(r"^H\d+$", ref) or re.match(r"MountingHole", str(fp.GetFPID().GetLibItemName()), re.I):
            return 0
    pretty = find_pretty("MountingHole")
    metric = {2.2: "M2", 2.7: "M2.5", 3.2: "M3", 4.3: "M4", 5.3: "M5"}
    added = 0
    for i, xyd in enumerate(MOUNTING_HOLES):
        x, y, d = xyd
        fp = None
        if pretty:
            for name in ("MountingHole_%gmm_%s" % (d, metric.get(d, "M3")),
                         "MountingHole_%gmm" % d,
                         "MountingHole_3.2mm_M3"):
                fp = pcbnew.FootprintLoad(pretty, name)
                if fp is not None:
                    break
        if fp is None:
            # No library footprint — bare NPTH pad of the right drill.
            fp = pcbnew.FOOTPRINT(board)
            pad = pcbnew.PAD(fp)
            pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            sz = pcbnew.VECTOR2I(mm(d), mm(d))
            pad.SetSize(sz)
            pad.SetDrillSize(sz)
            pad.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
            fp.Add(pad)
        ref = "H%d" % (101 + i)
        # Not in the schematic by design: board_only keeps the parity check
        # from listing a synthesized hole as an extra footprint.
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_BOARD_ONLY)
        fp.SetReference(ref)
        board.Add(fp)
        fp.SetPosition(vec(x, y))
        fps[ref] = fp
        fixed.add(ref)
        added += 1
    return added


def side_tag(fp):
    """The side a footprint occupies: both when any pad goes through the board, or a window it cuts (a reverse-mount LED's Edge.Cuts)."""
    for pad in fp.Pads():
        if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            return "both"
    try:
        if any(g.GetLayer() == pcbnew.Edge_Cuts for g in fp.GraphicalItems()):
            return "both"
    except Exception:
        pass
    return "B" if fp.IsFlipped() else "F"


def fp_far_boxes(fp):
    """What a through part holds on the face across from its body: the box round its through pads, 0.5 mm out
    (src/pcb/farFace.ts). None for an SMD part, a mounting hole and a part that cuts a window: those hold all of it."""
    try:
        if any(g.GetLayer() == pcbnew.Edge_Cuts for g in fp.GraphicalItems()):
            return None
    except Exception:
        pass
    ref = fp.GetReference()
    if (ref[:1] == "H" and ref[1:].isdigit()) or "mountinghole" in str(fp.GetFPID().GetLibItemName()).lower():
        return None
    leads = [p for p in fp.Pads() if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)]
    if not leads:
        return None
    e = mm(0.5)
    return [_Rect(min(p.GetBoundingBox().GetLeft() for p in leads) - e, min(p.GetBoundingBox().GetTop() for p in leads) - e,
                  max(p.GetBoundingBox().GetRight() for p in leads) + e, max(p.GetBoundingBox().GetBottom() for p in leads) + e)]


def held(fp, boxes):
    """An accepted part as legalize_real keeps it: its boxes, the face they are on ("both" for one that holds all of
    them on both), and what it holds across from them (fp_far_boxes)."""
    far = fp_far_boxes(fp)
    if far is None:
        return (boxes, side_tag(fp), None)
    return (boxes, "B" if fp.IsFlipped() else "F", far)


def fp_courtyard_bbox(fp):
    """Real courtyard bbox (the back courtyard on a flipped part); falls back to the text-free bounding box."""
    try:
        c = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        if c.OutlineCount():
            return c.BBox()
    except Exception:
        pass
    try:
        return fp.GetBoundingBox(False)
    except Exception:
        return fp.GetBoundingBox()


class _Rect:
    """A courtyard piece with the BOX2I accessors legalize_real reads."""

    def __init__(self, l, t, r, b):
        self.l, self.t, self.r, self.b = l, t, r, b

    def GetLeft(self):
        return self.l

    def GetTop(self):
        return self.t

    def GetRight(self):
        return self.r

    def GetBottom(self):
        return self.b


def fp_courtyard_boxes(fp):
    """The courtyard as rectangles. A rectilinear outline is cut into horizontal slabs: an antenna
    module's courtyard is a T (ESP32-C3-WROOM-02: a 28.5 mm keep-out band over a 19.5 mm body),
    and as one bounding box it held the band's width down past the pin rows, so the module's own
    caps and pull-ups were spiralled 10-20 mm away. Anything else (a hole's circle) is its box."""
    try:
        c = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        if c.OutlineCount() == 1 and c.HoleCount(0) == 0:
            ch = c.Outline(0)
            pts = [ch.CPoint(i) for i in range(ch.PointCount())]
            edges = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
            if len(pts) > 4 and all(a.x == b.x or a.y == b.y for a, b in edges):
                ys = sorted(set(q.y for q in pts))
                out = []
                for y0, y1 in zip(ys, ys[1:]):
                    ym = (y0 + y1) / 2.0
                    xs = sorted(a.x for a, b in edges if a.x == b.x and min(a.y, b.y) < ym < max(a.y, b.y))
                    for x0, x1 in zip(xs[0::2], xs[1::2]):
                        above = [r for r in out if r.l == x0 and r.r == x1 and r.b == y0]
                        if above:
                            above[0].b = y1
                        else:
                            out.append(_Rect(x0, y0, x1, y1))
                if out:
                    return out
    except Exception:
        pass
    bb = fp_courtyard_bbox(fp)
    return [_Rect(bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]


def fp_occupied_boxes(fp):
    """The courtyard and the pads' box: a generated footprint whose courtyard is its body alone
    (9b30b9f0's U22, SOT-23-5 pads at x = +-1.3 mm on a +-0.8 mm courtyard) had R36 set on its pads,
    a short no courtyard check sees."""
    boxes = fp_courtyard_boxes(fp)
    try:
        pads = list(fp.Pads())
        if pads:
            l = min(p.GetBoundingBox().GetLeft() for p in pads)
            t = min(p.GetBoundingBox().GetTop() for p in pads)
            r = max(p.GetBoundingBox().GetRight() for p in pads)
            b = max(p.GetBoundingBox().GetBottom() for p in pads)
            if not any(x.GetLeft() <= l and x.GetTop() <= t and x.GetRight() >= r and x.GetBottom() >= b for x in boxes):
                boxes = boxes + [_Rect(l, t, r, b)]
    except Exception:
        pass
    return boxes


def inside_outline(x, y):
    """Even-odd test against OUTLINE (mm); always true on a rectangular board."""
    if len(OUTLINE) < 3:
        return True
    inside = False
    j = len(OUTLINE) - 1
    for i in range(len(OUTLINE)):
        xi, yi = OUTLINE[i]
        xj, yj = OUTLINE[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _legacy_steps():
    """The millimetre square spiral out to 40 mm, ring by ring: the placement the deterministic placer seeds the
    board with (no room in placements.json) settles as it always has, so every later arm starts from it."""
    out = []
    for r in range(1, 41):
        for dx in range(-r, r + 1):
            for dy in (range(-r, r + 1) if abs(dx) == r else (-r, r)):
                out.append((dx, dy))
    return out


def _settle_steps():
    """The offsets a displaced part tries, nearest first: a quarter-millimetre grid out to 2 mm, then the
    millimetre grid out to 40 mm. On the millimetre grid alone an edge connector a fifth of a millimetre past
    the outline's inset went a whole millimetre in, onto a diode, and the diode's next free spot was 15 mm off,
    on the spot the placer had given a QFN (d3ec4f99: J12 -> D3 -> U13 -> Q2 -> MK1)."""
    near = sorted({(i * 0.25, j * 0.25) for i in range(-8, 9) for j in range(-8, 9)}, key=lambda d: (d[0] * d[0] + d[1] * d[1], d))
    far = []
    for r in range(3, 41):
        for dx in range(-r, r + 1):
            for dy in (range(-r, r + 1) if abs(dx) == r else (-r, r)):
                far.append((dx, dy))
    return near + far


# How much farther than the nearest free spot a displaced part may go for one that keeps the room, mm.
ROOM_DETOUR_MM = 3


def legalize_real(fps, fixed, keep_off=(), room=None):
    """The TS placer targets estimated courtyards; re-settle with the real ones.

    Footprints are accepted big-first; an overlapping part goes to the nearest spot (_settle_steps) clear
    of everything already accepted and inside the outline. Positions from placements.json are treated as
    targets, so a clean placement passes through untouched.

    A part it moves keeps off the others' targets too, not only the parts already accepted, and keeps the
    escape room (placements.json room: mm round a part's courtyard, a fine-pitch chip's pin escapes) of
    every part, its own included. Moved against the accepted parts alone, a displaced diode took a QFN's
    target and the QFN went to the next free spot, 0.25 mm from a module's pads, its pins boxed in: three
    of its nets stayed open at every route (d3ec4f99 PZ_VOC, PZ_VREF, PZ_VBAT_OV). Where no spot within
    ROOM_DETOUR_MM of the nearest free one holds that, the nearest free one, as before. A placements.json
    with no room (the seed placement's) settles the old way: the millimetre spiral, nearest free spot.
    """
    gap = mm(0.25)
    lo_x, lo_y, hi_x, hi_y = mm(0.3), mm(0.3), mm(W - 0.3), mm(H - 0.3)
    # areas no part may stand in, on either face (placements.json keep_off: an antenna module's clearance), mm
    keep = [(mm(a), mm(b), mm(c), mm(d)) for a, b, c, d in keep_off]
    legacy = room is None
    room = room or {}

    def off_outline(bb):
        # a shaped board: the box's edges, sampled every 0.5 mm, must lie inside the polygon (a
        # notch can pass between two corners); the rectangle test above holds for the rest
        if len(OUTLINE) < 3:
            return False
        x0, y0, x1, y1 = (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
        nx = max(1, int((x1 - x0) / 0.5))
        ny = max(1, int((y1 - y0) / 0.5))
        pts = [(x0 + (x1 - x0) * i / nx, y) for i in range(nx + 1) for y in (y0, y1)]
        pts += [(x, y0 + (y1 - y0) * j / ny) for j in range(ny + 1) for x in (x0, x1)]
        return any(not inside_outline(x, y) for x, y in pts)

    def touches(boxes, mine, others_list):
        for others, tag, far in others_list:
            # Parts on opposite sides share board area unless one goes through the board; a through part
            # already down holds only the room round its leads across from its body (fp_far_boxes).
            if mine != "both" and tag != "both" and mine != tag:
                if far is None:
                    continue
                others = far
            for bb in boxes:
                for other in others:
                    if (bb.GetLeft() < other.GetRight() + gap and other.GetLeft() < bb.GetRight() + gap
                            and bb.GetTop() < other.GetBottom() + gap and other.GetTop() < bb.GetBottom() + gap):
                        return True
        return False

    def hits(boxes, mine, accepted):
        for bb in boxes:
            if bb.GetLeft() < lo_x or bb.GetTop() < lo_y or bb.GetRight() > hi_x or bb.GetBottom() > hi_y:
                return True
            if off_outline(bb):
                return True
            for (kx0, ky0, kx1, ky1) in keep:
                if bb.GetLeft() < kx1 and kx0 < bb.GetRight() and bb.GetTop() < ky1 and ky0 < bb.GetBottom():
                    return True
        return touches(boxes, mine, accepted)

    def grown(boxes, d):
        e = mm(d)
        return [_Rect(b.GetLeft() - e, b.GetTop() - e, b.GetRight() + e, b.GetBottom() + e) for b in boxes]

    # every part where it stands: a settled one where it settled, the rest at their targets
    where = {f.GetReference(): held(f, fp_occupied_boxes(f)) for f in fps.values()}
    accepted = []
    order = sorted(fps.values(), key=lambda f: (f.GetReference() not in fixed,
                                                -fp_courtyard_bbox(f).GetArea(),
                                                f.GetReference()))
    steps = _legacy_steps() if legacy else _settle_steps()[1:]
    moved, stuck = 0, []
    for fp in order:
        ref = fp.GetReference()
        mine = side_tag(fp)
        if ref in fixed:
            accepted.append(where[ref])
            continue
        home = fp.GetPosition()
        bb = where[ref][0]
        if not hits(bb, mine, accepted):
            accepted.append(where[ref])
            continue
        others = [v for k, v in where.items() if k != ref]
        rings = [(grown(v[0], room[k]), v[1], grown(v[2], room[k]) if v[2] else None) for k, v in where.items() if k != ref and room.get(k, 0) > 0]
        ring = room.get(ref, 0)
        # the nearest spot clear of the accepted parts, then, no more than ROOM_DETOUR_MM farther, the nearest that
        # also keeps off the others' targets and everyone's room: a 1 mm move with room is worth a few more, a
        # 28 mm one is not (bc335e5a's U8)
        loose, best, reach = None, None, None
        for dx, dy in steps:
            r = max(abs(dx), abs(dy))
            if reach is not None and r > reach:
                break
            fp.SetPosition(pcbnew.VECTOR2I(home.x + mm(dx), home.y + mm(dy)))
            bb = fp_occupied_boxes(fp)
            if hits(bb, mine, accepted):
                continue
            if loose is None:
                loose = (dx, dy, bb)
                reach = r + ROOM_DETOUR_MM
                if legacy:
                    break
            if not (touches(bb, mine, others) or touches(bb, mine, rings) or (ring > 0 and touches(grown(bb, ring), mine, others))):
                best = (dx, dy, bb)
                break
        pick = best or loose
        settled = pick is not None
        if settled:
            fp.SetPosition(pcbnew.VECTOR2I(home.x + mm(pick[0]), home.y + mm(pick[1])))
            accepted.append(held(fp, pick[2]))
            where[ref] = held(fp, pick[2])
            moved += 1
        if not settled:
            fp.SetPosition(home)
            accepted.append(held(fp, fp_occupied_boxes(fp)))
            stuck.append(ref)
    return moved, stuck


def main(out, net):
    text = open(net).read()
    comps, nets = parse_netlist(text)
    board = pcbnew.BOARD()
    try:
        board.SetCopperLayerCount(4)
    except Exception:
        pass
    try:
        nc = board.GetDesignSettings().m_NetSettings.GetDefaultNetclass()
        nc.SetClearance(mm(0.15))
        nc.SetTrackWidth(mm(0.15))
        nc.SetViaDiameter(mm(0.45))
        nc.SetViaDrill(mm(0.2))
    except Exception:
        pass
    try:
        # Board minima must admit the engine's shrunken via-in-pad fanouts
        # and escapes — KiCad's defaults (0.5/0.3) would gate them. The floor
        # is the fab's, by layer count (config.viaFloors), and must match what
        # the .kicad_pro declares or DRC judges copper nobody routed to.
        ds = board.GetDesignSettings()
        ds.m_ViasMinSize = mm(0.4)
        ds.m_MinThroughDrill = mm(0.2)
        ds.m_ViasMinAnnularWidth = mm(0.075)
        # ...and the minimum TRACK width must admit the netclass we just set.
        # KiCad's default minimum is 0.2mm: when 4-layer boards relaxed to
        # 0.15mm signal tracks, every routed signal became a track_width
        # violation (199 on run 6305062c) even though the copper is exactly
        # what the board asked for. The rule follows the netclass.
        ds.m_TrackMinWidth = mm(0.15)
    except Exception:
        pass
    fps, missing = build(board, comps, nets)
    # the library footprints' own pads to the fab's ring and hole clearance, before anything routes to
    # them (the motor controller: 16 WSON thermal-via pads at a 0.15 mm ring and four USB-C shield
    # slots at 0.2 under 2 oz copper's 0.254, four USB-C GND pads 0.19 mm from the pegs' holes)
    grown, trimmed, dropped = fab_pads(fps, 0.15, pcbnew.ToMM(board.GetDesignSettings().m_HoleClearance), 0.15, None, 0.15)
    if grown or trimmed or dropped:
        print("fab pads: %d plated ring(s) grown to 0.15 mm, %d pad(s) trimmed off a hole, %d thermal via(s) dropped" % (grown, trimmed, dropped))
    outline(board)
    placements_path = os.path.join(os.path.dirname(os.path.abspath(out)), "placements.json")
    placements = []
    keep_off = []
    room = None
    if os.path.exists(placements_path):
        _pj = json.load(open(placements_path))
        placements = _pj.get("placements", [])
        keep_off = _pj.get("keep_off", [])
        room = _pj.get("room")
    applied, fixed = apply_placements(board, fps, placements)
    holes = add_mounting_holes(board, fps, fixed)
    # The TypeScript placer settles every footprint against real courtyards, so
    # legalize_real is only a no-op safety net for anything it could not place.
    moved, stuck = legalize_real(fps, fixed, keep_off, room)
    set_title_block(board, out)
    add_branding(board, fps, design_title(out))
    pcbnew.SaveBoard(out, board)
    print("built %d footprints (%d missing), placed %d from placements.json, %d mounting hole(s) added, %d nudged for real courtyards"
          % (len(fps), len(missing), len(applied), holes, moved))
    if missing:
        print("  no footprint for: %s%s" % (missing[:8], " ..." if len(missing) > 8 else ""))
    if stuck:
        print("  could not clear overlaps for: %s" % stuck[:8])


if __name__ == "__main__":
    _out = sys.argv[1]
    _net = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(_out), "circuit.net")
    main(_out, _net)
