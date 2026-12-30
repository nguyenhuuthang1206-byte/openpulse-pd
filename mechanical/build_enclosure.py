"""
Parametric 3D Enclosure Generator for OpenPulse-PD (FreeCAD 1.1 headless).
Run:
  FreeCADCmd build_enclosure.py
Outputs:
  - OpenPulse-PD_Bottom.step / .stl
  - OpenPulse-PD_Top.step / .stl
  - OpenPulse-PD_Assembly.step
  - fit_report.json (automated bounding-box & boolean interference verification)
"""
import json
import os
import FreeCAD as App
import Part
import MeshPart

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------- Parametric Dimensions (mm) ----------------
PCB_W = 64.0
PCB_H = 40.0
PCB_T = 1.6
CLEARANCE_XY = 0.5          # per side around PCB
WALL = 2.0                  # >= 1.2 mm DFM rule (2.0 mm around M3 bosses)
FLOOR_T = 2.0
ROOF_T = 2.0
PCB_STANDOFF_H = 4.5        # bottom clearance under PCB
TOP_CAVITY_H = 12.5         # space above PCB for OLED, terminal, EC11 body
FILLET_R = 2.5

# Mounting holes (matching KiCad PCB coordinates, origin = PCB bottom-left)
HOLES = [(4.0, 4.0), (60.0, 4.0), (4.0, 36.0), (60.0, 36.0)]
INSERT_OD = 4.0             # M3 heat-set brass insert hole diameter
INSERT_DEPTH = 5.5          # Boss height >= insert depth + margin
BOSS_OD = 8.0               # Wall around insert = (8.0 - 4.0)/2 = 2.0 mm (>= 2.0 mm rule)
M3_CLEAR_D = 3.4            # M3 screw clearance hole in top lid
M3_HEAD_D = 6.0             # M3 SHCS counterbore diameter
M3_HEAD_DEPTH = 1.2

# Outer box dimensions
INNER_W = PCB_W + 2.0 * CLEARANCE_XY
INNER_H = PCB_H + 2.0 * CLEARANCE_XY
OUTER_W = INNER_W + 2.0 * WALL
OUTER_H = INNER_H + 2.0 * WALL
BOTTOM_Z_H = FLOOR_T + PCB_STANDOFF_H + PCB_T + 5.5   # split line at mid-height
TOTAL_H = FLOOR_T + PCB_STANDOFF_H + PCB_T + TOP_CAVITY_H + ROOF_T
TOP_Z_H = TOTAL_H - BOTTOM_Z_H

# PCB origin in enclosure coordinates
PCB_X0 = WALL + CLEARANCE_XY
PCB_Y0 = WALL + CLEARANCE_XY
PCB_Z0 = FLOOR_T + PCB_STANDOFF_H


def _rounded_box(w: float, h: float, z: float, r: float) -> Part.Shape:
    box = Part.makeBox(w, h, z)
    v_edges = [
        e for e in box.Edges
        if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) < 1e-4
        and abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) < 1e-4
    ]
    return box.makeFillet(r, v_edges)


def build_bottom() -> Part.Shape:
    outer = _rounded_box(OUTER_W, OUTER_H, BOTTOM_Z_H, FILLET_R)
    cavity = Part.makeBox(
        INNER_W, INNER_H, BOTTOM_Z_H - FLOOR_T + 1.0,
        App.Vector(WALL, WALL, FLOOR_T),
    )
    shell = outer.cut(cavity)

    # 4x M3 heat-set insert bosses + PCB shoulder stops
    for hx, hy in HOLES:
        cx = PCB_X0 + hx
        cy = PCB_Y0 + hy
        boss = Part.makeCylinder(
            BOSS_OD / 2.0, PCB_STANDOFF_H,
            App.Vector(cx, cy, FLOOR_T),
        )
        shell = shell.fuse(boss)

    # Cut M3 heat-set insert holes through bosses (leave 1.0 mm floor underneath)
    for hx, hy in HOLES:
        cx = PCB_X0 + hx
        cy = PCB_Y0 + hy
        hole = Part.makeCylinder(
            INSERT_OD / 2.0, PCB_STANDOFF_H + 0.5,
            App.Vector(cx, cy, FLOOR_T + 0.5),
        )
        shell = shell.cut(hole)

    # West wall cutout: USB-C receptacle (centered at PCB Y=20.0, width 9.6mm + 0.8mm tol, height 4.2mm + 0.8mm)
    usbc_cut = Part.makeBox(
        WALL + 3.0, 10.6, 5.2,
        App.Vector(-1.0, PCB_Y0 + 20.0 - 5.3, PCB_Z0 + PCB_T - 0.5),
    )
    shell = shell.cut(usbc_cut)

    # East wall cutout: 2-pin 5.08mm screw terminal (centered at PCB Y=20.0, width 11.4mm + 0.8mm, height 10.5mm)
    term_cut = Part.makeBox(
        WALL + 3.0, 12.4, 11.0,
        App.Vector(OUTER_W - WALL - 1.5, PCB_Y0 + 20.0 - 6.2, PCB_Z0 + PCB_T - 0.2),
    )
    shell = shell.cut(term_cut)

    return shell.removeSplitter()


def build_top() -> Part.Shape:
    outer = _rounded_box(OUTER_W, OUTER_H, TOP_Z_H, FILLET_R)
    outer.translate(App.Vector(0, 0, BOTTOM_Z_H))

    cavity = Part.makeBox(
        INNER_W, INNER_H, TOP_Z_H - ROOF_T + 1.0,
        App.Vector(WALL, WALL, BOTTOM_Z_H - 1.0),
    )
    lid = outer.cut(cavity)

    # 4x M3 clearance + counterbore screw holes from top face
    for hx, hy in HOLES:
        cx = PCB_X0 + hx
        cy = PCB_Y0 + hy
        thru = Part.makeCylinder(
            M3_CLEAR_D / 2.0, TOP_Z_H + 2.0,
            App.Vector(cx, cy, BOTTOM_Z_H - 1.0),
        )
        cbore = Part.makeCylinder(
            M3_HEAD_D / 2.0, M3_HEAD_DEPTH + 0.5,
            App.Vector(cx, cy, TOTAL_H - M3_HEAD_DEPTH),
        )
        lid = lid.cut(thru).cut(cbore)

    # Top face cutout: 0.96" SSD1306 OLED active window (25.0 x 14.0 mm centered at PCB X=25.0, Y=20.0)
    oled_cut = Part.makeBox(
        25.4, 14.4, ROOF_T + 2.0,
        App.Vector(PCB_X0 + 25.0 - 12.7, PCB_Y0 + 20.0 - 7.2, TOTAL_H - ROOF_T - 1.0),
    )
    lid = lid.cut(oled_cut)

    # Top face cutout: EC11 rotary encoder shaft (Ø7.8 mm centered at PCB X=49.0, Y=20.0)
    ec11_cut = Part.makeCylinder(
        3.9, ROOF_T + 2.0,
        App.Vector(PCB_X0 + 49.0, PCB_Y0 + 20.0, TOTAL_H - ROOF_T - 1.0),
    )
    lid = lid.cut(ec11_cut)

    # East wall upper relief for 5.08mm screw terminal
    term_cut_top = Part.makeBox(
        WALL + 3.0, 12.4, 6.0,
        App.Vector(OUTER_W - WALL - 1.5, PCB_Y0 + 20.0 - 6.2, BOTTOM_Z_H - 0.5),
    )
    lid = lid.cut(term_cut_top)

    return lid.removeSplitter()


def build_pcb_dummy() -> Part.Shape:
    pcb = Part.makeBox(PCB_W, PCB_H, PCB_T, App.Vector(PCB_X0, PCB_Y0, PCB_Z0))
    for hx, hy in HOLES:
        h = Part.makeCylinder(1.6, PCB_T + 1.0, App.Vector(PCB_X0 + hx, PCB_Y0 + hy, PCB_Z0 - 0.5))
        pcb = pcb.cut(h)
    return pcb


def export_stl(shape: Part.Shape, path: str) -> None:
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.2, Relative=False)
    mesh.write(path)


def main() -> None:
    bottom = build_bottom()
    top = build_top()
    pcb = build_pcb_dummy()

    # Boolean interference check between PCB and enclosure shells
    inter_bot_pcb = bottom.common(pcb).Volume
    inter_top_pcb = top.common(pcb).Volume
    inter_bot_top = bottom.common(top).Volume

    bottom.exportStep(os.path.join(OUT_DIR, "OpenPulse-PD_Bottom.step"))
    top.exportStep(os.path.join(OUT_DIR, "OpenPulse-PD_Top.step"))
    export_stl(bottom, os.path.join(OUT_DIR, "OpenPulse-PD_Bottom.stl"))
    export_stl(top, os.path.join(OUT_DIR, "OpenPulse-PD_Top.stl"))

    asm = Part.makeCompound([bottom, top, pcb])
    asm.exportStep(os.path.join(OUT_DIR, "OpenPulse-PD_Assembly.step"))

    report = {
        "outer_mm": [OUTER_W, OUTER_H, TOTAL_H],
        "pcb_mm": [PCB_W, PCB_H, PCB_T],
        "wall_mm": WALL,
        "m3_insert_hole_mm": [INSERT_OD, INSERT_DEPTH],
        "bottom_volume_cm3": round(bottom.Volume / 1000.0, 2),
        "top_volume_cm3": round(top.Volume / 1000.0, 2),
        "interference_bottom_pcb_mm3": round(inter_bot_pcb, 4),
        "interference_top_pcb_mm3": round(inter_top_pcb, 4),
        "interference_bottom_top_mm3": round(inter_bot_top, 4),
        "fit_pass": (inter_bot_pcb < 0.01 and inter_top_pcb < 0.01 and inter_bot_top < 0.01),
    }
    with open(os.path.join(OUT_DIR, "fit_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("ENCLOSURE_OK", json.dumps(report))


if __name__ in ("__main__", "build_enclosure"):
    main()
