from typing import Literal
import json, hashlib, math
from pydantic import Field, TypeAdapter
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


class Raw(Model):
    locator: Text
    source_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    ordinal: int = Field(ge=0, strict=True)
    fields: dict
    duplicate_of: str | None = None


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
