"""Lightweight wrapper around the Wikidata API using qwikidata with HTTP fallback."""

from __future__ import annotations

import json
from collections import OrderedDict
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

try:  # pragma: no cover - optional dependency
    from qwikidata.linked_data_interface import get_entity_dict_from_api as _get_entity_dict_from_api
except Exception:  # noqa: BLE001
    _get_entity_dict_from_api = None


class WikidataClient:
    """Thin client that caches Wikidata lookups by QID."""

    def __init__(self, *, cache_size: int = 256, timeout: int = 10) -> None:
        self._cache_size = cache_size
        self._cache: "OrderedDict[str, Dict]" = OrderedDict()
        self._timeout = timeout
        self._search_cache: "OrderedDict[str, List[str]]" = OrderedDict()
        self._search_cache_size = cache_size * 2

    def fetch(self, qid: str) -> Dict:
        """Return the entity document for a single QID."""
        normalized = self._normalize_qid(qid)
        if normalized in self._cache:
            self._cache.move_to_end(normalized)
            return self._cache[normalized]
        try:
            entity = self._fetch_entity(normalized)
        except Exception as exc:  # pragma: no cover - network failure surface area
            raise RuntimeError(f"Failed to fetch entity {normalized}") from exc
        self._cache[normalized] = entity
        if len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        return entity

    def bulk_fetch(self, qids: Iterable[str]) -> Dict[str, Dict]:
        """Fetch multiple QIDs, returning a mapping keyed by normalized QID."""
        results: Dict[str, Dict] = {}
        for qid in qids:
            normalized = self._normalize_qid(qid)
            results[normalized] = self.fetch(normalized)
        return results

    def get_label(self, qid: str, language: str = "en") -> Optional[str]:
        """Convenience helper that extracts a label in the requested language."""
        entity = self.fetch(qid)
        try:
            return entity["labels"][language]["value"]
        except KeyError:
            return None

    def get_image_url(self, qid: str, width: int = 800) -> Optional[str]:
        """Return the Wikimedia Commons image URL referenced by property P18."""
        return self._get_commons_image(qid, "P18", width)

    def get_signature_url(self, qid: str, width: int = 600) -> Optional[str]:
        """Return the signature image (P109) when available."""
        return self._get_commons_image(qid, "P109", width)

    def find_artwork_image(
        self, title: str, artist: Optional[str] = None, *, width: int = 600, search_limit: int = 5
    ) -> Tuple[Optional[str], Optional[str]]:
        """Attempt to locate an artwork image on Wikidata via the search API."""
        query = " ".join(filter(None, [title.strip(), artist.strip() if artist else None])).strip()
        if not query:
            return None, None
        candidate_qids = self._search_entities(query, limit=search_limit)
        for candidate in candidate_qids:
            try:
                image_url = self._get_commons_image(candidate, "P18", width)
            except RuntimeError:
                continue
            if image_url:
                return image_url, candidate
        return None, None

    def _get_commons_image(self, qid: str, property_id: str, width: int) -> Optional[str]:
        entity = self.fetch(qid)
        filename = self._extract_claim_image(entity, property_id)
        if not filename:
            return None
        filename = filename.replace(" ", "_")
        safe_filename = quote(filename, safe="()'!-._~")
        base = f"https://commons.wikimedia.org/wiki/Special:FilePath/{safe_filename}"
        return f"{base}?width={width}" if width else base

    @staticmethod
    def _extract_claim_image(entity: Dict, property_id: str) -> Optional[str]:
        try:
            claims = entity["claims"][property_id]
        except KeyError:
            return None
        for claim in claims:
            try:
                return claim["mainsnak"]["datavalue"]["value"]
            except KeyError:
                continue
        return None

    def _fetch_entity(self, qid: str) -> Dict:
        """Fetch entity via qwikidata if available, otherwise HTTP fallback."""
        if _get_entity_dict_from_api is not None:
            try:
                return _get_entity_dict_from_api(qid)
            except Exception:
                # Fall back to manual HTTP fetch (handles older qwikidata issues / network quirks).
                pass
        return self._http_fetch(qid)

    def _http_fetch(self, qid: str) -> Dict:
        """Minimal HTTP client hitting Special:EntityData for resiliency."""
        try:
            payload = self._request_json(
                f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"
            )
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(f"Wikidata HTTP error for {qid}: {exc}") from exc
        try:
            return payload["entities"][qid]
        except KeyError as exc:
            raise RuntimeError(f"Wikidata response missing entity {qid}") from exc

    def _search_entities(self, term: str, *, limit: int = 5) -> List[str]:
        term = term.strip()
        if not term:
            return []
        cache_key = f"{term.lower()}::{limit}"
        if cache_key in self._search_cache:
            self._search_cache.move_to_end(cache_key)
            return self._search_cache[cache_key]
        params = {
            "action": "wbsearchentities",
            "format": "json",
            "language": "en",
            "type": "item",
            "limit": str(limit),
            "search": term,
        }
        data = self._request_json("https://www.wikidata.org/w/api.php", params=params)
        results = [entry["id"] for entry in data.get("search", []) if entry.get("id")]
        self._search_cache[cache_key] = results
        if len(self._search_cache) > self._search_cache_size:
            self._search_cache.popitem(last=False)
        return results

    def _request_json(self, url: str, *, params: Optional[Dict[str, str]] = None) -> Dict:
        if params:
            url = f"{url}?{urlencode(params)}"
        request = Request(
            url,
            headers={"User-Agent": "MoMA Linked Data Explorer/1.0 (+https://www.moma.org/)"},
        )
        with urlopen(request, timeout=self._timeout) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _normalize_qid(qid: str) -> str:
        qid = qid.strip()
        if not qid:
            raise ValueError("Missing QID")
        if qid[0] in {"q", "Q"}:
            return f"Q{qid[1:]}"
        raise ValueError(f"{qid!r} is not a Wikidata QID")
