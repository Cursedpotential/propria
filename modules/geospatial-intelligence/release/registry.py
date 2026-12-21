"""Shared typed catalogue. No code from incoming requests is executed."""

import importlib.metadata as meta
import platform
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, BeforeValidator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def number(x):
    if type(x) not in (int, float):
        raise ValueError("Expected a JSON number")
    return x


Num = Annotated[float, BeforeValidator(number)]
Positive = Annotated[Num, Field(gt=0)]
Nonnegative = Annotated[Num, Field(ge=0)]
Lon = Annotated[Num, Field(ge=-180, le=180)]
Lat = Annotated[Num, Field(ge=-90, le=90)]
Point = tuple[Lon, Lat]
Sample = tuple[Lon, Lat, Num]
Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
RELEASE = "1.0.4"
OPS = {}
EXTRAS = {
    "pyproj": "spatial",
    "shapely": "spatial",
    "scikit-learn": "analysis",
    "duckdb": "batch",
    "surrealdb": "database",
    "surrealdb-embedded": "database",
}


def operation(example, *deps, maturity="tested"):
    def register(fn):
        args = fn.__annotations__["x"]
        out = fn.__annotations__["return"]
        assert fn.__name__ not in OPS
        versions = {}
        for dep in deps:
            try:
                versions[dep] = meta.version(dep)
            except meta.PackageNotFoundError:
                versions[dep] = None
        OPS[fn.__name__] = (
            fn,
            args,
            out,
            dict(
                name=fn.__name__,
                description=fn.__doc__,
                input_schema=args.model_json_schema(),
                output_schema=out.model_json_schema(),
                example={"operation": fn.__name__, "arguments": example},
                maturity=maturity,
                versions=versions,
                available=all(versions.values()),
                extras=sorted({EXTRAS[d] for d in deps}),
                python=platform.python_version(),
                requires_python=">=3.12,<3.14",
                release=RELEASE,
            ),
        )
        return fn

    return register
