"""Business logic that links the MoMA datasets on Wikidata IDs."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterator, Mapping, Optional, Sequence

from . import data_loader
from .models import ArtistRecord, ArtworkRecord, ExhibitionRecord, JoinedEntity


def full_outer_join(
    artists: Sequence[ArtistRecord],
    exhibitions: Sequence[ExhibitionRecord],
    artworks: Optional[Sequence[ArtworkRecord]] = None,
) -> Dict[str, JoinedEntity]:
    """Link artist and exhibition rows on Wikidata ID."""
    joined: Dict[str, JoinedEntity] = {}
    art_by_constituent = _group_artworks_by_constituent(artworks or [])

    for artist in artists:
        entry = joined.setdefault(artist.wikidata_id, JoinedEntity(wikidata_id=artist.wikidata_id))
        entry.artists.append(artist)
        if artist.constituent_id:
            entry.artworks.extend(art_by_constituent.get(artist.constituent_id, []))

    for record in exhibitions:
        entry = joined.setdefault(record.wikidata_id, JoinedEntity(wikidata_id=record.wikidata_id))
        entry.exhibitions.append(record)

    return joined


def load_and_join(
    artists_csv: Path, exhibitions_csv: Path, artworks_csv: Optional[Path] = None
) -> Dict[str, JoinedEntity]:
    """Convenience wrapper that loads both datasets before joining them."""
    artists = data_loader.load_artist_records(artists_csv)
    exhibitions = data_loader.load_exhibition_records(exhibitions_csv)
    artworks = data_loader.load_artwork_records(artworks_csv) if artworks_csv else None
    return full_outer_join(artists, exhibitions, artworks)


def iter_joined_entities(joined: Mapping[str, JoinedEntity]) -> Iterator[JoinedEntity]:
    """Yield joined entities sorted by Wikidata ID for deterministic output."""
    for wikidata_id in sorted(joined):
        yield joined[wikidata_id]


def _group_artworks_by_constituent(
    artworks: Sequence[ArtworkRecord],
) -> Dict[str, list[ArtworkRecord]]:
    grouped: Dict[str, list[ArtworkRecord]] = {}
    for artwork in artworks:
        grouped.setdefault(artwork.constituent_id, []).append(artwork)
    return grouped
