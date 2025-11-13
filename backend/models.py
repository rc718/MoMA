"""Domain models used by the MoMA dataset backend."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional


@dataclass(frozen=True)
class ArtistRecord:
    """Normalized representation of an artist row from Artists.csv."""

    wikidata_id: str
    raw: Mapping[str, str]

    @property
    def display_name(self) -> str:
        return self.raw.get("DisplayName", "").strip()

    @property
    def constituent_id(self) -> Optional[str]:
        return self.raw.get("ConstituentID")

    @property
    def nationality(self) -> str:
        return self.raw.get("Nationality", "").strip()

    @property
    def moma_url(self) -> Optional[str]:
        cid = self.constituent_id
        if cid:
            return f"https://www.moma.org/artists/{cid}"
        return None


@dataclass(frozen=True)
class ExhibitionRecord:
    """Normalized representation of a constituent row from the exhibition CSV."""

    wikidata_id: str
    raw: Mapping[str, str]

    @property
    def display_name(self) -> str:
        return self.raw.get("DisplayName", "").strip()

    @property
    def exhibition_id(self) -> Optional[str]:
        return self.raw.get("ExhibitionID")

    @property
    def role(self) -> str:
        return self.raw.get("ExhibitionRole", "").strip()

    @property
    def exhibition_url(self) -> Optional[str]:
        url = self.raw.get("ExhibitionURL", "").strip()
        if not url:
            return None
        if url.startswith("http"):
            return url
        return f"https://{url}"

    @property
    def participant_url(self) -> Optional[str]:
        url = self.raw.get("ConstituentURL", "").strip()
        if not url:
            return None
        if url.startswith("http"):
            return url
        return f"https://{url}"


@dataclass(frozen=True)
class ArtworkRecord:
    """Representation of an artwork row from Artworks.csv."""

    constituent_id: str
    raw: Mapping[str, str]

    @property
    def title(self) -> str:
        return self.raw.get("Title", "").strip()

    @property
    def date(self) -> str:
        return self.raw.get("Date", "").strip()

    @property
    def moma_url(self) -> Optional[str]:
        url = self.raw.get("URL", "").strip()
        return url or None


@dataclass
class JoinedEntity:
    """Result of the full outer join between artist and exhibition records."""

    wikidata_id: str
    artists: List[ArtistRecord] = field(default_factory=list)
    exhibitions: List[ExhibitionRecord] = field(default_factory=list)
    artworks: List[ArtworkRecord] = field(default_factory=list)

    def as_dict(self) -> Dict[str, object]:
        """Return a JSON-serializable structure with the joined data."""
        return {
            "wikidata_id": self.wikidata_id,
            "artists": [record.raw for record in self.artists],
            "exhibitions": [record.raw for record in self.exhibitions],
            "artworks": [record.raw for record in self.artworks],
        }
