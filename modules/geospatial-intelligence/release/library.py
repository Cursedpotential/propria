"""The same six entries back the filesystem package, MCP resources and Code Mode."""

from pathlib import Path
from registry import Model, Text, operation
from pydantic import Field

ROOT = Path(__file__).resolve().parent
FILES = {
    p.relative_to(ROOT).as_posix(): p
    for folder in ["skills", "references"]
    for p in (ROOT / folder).rglob("*.md")
    if not p.is_symlink() and p.resolve().is_relative_to(ROOT)
}
SKILLS = {}
for path, p in FILES.items():
    if p.name == "SKILL.md":
        fields = dict(
            line.split(": ", 1)
            for line in p.read_text().split("---", 2)[1].strip().splitlines()
        )
        name = fields["name"]
        SKILLS[name] = dict(
            name=name,
            description=fields["description"],
            path=path,
            uri="skill://" + name + "/SKILL.md",
            load='geo.skill(name="' + name + '")',
        )


class Skill(Model):
    name: Text


class File(Model):
    path: Text
    offset: int = Field(default=0, ge=0)


class Page(Model):
    path: str
    text: str
    next_offset: int | None


@operation(dict(path="skills/geomaster/SKILL.md"))
def read(x: File) -> Page:
    """Read an exact catalog path with optional character offset. No external filesystem access."""
    if x.path not in FILES:
        raise ValueError("Search kind=files for a listed path")
    data = FILES[x.path].read_text(encoding="utf-8")
    end = x.offset + 16000
    return Page(
        path=x.path,
        text=data[x.offset : end],
        next_offset=end if end < len(data) else None,
    )


@operation(dict(name="geospatial-intelligence"))
def skill(x: Skill) -> Page:
    """Load one named skill with its reference routes."""
    if x.name not in SKILLS:
        raise ValueError("Search kind=skills for an exact name")
    return read(File(path=SKILLS[x.name]["path"]))


import hashlib
from mcp.server.extension import Extension, MethodBinding
from mcp.types import RequestParams, PaginatedRequestParams


class SkillRequest(RequestParams):
    uri: str


def manifest(entry):
    data = FILES[entry["path"]].read_bytes()
    return dict(
        uri=entry["uri"],
        frontmatter=dict(name=entry["name"], description=entry["description"]),
        resources=[
            dict(
                uri=entry["uri"],
                size=len(data),
                digest="sha256:" + hashlib.sha256(data).hexdigest(),
            )
        ],
    )


class SkillsExtension(Extension):
    identifier = "io.modelcontextprotocol/skills"

    async def list_entries(self, ctx, params):
        if params.cursor:
            raise ValueError("All skills are on the first page")
        return dict(
            skills=[manifest(s) for s in SKILLS.values()],
            cacheScope="private",
            ttlMs=60000,
        )

    async def get_entry(self, ctx, params):
        for s in SKILLS.values():
            if s["uri"] == params.uri:
                return dict(skill=manifest(s), cacheScope="private", ttlMs=60000)
        raise ValueError("Unknown skill URI")

    def methods(self):
        return [
            MethodBinding("skills/list", PaginatedRequestParams, self.list_entries),
            MethodBinding("skills/get", SkillRequest, self.get_entry),
        ]
