"""Offline route planning on the pack's bathymetry grid.

A straight line when the water allows it, otherwise Dijkstra around land and shallows. The grid is a
coarse public bathymetry: this is trip planning, not navigation.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .geo import KM_PER_DEG, NM_KM, haversine_km, nearest_index, nearest_valid_index
from .pack import Pack

Cell = tuple[int, int]
Point = tuple[float, float]
MAX_TREES = 8
_MOVES = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


class NoRouteError(Exception):
    """No navigable water connects the two points on this grid."""


@dataclass
class RouteGrid:
    lats: NDArray[np.float64]
    lons: NDArray[np.float64]
    passable: NDArray[np.bool_]
    cell_km: float
    _trees: dict[Cell, dict[Cell, Cell]] = field(default_factory=dict, repr=False)
    _open: NDArray[np.bool_] | None = field(default=None, repr=False)

    @classmethod
    def build(cls, elevation: Any, lats: Any, lons: Any, draft_m: float = 1.5) -> RouteGrid:
        lats_a, lons_a = np.asarray(lats, float), np.asarray(lons, float)
        passable = np.nan_to_num(np.asarray(elevation, float), nan=1.0) <= -abs(draft_m)
        return cls(lats_a, lons_a, passable, float(abs(lats_a[1] - lats_a[0]) * KM_PER_DEG))

    @classmethod
    def from_pack(cls, pack: Pack, draft_m: float = 1.5) -> RouteGrid:
        key = ("route_grid", round(draft_m, 2))
        if key not in pack.cache:
            ds = pack.grid("bathymetry")
            pack.cache[key] = cls.build(ds["elevation"].values, ds["lat"].values, ds["lon"].values, draft_m)
        return pack.cache[key]

    def cell(self, lat: float, lon: float) -> Cell:
        return nearest_index(self.lats, lat), nearest_index(self.lons, lon)

    def point(self, cell: Cell) -> Point:
        return float(self.lats[cell[0]]), float(self.lons[cell[1]])

    def snap(self, lat: float, lon: float, max_km: float = 10.0) -> tuple[Cell, float]:
        """Nearest passable cell, for a start point in a harbour or on the shore."""
        cell = self.cell(lat, lon)
        water = self.open_water()
        if water[cell]:
            return cell, 0.0
        i, j = cell
        r = int(max_km / self.cell_km) + 2
        i0, j0 = max(0, i - r), max(0, j - r)
        window = water[i0 : i + r + 1, j0 : j + r + 1]
        found = nearest_valid_index(window, self.lats[i0 : i + r + 1], self.lons[j0 : j + r + 1], lat, lon, max_km)
        if found is None and self.passable[cell]:
            return cell, 0.0  # nothing but the pocket within reach
        if found is None:
            raise NoRouteError(f"no navigable water within {max_km:.0f} km of {lat:.4f}, {lon:.4f}")
        snapped = (i0 + found[0], j0 + found[1])
        return snapped, float(haversine_km(lat, lon, *self.point(snapped)))

    def open_water(self) -> NDArray[np.bool_]:
        """Water that leads somewhere: every connected body at least a tenth the size of the largest.

        Coarse bathymetry leaves harbours and creeks as closed pockets. Diagonal moves never cut a land corner,
        so bodies are connected through their four sides only.
        """
        if self._open is None:
            labels = np.zeros(self.passable.shape, dtype=np.int32)
            rows, cols = self.passable.shape
            sizes = [0]
            for start in zip(*np.nonzero(self.passable), strict=True):
                if labels[start]:
                    continue
                label, stack, size = len(sizes), [start], 0
                labels[start] = label
                while stack:
                    i, j = stack.pop()
                    size += 1
                    for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
                        if 0 <= a < rows and 0 <= b < cols and self.passable[a, b] and not labels[a, b]:
                            labels[a, b] = label
                            stack.append((a, b))
                sizes.append(size)
            keep = np.array(sizes) >= max(sizes) / 10
            keep[0] = False
            self._open = keep[labels]
        return self._open

    def line_clear(self, a: Cell, b: Cell) -> bool:
        steps = max(abs(a[0] - b[0]), abs(a[1] - b[1])) * 2 + 1
        for t in np.linspace(0.0, 1.0, steps + 1):
            i, j = round(a[0] + (b[0] - a[0]) * t), round(a[1] + (b[1] - a[1]) * t)
            if not self.passable[i, j]:
                return False
        return True

    def _tree(self, start: Cell) -> dict[Cell, Cell]:
        """Shortest-path tree from start over all water cells (Dijkstra), cached per start.

        One tree serves every candidate zone of a request, which is far cheaper than one search each.
        """
        if start in self._trees:
            return self._trees[start]
        dy = self.cell_km
        dx = abs(self.lons[1] - self.lons[0]) * KM_PER_DEG * np.cos(np.radians(self.lats))
        rows, cols = self.passable.shape
        best: dict[Cell, float] = {start: 0.0}
        parent: dict[Cell, Cell] = {}
        heap: list[tuple[float, Cell]] = [(0.0, start)]
        done: set[Cell] = set()
        while heap:
            cost, cur = heapq.heappop(heap)
            if cur in done:
                continue
            done.add(cur)
            i, j = cur
            for di, dj in _MOVES:
                ni, nj = i + di, j + dj
                if not (0 <= ni < rows and 0 <= nj < cols) or not self.passable[ni, nj]:
                    continue
                if di and dj and not (self.passable[i + di, j] and self.passable[i, j + dj]):
                    continue  # never cut a land corner
                nxt = (ni, nj)
                step = cost + math.hypot(dy * di, float(dx[i]) * dj)
                if step < best.get(nxt, math.inf):
                    best[nxt] = step
                    parent[nxt] = cur
                    heapq.heappush(heap, (step, nxt))
        if len(self._trees) >= MAX_TREES:
            self._trees.pop(next(iter(self._trees)))  # oldest first: bounded memory for roaming GPS starts
        self._trees[start] = parent
        return parent

    def shortest_path(self, start: Cell, goal: Cell) -> list[Cell]:
        parent = self._tree(start)
        if goal != start and goal not in parent:
            raise NoRouteError("no water route between the two points on this grid")
        path = [goal]
        while path[-1] in parent:
            path.append(parent[path[-1]])
        return path[::-1]

    def simplify(self, cells: list[Cell]) -> list[Cell]:
        """Drop intermediate cells while the straight segment stays in water."""
        out = [cells[0]]
        anchor = 0
        while anchor < len(cells) - 1:
            nxt = len(cells) - 1
            while nxt > anchor + 1 and not self.line_clear(cells[anchor], cells[nxt]):
                nxt -= 1
            out.append(cells[nxt])
            anchor = nxt
        return out


def plan_route(grid: RouteGrid, start: Point, goal: Point, snap_km: float = 10.0) -> dict[str, Any]:
    """Route between two (lat, lon) points. Raises :class:`NoRouteError`."""
    s_cell, s_snap = grid.snap(*start, snap_km)
    g_cell, g_snap = grid.snap(*goal, snap_km)
    if grid.line_clear(s_cell, g_cell):
        cells, method = [s_cell, g_cell], "direct"
    else:
        cells, method = grid.simplify(grid.shortest_path(s_cell, g_cell)), "around_land"
    points = [grid.point(c) for c in cells]
    if s_snap == 0.0:
        points[0] = (float(start[0]), float(start[1]))
    if g_snap == 0.0:
        points[-1] = (float(goal[0]), float(goal[1]))
    km = sum(float(haversine_km(*points[k], *points[k + 1])) for k in range(len(points) - 1))
    return {
        "method": method,
        "waypoints": [[round(p[0], 4), round(p[1], 4)] for p in points],
        "distance_nm": round(km / NM_KM, 1),
        "origin_snapped_km": round(s_snap, 1),
        "target_snapped_km": round(g_snap, 1),
    }


#: a landing site whose listed position is farther than this from navigable water cannot be a start point
PORT_WATER_KM = 10.0


def usable_ports(pack: Pack) -> list[dict[str, Any]]:
    """The pack's landing sites a boat can actually leave from.

    Some official positions are an office address inland (KKP lists CP. Argawana 11 km from the sea). Offering such a
    site as a start would put the fisher "on land" after choosing it, so sites beyond ``PORT_WATER_KM`` from navigable
    water (for the shallowest boat) are left out. Without a depth layer every site is kept.
    """
    key = ("usable_ports",)
    if key in pack.cache:
        return pack.cache[key]
    ports = list(pack.region.get("ports", []))
    try:
        grid = RouteGrid.from_pack(pack, draft_m=1.0)
    except Exception:  # no bathymetry: nothing to check against
        pack.cache[key] = ports
        return ports
    keep = []
    for p in ports:
        try:
            grid.snap(float(p["lat"]), float(p["lon"]), PORT_WATER_KM)
        except NoRouteError:
            continue
        keep.append(p)
    pack.cache[key] = keep
    return keep
