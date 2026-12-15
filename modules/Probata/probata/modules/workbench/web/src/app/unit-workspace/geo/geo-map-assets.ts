/** Start the three map assets together while the export metadata is loading. */
export function mapAssets() {
  return Promise.all([
    import("maplibre-gl"),
    import("maplibre-theme/icons.default.css"),
    import("maplibre-theme/modern.css"),
  ]);
}
