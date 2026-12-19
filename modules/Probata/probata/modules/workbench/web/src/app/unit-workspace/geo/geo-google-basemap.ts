import type { LngLatBounds, StyleSpecification } from "maplibre-gl";

export const GOOGLE_BASEMAPS = [
  ["google-roadmap", "Streets (Google)"],
  ["google-hybrid", "Satellite with labels (Google)"],
] as const;
export type GoogleBasemap = (typeof GOOGLE_BASEMAPS)[number][0];

const endpoint = (import.meta.env.VITE_GOOGLE_MAP_TILES_ENDPOINT as string | undefined)
  ?.trim()
  .replace(/\/+$/, "");
const language = (import.meta.env.VITE_GOOGLE_MAP_TILES_LANGUAGE as string | undefined)?.trim();
const region = (import.meta.env.VITE_GOOGLE_MAP_TILES_REGION as string | undefined)?.trim();
export const googleTilesKey = endpoint && language && region
  ? (import.meta.env.VITE_GOOGLE_MAP_TILES_BROWSER_KEY as string | undefined)?.trim()
  : undefined;

export function isGoogleBasemap(value: string): value is GoogleBasemap {
  return GOOGLE_BASEMAPS.some(([id]) => id === value);
}

const refreshEarlyMs = 60_000;

async function readJson(url: string, signal: AbortSignal, init?: RequestInit) {
  const response = await fetch(url, { ...init, signal });
  if (!response.ok) throw new Error(`Google Map Tiles returned HTTP ${response.status}.`);
  return response.json();
}

export async function openGoogleBasemap(basemap: GoogleBasemap, signal: AbortSignal) {
  if (!googleTilesKey || !endpoint || !language || !region) throw new Error("Google Map Tiles is not configured.");

  const key = encodeURIComponent(googleTilesKey);
  const satellite = basemap === "google-hybrid";
  const session: { session?: string; expiry?: string; tileWidth?: number; tileHeight?: number } =
    await readJson(`${endpoint}/v1/createSession?key=${key}`, signal, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mapType: satellite ? "satellite" : "roadmap",
        language,
        region,
        ...(satellite ? { layerTypes: ["layerRoadmap"] } : {}),
      }),
    });
  const expiresAt = Number(session.expiry) * 1000;
  if (
    !session.session ||
    !Number.isFinite(expiresAt) ||
    expiresAt <= Date.now() + refreshEarlyMs ||
    !session.tileWidth ||
    session.tileWidth !== session.tileHeight
  ) {
    throw new Error("Google Map Tiles did not return a usable session.");
  }
  const params = `session=${encodeURIComponent(session.session)}&key=${key}`;
  const style: StyleSpecification = {
    version: 8,
    sources: {
      google: {
        type: "raster",
        tiles: [`${endpoint}/v1/2dtiles/{z}/{x}/{y}?${params}`],
        tileSize: session.tileWidth,
        maxzoom: 22,
      },
    },
    layers: [{ id: "google", type: "raster", source: "google" }],
  };

  return {
    style,
    refreshAfterMs: expiresAt - Date.now() - refreshEarlyMs,
    async attribution(bounds: LngLatBounds, zoom: number, signal: AbortSignal): Promise<string> {
      const clamp = (value: number, limit: number) => Math.min(limit, Math.max(-limit, value));
      const longitude = (value: number) => ((((value + 180) % 360) + 360) % 360) - 180;
      const global = bounds.getEast() - bounds.getWest() >= 360;
      const viewport = new URLSearchParams({
        zoom: String(Math.floor(Math.min(22, Math.max(0, zoom)))),
        north: String(clamp(bounds.getNorth(), 85.051129)),
        south: String(clamp(bounds.getSouth(), 85.051129)),
        east: String(global ? 180 : longitude(bounds.getEast())),
        west: String(global ? -180 : longitude(bounds.getWest())),
      });
      const result: { copyright?: string } = await readJson(
        `${endpoint}/tile/v1/viewport?${params}&${viewport}`,
        signal,
      );
      if (typeof result.copyright !== "string" || !result.copyright.trim()) {
        throw new Error("Google Map Tiles did not return attribution for this view.");
      }
      return result.copyright;
    },
  };
}
