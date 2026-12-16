import type { StyleSpecification } from "maplibre-gl";
export type FeatureGroup = { name: string; ids: string[] };

// Group only layers offered by the loaded style. Baked-in labels on a raster tile cannot be separated.
export function basemapGroups(layers: StyleSpecification["layers"]): FeatureGroup[] {
  const groups = new Map<string, string[]>();
  for (const layer of layers) {
    if (layer.id.startsWith("geo-") || layer.layout?.visibility === "none") continue;
    const source = "source-layer" in layer ? (layer["source-layer"] ?? "") : "";
    const key = (source + " " + layer.id).toLowerCase();
    const label = layer.type === "symbol";
    let name = "";
    if (layer.type === "raster") {
      if (layer.id === "roads") name = "Road overlay";
      if (layer.id === "names") name = "Place labels";
    } else if (label && /house.?num|housenr|address/.test(key)) name = "House numbers";
    else if (label && /poi|amenity|shop|attraction/.test(key)) name = "Points of interest";
    else if (label && /street|road|highway|transportation|motorway/.test(key)) name = "Road names";
    else if (label && /place|settlement|country|town|city|village|neighbo/.test(key)) name = "Place names";
    else if (!label && /building/.test(key)) name = "Buildings";
    else if (!label && /boundary|admin/.test(key)) name = "Boundaries";
    else if (!label && /railway|railroad|transit-rail/.test(key)) name = "Railways";
    else if (!label && /road|street|motorway|highway/.test(key)) name = "Roads";
    if (name) {
      if (!groups.has(name)) groups.set(name, []);
      groups.get(name)?.push(layer.id);
    }
  }
  return Array.from(groups, ([name, ids]) => ({ name, ids })).sort((a, b) => a.name.localeCompare(b.name));
}
