# Project Context Dossier - ADPS (Autonomous Dump Planning System)

This document captures a code-accurate, project-wide context map for the repository at `c:\Users\nanda\desktop\optimaldumping`.

---

## 1) What This Project Is

ADPS is a full-stack dump-yard simulation and dispatch system focused on autonomous truck payload placement inside user-defined yard boundaries.

- Core optimization intent: assign dump spots and routes to maximize packing density while avoiding path conflicts.
- Frontend role: simulation runtime, custom yard authoring, 2D/3D visualization, and operational metrics.
- Backend role: geometric yard decomposition, truck/spot coordination, reservation lifecycle, and obstacle-aware A* routing.

---

## 2) Current Runtime Modes (Important)

The frontend store has two execution modes:

- `DEMO_LOOP_MODE = true` (currently active in `frontend/src/simulation/store.ts`):
  - Uses frontend-local assignment logic for targets.
  - Does not call backend during main simulation loop.
  - Still uses the same truck state machine and metrics flow.
- `DEMO_LOOP_MODE = false`:
  - Enables backend API orchestration (`/api/init_yard`, `/api/trucks`, `/api/assign_dump`, `/api/complete_dump`, `/api/return_route`).
  - Uses backend A* route arrays for movement.

This means codebase capabilities are full-stack, but the current default runtime behavior is frontend-driven demo mode.

---

## 3) High-Level Architecture

### Frontend (React + TypeScript + Vite)

- Entry path: `main.tsx` -> `App.tsx` -> `SimulationPage.tsx`.
- Router:
  - `/` -> simulation screen.
  - `*` -> `NotFound` page.
- Core simulation state in Zustand (`frontend/src/simulation/store.ts`).
- Rendering:
  - 2D operations view: `Canvas2D.tsx`.
  - 3D scene view: `Terrain3D.tsx` (`@react-three/fiber` + `drei`).
- Metrics and controls:
  - `ControlBar.tsx` for command controls.
  - `MetricsPanel.tsx` for KPIs, fleet configuration, density chart.

### Backend (FastAPI + Shapely)

- API entrypoint in `backend/app/main.py`.
- Domain logic in `DumpManager` (`backend/app/dump_manager.py`).
- Path planning in `AStarPathfinder` (`backend/app/pathfinder.py`).
- Schemas in Pydantic models (`backend/app/models.py`).

---

## 4) End-to-End Flow

### Frontend Lifecycle

1. `SimulationPage` mounts and calls `init()`.
2. `init()` constructs grid/zones/trucks and resets metrics.
3. Control loop uses `requestAnimationFrame`; effective step cadence based on `speed`.
4. On each step, trucks transition through state machine:
   - `idle` -> `requesting_dump` or `moving_to_dump`
   - `moving_to_dump` -> `dumping`
   - `dumping` -> `requesting_return` or `returning`
   - `returning` -> `idle`
   - fallback `waiting` state for failed assignment retries
5. Metrics recomputed each tick (density history, active trucks, dump counts).

### Backend-enabled Flow (`DEMO_LOOP_MODE = false`)

1. `POST /api/init_yard` with polygon + entry point.
2. Backend returns generated zones with polygons/colors.
3. Frontend registers each truck with `POST /api/trucks`.
4. Truck requests assignment via `POST /api/assign_dump?zone_name=...`.
5. Backend reserves spot and returns route.
6. Truck reports completion via `POST /api/complete_dump`.
7. Truck requests route home via `POST /api/return_route`.

### Demo Mode Flow (`DEMO_LOOP_MODE = true`)

- Frontend computes deterministic far-end-first targets via `getDemoDumpTarget()`.
- Spacing and yield checks are local (`isSpotAvailableForDemo`, `shouldYieldInDemo`).
- No backend dependency during ticks.

---

## 5) Backend Deep Context

### 5.1 API Surface (`backend/app/main.py`)

- `POST /api/init_yard`
  - Resets manager state.
  - Initializes yard polygon and zone partition.
  - Returns `zones` and message.
- `POST /api/zones` (legacy/manual zone endpoint)
  - Adds a zone by name and polygon.
- `POST /api/trucks`
  - Registers truck config and initial state.
- `POST /api/assign_dump?zone_name=...`
  - Validates truck.
  - Syncs latest truck position.
  - Returns `SpotAssignment` containing assigned spot + route.
- `POST /api/complete_dump?truck_id=...&zone_name=...`
  - Marks reservation completed and updates zone pile counters.
- `POST /api/return_route?zone_name=...&entry_x=...&entry_y=...`
  - Returns route list to entry point (or direct fallback).
- `GET /api/status`
  - Full trucks snapshot + per-zone pile inventory summary.

### 5.2 Domain State (`DumpManager`)

Global mutable state:

- `zones: Dict[str, DumpZone]`
- `trucks: Dict[str, Truck]`
- `yard_polygon`, `entry_point`
- `reserved_spots`: canonical reservation/completion list
- `global_pathfinder: AStarPathfinder`
- `_lock`: threading lock guarding shared mutable state

Reservation records have shape:

- `{ x, y, radius, status: 'reserved' | 'completed', truck_id }`

### 5.3 Yard Initialization and Zone Generation

- Yard polygon set from user points.
- Pathfinder bounds expanded around polygon + entry with +/-60 unit buffer.
- Walkable area generated from polygon interior plus entry corridor.
- Zone generation strategy:
  - Split bbox into 3x3 cells.
  - Intersect each cell with yard polygon.
  - Keep intersections with area > 50.
  - Sort zones by centroid distance from entry (furthest first).
  - Emit named zones (`zone_0`, `zone_1`, ...), polygon points, and color tokens.

### 5.4 Spot Selection Strategy

`_find_best_spot(dump_radius)`:

- Shrinks yard polygon by `dump_radius` to keep pile centers safely inside.
- Samples candidate points on a spacing step of `dump_radius * 1.8`.
- Rejects candidate if too close to any reserved/completed spot.
- Scores candidates by radial layers from entry point:
  - Primary: quantized distance layer.
  - Tiebreak: angle for smooth lateral sweep.
- Returns max-scored candidate (furthest-first layering behavior).

### 5.5 Assignment, Return Routing, and Completion

- `assign_truck_to_zone()`:
  - Cleans stale reservation for same truck if needed.
  - Reserves selected spot immediately under lock.
  - Builds temporary obstacle cells from currently reserved spots.
  - Releases lock before pathfinding for better concurrency.
  - Plans route from truck position (or entry fallback) to spot.
- `get_return_route()`:
  - Builds temporary reserved-spot obstacles.
  - Plans path back to provided entry point.
- `mark_dump_complete()`:
  - Finds matching reserved spot (tolerance-based coordinate match).
  - Marks as `completed`.
  - Adds permanent obstacle to pathfinder.
  - Updates per-zone pile and count.
  - Sets truck state back to `IDLE`.

### 5.6 Pathfinding (`AStarPathfinder`)

- Grid quantization via configurable `grid_size` (default `5.0`).
- Supports:
  - bounded search region
  - persistent obstacles (completed piles)
  - extra temporary obstacles (reserved spots)
  - explicit walkable mask from polygon
- Neighbor policy:
  - 4 cardinal + 4 diagonal moves
  - diagonal corner-cut prevention
- Robustness helpers:
  - nearest-free-node snap for blocked start/goal
  - iteration cap (`max_iterations = 50000`)
  - line-of-sight smoothing over reconstructed path
- Fallback behavior:
  - if no path found, returns direct snapped-goal point list.

---

## 6) Frontend Deep Context

### 6.1 Simulation State (`frontend/src/simulation/store.ts`)

Key state groups:

- Runtime control: `running`, `speed`, `viewMode`, `tick`, `showHeatmap`.
- Yard editing: `isDrawing`, `polygonVertices`, `settingEntryPoint`, `entryPoint`, `yardPolygon`.
- Simulation data: `grid`, `zones`, `trucks`, `piles`, `fleetConfig`, `currentZoneIndex`.
- Metrics: totals, density trend, active status, peak-distance proxy.

Truck states:

- `idle`, `requesting_dump`, `moving_to_dump`, `dumping`, `requesting_return`, `returning`, `waiting`.

### 6.2 Initialization Behavior

- Creates default grid from `DEFAULT_CONFIG` (20x30).
- Uses custom yard polygon if drawn; otherwise rectangle fallback.
- In demo mode:
  - zones assigned locally with `assignZones()`.
  - trucks created locally via `createTrucks()`.
- In backend mode:
  - posts yard to `/api/init_yard`.
  - maps backend zones to local structures.
  - assigns cells to nearest zone center.
  - registers each truck in backend.

### 6.3 Movement and Collision Logic

- Movement functions:
  - `moveTowardDirect()` for demo direct travel.
  - `moveToward()` for steering-aware movement with angular throttling.
- Collision policy:
  - backend mode uses `avoidCollisions()` (front-cone + priority yielding).
  - demo mode uses deterministic yield based on ID and spacing.
- Request throttling:
  - `isRequestingLock` Set prevents duplicate concurrent API requests per truck.

### 6.4 Dump Placement and Metrics

- When dump completes:
  - pile added at target point with radius scaled by truck type.
  - dump sound effect played (`playDumpSound()`).
  - truck transitions to return flow.
- Density metric:
  - percentage of grid cells overlapped by any pile radius.
  - history capped to last 60 points.
- `maxPeakDistance` currently represents average nearest-neighbor pile distance approximation.

### 6.5 Yard Authoring UX

- `Draw Yard` mode captures polygon vertices on canvas pointer clicks.
- `Finish Polygon` requires >= 3 vertices.
- Entry point mode captures click and triggers `submitCustomYard()` -> `init()`.

### 6.6 Rendering Pipeline

#### `Canvas2D.tsx`

- Draws:
  - yard polygon outline/fill
  - live piles with layered circles
  - optional path polylines for route-following trucks
  - target cell highlights
  - truck glyphs, labels, and state badges
  - entry point marker and drawing-mode overlays
- Uses `roundRect` truck rendering and per-state color accents.

#### `Terrain3D.tsx`

- Uses `@react-three/fiber` scene with ambient/directional/hemisphere lights.
- Terrain mesh from `PlaneGeometry` with per-vertex colors derived from cell heights.
- Renders trucks as grouped primitives and piles as rounded boxes.
- Camera control via `OrbitControls`.

### 6.7 Metrics and Controls

`ControlBar.tsx`:

- Start/Pause/Reset
- Draw yard / finish polygon / move entry point
- speed slider (`0.5x` to `5x`)
- heatmap toggle
- 2D/3D view toggle

`MetricsPanel.tsx`:

- KPIs: total dumps, peak distance, density, active trucks.
- Fleet editor for small/large counts (re-initializes simulation).
- Density trend chart (`react-chartjs-2`).
- Grouped truck status cards by large vs small truck type.

---

## 7) Data Models and Contracts

### Backend Pydantic (`backend/app/models.py`)

- `Point { x, y }`
- `Truck { id, type, payload_capacity, turn_radius, width, length, dump_radius, position?, status, assigned_spot? }`
- `InitYardRequest { polygon: Point[], entry_point: Point }`
- `RouteRequest { truck_id, current_position }`
- `SpotAssignment { truck_id, assigned_spot, route: Point[], status }`
- `DumpZoneCreate`, `ZoneDefinition`

### Frontend Simulation Types (`frontend/src/simulation/types.ts`)

- `GridCell`, `Zone`, `Truck`, `Pile`, `FleetConfig`, `SimMetrics`, `SimConfig`
- Truck includes path-following fields (`path`, `pathIndex`, `targetCell`) and finite state marker.

---

## 8) Tooling, Dependencies, and Configuration

### Backend

- Runtime dependencies (`backend/requirements.txt`):
  - `fastapi`, `uvicorn`, `pydantic`, `shapely`, `numpy`, `networkx`

### Frontend

- Build/runtime framework: Vite + React 18 + TypeScript.
- State: Zustand.
- Visualization: Canvas2D + Three.js/Fiber.
- UI primitives: shadcn/Radix wrappers in `src/components/ui/*`.
- Styling: Tailwind with CSS custom properties in `src/index.css`.
- Data/UX helpers: TanStack Query, Lucide, Sonner toasts.
- Charts: Chart.js + react-chartjs-2.
- Tests: Vitest + Testing Library.

Vite server config (`frontend/vite.config.ts`):

- Host `::`
- Port `8080`
- Alias `@ -> ./src`

---

## 9) File-by-File Context Map (Project-Owned)

### Root

- `README.md`: high-level product narrative and local run guide.
- `PROJECT_CONTEXT.md`: this dossier.

### Backend

- `backend/app/main.py`: FastAPI app, CORS, route handlers.
- `backend/app/dump_manager.py`: dispatch planner, reservation lifecycle, zone/pile ownership.
- `backend/app/pathfinder.py`: A* engine, walkable mask, smoothing.
- `backend/app/models.py`: API schemas and typed payloads.
- `backend/app/__init__.py`: package initializer.
- `backend/requirements.txt`: backend dependency list.
- `backend/hello.md`: short intent note about backend authority.

### Frontend App and Simulation

- `frontend/src/App.tsx`: providers + router.
- `frontend/src/main.tsx`: app bootstrap.
- `frontend/src/pages/SimulationPage.tsx`: frame loop and primary layout.
- `frontend/src/pages/NotFound.tsx`: 404 fallback.
- `frontend/src/pages/Index.tsx`: scaffold placeholder (unrouted).
- `frontend/src/simulation/store.ts`: full simulation runtime and API bridge.
- `frontend/src/simulation/config.ts`: constants/presets/colors.
- `frontend/src/simulation/types.ts`: simulation type system.
- `frontend/src/simulation/sounds.ts`: WebAudio dump/collision cues.

### Frontend Visualization and Controls

- `frontend/src/components/Canvas2D.tsx`: 2D operational renderer + interaction.
- `frontend/src/components/Terrain3D.tsx`: 3D renderer.
- `frontend/src/components/ControlBar.tsx`: top-level operational controls.
- `frontend/src/components/MetricsPanel.tsx`: dashboard, charting, fleet controls.
- `frontend/src/components/NavLink.tsx`: router link wrapper.

### Frontend Styling and UI Library

- `frontend/src/index.css`: tokens, utility classes, panel/canvas styling.
- `frontend/src/App.css`: scaffold residue (largely non-critical).
- `frontend/src/components/ui/*`: reusable shadcn/Radix wrappers.
- `frontend/src/hooks/*`: utility hooks (toast/mobile).
- `frontend/src/lib/utils.ts`: `cn()` helper.

### Frontend Tooling and Tests

- `frontend/package.json`: scripts and dependency graph.
- `frontend/vite.config.ts`: dev server and alias config.
- `frontend/tailwind.config.ts`: theme extension and animation tokens.
- `frontend/vitest.config.ts`: unit test config.
- `frontend/playwright.config.ts`, `frontend/playwright-fixture.ts`: E2E setup scaffold.
- `frontend/src/test/example.test.ts`: basic smoke test.
- `frontend/src/test/setup.ts`: test environment setup.

### Lockfiles and Package Manager State

- `frontend/package-lock.json` (npm)
- `frontend/bun.lock` and `frontend/bun.lockb` (Bun)

Multiple lockfile ecosystems are present simultaneously.

---

## 10) Operational Commands

Backend:

```bash
cd backend
python -m venv venv
# Windows activation: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Default frontend dev URL: `http://localhost:8080`.

---

## 11) Risks, Gaps, and Tech Debt (Code-Observed)

1. Runtime mismatch with docs:
   - `DEMO_LOOP_MODE` is currently `true`, so backend orchestration is bypassed during normal stepping.
2. Heatmap toggle currently has no active rendering effect in `Canvas2D`.
3. Grid `height`/`filled` are not materially updated for terrain accumulation; 3D terrain remains mostly flat while piles are separate meshes.
4. `avgSpacing` metric is currently fixed at `1.0` and not computed from pile geometry.
5. `zone_name` parameter is accepted in backend assignment methods, but spot selection is effectively global (not constrained per-zone polygon during `_find_best_spot`).
6. CORS policy is permissive (`allow_origins=["*"]`). Suitable for local dev; risky for production as-is.
7. Tests are minimal (single passing sample test).
8. Mixed lockfiles (`npm` + `bun`) can cause dependency drift across teams.
9. Frontend scaffold artifacts still present (`frontend/src/pages/Index.tsx`, `frontend/src/App.css`, generic Lovable frontend README).

---

## 12) Suggested Next Documentation Additions

1. Explicitly document demo mode vs backend mode and how to toggle.
2. Add endpoint request/response examples (JSON) for each API route.
3. Add a truck state-transition diagram from store logic.
4. Document package manager policy (npm vs bun) as single source of truth.
5. Add troubleshooting notes for pathfinding fallback behavior and stalled truck states.

---

## 13) Scope Boundary

This dossier documents authored project code/config in this workspace and intentionally excludes dependency internals (for example `frontend/node_modules/**`).
