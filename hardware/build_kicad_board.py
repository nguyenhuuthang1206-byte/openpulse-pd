"""
Generate clean KiCad 10 project + 64.0x40.0mm PCB outline/mounting holes/keepout for OpenPulse-PD.
Verifies with kicad-cli pcb drc (0 errors) and exports 2D SVG preview.
"""
import json
import os
import subprocess
import uuid

HW_DIR = os.path.dirname(os.path.abspath(__file__))
PRO_PATH = os.path.join(HW_DIR, "OpenPulse-PD.kicad_pro")
PCB_PATH = os.path.join(HW_DIR, "OpenPulse-PD.kicad_pcb")
DRC_PATH = os.path.join(HW_DIR, "drc_report.json")
SVG_PATH = os.path.join(HW_DIR, "OpenPulse-PD_outline.svg")

# 1. KiCad 10 .kicad_pro (no BOM, standard PCBWay 2-layer 0.2mm/0.3mm rules)
kicad_pro = {
    "board": {
        "design_settings": {
            "defaults": {
                "board_outline_line_width": 0.1,
                "copper_line_width": 0.25,
                "copper_text_size_h": 1.0,
                "copper_text_size_v": 1.0,
                "silk_line_width": 0.15,
                "silk_text_size_h": 1.0,
                "silk_text_size_v": 1.0,
            },
            "rules": {
                "min_clearance": 0.2,
                "min_copper_edge_clearance": 0.3,
                "min_hole_clearance": 0.25,
                "min_hole_to_hole": 0.25,
                "min_silk_clearance": 0.15,
                "min_through_hole_diameter": 0.3,
                "min_track_width": 0.2,
                "min_via_annular_width": 0.15,
                "min_via_diameter": 0.6,
            },
        }
    },
    "meta": {"filename": "OpenPulse-PD.kicad_pro", "version": 3},
}
with open(PRO_PATH, "w", encoding="utf-8") as f:
    json.dump(kicad_pro, f, indent=2)

# 2. KiCad 10 .kicad_pcb (64.0 x 40.0 mm centered at origin 100, 80 mm)
OX, OY = 100.0, 80.0
W, H = 64.0, 40.0
HOLES = [(4.0, 4.0), (60.0, 4.0), (4.0, 36.0), (60.0, 36.0)]

def uid() -> str:
    return str(uuid.uuid4())

hole_blocks = []
for idx, (hx, hy) in enumerate(HOLES, 1):
    x = OX + hx
    y = OY + hy
    hole_blocks.append(f"""
  (footprint "OpenPulse_Local:M3_NPTH_3.2mm"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {x:.2f} {y:.2f})
    (property "Reference" "H{idx}" (at 0 -3.2 0) (layer "F.SilkS") (hide yes) (uuid "{uid()}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "M3" (at 0 3.2 0) (layer "F.Fab") (hide yes) (uuid "{uid()}") (effects (font (size 1 1) (thickness 0.15))))
    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))
    (fp_circle (center 0 0) (end 2.8 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))
  )""")

# ESP32-C3 antenna keepout zone on top board edge, clear of H2 M3 screw at (60, 4)
kx1, ky1 = OX + 38.0, OY + 0.5
kx2, ky2 = OX + 53.0, OY + 8.5

pcb_sexpr = f"""(kicad_pcb
  (version 20241229)
  (generator "openpulse_gen")
  (generator_version "1.0")
  (general (thickness 1.6) (legacy_teardrops no))
  (paper "A4")
  (title_block
    (title "OpenPulse-PD — USB-C PD 3.0 & INA226 Power Logger")
    (date "2026-12-30")
    (rev "1.0")
    (comment 1 "Open-Source Hardware (CERN-OHL-S v2) | 64.0 x 40.0 mm | 2-Layer 1oz FR4")
  )
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive")
    (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings")
    (41 "Cmts.User" user "User.Comments")
    (44 "Edge.Cuts" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )
  (setup
    (pad_to_mask_clearance 0.05)
    (allow_soldermask_bridges_in_footprints no)
    (aux_axis_origin {OX:.2f} {OY:.2f})
    (grid_origin {OX:.2f} {OY:.2f})
  )
  (net 0 "")
  (gr_rect
    (start {OX:.2f} {OY:.2f})
    (end {OX + W:.2f} {OY + H:.2f})
    (stroke (width 0.15) (type solid))
    (fill none)
    (layer "Edge.Cuts")
    (uuid "{uid()}")
  )
  (gr_text "OpenPulse-PD v1.0 | 5-20V 3A | INA226 + ESP32-C3"
    (at {OX + 32.0:.2f} {OY + 37.5:.2f} 0)
    (layer "F.SilkS")
    (uuid "{uid()}")
    (effects (font (size 1.1 1.1) (thickness 0.16)))
  )
  (zone
    (net 0)
    (net_name "")
    (layers "F.Cu" "B.Cu")
    (uuid "{uid()}")
    (name "ESP32_ANT_KEEPOUT")
    (hatch edge 0.5)
    (connect_pads (clearance 0.2))
    (min_thickness 0.2)
    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints not_allowed))
    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))
    (polygon (pts (xy {kx1:.2f} {ky1:.2f}) (xy {kx2:.2f} {ky1:.2f}) (xy {kx2:.2f} {ky2:.2f}) (xy {kx1:.2f} {ky2:.2f})))
  )
  {"".join(hole_blocks)}
)
"""
with open(PCB_PATH, "w", encoding="utf-8") as f:
    f.write(pcb_sexpr)

kcli = os.environ.get("KICAD_CLI", "kicad-cli")
if not os.path.exists(kcli):
    for cand in [r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"]:
        if os.path.exists(cand):
            kcli = cand
            break
r1 = subprocess.run([kcli, "pcb", "drc", "--format", "json", "--output", DRC_PATH, PCB_PATH], capture_output=True)
r2 = subprocess.run([kcli, "pcb", "export", "svg", "--layers", "Edge.Cuts,F.SilkS,F.CrtYd", "--output", SVG_PATH, PCB_PATH], capture_output=True)
drc = json.load(open(DRC_PATH, encoding="utf-8"))
print("KICAD_DRC_RC:", r1.returncode, "VIOLATIONS:", len(drc.get("violations", [])), "UNCONNECTED:", len(drc.get("unconnected_items", [])))
print("KICAD_SVG_RC:", r2.returncode, "SVG_BYTES:", os.path.getsize(SVG_PATH) if os.path.exists(SVG_PATH) else 0)
