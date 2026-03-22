from typing import List, Optional, Tuple, Dict
from shapely.geometry import Point, Polygon
from .models import Point as PydanticPoint, Truck
from .pathfinder import AStarPathfinder
import math

class DumpZone:
    def __init__(self, name: str, polygon_coords: List[PydanticPoint], entry_point: PydanticPoint = None):
        self.name = name
        self.polygon = Polygon([(p.x, p.y) for p in polygon_coords])
        self.piles: List[Point] = []
        # Store radii of placed piles
        self.pile_radii: List[float] = []
        self.entry_point = Point(entry_point.x, entry_point.y) if entry_point else None

    def get_available_spots(self, dump_radius: float, clearance: float) -> Optional[Tuple[float, float]]:
        # This is a simplified dynamic spot packing strategy.
        # It tries to find a position deep inside the polygon that is safe (no overlaps).
        # We shrink the polygon by dump_radius + clearance to ensure the truck fits completely.
        safe_area = self.polygon.buffer(-(dump_radius + clearance))
        
        if safe_area.is_empty:
            return None # Polygon is full or too small
            
        # We need to pick a spot inside safe_area that doesn't overlap existing piles
        # We evaluate a grid of points over the bounding box of safe_area
        bounds = safe_area.bounds
        if not bounds: return None
        minx, miny, maxx, maxy = bounds
        
        step = max(1.0, float(dump_radius))
        candidates = []
        
        x = minx
        while x <= maxx:
            y = miny
            while y <= maxy:
                p = Point(x, y)
                if safe_area.contains(p):
                    # Check overlap with existing piles
                    overlap = False
                    for existing_pile, r in zip(self.piles, self.pile_radii):
                        if p.distance(existing_pile) < (dump_radius + r + clearance):
                            overlap = True
                            break
                    if not overlap:
                        candidates.append((x, y))
                y += step
            x += step
            
        if not candidates:
            return None
            
        ep = self.entry_point if self.entry_point else Point(minx, miny)
        centroid = safe_area.centroid
        
        # Calculate main vector away from the entry point
        vec_x = centroid.x - ep.x
        vec_y = centroid.y - ep.y
        length = math.hypot(vec_x, vec_y)
        if length == 0:
            vec_x, vec_y = 1, 0
            length = 1
        dir_x, dir_y = vec_x / length, vec_y / length
        ortho_x, ortho_y = -dir_y, dir_x
        
        def score(pt):
            # Distance along the main axis radiating AWAY from the entry point
            px = pt[0] - ep.x
            py = pt[1] - ep.y
            depth = px * dir_x + py * dir_y
            
            # Snap to a strict layer to force sweeping lines
            layer_thickness = float(dump_radius) * 1.5
            layer_idx = round(depth / layer_thickness)
            
            # Distance along orthogonal line forming the sweep
            sweep = px * ortho_x + py * ortho_y
            
            # We want the HIGHEST layer (furthest away), and then sequentially lower sweep value (left-to-right)
            return (layer_idx, -sweep)

        best_point = max(candidates, key=score)
        self.piles.append(Point(*best_point))
        self.pile_radii.append(dump_radius)
        return best_point

class DumpManager:
    def __init__(self):
        self.zones: Dict[str, DumpZone] = {}
        self.trucks: Dict[str, Truck] = {}
        self.global_pathfinder = AStarPathfinder(grid_size=3.0)
        self.yard_polygon = None
        self.entry_point = None
        self.piles_data: List[dict] = []

    def reset(self):
        self.zones.clear()
        self.trucks.clear()
        self.global_pathfinder = AStarPathfinder(grid_size=3.0)
        self.yard_polygon = None
        self.entry_point = None
        self.piles_data.clear()

    def init_yard(self, polygon_coords: List[PydanticPoint], entry_point: PydanticPoint) -> List[dict]:
        main_poly = Polygon([(p.x, p.y) for p in polygon_coords])
        bounds = main_poly.bounds
        if not bounds:
            return []
            
        self.yard_polygon = main_poly
        self.entry_point = Point(entry_point.x, entry_point.y)
        self.global_pathfinder.set_polygon_bounds([(p.x, p.y) for p in polygon_coords])
            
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
                
                cell_poly = Polygon([
                    (cx1, cy1), (cx2, cy1), (cx2, cy2), (cx1, cy2)
                ])
                
                intersection = main_poly.intersection(cell_poly)
                if not intersection.is_empty and intersection.area > 50:
                    raw_zones.append(intersection)
                    
        # Sort raw_zones by distance to entry_point (furthest first)
        ep = self.entry_point
        raw_zones.sort(key=lambda z: z.centroid.distance(ep), reverse=True)
        
        zones_out = []
        colors = [
            'hsla(48, 96%, 53%, 0.35)', 'hsla(160, 84%, 39%, 0.35)', 'hsla(199, 89%, 48%, 0.35)', 
            'hsla(280, 67%, 55%, 0.35)', 'hsla(20, 90%, 50%, 0.35)', 'hsla(340, 80%, 50%, 0.35)'
        ]
        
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
            self.zones[name] = DumpZone(name, p_coords, entry_point) # Keep for frontend compatibility
            
            zones_out.append({
                "id": i,
                "name": name,
                "polygon": [{"x": c[0], "y": c[1]} for c in coords],
                "color": colors[i % len(colors)]
            })
            
        return zones_out
        
    def register_truck(self, truck: Truck):
        self.trucks[truck.id] = truck
        
    def _get_global_spot(self, dump_radius: float, clearance: float) -> Optional[Tuple[float, float]]:
        if not self.yard_polygon or not self.entry_point:
            return None
            
        safe_area = self.yard_polygon.buffer(-dump_radius * 0.8) # Allow deep edge packing
        if safe_area.is_empty:
            return None
            
        bounds = safe_area.bounds
        if not bounds: return None
        minx, miny, maxx, maxy = bounds
        
        candidates = []
        step = max(3.0, float(dump_radius) * 0.75)
        
        furthest_pt = max(self.yard_polygon.exterior.coords, key=lambda c: math.hypot(c[0]-self.entry_point.x, c[1]-self.entry_point.y))
        vec_x = furthest_pt[0] - self.entry_point.x
        vec_y = furthest_pt[1] - self.entry_point.y
        length = math.hypot(vec_x, vec_y)
        if length == 0:
            vec_x, vec_y = 1, 0
            length = 1
        dir_x, dir_y = vec_x / length, vec_y / length
        ortho_x, ortho_y = -dir_y, dir_x
        
        # Dense continuous sampling to achieve staffing operation density
        # Supports mixed fleet by actively checking dynamic dump_radius
        reachable_grids = self.global_pathfinder.get_reachable_nodes((self.entry_point.x, self.entry_point.y))

        x = minx
        while x <= maxx:
            y = miny
            while y <= maxy:
                p = Point(x, y)
                if safe_area.contains(p):
                    gx, gy = self.global_pathfinder._to_grid(x, y)
                    if (gx, gy) not in reachable_grids:
                        y += step
                        continue

                    overlap = False
                    for pd in self.piles_data:
                        # Tighter overlaps (0.70) massively decreases gaps and increases raw block density globally 
                        if math.hypot(pd['x'] - x, pd['y'] - y) < (dump_radius + pd['radius']) * 0.70:
                            # Immediately block overlap since 1 truck = 1 pile now
                            overlap = True
                            break
                    if not overlap:
                        candidates.append((x, y))
                y += step
            x += step
            
        if not candidates:
            return None
        
        def score(pt):
            # Radial Fill Pattern: Absolute distance from entry point
            dist_from_entry = math.hypot(pt[0] - self.entry_point.x, pt[1] - self.entry_point.y)
            # Find contiguous points to prevent micro-gaps
            dist_to_nearest = min((math.hypot(pt[0] - pd['x'], pt[1] - pd['y']) for pd in self.piles_data), default=0)
            
            # Dominant weight on radial depth fills farthest edges entirely before creeping towards entry
            return dist_from_entry * 100.0 - dist_to_nearest

        best_point = max(candidates, key=score)
        
        # Register intention to prevent overlapping dispatches
        self.piles_data.append({'x': best_point[0], 'y': best_point[1], 'radius': dump_radius, 'status': 'reserved'})
        return best_point

    def assign_truck_to_zone(self, truck_id: str, zone_name: str) -> Optional[Tuple[PydanticPoint, List[PydanticPoint]]]:
        if truck_id not in self.trucks:
            return None
            
        truck = self.trucks[truck_id]
        pf = self.global_pathfinder
        
        # Ignore zone_name, pick spot completely globally across the yard polygon
        spot = self._get_global_spot(truck.dump_radius, clearance=truck.turn_radius)
        if not spot:
            return None
            
        spot_pydantic = PydanticPoint(x=spot[0], y=spot[1])
        truck.assigned_spot = spot_pydantic
        truck.status = "EN_ROUTE"
        
        route_points = []
        if truck.position:
            path = pf.find_path(
                (truck.position.x, truck.position.y),
                (spot[0], spot[1])
            )
            route_points = [PydanticPoint(x=p[0], y=p[1]) for p in path]
            
        return spot_pydantic, route_points
        
    def get_return_route(self, truck_id: str, zone_name: str, entry_point: PydanticPoint) -> Optional[List[PydanticPoint]]:
        if truck_id not in self.trucks:
            return None
            
        truck = self.trucks[truck_id]
        pf = self.global_pathfinder
        
        route_points = []
        if truck.position:
            path = pf.find_path(
                (truck.position.x, truck.position.y),
                (entry_point.x, entry_point.y)
            )
            route_points = [PydanticPoint(x=p[0], y=p[1]) for p in path]
            
        return route_points
        
    def mark_dump_complete(self, truck_id: str, zone_name: str):
        if truck_id in self.trucks:
            truck = self.trucks[truck_id]
            if truck.assigned_spot:
                spot = (truck.assigned_spot.x, truck.assigned_spot.y)
                # Adding obstacle for the newly dumped pile so subsequent paths route around it.
                # Only block if it hasn't been blocked yet
                for pd in self.piles_data:
                    if pd['x'] == spot[0] and pd['y'] == spot[1]:
                        if pd.get('status') != 'completed':
                            pd['status'] = 'completed'
                            self.global_pathfinder.add_obstacle(spot[0], spot[1], truck.dump_radius)
                        break
            truck.status = "IDLE"
            truck.assigned_spot = None
