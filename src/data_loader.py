"""
YAML Data Loader for COTC game data.

Loads human-curated YAML files and parses them into Pydantic models.
Handles validation and provides helpful error messages for malformed data.
"""

import hashlib
import logging
from pathlib import Path
from typing import TypeVar

import yaml
from pydantic import ValidationError

from .models import Accessory, Boss, Character, Keeper, Team, Weapon

logger = logging.getLogger(__name__)

T = TypeVar("T", Character, Boss, Team)
CatalogT = TypeVar("CatalogT", Accessory, Keeper, Weapon)

# The C parser is about ten times faster; PyYAML builds without libyaml lack it
YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class DataLoader:
    """
    Loads game data from YAML files.

    All loaded data is human-curated. This loader does NOT generate
    any game knowledge - it only reads what humans have provided.
    Invalid files are logged and skipped; tests/test_data_integrity.py catches them.
    """

    def __init__(self, data_dir: str | Path):
        """
        Initialize the data loader.

        Args:
            data_dir: Path to the data directory containing
                      characters/, bosses/, teams/ subdirectories.
        """
        self.data_dir = Path(data_dir)
        if not self.data_dir.exists():
            raise FileNotFoundError(f"Data directory not found: {self.data_dir}")

    def fingerprint(self) -> str:
        """Cheap change detector over data files (path, size, mtime); no file reads."""
        digest = hashlib.sha256()
        for path in sorted(self.data_dir.rglob("*.y*ml")):
            stat = path.stat()
            digest.update(
                f"{path.relative_to(self.data_dir)}:{stat.st_size}:{stat.st_mtime_ns}\n".encode()
            )
        return digest.hexdigest()

    def _read_yaml(self, path: Path) -> dict:
        """Parse one YAML file. Unreadable or empty files are logged and give an empty dict."""
        try:
            data = yaml.load(path.read_text(encoding="utf-8"), Loader=YAML_LOADER)
        except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
            logger.error(f"Cannot read {path}: {e}")
            return {}
        if not data:
            logger.warning(f"Empty file: {path}")
        return data or {}

    def _load_directory(self, kind: str, model_class: type[T]) -> list[T]:
        """Load data/<kind>/*.yaml, one entity per file. Files starting with "_" are not data."""
        directory = self.data_dir / kind
        if not directory.is_dir():
            logger.warning(f"Data directory not found: {directory}")
            return []

        entities: list[T] = []
        for path in sorted(directory.glob("*.y*ml")):
            if path.name.startswith("_") or not (data := self._read_yaml(path)):
                continue
            try:
                entities.append(model_class.model_validate(data))
            except ValidationError as e:
                logger.error(f"Validation error in {path}:\n{e}")
        logger.info(f"Loaded {len(entities)} {kind}")
        return entities

    def _load_catalog(self, kind: str, model_class: type[CatalogT]) -> list[CatalogT]:
        """Load data/<kind>/catalog.yaml, one file holding a list of items under <kind>."""
        path = self.data_dir / kind / "catalog.yaml"
        if not path.is_file():
            return []

        items: list[CatalogT] = []
        for raw in self._read_yaml(path).get(kind) or []:
            try:
                items.append(model_class.model_validate(raw))
            except ValidationError as e:
                logger.error(f"Validation error in {path}:\n{e}")
        logger.info(f"Loaded {len(items)} {kind}")
        return items

    def load_characters(self) -> list[Character]:
        """Load all character files."""
        return self._load_directory("characters", Character)

    def load_bosses(self) -> list[Boss]:
        """Load all boss files."""
        return self._load_directory("bosses", Boss)

    def load_teams(self) -> list[Team]:
        """Load all team files."""
        return self._load_directory("teams", Team)

    def load_all(self) -> tuple[list[Character], list[Boss], list[Team]]:
        """
        Load all game data.

        Returns:
            Tuple of (characters, bosses, teams).
        """
        return self.load_characters(), self.load_bosses(), self.load_teams()

    def load_accessories(self) -> list[Accessory]:
        """Load the accessory catalogue."""
        return self._load_catalog("accessories", Accessory)

    def load_keepers(self) -> list[Keeper]:
        """Load the keeper (pet) catalogue."""
        return self._load_catalog("keepers", Keeper)

    def load_search_synonyms(self) -> list[list[str]]:
        """Groups of words that keyword search treats as the same word."""
        path = self.data_dir / "reference" / "search_synonyms.yaml"
        if not path.is_file():
            return []
        return self._read_yaml(path).get("groups") or []

    def load_weapons(self) -> list[Weapon]:
        """Load the weapon catalogue."""
        return self._load_catalog("weapons", Weapon)
