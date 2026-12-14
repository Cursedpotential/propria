import type { GeoPoint } from "@/lib/geo-client";

export interface DeviceEpisode {
  kind: "Repeated close pairs" | "Close observations" | "Repeated returns" | "Jump and return" | "Near copy";
  points: GeoPoint[];
  pairs: { a: GeoPoint; b: GeoPoint; seconds: number; meters: number }[];
}

export interface DeviceReviewResult {
  episodes: DeviceEpisode[];
  flags: GeoPoint[];
  skipped: number;
  duplicates: number;
  limited: boolean;
}

export function deviceReview(points: readonly GeoPoint[]): DeviceReviewResult;
