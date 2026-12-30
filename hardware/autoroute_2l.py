"""
2-Layer Steiner-Tree A* Grid Autorouter for OpenPulse-PD (64.0 x 40.0 mm, F.Cu + B.Cu).
Routes all nets with fine-pitch escape, deduped vias, and strict clearance halos.
"""
from __future__ import annotations

import heapq
import math

GRID = 0.25  # mm grid step (0.50mm track spacing -> 0.25mm clearance >> 0.15mm min_clearance!)


def route_board(
    ox: float,
    oy: float,
    w: float,
    h: float,
    pad_records: list[tuple[str, float, float, float, float, str]],
    npth_holes: list[tuple[float, float, float]],
    keepout_rect: tuple[float, float, float, float],
    net_id: dict[str, int],
) -> tuple[list[tuple[float, float, float, float, float, str, int]], list[tuple[float, float, int]], list[str]]:
    nx = int(round(w / GRID)) + 1
    ny = int(round(h / GRID)) + 1

    def to_g(x: float, y: float) -> tuple[int, int]:
        return (
            max(1, min(nx - 2, int(round((x - ox) / GRID)))),
            max(1, min(ny - 2, int(round((y - oy) / GRID)))),
        )

    def to_mm(gx: int, gy: int) -> tuple[float, float]:
        return (round(ox + gx * GRID, 4), round(oy + gy * GRID, 4))

    owner = [
        [[0] * ny for _ in range(nx)],
        [[0] * ny for _ in range(nx)],
    ]

    # Board edge margin (0.5 mm)
    for lyr in (0, 1):
        for gx in range(nx):
            for gy in range(ny):
                if gx < 2 or gx >= nx - 2 or gy < 2 or gy >= ny - 2:
                    owner[lyr][gx][gy] = -1

    # Antenna keepout on both layers
    kx1, ky1, kx2, ky2 = keepout_rect
    gkx1, gky1 = to_g(kx1 - 0.3, ky1 - 0.3)
    gkx2, gky2 = to_g(kx2 + 0.3, ky2 + 0.3)
    for lyr in (0, 1):
        for gx in range(gkx1, gkx2 + 1):
            for gy in range(gky1, gky2 + 1):
                owner[lyr][gx][gy] = -1

    # NPTH mounting holes on both layers
    for hx, hy, hr in npth_holes:
        rad = hr + 0.65
        gx0, gy0 = to_g(hx - rad, hy - rad)
        gx1, gy1 = to_g(hx + rad, hy + rad)
        for gx in range(gx0, gx1 + 1):
            for gy in range(gy0, gy1 + 1):
                mx, my = to_mm(gx, gy)
                if (mx - hx) ** 2 + (my - hy) ** 2 <= rad ** 2:
                    owner[0][gx][gy] = -1
                    owner[1][gx][gy] = -1

    # Mark pads with 0.05 mm halo (can_use halo=1 adds 0.25mm > 0.15mm min_clearance!)
    pad_clear = 0.05
    net_pads: dict[str, list[tuple[float, float, int, int, str]]] = {}
    for net, ax, ay, sx, sy, ptype in pad_records:
        nid = net_id[net]
        gx, gy = to_g(ax, ay)
        net_pads.setdefault(net, []).append((ax, ay, gx, gy, ptype))
        rx = sx / 2.0 + pad_clear
        ry = sy / 2.0 + pad_clear
        x0, y0 = to_g(ax - rx, ay - ry)
        x1, y1 = to_g(ax + rx, ay + ry)
        for lyr in ((0, 1) if ptype == "thru" else (0,)):
            for cx in range(x0, x1 + 1):
                for cy in range(y0, y1 + 1):
                    if owner[lyr][cx][cy] == 0:
                        owner[lyr][cx][cy] = nid

    # Exact pad centers always owned by their own net
    for net, ax, ay, sx, sy, ptype in pad_records:
        nid = net_id[net]
        gx, gy = to_g(ax, ay)
        owner[0][gx][gy] = nid
        if ptype == "thru":
            owner[1][gx][gy] = nid

    # Pad center + 3-cell escape points along pin axis for fine-pitch ICs (MSOP10/SOT23)
    pad_cells: dict[int, set[tuple[int, int, int]]] = {}
    for net, plist in net_pads.items():
        nid = net_id[net]
        s = pad_cells.setdefault(nid, set())
        for _, _, gx, gy, ptype in plist:
            s.add((0, gx, gy))
            for dist in (1, 2, 3):
                for dx, dy in ((dist, 0), (-dist, 0), (0, dist), (0, -dist)):
                    nx_, ny_ = gx + dx, gy + dy
                    if 1 <= nx_ < nx - 1 and 1 <= ny_ < ny - 1 and owner[0][nx_][ny_] in (0, nid):
                        s.add((0, nx_, ny_))
            if ptype == "thru":
                s.add((1, gx, gy))

    def can_use(lyr: int, gx: int, gy: int, nid: int, own_targets: set[tuple[int, int, int]]) -> bool:
        if (lyr, gx, gy) in own_targets:
            return True
        if owner[lyr][gx][gy] not in (0, nid):
            return False
        for dx in (-1, 0, 1):
            nx_ = gx + dx
            if nx_ < 1 or nx_ >= nx - 1:
                return False
            for dy in (-1, 0, 1):
                ny_ = gy + dy
                if ny_ < 1 or ny_ >= ny - 1:
                    return False
                if owner[lyr][nx_][ny_] not in (0, nid):
                    return False
        return True

    def can_via(gx: int, gy: int, nid: int) -> bool:
        for lyr in (0, 1):
            for dx in range(-2, 3):
                nx_ = gx + dx
                if nx_ < 2 or nx_ >= nx - 2:
                    return False
                for dy in range(-2, 3):
                    ny_ = gy + dy
                    if ny_ < 2 or ny_ >= ny - 2:
                        return False
                    if dx * dx + dy * dy <= 5:
                        if owner[lyr][nx_][ny_] not in (0, nid):
                            return False
        return True

    active_nets = [n for n, plist in net_pads.items() if len(plist) >= 2]
    PRIORITY_FINE = {"INA_ALERT", "I2C_SDA", "I2C_SCL", "Q1_GATE", "Q2_DRAIN", "BUCK_BOOT", "BUCK_FB"}

    def net_sort_key(n: str) -> tuple[int, float]:
        if n == "GND":
            return (3, 1e9)
        pts = net_pads[n]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if n in PRIORITY_FINE:
            return (0, (max(xs) - min(xs)) + (max(ys) - min(ys)))
        return (1 if len(pts) == 2 else 2, (max(xs) - min(xs)) + (max(ys) - min(ys)))

    active_nets.sort(key=net_sort_key)

    segments: list[tuple[float, float, float, float, float, str, int]] = []
    vias: list[tuple[float, float, int]] = []
    placed_vias: set[tuple[int, int]] = set()
    failed_nets: list[str] = []
    DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

    for net in active_nets:
        nid = net_id[net]
        tr_w = 0.25 if net in ("VBUS", "VBUS_SENSED", "VOUT", "GND", "3V3") else 0.20
        pts = net_pads[net]
        own_targets = pad_cells[nid]
        net_tree_cells: set[tuple[int, int, int]] = {(0, pts[0][2], pts[0][3])}
        if pts[0][4] == "thru":
            net_tree_cells.add((1, pts[0][2], pts[0][3]))

        connected = [0]
        remaining = list(range(1, len(pts)))
        net_ok = True

        while remaining:
            best_pair = None
            best_d = 1e9
            for ci in connected:
                for ri in remaining:
                    d = abs(pts[ci][0] - pts[ri][0]) + abs(pts[ci][1] - pts[ri][1])
                    if d < best_d:
                        best_d = d
                        best_pair = (ci, ri)
            ci, ri = best_pair
            ax2, ay2, tx, ty, pt2 = pts[ri]
            ax1, ay1, sx, sy, pt1 = pts[ci]

            goals = net_tree_cells
            pq: list[tuple[float, float, int, int, int]] = []
            g_cost: dict[tuple[int, int, int], float] = {}
            parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {}

            starts = [(0, tx, ty)]
            if pt2 == "thru":
                starts.append((1, tx, ty))
            for st in starts:
                g_cost[st] = 0.0
                parent[st] = None
                heapq.heappush(pq, (abs(st[1] - sx) + abs(st[2] - sy), 0.0, st[0], st[1], st[2]))

            found = None
            expansions = 0
            while pq and expansions < 65000:
                _, gc, lyr, gx, gy = heapq.heappop(pq)
                state = (lyr, gx, gy)
                if gc > g_cost.get(state, 1e9) + 1e-6:
                    continue
                if state in goals:
                    found = state
                    break
                expansions += 1

                for dx, dy in DIRS:
                    nx_, ny_ = gx + dx, gy + dy
                    if nx_ < 1 or nx_ >= nx - 1 or ny_ < 1 or ny_ >= ny - 1:
                        continue
                    nxt = (lyr, nx_, ny_)
                    if nxt not in goals and not can_use(lyr, nx_, ny_, nid, own_targets):
                        continue
                    step_cost = 1.25 if ((lyr == 0 and dx != 0) or (lyr == 1 and dy != 0)) else 1.0
                    ng = gc + step_cost
                    if ng < g_cost.get(nxt, 1e9):
                        g_cost[nxt] = ng
                        parent[nxt] = state
                        heapq.heappush(pq, (ng + (abs(nx_ - sx) + abs(ny_ - sy)) * 1.15, ng, lyr, nx_, ny_))

                other = 1 - lyr
                nxt_v = (other, gx, gy)
                if (gx, gy) not in placed_vias and can_via(gx, gy, nid):
                    ng = gc + 5.5
                    if ng < g_cost.get(nxt_v, 1e9):
                        g_cost[nxt_v] = ng
                        parent[nxt_v] = state
                        heapq.heappush(pq, (ng + (abs(gx - sx) + abs(gy - sy)) * 1.15, ng, other, gx, gy))

            if found is None:
                net_ok = False
                connected.append(ri)
                remaining.remove(ri)
                continue

            path: list[tuple[int, int, int]] = []
            cur = found
            while cur is not None:
                path.append(cur)
                cur = parent[cur]
            path.reverse()

            for lyr, gx, gy in path:
                owner[lyr][gx][gy] = nid
                net_tree_cells.add((lyr, gx, gy))
            net_tree_cells.add((0, tx, ty))
            if pt2 == "thru":
                net_tree_cells.add((1, tx, ty))

            # Build merged segments; attach exact pad center directly to first/last segment (0 micro-segments!)
            path_segs: list[list] = []
            i = 0
            while i < len(path) - 1:
                l0, x0, y0 = path[i]
                l1, x1, y1 = path[i + 1]
                if l0 != l1:
                    if (x0, y0) not in placed_vias:
                        placed_vias.add((x0, y0))
                        vx, vy = to_mm(x0, y0)
                        vias.append((vx, vy, nid))
                        for dx in range(-1, 2):
                            for dy in range(-1, 2):
                                owner[0][x0 + dx][y0 + dy] = nid
                                owner[1][x0 + dx][y0 + dy] = nid
                    i += 1
                    continue
                dx, dy = x1 - x0, y1 - y0
                j = i + 1
                while j + 1 < len(path) and path[j + 1][0] == l0 and (path[j + 1][1] - path[j][1], path[j + 1][2] - path[j][2]) == (dx, dy):
                    j += 1
                mx0, my0 = to_mm(x0, y0)
                mx1, my1 = to_mm(path[j][1], path[j][2])
                if math.hypot(mx1 - mx0, my1 - my0) >= 0.16:
                    path_segs.append([mx0, my0, mx1, my1, tr_w, "F.Cu" if l0 == 0 else "B.Cu", nid])
                i = j

            if path_segs:
                path_segs[0][0], path_segs[0][1] = ax2, ay2
                if path[-1][1] == sx and path[-1][2] == sy:
                    path_segs[-1][2], path_segs[-1][3] = ax1, ay1
                for s in path_segs:
                    if math.hypot(s[2] - s[0], s[3] - s[1]) >= 0.16:
                        segments.append(tuple(s))

            connected.append(ri)
            remaining.remove(ri)

        if not net_ok:
            failed_nets.append(net)

    return segments, vias, failed_nets
