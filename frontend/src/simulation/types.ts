export interface Point {
  x: number;
  y: number;
}

export interface GridCell {
  row: number;
  col: number;
  x: number;
  y: number;
  height: number;
  filled: boolean;
  zoneId: number;
}

export interface Pile {
  x: number;
  y: number;
  radius: number;
}

export interface FleetConfig {
  small: number;
  large: number;
}

export interface Zone {
  id: number;
  center: Point;
  color: string;
  cells: GridCell[];
  dumpCount: number;
}
export type TruckState = 'idle' | 'requesting_dump' | 'moving_to_dump' | 'dumping' | 'requesting_return' | 'returning' | 'waiting';
export interface Truck {
  id: number;
  label: string;
  type: 'small' | 'large';
  x: number;
  y: number;
  angle: number;
  vx: number;
  vy: number;
  targetX: number;
  targetY: number;
  speed: number;
  state: TruckState;
  assignedZone: number;
  dumpCount: number;
  targetCell: { row: number; col: number } | null;
  path: Point[] | null;
  pathIndex: number;
  waitTimer: number;
  dumpTimer: number;
  color: string;
  zoneName: string;
}

export interface SimMetrics {
  totalDumps: number;
  missedDumps: number;
  avgSpacing: number;
  packingDensity: number;
  densityHistory: number[];
  zoneDumps: number[];
  timeSteps: number;
  maxPeakDistance?: number;
  peakPoints?: [Point, Point] | null;
}

export interface SimConfig {
  gridRows: number;
  gridCols: number;
  cellSize: number;
  numTrucks: number;
  numZones: number;
  truckSpeed: number;
  dumpDuration: number;
  yardWidth: number;
  yardHeight: number;
  yardPadding: number;
}
