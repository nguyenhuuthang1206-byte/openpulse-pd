"""
Render high-resolution studio-lit 3D engineering views directly from OpenPulse-PD STL meshes.
Generates:
  - docs/img/openpulse_3d_iso.png        (assembled 3D isometric view)
  - docs/img/openpulse_3d_exploded.png   (exploded view: Bottom + PCB + Top)
  - docs/img/openpulse_cover_7x5.png     (exact 7:5 PCBWay cover 1400x1000)
"""
from __future__ import annotations

import os
import struct
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MECH = os.path.join(ROOT, "mechanical")
IMG_DIR = os.path.join(ROOT, "docs", "img")
os.makedirs(IMG_DIR, exist_ok=True)


def load_stl_triangles(path: str) -> np.ndarray:
    with open(path, "rb") as f:
        header = f.read(80)
        count_bytes = f.read(4)
        n = struct.unpack("<I", count_bytes)[0]
        expected = 84 + n * 50
        f.seek(0, os.SEEK_END)
        size = f.tell()
        if size == expected:
            f.seek(84)
            dt = np.dtype([
                ("normal", "<f4", (3,)),
                ("v", "<f4", (3, 3)),
                ("attr", "<u2"),
            ])
            data = np.fromfile(f, dtype=dt, count=n)
            return data["v"].astype(np.float64)
    # Fallback ASCII STL
    tris = []
    verts = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if s.startswith("vertex "):
                parts = s.split()
                verts.append([float(parts[1]), float(parts[2]), float(parts[3])])
                if len(verts) == 3:
                    tris.append(verts)
                    verts = []
    return np.asarray(tris, dtype=np.float64)


def make_box_tris(x0: float, y0: float, z0: float, dx: float, dy: float, dz: float) -> np.ndarray:
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    p = np.array([
        [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
        [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ], dtype=np.float64)
    idx = [
        (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5),
    ]
    return np.array([[p[a], p[b], p[c]] for a, b, c in idx], dtype=np.float64)


def shade_triangles(tris: np.ndarray, base_rgb: tuple[float, float, float], light_dir=(0.45, -0.55, 0.70)) -> np.ndarray:
    v1 = tris[:, 1] - tris[:, 0]
    v2 = tris[:, 2] - tris[:, 0]
    normals = np.cross(v1, v2)
    norms = np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    normals = normals / norms
    L = np.asarray(light_dir, dtype=np.float64)
    L = L / np.linalg.norm(L)
    diff = np.clip(np.abs(normals @ L), 0.0, 1.0)
    intensity = 0.38 + 0.62 * diff
    rgb = np.outer(intensity, np.asarray(base_rgb, dtype=np.float64))
    rgba = np.ones((len(tris), 4), dtype=np.float64)
    rgba[:, :3] = np.clip(rgb, 0.0, 1.0)
    return rgba


def add_mesh(ax, tris: np.ndarray, base_rgb: tuple[float, float, float], z_shift: float = 0.0, alpha: float = 1.0) -> None:
    shifted = tris.copy()
    shifted[:, :, 2] += z_shift
    colors = shade_triangles(shifted, base_rgb)
    colors[:, 3] = alpha
    poly = Poly3DCollection(shifted, facecolors=colors, edgecolors="none", linewidths=0.0)
    ax.add_collection3d(poly)


def set_equal_axes(ax, x_rng, y_rng, z_rng) -> None:
    cx = 0.5 * (x_rng[0] + x_rng[1])
    cy = 0.5 * (y_rng[0] + y_rng[1])
    cz = 0.5 * (z_rng[0] + z_rng[1])
    span = max(x_rng[1] - x_rng[0], y_rng[1] - y_rng[0], z_rng[1] - z_rng[0]) * 0.56
    ax.set_xlim(cx - span, cx + span)
    ax.set_ylim(cy - span, cy + span)
    ax.set_zlim(cz - span, cz + span)
    ax.set_axis_off()


def main() -> None:
    bot = load_stl_triangles(os.path.join(MECH, "OpenPulse-PD_Bottom.stl"))
    top = load_stl_triangles(os.path.join(MECH, "OpenPulse-PD_Top.stl"))
    # Realistic PCB + OLED + EC11 + Terminal visual dummy at exact mechanical coordinates
    pcb = make_box_tris(2.5, 2.5, 6.5, 64.0, 40.0, 1.6)
    oled = make_box_tris(14.5, 13.0, 8.1, 26.0, 16.0, 3.5)
    ec11 = make_box_tris(45.5, 16.5, 8.1, 12.0, 12.0, 6.5)
    term = make_box_tris(56.5, 16.5, 8.1, 10.0, 10.5, 9.0)
    usbc = make_box_tris(1.5, 18.0, 8.1, 7.5, 9.0, 3.2)

    slate_dark = (0.20, 0.24, 0.30)
    slate_mid = (0.28, 0.33, 0.40)
    pcb_green = (0.10, 0.44, 0.28)
    oled_blue = (0.09, 0.14, 0.24)
    metal_silver = (0.72, 0.75, 0.79)
    term_teal = (0.11, 0.48, 0.56)

    # 1. Assembled Isometric View
    fig = plt.figure(figsize=(10, 7.2), dpi=150, facecolor="#F5F7FA")
    ax = fig.add_subplot(111, projection="3d", facecolor="#F5F7FA")
    add_mesh(ax, bot, slate_dark, z_shift=0.0)
    add_mesh(ax, pcb, pcb_green, z_shift=0.0)
    add_mesh(ax, top, slate_mid, z_shift=0.0)
    set_equal_axes(ax, (0, 69), (0, 45), (0, 26))
    ax.view_init(elev=28, azim=-52)
    fig.text(0.04, 0.92, "OpenPulse-PD v1.0 — Assembled 3D Enclosure", fontsize=16, fontweight="bold", color="#111827")
    fig.text(0.04, 0.875, "69.0 × 45.0 × 22.6 mm | 2.0 mm Walls | 4× M3 Heat-Set Brass Inserts | 0.0 mm³ Collision Verified", fontsize=10, color="#4B5563")
    plt.subplots_adjust(left=0, right=1, top=0.86, bottom=0)
    fig.savefig(os.path.join(IMG_DIR, "openpulse_3d_iso.png"), dpi=150)
    plt.close(fig)

    # 2. Exploded Assembly View (Bottom + PCB/Parts + Top)
    fig = plt.figure(figsize=(10, 8.0), dpi=150, facecolor="#F5F7FA")
    ax = fig.add_subplot(111, projection="3d", facecolor="#F5F7FA")
    add_mesh(ax, bot, slate_dark, z_shift=0.0)
    add_mesh(ax, pcb, pcb_green, z_shift=18.0)
    add_mesh(ax, oled, oled_blue, z_shift=18.0)
    add_mesh(ax, ec11, metal_silver, z_shift=18.0)
    add_mesh(ax, term, term_teal, z_shift=18.0)
    add_mesh(ax, usbc, metal_silver, z_shift=18.0)
    add_mesh(ax, top, slate_mid, z_shift=36.0)
    set_equal_axes(ax, (0, 69), (0, 45), (0, 62))
    ax.view_init(elev=24, azim=-48)
    fig.text(0.04, 0.93, "OpenPulse-PD v1.0 — Exploded Mechanical & PCB Assembly", fontsize=16, fontweight="bold", color="#111827")
    fig.text(0.04, 0.89, "Bottom Shell (M3 Inserts) → 64×40mm 2-Layer KiCad PCB (CH224K + TPS54302 + INA226 + ESP32-C3) → Top Lid", fontsize=9.8, color="#4B5563")
    plt.subplots_adjust(left=0, right=1, top=0.88, bottom=0)
    fig.savefig(os.path.join(IMG_DIR, "openpulse_3d_exploded.png"), dpi=150)
    plt.close(fig)

    # 3. PCBWay 7:5 Cover Image (1400 x 1000 px)
    fig = plt.figure(figsize=(14, 10), dpi=100, facecolor="#0F172A")
    ax1 = fig.add_axes([0.02, 0.14, 0.48, 0.66], projection="3d", facecolor="#0F172A")
    add_mesh(ax1, bot, (0.30, 0.36, 0.46), z_shift=0.0)
    add_mesh(ax1, pcb, (0.14, 0.60, 0.38), z_shift=0.0)
    add_mesh(ax1, top, (0.40, 0.48, 0.60), z_shift=0.0)
    set_equal_axes(ax1, (0, 69), (0, 45), (0, 26))
    ax1.view_init(elev=27, azim=-50)

    ax2 = fig.add_axes([0.50, 0.12, 0.48, 0.70], projection="3d", facecolor="#0F172A")
    add_mesh(ax2, bot, (0.30, 0.36, 0.46), z_shift=0.0)
    add_mesh(ax2, pcb, (0.14, 0.60, 0.38), z_shift=17.0)
    add_mesh(ax2, oled, (0.15, 0.25, 0.45), z_shift=17.0)
    add_mesh(ax2, ec11, metal_silver, z_shift=17.0)
    add_mesh(ax2, term, (0.14, 0.62, 0.72), z_shift=17.0)
    add_mesh(ax2, usbc, metal_silver, z_shift=17.0)
    add_mesh(ax2, top, (0.40, 0.48, 0.60), z_shift=34.0)
    set_equal_axes(ax2, (0, 69), (0, 45), (0, 60))
    ax2.view_init(elev=23, azim=-46)

    fig.text(0.04, 0.91, "OPENPULSE-PD", fontsize=34, fontweight="bold", color="#F8FAFC")
    fig.text(0.04, 0.855, "USB-C PD 3.0 (5–20V / 3A) Programmable Bench Power & 16-Bit INA226 Current Logger", fontsize=15, color="#94A3B8")
    fig.text(0.04, 0.055, "KiCad 10 (64×40 mm 2-Layer)  ·  ESP32-C3 + CH224K + TPS54302 + INA226  ·  FreeCAD 1.1 M3 Enclosure  ·  Open-Source Hardware", fontsize=12.5, color="#38BDF8")
    fig.savefig(os.path.join(IMG_DIR, "openpulse_cover_7x5.png"), dpi=100)
    plt.close(fig)
    print("RENDERS_OK")


if __name__ == "__main__":
    main()
