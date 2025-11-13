"""Utility helpers to load MoMA CSV datasets."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import List, Optional

from .models import ArtistRecord, ArtworkRecord, ExhibitionRecord

ARTIST_QID_FIELD = "Wiki QID"
EXHIBITION_QID_FIELD = "WikidataID"
ARTWORK_CONSTITUENT_FIELD = "ConstituentID"


def load_artist_records(csv_path: Path) -> List[ArtistRecord]:
    """Load Artists.csv and return normalized ArtistRecord objects."""
    path = Path(csv_path)
    records: List[ArtistRecord] = []
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            qid = _normalize_qid(row.get(ARTIST_QID_FIELD))
            if not qid:
                continue
            records.append(ArtistRecord(wikidata_id=qid, raw=row))
    return records


def load_exhibition_records(csv_path: Path) -> List[ExhibitionRecord]:
    """Load MoMA exhibitions CSV and return normalized ExhibitionRecord objects."""
    path = Path(csv_path)
    records: List[ExhibitionRecord] = []
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            qid = _normalize_qid(row.get(EXHIBITION_QID_FIELD))
            if not qid:
                continue
            records.append(ExhibitionRecord(wikidata_id=qid, raw=row))
    return records


def load_artwork_records(csv_path: Path) -> List[ArtworkRecord]:
    """Load Artworks.csv and return ArtworkRecord objects keyed by constituent ID."""
    path = Path(csv_path)
    records: List[ArtworkRecord] = []
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            constituent_id = _normalize_constituent_id(row.get(ARTWORK_CONSTITUENT_FIELD))
            if not constituent_id:
                continue
            records.append(ArtworkRecord(constituent_id=constituent_id, raw=row))
    return records


def _normalize_qid(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    qid = value.strip()
    if not qid:
        return None
    if qid[0] in {"q", "Q"}:
        return f"Q{qid[1:]}"
    # Some rows contain numeric IDs; ignore those because they are not QIDs.
    return None


def _normalize_constituent_id(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
