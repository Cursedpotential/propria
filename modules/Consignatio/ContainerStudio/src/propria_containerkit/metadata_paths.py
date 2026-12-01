"""Case-sensitive metadata directories for Vault, Cell and Package objects."""

VAULT_METADATA = ".valt"
CELL_METADATA = ".CELL"
PACKAGE_METADATA = ".PACK"
LEGACY_METADATA = ".propria"

_RESERVED = frozenset(
    name.casefold() for name in (VAULT_METADATA, CELL_METADATA, PACKAGE_METADATA, LEGACY_METADATA)
)


def is_metadata_path(path: str) -> bool:
    """Recognize reserved directory components, including on case-insensitive filesystems."""
    return any(part.casefold() in _RESERVED for part in path.split("/"))


def package_metadata_prefix(package_id: str, folder: str | None = None) -> str:
    """Write beside the package, or under its ID when an old package has no safe folder."""
    parent = folder or f"{CELL_METADATA}/packages/{package_id}"
    return f"{parent}/{PACKAGE_METADATA}/"
