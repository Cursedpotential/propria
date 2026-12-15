import type { GeoPoint } from "@/lib/geo-client";

export interface DeviceEpisode {
  kind: string;
  points: GeoPoint[];
  pairs: { a: GeoPoint; b: GeoPoint; seconds: number; meters: number; mph: number | null }[];
}

export interface DeviceReviewResult {
  episodes: DeviceEpisode[];
  skipped: number;
  duplicates: number;
  checked: number;
}

export const defaults: { minutes: number; repeats: number; pause: number; speed: number };
export function distance(a: GeoPoint, b: GeoPoint): number;
export function deviceReview(points: readonly GeoPoint[], options?: Partial<typeof defaults>): DeviceReviewResult;
