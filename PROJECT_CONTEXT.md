# Project Context Dossier — ADPS (Autonomous Dump Planning System)

This document captures a detailed, project-wide context map for the repository at `c:\Users\admin\desktop\cat\catepillar`.

---

## 1) What this project is

ADPS is a full-stack simulation system for autonomous dump truck dispatching and yard packing optimization.

- **Core problem solved:** assign dump spots and routes for multiple trucks in a constrained polygonal yard while minimizing path conflicts and maximizing packing density.
- **Frontend role:** interactive yard setup + 2D/3D live simulation + metrics dashboard.
- **Backend role:** geometric yard initialization, dump spot reservation/completion, and pathfinding (A*).

---

## 2) High-level architecture

### Frontend (React + TypeScript + Vite)

- Runs the simulation state machine in `zustand` store.
- Calls backend for:
  - yard initialization (`/api/init_yard`)
  - truck registration (`/api/trucks`)
  - dump assignment (`/api/assign_dump`)
  - dump completion (`/api/complete_dump`)
  - return routing (`/api/return_route`)
- Renders simulation in:
  - **2D Canvas** (`Canvas2D.tsx`) for operational clarity
  - **3D Terrain** (`Terrain3D.tsx`) for elevation/visual polish

### Backend (FastAPI + Shapely)

- Owns yard polygon, zone definitions, truck registry, reservation state.
- Uses a central `DumpManager` for dispatch logic.
- Uses grid-based A* (`AStarPathfinder`) with obstacle handling and path smoothing.

---

## 3) Runtime behavior and data flow

1. Frontend page mounts (`SimulationPage`) and calls `init()` in store.
2. Store posts custom/default yard polygon and entry point to `/api/init_yard`.
3. Backend subdivides yard into 3×3 intersections, returns zone metadata.
4. Frontend creates local truck entities and registers each truck via `/api/trucks`.
5. During simulation ticks:
   - Idle trucks request dump spots (`/api/assign_dump`).
   - Backend reserves candidate spots and computes routes around obstacles.
   - Trucks move, dump, then request return route (`/api/return_route`).
   - On completion, frontend calls `/api/complete_dump`.
6. Metrics update continuously: density trend, active trucks, peak spacing, dump counts.

---

## 4) API surface

- `POST /api/init_yard` — initialize polygon yard + entry point; returns zones.
- `POST /api/zones` — legacy zone creation endpoint.
- `POST /api/trucks` — register truck model details.
- `POST /api/assign_dump?zone_name=...` — reserve spot + return route.
- `POST /api/complete_dump?truck_id=...&zone_name=...` — mark dump complete.
- `POST /api/return_route?zone_name=...&entry_x=...&entry_y=...` — path to entry.
- `GET /api/status` — trucks/zones snapshot.

---

## 5) Technical highlights

- **Geometric validity:** Shapely polygon containment and safe-area buffering.
- **Packing strategy:** radial-layer scoring from far-to-near relative to entry point.
- **Pathfinding robustness:** obstacle-aware A* + nearest-free-node fallback + LOS smoothing.
- **Concurrency safety:** backend lock around reservation and mutable shared state.
- **Frontend control richness:** draw-yard mode, move-entry-point mode, speed scaling, 2D/3D toggle.

---

## 6) File-by-file context map (project-owned files)

> Notes:
> - This section covers **project-owned files** in this workspace.
> - Generated dependency trees like `frontend/node_modules/**` are intentionally excluded.

## Root files

- `README.md` — Primary project readme with challenge context, stack, and run instructions.
- `.gitignore` — Global ignore rules for Python, Node, env files, build outputs, and editor artifacts.

## Backend

- `backend/hello.md` — Informal notes describing backend ownership of routing/assignment behavior.
- `backend/requirements.txt` — Python dependencies (`fastapi`, `uvicorn`, `pydantic`, `shapely`, `numpy`, `networkx`).
- `backend/app/__init__.py` — Package initializer.
- `backend/app/main.py` — FastAPI entrypoint and all API route handlers.
- `backend/app/models.py` — Pydantic request/response models (`Point`, `Truck`, `RouteRequest`, etc.).
- `backend/app/pathfinder.py` — A* pathfinding engine with walkable bounds, obstacles, smoothing.
- `backend/app/dump_manager.py` — Core dispatch domain logic, zone initialization, reservations, completion handling.

## Frontend — root/config/tooling

- `frontend/.gitignore` — Frontend-local ignore rules (node_modules, build artifacts, logs).
- `frontend/README.md` — Lovable scaffold readme with generic setup/deploy notes.
- `frontend/package.json` — Scripts, runtime deps, dev deps for React/Vite app.
- `frontend/package-lock.json` — npm lockfile (exact dependency graph for npm installs).
- `frontend/bun.lock` — Bun lockfile (text lock format).
- `frontend/bun.lockb` — Bun binary lockfile.
- `frontend/components.json` — shadcn/ui generator config and path aliases.
- `frontend/eslint.config.js` — ESLint setup (TS + React hooks + refresh rules).
- `frontend/index.html` — HTML shell and metadata; mounts React at `#root`.
- `frontend/playwright.config.ts` — Playwright config via Lovable helper.
- `frontend/playwright-fixture.ts` — Re-exported Playwright test fixture.
- `frontend/postcss.config.js` — PostCSS plugins (Tailwind + Autoprefixer).
- `frontend/tailwind.config.ts` — Tailwind theme tokens, colors, animations, and content globs.
- `frontend/tsconfig.json` — TS project references and baseline compiler options.
- `frontend/tsconfig.app.json` — App TS settings (bundler mode, jsx, include src, vitest globals).
- `frontend/tsconfig.node.json` — TS settings for Vite/node-side config typing.
- `frontend/vite.config.ts` — Vite dev server config, plugin wiring, alias `@ -> src`.
- `frontend/vitest.config.ts` — Vitest config (jsdom, setup file, test include pattern).

## Frontend — static/public assets

- `frontend/public/robots.txt` — crawler directives (allow all agents listed).
- `frontend/public/placeholder.svg` — placeholder vector graphic asset.

## Frontend — app core

- `frontend/src/main.tsx` — React DOM bootstrap.
- `frontend/src/App.tsx` — App shell: query provider, tooltips, toasters, router.
- `frontend/src/App.css` — Legacy scaffold CSS (mostly unused by current layout).
- `frontend/src/index.css` — Main global styles, CSS variables, utility classes for dashboard/simulation look.
- `frontend/src/vite-env.d.ts` — Vite TypeScript ambient reference.

## Frontend — pages

- `frontend/src/pages/SimulationPage.tsx` — Main simulation screen and frame loop orchestrator.
- `frontend/src/pages/NotFound.tsx` — 404 page with route logging.
- `frontend/src/pages/Index.tsx` — Placeholder page from scaffold (currently not routed).

## Frontend — simulation domain

- `frontend/src/simulation/types.ts` — Core simulation types/interfaces (`Truck`, `Zone`, `SimMetrics`, etc.).
- `frontend/src/simulation/config.ts` — Default constants (grid, yard size, colors, entry point, polygon).
- `frontend/src/simulation/store.ts` — Main Zustand store, async backend calls, simulation step state machine.
- `frontend/src/simulation/sounds.ts` — Web Audio effects (`playDumpSound`, `playCollisionWarning`).

## Frontend — primary components

- `frontend/src/components/Canvas2D.tsx` — 2D renderer and pointer interaction layer for drawing/entry placement.
- `frontend/src/components/Terrain3D.tsx` — 3D terrain/truck rendering with `@react-three/fiber`.
- `frontend/src/components/ControlBar.tsx` — Top controls (start/pause/reset, draw modes, speed, heatmap, 2D/3D).
- `frontend/src/components/MetricsPanel.tsx` — KPI cards, density line chart, truck status list.
- `frontend/src/components/NavLink.tsx` — Compatibility wrapper around React Router `NavLink`.

## Frontend — hooks and utilities

- `frontend/src/hooks/use-mobile.tsx` — `useIsMobile` media-query hook.
- `frontend/src/hooks/use-toast.ts` — Toast reducer/store hook and toast dispatch API.
- `frontend/src/lib/utils.ts` — `cn()` utility (`clsx` + `tailwind-merge`).

## Frontend — tests

- `frontend/src/test/example.test.ts` — Basic sanity test.
- `frontend/src/test/setup.ts` — Test environment setup (e.g., `matchMedia` mock).

## Frontend — UI library wrappers (`src/components/ui/*`)

These are shadcn/Radix-based reusable primitives (composition wrappers, variants, and utility styling).

- `frontend/src/components/ui/accordion.tsx` — Accordion primitives and styling wrappers.
- `frontend/src/components/ui/alert-dialog.tsx` — Confirm/cancel modal dialog primitives.
- `frontend/src/components/ui/alert.tsx` — Inline alert variants.
- `frontend/src/components/ui/aspect-ratio.tsx` — Aspect ratio container primitive.
- `frontend/src/components/ui/avatar.tsx` — Avatar/image/fallback wrapper.
- `frontend/src/components/ui/badge.tsx` — Badge variants.
- `frontend/src/components/ui/breadcrumb.tsx` — Breadcrumb navigation components.
- `frontend/src/components/ui/button.tsx` — Button variants and sizing.
- `frontend/src/components/ui/calendar.tsx` — Calendar/date picker wrapper.
- `frontend/src/components/ui/card.tsx` — Card layout primitives.
- `frontend/src/components/ui/carousel.tsx` — Carousel wrapper components.
- `frontend/src/components/ui/chart.tsx` — Chart helper wrappers/styles.
- `frontend/src/components/ui/checkbox.tsx` — Checkbox primitive wrapper.
- `frontend/src/components/ui/collapsible.tsx` — Collapsible section primitives.
- `frontend/src/components/ui/command.tsx` — Command palette style primitives.
- `frontend/src/components/ui/context-menu.tsx` — Context menu primitives.
- `frontend/src/components/ui/dialog.tsx` — Generic dialog primitives.
- `frontend/src/components/ui/drawer.tsx` — Drawer/sheet-style panel wrapper.
- `frontend/src/components/ui/dropdown-menu.tsx` — Dropdown menu primitives.
- `frontend/src/components/ui/form.tsx` — Form utilities and field wrappers.
- `frontend/src/components/ui/hover-card.tsx` — Hover card primitives.
- `frontend/src/components/ui/input-otp.tsx` — OTP segmented input wrapper.
- `frontend/src/components/ui/input.tsx` — Text input wrapper.
- `frontend/src/components/ui/label.tsx` — Label wrapper.
- `frontend/src/components/ui/menubar.tsx` — Menubar primitives.
- `frontend/src/components/ui/navigation-menu.tsx` — Navigation menu primitives.
- `frontend/src/components/ui/pagination.tsx` — Pagination controls.
- `frontend/src/components/ui/popover.tsx` — Popover primitives.
- `frontend/src/components/ui/progress.tsx` — Progress bar wrapper.
- `frontend/src/components/ui/radio-group.tsx` — Radio group wrappers.
- `frontend/src/components/ui/resizable.tsx` — Resizable panel wrappers.
- `frontend/src/components/ui/scroll-area.tsx` — Scroll area primitive wrapper.
- `frontend/src/components/ui/select.tsx` — Select/dropdown wrappers.
- `frontend/src/components/ui/separator.tsx` — Separator primitive.
- `frontend/src/components/ui/sheet.tsx` — Side sheet wrappers.
- `frontend/src/components/ui/sidebar.tsx` — Sidebar composition primitives.
- `frontend/src/components/ui/skeleton.tsx` — Skeleton loading placeholder.
- `frontend/src/components/ui/slider.tsx` — Slider wrapper.
- `frontend/src/components/ui/sonner.tsx` — Sonner toaster wrapper.
- `frontend/src/components/ui/switch.tsx` — Switch/toggle wrapper.
- `frontend/src/components/ui/table.tsx` — Table primitives.
- `frontend/src/components/ui/tabs.tsx` — Tabs primitives.
- `frontend/src/components/ui/textarea.tsx` — Textarea wrapper.
- `frontend/src/components/ui/toast.tsx` — Toast primitives.
- `frontend/src/components/ui/toaster.tsx` — Toast renderer container.
- `frontend/src/components/ui/toggle-group.tsx` — Toggle group wrappers.
- `frontend/src/components/ui/toggle.tsx` — Toggle wrapper.
- `frontend/src/components/ui/tooltip.tsx` — Tooltip primitives.
- `frontend/src/components/ui/use-toast.ts` — UI-layer re-export of toast hooks.

---

## 7) Operational commands (documented behavior)

- Backend expected run target: `uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`
- Frontend expected run target: `vite` (via `npm run dev`), typically on port `8080`.

---

## 8) Risks / tech debt observed

- `frontend/src/pages/Index.tsx` is not currently used by routing.
- `frontend/src/App.css` appears mostly scaffold residue and can likely be minimized.
- `frontend/index.html` contains leftover generic OG metadata from scaffold (`Lovable App`).
- Repository currently includes multiple lock formats (`package-lock`, `bun.lock`, `bun.lockb`) which can cause team drift if package manager choice is not standardized.

---

## 9) Suggested next documentation additions (optional)

- Add sequence diagrams for dispatch lifecycle and truck state transitions.
- Add explicit API schemas/examples for each endpoint.
- Add a “single source of truth” package manager note (npm vs bun).
- Add troubleshooting section for common backend startup/CORS/pathfinding issues.

---

## 10) Scope boundary of this dossier

This dossier documents the project’s authored source/config files in detail and intentionally excludes dependency implementation files in `frontend/node_modules/**`.
