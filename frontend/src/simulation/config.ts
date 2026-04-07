import { SimConfig } from './types';

export const DEFAULT_FLEET = {
  small: 4,
  large: 4,
};

export const TRUCK_SIZE_PRESETS = {
  small: {
    payloadCapacity: 50,
    turnRadius: 3,
    width: 3,
    length: 6,
    dumpRadiusFactor: 0.3,
    renderScale: [0.85, 0.7, 0.9] as [number, number, number],
  },
  large: {
    payloadCapacity: 100,
    turnRadius: 6,
    width: 5,
    length: 9,
    dumpRadiusFactor: 0.6,
    renderScale: [1.2, 1.0, 1.25] as [number, number, number],
  },
} as const;

export const DEFAULT_CONFIG: SimConfig = {
  gridRows: 20,
  gridCols: 30,
  cellSize: 24,
  numTrucks: 8,
  numZones: 4,
  truckSpeed: 2.5,
  dumpDuration: 180, // 3 seconds at 60fps
  yardWidth: 720,
  yardHeight: 480,
  yardPadding: 40,
};

export const ZONE_COLORS = [
  'hsla(48, 96%, 53%, 0.35)',
  'hsla(160, 84%, 39%, 0.35)',
  'hsla(199, 89%, 48%, 0.35)',
  'hsla(280, 67%, 55%, 0.35)',
  'hsla(20, 90%, 50%, 0.35)',
  'hsla(340, 80%, 50%, 0.35)',
];

export const ZONE_BORDER_COLORS = [
  'hsla(48, 96%, 53%, 0.9)',
  'hsla(160, 84%, 39%, 0.9)',
  'hsla(199, 89%, 48%, 0.9)',
  'hsla(280, 67%, 55%, 0.9)',
  'hsla(20, 90%, 50%, 0.9)',
  'hsla(340, 80%, 50%, 0.9)',
];

export const TRUCK_COLORS = [
  '#FACC15', '#F59E0B', '#EAB308', '#D97706',
  '#FCD34D', '#FDE68A', '#F59E0B', '#CA8A04',
];

export const ENTRY_POINT = { x: 20, y: 240 };

// Polygon boundary for the dump yard (relative to canvas)
export const YARD_POLYGON: { x: number; y: number }[] = [
  { x: 60, y: 30 },
  { x: 700, y: 30 },
  { x: 710, y: 60 },
  { x: 710, y: 420 },
  { x: 700, y: 450 },
  { x: 60, y: 450 },
  { x: 50, y: 420 },
  { x: 50, y: 60 },
];
