"""The table of systems and their ROM extensions, read from es_systems.cfg."""

import os
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class System:
    """A system of the console: its id, display name and accepted extensions.

    Extensions are lowercase, without a leading dot and sorted.
    """

    id: str
    name: str
    extensions: tuple[str, ...]


def _bare(ext: str) -> str:
    """Return an extension in the form the table stores it."""
    return ext.lower().removeprefix(".")


def _extension_tokens(text: str) -> tuple[str, ...]:
    """Split an <extension> value into lowercase, dotless, sorted unique tokens."""
    tokens = {_bare(token) for token in text.split()}
    return tuple(sorted(token for token in tokens if token))


class SystemTable:
    """Systems by id, and extensions mapped to the systems that accept them."""

    def __init__(self, systems: Iterable[System]) -> None:
        self.systems: dict[str, System] = {system.id: system for system in systems}
        owners: dict[str, list[str]] = {}
        for system in self.systems.values():
            for ext in system.extensions:
                owners.setdefault(ext, []).append(system.id)
        self.by_extension: dict[str, tuple[str, ...]] = {
            ext: tuple(sorted(ids)) for ext, ids in owners.items()
        }

    def get(self, system_id: str) -> System | None:
        return self.systems.get(system_id)

    def owners(self, ext: str) -> tuple[str, ...]:
        """Ids of the systems that accept `ext`, sorted; empty when unknown."""
        return self.by_extension.get(_bare(ext), ())

    def accepts(self, system_id: str, ext: str) -> bool:
        system = self.systems.get(system_id)
        return system is not None and _bare(ext) in system.extensions

    def ids(self) -> tuple[str, ...]:
        """System ids sorted by display name, then by id."""
        return tuple(
            sorted(self.systems, key=lambda sid: (self.systems[sid].name.casefold(), sid))
        )


def load_system_table(paths: Sequence[Path], roms_root: Path) -> SystemTable:
    """Build the table from cfg files given in increasing precedence.

    A later file replaces the tags it mentions for a system and keeps the others.
    """
    root_prefix = str(roms_root.resolve()) + os.sep
    records: dict[str, dict[str, str]] = {}
    for path in paths:
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        for node in root.iter("system"):
            tags = {child.tag: (child.text or "").strip() for child in node}
            system_id = tags.get("name", "")
            if not system_id:
                continue
            records.setdefault(system_id, {}).update(tags)

    systems = []
    for system_id, tags in records.items():
        extensions = _extension_tokens(tags.get("extension", ""))
        path_text = tags.get("path", "")
        if not extensions or not path_text:
            continue
        if not str(Path(path_text).resolve()).startswith(root_prefix):
            continue
        systems.append(System(system_id, tags.get("fullname") or system_id, extensions))
    if not systems:
        raise ValueError("no systems found")
    return SystemTable(systems)
