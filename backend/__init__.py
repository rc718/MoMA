"""High-level helpers for linking MoMA datasets via Wikidata IDs."""

from .data_loader import load_artist_records, load_artwork_records, load_exhibition_records
from .join_service import full_outer_join, iter_joined_entities, load_and_join

try:  # pragma: no cover - exercised during runtime import
    from .wikidata_client import WikidataClient
except ModuleNotFoundError as exc:  # pragma: no cover - requires missing dependency
    class WikidataClient:  # type: ignore[override]
        def __init__(self, *_args, **_kwargs) -> None:
            raise ImportError(
                "WikidataClient requires the 'qwikidata' dependency. "
                "Install it via `pip install -r requirements.txt`."
            ) from exc


__all__ = [
    "WikidataClient",
    "full_outer_join",
    "iter_joined_entities",
    "load_and_join",
    "load_artist_records",
    "load_artwork_records",
    "load_exhibition_records",
]
