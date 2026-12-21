from collections import Counter
from typing import Any, Literal
import json, hashlib, math
from pydantic import Field, TypeAdapter
from google_timeline import FAMILIES, decode_source, hash_key, timeline_rows
from registry import Model, Text, Point, Nonnegative, operation
from quality import instant


class Document(Model):
    content: str


class Inspection(Model):
    format: Literal["GeoJSON", "JSON records", "JSON"]
    rows: int
    fields: list[str]
    utf8_sha256: str


@operation(dict(content='[{"time":"2024-01-01T00:00:00Z","longitude":0}]'))
def inspect_json(x: Document) -> Inspection:
    """Inspect supplied JSON text without filesystem access. Fingerprint is for the UTF-8 text received."""
    value = json.loads(x.content)
    geo = (
        isinstance(value, dict)
        and value.get("type") == "FeatureCollection"
        and isinstance(value.get("features"), list)
    )
    items = value["features"] if geo else value if isinstance(value, list) else [value]
    return Inspection(
        format="GeoJSON"
        if geo
        else "JSON records"
        if isinstance(value, list)
        else "JSON",
        rows=len(items),
        fields=sorted({k for i in items if isinstance(i, dict) for k in i}),
        utf8_sha256=hashlib.sha256(x.content.encode()).hexdigest(),
    )


TimelineFamily = Literal["segments", "children", "points", "signals", "profiles", "other"]


class TimelineInput(Document):
    content: str = Field(exclude=True, repr=False)
    source_locator: Text
    family: TimelineFamily = "points"
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=25, ge=1, le=200)


class TimelineOccurrence(Model):
    ordinal: int
    pointer: str
    occurrence_id: str
    parent_occurrence_id: str | None
    kind: str
    status: Literal["accepted", "rejected", "unsupported", "duplicate"]
    reasons: list[str]
    normalized: dict[str, Any] | None


class TimelinePage(Model):
    source_id: str
    source_locator: str
    utf8_sha256: str
    family: TimelineFamily
    counts: dict[str, dict[str, int]]
    occurrences: list[TimelineOccurrence]
    next_offset: int | None


@operation(dict(content='{"semanticSegments":[]}', source_locator="provider-export.json"))
def timeline_extract(x: TimelineInput) -> TimelinePage:
    """Convert Google on-device Timeline JSON into typed occurrence pages and a family census. Keeps exact source pointers, signed epoch nanoseconds and rejection reasons."""
    blob = x.content.encode("utf-8")
    digest = hashlib.sha256(blob).hexdigest()
    source = dict(
        source_id=hash_key(x.source_locator, digest),
        source_sha256=digest,
        source_locator=x.source_locator,
    )
    counts = {family: Counter() for family in FAMILIES}
    occurrences = []
    finish = x.offset + x.limit
    selected = 0
    for row in timeline_rows(decode_source(blob), source):
        family = row["family"]
        counts[family][row["status"]] += 1
        if family == x.family:
            if x.offset <= selected < finish:
                occurrences.append(TimelineOccurrence.model_validate(
                    {key: row[key] for key in TimelineOccurrence.model_fields}
                ))
            selected += 1
    return TimelinePage(
        source_id=source["source_id"],
        source_locator=x.source_locator,
        utf8_sha256=digest,
        family=x.family,
        counts=counts,
        occurrences=occurrences,
        next_offset=finish if finish < selected else None,
    )


class Raw(Model):
    locator: Text
    source_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    ordinal: int = Field(ge=0, strict=True)
    fields: dict
    duplicate_of: str | None = None


class TileInput(Document):
    content: str = Field(exclude=True, repr=False)
    zoom: int = Field(ge=0, le=24, strict=True)
    x: int = Field(ge=0, strict=True)
    y: int = Field(ge=0, strict=True)


class TileResult(Model):
    zoom: int
    x: int
    y: int
    bounds: tuple[float, float, float, float]
    utf8_sha256: str
    source_feature_count: int
    tile: dict[str, Any]


def tile_latitude(row: int, grid: int) -> float:
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * row / grid))))


@operation(dict(content='{"type":"FeatureCollection","features":[]}', zoom=0, x=0, y=0), "shapely")
def geojson_tile(x: TileInput) -> TileResult:
    """Clip an RFC 7946 GeoJSON FeatureCollection to a Web Mercator XYZ tile. Preserves source IDs and properties."""
    from shapely import orient_polygons
    from shapely.geometry import box, mapping, shape

    grid = 1 << x.zoom
    if x.x >= grid or x.y >= grid:
        raise ValueError("XYZ indices fall outside the zoom grid")
    bounds = (
        x.x * 360 / grid - 180, tile_latitude(x.y + 1, grid),
        (x.x + 1) * 360 / grid - 180, tile_latitude(x.y, grid),
    )
    clipping_area = box(*bounds)
    supplied = json.loads(x.content)
    if not isinstance(supplied, dict) or supplied.get("type") != "FeatureCollection":
        raise ValueError("Supply a GeoJSON FeatureCollection")
    if "crs" in supplied or not isinstance(supplied.get("features"), list):
        raise ValueError("Supply RFC 7946 longitude/latitude features without a custom CRS")
    features = []
    for ordinal, feature in enumerate(supplied["features"]):
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValueError(f"Invalid feature at /features/{ordinal}")
        geometry = feature.get("geometry")
        properties = feature.get("properties")
        if properties is not None and not isinstance(properties, dict):
            raise ValueError(f"Invalid properties at /features/{ordinal}/properties")
        if geometry is None:
            continue
        original = shape(geometry)
        if not original.is_valid or original.is_empty:
            raise ValueError(f"Invalid or empty geometry at /features/{ordinal}/geometry")
        pieces = [original]
        while pieces:
            part = pieces.pop()
            if hasattr(part, "geoms"):
                pieces.extend(part.geoms)
            elif part.geom_type == "Polygon":
                pieces.extend([part.exterior, *part.interiors])
            else:
                coords = list(part.coords)
                if any(not (-180 <= lng <= 180 and -90 <= lat <= 90) for lng, lat, *_ in coords):
                    raise ValueError(f"Out-of-range coordinate at /features/{ordinal}/geometry")
                if any(abs(a[0] - b[0]) > 180 for a, b in zip(coords, coords[1:])):
                    raise ValueError(f"Split antimeridian segments at /features/{ordinal}/geometry")
        clipped = original.intersection(clipping_area)
        if not clipped.is_empty:
            item = {
                "type": "Feature",
                "geometry": mapping(orient_polygons(clipped)),
                "properties": properties,
            }
            if "id" in feature:
                item["id"] = feature["id"]
            features.append(item)
    return TileResult(
        zoom=x.zoom, x=x.x, y=x.y, bounds=bounds,
        utf8_sha256=hashlib.sha256(x.content.encode("utf-8")).hexdigest(),
        source_feature_count=len(supplied["features"]),
        tile={"type": "FeatureCollection", "features": features},
    )


class Mapping(Model):
    time: Text = "time"
    longitude: Text = "lon"
    latitude: Text = "lat"
    end: Text = "end"


class Import(Model):
    records: list[Raw] = Field(max_length=10000)
    mapping: Mapping = Mapping()


class Occurrence(Model):
    id: str
    source: Raw
    status: Literal["accepted", "rejected", "duplicate", "unsupported"]
    reason: str
    point: Point | None = None
    epoch_ns: str | None = None


class Ledger(Model):
    raw: int
    total: int
    accepted: int
    rejected: int
    duplicate: int
    unsupported: int
    occurrences: list[Occurrence]
    chronological_ids: list[str]


def identity(r):
    return hashlib.sha256(
        json.dumps(
            [r.locator, r.source_sha256, r.ordinal], separators=(",", ":")
        ).encode()
    ).hexdigest()


DEMO = dict(
    locator="a/example.json",
    ordinal=0,
    source_sha256="0" * 64,
    fields=dict(lon=0, lat=0, time="2020-01-01T00:00:00.123Z"),
)


@operation(dict(records=[DEMO]))
def reconcile(x: Import) -> Ledger:
    """Account for each mapped point record. Supply a full locator, immutable source digest and source ordinal."""
    m = x.mapping
    if len(set(m.model_dump().values())) != 4:
        raise ValueError("Use distinct field names")
    by_id = {identity(r): r for r in x.records}
    if len(by_id) != len(x.records):
        raise ValueError(
            "Repeated source identity. Supply a distinct locator or ordinal for each occurrence"
        )
    rows = []
    counter = dict(accepted=0, rejected=0, duplicate=0, unsupported=0)
    point = TypeAdapter(Point)
    for key, r in by_id.items():
        f = r.fields
        status, reason = "accepted", "valid mapped point"
        xy = ns = None
        if r.duplicate_of is not None:
            other = by_id.get(r.duplicate_of)
            if (
                not other
                or other is r
                or other.duplicate_of is not None
                or json.dumps(other.fields, sort_keys=True)
                != json.dumps(f, sort_keys=True)
            ):
                status, reason = (
                    "rejected",
                    "invalid duplicate reference or nonidentical mapped record",
                )
            else:
                status, reason = (
                    "duplicate",
                    "caller confirmed matching occurrence " + r.duplicate_of,
                )
        elif "path" in f and f["path"] == []:
            status, reason = "rejected", "empty path"
        elif not any(k in f for k in (m.longitude, m.latitude, m.time)):
            status, reason = "unsupported", "no mapped point fields"
        else:
            try:
                t = instant(f[m.time])[0]
                if m.end in f and instant(f[m.end])[0] < t:
                    raise ValueError("reversed")
            except (ValueError, TypeError, KeyError, OverflowError):
                status, reason = (
                    "rejected",
                    "missing, malformed, offset-free or reversed time",
                )
            else:
                try:
                    xy = point.validate_python([f.get(m.longitude), f.get(m.latitude)])
                    ns = str(t)
                except ValueError:
                    status, reason = "rejected", "invalid or missing longitude/latitude"
        rows.append(
            Occurrence(
                id=key, source=r, status=status, reason=reason, point=xy, epoch_ns=ns
            )
        )
        counter[status] += 1
    chronology = sorted(
        (r for r in rows if r.status == "accepted"), key=lambda r: int(r.epoch_ns)
    )
    return Ledger(
        raw=len(x.records),
        total=sum(counter.values()),
        **counter,
        occurrences=rows,
        chronological_ids=[r.id for r in chronology],
    )


class Loaded(Model):
    ledger: Ledger
    loaded: int
    by_status: dict[str, int]


@operation(dict(records=[DEMO]), "duckdb")
def load_demo(x: Import) -> Loaded:
    """Load all audit rows in memory in DuckDB and verify each occurrence against a readback."""
    import duckdb

    ledger = reconcile(x)
    rows = [(r.id, r.status, r.model_dump_json()) for r in ledger.occurrences]
    with duckdb.connect(":memory:", config={"threads": 1}) as db:
        db.execute(
            "CREATE TABLE source_demo (id VARCHAR PRIMARY KEY, status VARCHAR, payload VARCHAR)"
        )
        if rows:
            db.executemany("INSERT INTO source_demo VALUES (?,?,?)", rows)
        actual = db.execute("SELECT * FROM source_demo ORDER BY id").fetchall()
        counts = dict(
            db.execute(
                "SELECT status,count(*) FROM source_demo GROUP BY status"
            ).fetchall()
        )
        if actual != sorted(rows):
            raise RuntimeError("Occurrence readback differs")
    return Loaded(ledger=ledger, loaded=len(actual), by_status=counts)


class Projection(Model):
    point: Point
    target_epsg: int = Field(ge=1, strict=True)


class XY(Model):
    xy: tuple[float, float]
    units: list[str]
    transform: str


@operation(dict(point=[1, 2], target_epsg=3857), "pyproj")
def project(x: Projection) -> XY:
    """Transform a WGS84 longitude/latitude pair, enforcing XY order and disabling ballpark transformations."""
    from pyproj import Transformer

    t = Transformer.from_crs(4326, x.target_epsg, always_xy=True, allow_ballpark=False)
    if len(t.target_crs.axis_info) != 2:
        raise ValueError("Choose a horizontal two-axis target")
    return XY(
        xy=t.transform(*x.point, errcheck=True),
        units=[a.unit_name for a in t.target_crs.axis_info],
        transform=t.description,
    )


class Geometry(Model):
    wkt: Text


class Check(Model):
    valid: bool
    reason: str


@operation(dict(wkt="POLYGON ((0 0,2 2,0 2,2 0,0 0))"), "shapely")
def validate(x: Geometry) -> Check:
    """Check planar WKT topology and reject empty geometry. CRS and real-world accuracy are separate."""
    import shapely as s

    g = s.from_wkt(x.wkt)
    return Check(
        valid=bool(s.is_valid(g) and not g.is_empty),
        reason="empty" if g.is_empty else s.is_valid_reason(g),
    )


class Line(Model):
    source_id: Text
    points: list[Point] = Field(min_length=2)
    tolerance_deg: Nonnegative


class Layer(Model):
    geojson: dict
    vertices: int
    display_only: bool = True


@operation(
    dict(
        source_id="example", points=[[0, 0], [0.1, 0.001], [0.2, 0]], tolerance_deg=0.01
    ),
    "shapely",
)
def simplify(x: Line) -> Layer:
    """Create a display-only GeoJSON line in degrees. Split date-line crossings before simplifying."""
    from shapely.geometry import LineString

    if any(abs(a[0] - b[0]) > 180 for a, b in zip(x.points, x.points[1:])):
        raise ValueError("Split antimeridian crossings first")
    line = LineString(x.points)
    if not line.is_valid:
        raise ValueError("Line must have at least two distinct points")
    pts = list(line.simplify(x.tolerance_deg, preserve_topology=True).coords)
    if any(abs(a[0] - b[0]) > 180 for a, b in zip(pts, pts[1:])):
        raise ValueError("Reduce tolerance or split the line to avoid wrapping")
    return Layer(
        geojson=dict(
            type="Feature",
            id=x.source_id,
            properties={"source_ref": x.source_id},
            geometry=dict(type="LineString", coordinates=pts),
        ),
        vertices=len(pts),
    )


class Bands(Model):
    red: Nonnegative
    nir: Nonnegative


class Index(Model):
    ndvi: float | None
    reason: str


@operation(dict(red=0.2, nir=0.6))
def ndvi(x: Bands) -> Index:
    """NDVI for one aligned, unmasked reflectance pair. Caller handles clouds, scale and nodata."""
    d = x.nir + x.red
    if not math.isfinite(d):
        raise ValueError("Reflectance sum overflow")
    return Index(
        ndvi=(x.nir - x.red) / d if d else None,
        reason="normalized difference" if d else "zero denominator",
    )


class Empty(Model):
    pass


class Plan(Model):
    engine: str
    query: str
    plan: dict
    signed_ns: int


@operation({}, "surrealdb", "surrealdb-embedded", maturity="embedded demo")
def explain_demo(x: Empty) -> Plan:
    """Probe a fixed radius query, spatial index plan and signed time delta in an ephemeral SurrealDB namespace."""
    from surrealdb import Surreal

    with Surreal("mem://") as db:
        db.use("synthetic", "geo_demo")

        def run(q):
            return db.query(q).execute()[0]

        run("DEFINE INDEX demo_location ON demo FIELDS location SPATIAL")
        run("CREATE demo:near SET location = (1.0,2.0)")
        query = (
            "SELECT * FROM demo WHERE geo::distance(location,(1.0,2.0)) <= 500 EXPLAIN"
        )
        ns = run(
            "RETURN time::nano(d'1970-01-01T00:00:59.9Z')-time::nano(d'1970-01-01T00:01:00.1Z')"
        )
        return Plan(engine=db.version(), query=query, plan=run(query), signed_ns=ns)
