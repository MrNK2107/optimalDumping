from typing import List, Optional, Tuple, Dict
from shapely.geometry import Point, Polygon
from .models import Point as PydanticPoint, Truck
from .pathfinder import AStarPathfinder
import math
from threading import Lock

class DumpZone:
    def __init__(self, name: str, polygon_coords: List[PydanticPoint], entry_point: PydanticPoint = None):
        self.name = name
        self.polygon = Polygon([(p.x, p.y) for p in polygon_coords])
        self.piles: List[Point] = []
        self.pile_radii: List[float] = []
        self.entry_point = Point(entry_point.x, entry_point.y) if entry_point else None
        self.dump_count = 0

class DumpManager:
    def __init__(self):
        self.zones: Dict[str, DumpZone] = {}
        self.trucks: Dict[str, Truck] = {}
        self.global_pathfinder = AStarPathfinder(grid_size=5.0)
        self.yard_polygon: Optional[Polygon] = None
        self.entry_point: Optional[Point] = None
        # Central reservation list - SINGLE source of truth for all placed/reserved spots
        # Each entry: {'x': float, 'y': float, 'radius': float, 'status': 'reserved'|'completed'}
        self.reserved_spots: List[dict] = []
        self._lock = Lock()

    def reset(self):
        with self._lock:
            self.zones.clear()
            self.trucks.clear()
            self.global_pathfinder = AStarPathfinder(grid_size=5.0)
            self.yard_polygon = None
            self.entry_point = None
            self.reserved_spots.clear()

    def init_yard(self, polygon_coords: List[PydanticPoint], entry_point: PydanticPoint) -> List[dict]:
        main_poly = Polygon([(p.x, p.y) for p in polygon_coords])
        if main_poly.is_empty:
            return []

        self.yard_polygon = main_poly
        ep = Point(entry_point.x, entry_point.y)
        self.entry_point = ep

        bounds = main_poly.bounds
        b_minx, b_miny, b_maxx, b_maxy = bounds
        # Extend bounds to include the entry point with buffer
        b_minx = min(b_minx, ep.x) - 60.0
        b_miny = min(b_miny, ep.y) - 60.0
        b_maxx = max(b_maxx, ep.x) + 60.0
        b_maxy = max(b_maxy, ep.y) + 60.0
        self.global_pathfinder.set_bounds(b_minx, b_miny, b_maxx, b_maxy)

        # Set yard polygon as the walkable boundary on the pathfinder
        self.global_pathfinder.set_walkable_polygon(main_poly, ep)

        # Create 3x3 sub-zones for color visualization
        minx, miny, maxx, maxy = bounds
        grid_rows, grid_cols = 3, 3
        cell_w = (maxx - minx) / grid_cols
        cell_h = (maxy - miny) / grid_rows

        raw_zones = []
        for r in range(grid_rows):
            for c in range(grid_cols):
                cx1 = minx + c * cell_w
                cy1 = miny + r * cell_h
                cx2 = cx1 + cell_w
                cy2 = cy1 + cell_h
                cell_poly = Polygon([(cx1, cy1), (cx2, cy1), (cx2, cy2), (cx1, cy2)])
                intersection = main_poly.intersection(cell_poly)
                if not intersection.is_empty and intersection.area > 50:
                    raw_zones.append(intersection)

        # Sort furthest zones first
        raw_zones.sort(key=lambda z: z.centroid.distance(ep), reverse=True)

        colors = [
            'hsla(48, 96%, 53%, 0.35)', 'hsla(160, 84%, 39%, 0.35)', 'hsla(199, 89%, 48%, 0.35)',
            'hsla(280, 67%, 55%, 0.35)', 'hsla(20, 90%, 50%, 0.35)', 'hsla(340, 80%, 50%, 0.35)'
        ]

        zones_out = []
        for i, poly in enumerate(raw_zones):
            name = f"zone_{i}"
            if poly.geom_type == 'Polygon':
                coords = list(poly.exterior.coords)
            elif poly.geom_type == 'MultiPolygon':
                largest = max(poly.geoms, key=lambda p: p.area)
                coords = list(largest.exterior.coords)
            else:
                continue
            p_coords = [PydanticPoint(x=c[0], y=c[1]) for c in coords]
            self.zones[name] = DumpZone(name, p_coords, entry_point)
            zones_out.append({
                "id": i,
                "name": name,
                "polygon": [{"x": c[0], "y": c[1]} for c in coords],
                "color": colors[i % len(colors)]
            })
        return zones_out

    def register_truck(self, truck: Truck):
        self.trucks[truck.id] = truck

    def _find_best_spot(self, dump_radius: float) -> Optional[Tuple[float, float]]:
        """
        Find the best available dump spot using radial-fill pattern.
        Starts from the far end and works towards the entry point.
        MUST be called under self._lock.
        """
        if not self.yard_polygon or not self.entry_point:
            return None

        # Shrink yard inward by dump_radius to keep piles fully inside
        safe_area = self.yard_polygon.buffer(-dump_radius)
        if safe_area.is_empty:
            return None

        bounds = safe_area.bounds
        minx, miny, maxx, maxy = bounds

        # Step size = diameter of a pile for tight packing
        step = dump_radius * 1.8

        ep = self.entry_point
        candidates = []

        x = minx
        while x <= maxx:
            y = miny
            while y <= maxy:
                pt = Point(x, y)
                if safe_area.contains(pt):
                    # Check against ALL already reserved/completed spots
                    conflict = False
                    for rs in self.reserved_spots:
                        dist = math.hypot(rs['x'] - x, rs['y'] - y)
                        # Two piles must be at least 1.8 radii apart (tight packing)
                        if dist < (dump_radius + rs['radius']) * 0.9:
                            conflict = True
                            break
                    if not conflict:
                        candidates.append((x, y))
                y += step
            x += step

        if not candidates:
            return None

        # Score: prioritize furthest from entry point using concentric layers
        def score(pt):
            dist = math.hypot(pt[0] - ep.x, pt[1] - ep.y)
            # Quantize distance into tight uniform rings so dumping sweeps side-to-side contiguously
            layer = round(dist / (dump_radius * 1.5))
            # Use angle as tiebreaker for smooth sweeping inside the same layer
            angle = math.atan2(pt[1] - ep.y, pt[0] - ep.x)
            return (layer, angle)


        best = max(candidates, key=score)
        return best

    def assign_truck_to_zone(self, truck_id: str, zone_name: str) -> Optional[Tuple[PydanticPoint, List[PydanticPoint]]]:
        with self._lock:
            if truck_id not in self.trucks:
                return None

            truck = self.trucks[truck_id]

            # If truck receives an error and polls again, clear the old ghost reservation
            if truck.assigned_spot is not None:
                self.reserved_spots = [rs for rs in self.reserved_spots if not (rs.get('truck_id') == truck_id and rs['status'] == 'reserved')]
                truck.assigned_spot = None
                truck.status = "IDLE"

            spot = self._find_best_spot(truck.dump_radius)
            if not spot:
                return None

            # IMMEDIATELY reserve this spot before releasing the lock
            self.reserved_spots.append({
                'x': spot[0],
                'y': spot[1],
                'radius': truck.dump_radius,
                'status': 'reserved',
                'truck_id': truck_id
            })

            spot_pydantic = PydanticPoint(x=spot[0], y=spot[1])
            truck.assigned_spot = spot_pydantic
            truck.status = "EN_ROUTE"

            # Pre-compute temporary obstacles under lock
            extra_obstacles = set()
            for rs in self.reserved_spots:
                if rs['status'] == 'reserved':
                    grid_cx, grid_cy = self.global_pathfinder._to_grid(rs['x'], rs['y'])
                    steps = max(1, int(math.ceil(rs['radius'] / self.global_pathfinder.grid_size)))
                    for dx in range(-steps, steps + 1):
                        for dy in range(-steps, steps + 1):
                            dist = math.hypot(dx * self.global_pathfinder.grid_size, dy * self.global_pathfinder.grid_size)
                            if dist <= rs['radius']:
                                extra_obstacles.add((grid_cx + dx, grid_cy + dy))

        # Compute path outside the lock to allow high threading concurrency across the 8 trucks
        route_points = []
        if truck.position:
            path = self.global_pathfinder.find_path(
                (truck.position.x, truck.position.y),
                (spot[0], spot[1]),
                extra_obstacles=extra_obstacles
            )
            route_points = [PydanticPoint(x=p[0], y=p[1]) for p in path]
        elif self.entry_point:
            # Fallback if position is uninitialized (e.g. freshly spawned truck)
            path = self.global_pathfinder.find_path(
                (self.entry_point.x, self.entry_point.y),
                (spot[0], spot[1]),
                extra_obstacles=extra_obstacles
            )
            route_points = [PydanticPoint(x=p[0], y=p[1]) for p in path]
        else:
            route_points = [spot_pydantic]

        return spot_pydantic, route_points

    def get_return_route(self, truck_id: str, zone_name: str, entry_point: PydanticPoint) -> Optional[List[PydanticPoint]]:
        with self._lock:
            if truck_id not in self.trucks:
                return None

            truck = self.trucks[truck_id]

            if not truck.position:
                return [entry_point]
            
            # Pre-compute temporary obstacles under lock
            extra_obstacles = set()
            for rs in self.reserved_spots:
                if rs['status'] == 'reserved':
                    grid_cx, grid_cy = self.global_pathfinder._to_grid(rs['x'], rs['y'])
                    steps = max(1, int(math.ceil(rs['radius'] / self.global_pathfinder.grid_size)))
                    for dx in range(-steps, steps + 1):
                        for dy in range(-steps, steps + 1):
                            dist = math.hypot(dx * self.global_pathfinder.grid_size, dy * self.global_pathfinder.grid_size)
                            if dist <= rs['radius']:
                                extra_obstacles.add((grid_cx + dx, grid_cy + dy))

        # Pathfinding outside lock
        path = self.global_pathfinder.find_path(
            (truck.position.x, truck.position.y),
            (entry_point.x, entry_point.y),
            extra_obstacles=extra_obstacles
        )

        if not path:
            return [entry_point]

        return [PydanticPoint(x=p[0], y=p[1]) for p in path]

    def mark_dump_complete(self, truck_id: str, zone_name: str):
        with self._lock:
            if truck_id not in self.trucks:
                return

            truck = self.trucks[truck_id]
            if truck.assigned_spot:
                sx, sy = truck.assigned_spot.x, truck.assigned_spot.y
                # Mark the spot as completed and add as permanent obstacle
                for rs in self.reserved_spots:
                    if math.isclose(rs['x'], sx, abs_tol=1.0) and math.isclose(rs['y'], sy, abs_tol=1.0):
                        if rs.get('status') != 'completed':
                            rs['status'] = 'completed'
                            # Add completed dump as obstacle to pathfinder
                            self.global_pathfinder.add_obstacle(sx, sy, truck.dump_radius)
                        break

                if zone_name in self.zones:
                    self.zones[zone_name].piles.append(Point(sx, sy))
                    self.zones[zone_name].pile_radii.append(truck.dump_radius)
                    self.zones[zone_name].dump_count += 1

            truck.status = "IDLE"
            truck.assigned_spot = None
