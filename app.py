from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlencode

from flask import Flask, abort, jsonify, render_template, request, url_for

from backend import iter_joined_entities, load_and_join, WikidataClient
from backend.models import JoinedEntity

ARTISTS_CSV = Path("collection/Artists.csv")
ARTWORKS_CSV = Path("collection/Artworks.csv")
EXHIBITIONS_CSV = Path("exhibitions/MoMAExhibitions1929to1989.csv")
PAGE_SIZE = 25
SUMMARY_FIELD_CONFIG = {
    "Nationality": ("artist", "Nationality"),
    "Gender": ("artist", "Gender"),
    "BeginDate": ("artist", "BeginDate"),
    "EndDate": ("artist", "EndDate"),
    "Medium": ("artwork", "Medium"),
    "Dimensions": ("artwork", "Dimensions"),
    "CreditLine": ("artwork", "CreditLine"),
    "Department": ("artwork", "Department"),
    "DateAcquired": ("artwork", "DateAcquired"),
    "ExhibitionTitle": ("exhibition", "ExhibitionTitle"),
    "ExhibitionCitationDate": ("exhibition", "ExhibitionCitationDate"),
    "ExhibitionBeginDate": ("exhibition", "ExhibitionBeginDate"),
    "ExhibitionEndDate": ("exhibition", "ExhibitionEndDate"),
}
FILTER_FIELDS = list(SUMMARY_FIELD_CONFIG.keys())


def create_app() -> Flask:
    app = Flask(__name__)

    joined_index = load_and_join(ARTISTS_CSV, EXHIBITIONS_CSV, ARTWORKS_CSV)
    ordered_entities: List[JoinedEntity] = list(iter_joined_entities(joined_index))
    entity_by_qid: Dict[str, JoinedEntity] = {
        entity.wikidata_id.upper(): entity for entity in ordered_entities
    }
    global_summary = _compute_summary(ordered_entities, limit=25)
    base_filter_options = {
        field: [item["value"] for item in stats]
        for field, stats in global_summary.items()
    }

    @app.context_processor
    def inject_globals():
        return {"total_entities": len(ordered_entities)}

    @app.route("/")
    def index():
        query = request.args.get("q", "").strip()
        page = _parse_positive_int(request.args.get("page", "1"), default=1)
        filters = {
            field: [value for value in request.args.getlist(field) if value.strip()]
            for field in FILTER_FIELDS
        }
        filtered = _filter_entities(ordered_entities, query, filters)
        total = len(filtered)
        total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        if total_pages:
            page = min(page, total_pages)
        start = (page - 1) * PAGE_SIZE
        end = start + PAGE_SIZE
        page_entities = filtered[start:end]
        summary_stats = _compute_summary(filtered, limit=5)
        filter_options = {
            field: _merge_filter_options(base_filter_options.get(field, []), filters[field])
            for field in FILTER_FIELDS
        }
        prev_url = _build_page_url(request.args, page - 1) if page > 1 else None
        next_url = _build_page_url(request.args, page + 1) if page < total_pages else None
        return render_template(
            "index.html",
            entities=page_entities,
            query=query,
            page=page,
            total_pages=total_pages,
            total_filtered=total,
            summary_stats=summary_stats,
            filter_fields=FILTER_FIELDS,
            filter_options=filter_options,
            active_filters=filters,
            prev_url=prev_url,
            next_url=next_url,
            clear_url=url_for("index"),
        )

    @app.route("/entity/<qid>")
    def entity_detail(qid: str):
        try:
            normalized = _normalize_qid(qid)
        except ValueError:
            abort(404)
        entity = entity_by_qid.get(normalized)
        if entity is None:
            abort(404)
        wikidata_page_url = f"https://www.wikidata.org/wiki/{normalized}"
        client, client_error = _get_wikidata_client()
        image_url = None
        wikidata_error = client_error
        signature_url = None
        signature_error: Optional[str] = None
        if client:
            image_url, wikidata_error = _try_call(client.get_image_url, normalized)
            if entity.artists:
                signature_url, signature_error = _try_call(client.get_signature_url, normalized)
        elif entity.artists:
            signature_error = client_error
        return render_template(
            "entity.html",
            entity=entity,
            wikidata_page_url=wikidata_page_url,
            image_url=image_url,
            wikidata_error=wikidata_error,
            signature_url=signature_url,
            signature_error=signature_error,
        )

    @app.route("/entity/<qid>/wikidata")
    def entity_wikidata(qid: str):
        try:
            normalized = _normalize_qid(qid)
        except ValueError:
            return jsonify({"error": "Invalid QID"}), 400
        client, client_error = _get_wikidata_client()
        if not client:
            return jsonify({"error": client_error}), 200
        image_url, image_error = _try_call(client.get_image_url, normalized)
        signature_url, signature_error = _try_call(client.get_signature_url, normalized)
        try:
            data = client.fetch(normalized)
        except Exception as exc:
            combined_error = f"{image_error}; {exc}" if image_error else str(exc)
            return jsonify({"error": combined_error}), 200
        return jsonify(
            {
                "entity": data,
                "image_url": image_url,
                "image_error": image_error,
                "signature_url": signature_url,
                "signature_error": signature_error,
            }
        )

    @app.route("/entity/<qid>/image")
    def entity_image(qid: str):
        try:
            normalized = _normalize_qid(qid)
        except ValueError:
            return jsonify({"error": "Invalid QID"}), 400
        client, client_error = _get_wikidata_client()
        if not client:
            return jsonify({"error": client_error}), 200
        image_url, image_error = _try_call(client.get_image_url, normalized, width=400)
        return jsonify({"image_url": image_url, "error": image_error})

    @app.route("/artwork/image")
    def artwork_image():
        title = request.args.get("title", "").strip()
        artist = request.args.get("artist", "").strip()
        if not title:
            return jsonify({"error": "Missing title parameter"}), 400
        client, client_error = _get_wikidata_client()
        if not client:
            return jsonify({"error": client_error}), 200
        try:
            image_url, qid = client.find_artwork_image(title, artist or None)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 200
        error = None if image_url else "No Wikidata image found."
        return jsonify({"image_url": image_url, "qid": qid, "error": error})

    @app.route("/attribution")
    def attribution():
        return render_template("attribution.html")

    return app


def _collect_display_names(entity: JoinedEntity) -> List[str]:
    names: List[str] = []
    for artist in entity.artists:
        name = artist.display_name.strip().lower()
        if name:
            names.append(name)
    for record in entity.exhibitions:
        name = record.display_name.strip().lower()
        if name:
            names.append(name)
    for artwork in entity.artworks:
        title = artwork.title.strip().lower()
        if title:
            names.append(title)
    return names


def _parse_positive_int(value: str | None, default: int = 1) -> int:
    try:
        parsed = int(value or default)
        return parsed if parsed > 0 else default
    except (TypeError, ValueError):
        return default


def _normalize_qid(qid: str) -> str:
    qid = (qid or "").strip().upper()
    if not qid:
        raise ValueError("Missing QID")
    if not qid.startswith("Q"):
        qid = f"Q{qid}"
    return qid


def _filter_entities(
    entities: List[JoinedEntity], query: str, filters: Dict[str, List[str]]
) -> List[JoinedEntity]:
    needle = query.lower()
    results: List[JoinedEntity] = []
    for entity in entities:
        if needle and not _matches_query(entity, needle):
            continue
        if not _entity_matches_filters(entity, filters):
            continue
        results.append(entity)
    return results


def _matches_query(entity: JoinedEntity, needle: str) -> bool:
    if needle in entity.wikidata_id.lower():
        return True
    names = _collect_display_names(entity)
    return any(needle in name for name in names)


def _entity_matches_filters(entity: JoinedEntity, filters: Dict[str, List[str]]) -> bool:
    for field, values in filters.items():
        if not values:
            continue
        entity_values = [value.lower() for value in _entity_field_values(entity, field)]
        if not entity_values:
            return False
        selected = {value.lower() for value in values}
        if not selected.intersection(entity_values):
            return False
    return True


def _entity_field_values(entity: JoinedEntity, field: str) -> List[str]:
    source, key = SUMMARY_FIELD_CONFIG[field]
    values: List[str] = []
    if source == "artist":
        for artist in entity.artists:
            value = artist.raw.get(key, "")
            value = value.strip()
            if value:
                values.append(value)
    elif source == "artwork":
        for artwork in entity.artworks:
            value = artwork.raw.get(key, "")
            value = value.strip()
            if value:
                values.append(value)
    elif source == "exhibition":
        for record in entity.exhibitions:
            value = record.raw.get(key, "")
            value = value.strip()
            if value:
                values.append(value)
    return values


def _compute_summary(
    entities: List[JoinedEntity], limit: int = 5
) -> Dict[str, List[Dict[str, object]]]:
    summary: Dict[str, List[Dict[str, object]]] = {}
    for field in FILTER_FIELDS:
        counter: Counter[str] = Counter()
        for entity in entities:
            counter.update(_entity_field_values(entity, field))
        top_values = counter.most_common(limit)
        max_count = top_values[0][1] if top_values else 0
        summary[field] = [
            {
                "value": value,
                "count": count,
                "percent": int((count / max_count) * 100) if max_count else 0,
            }
            for value, count in top_values
        ]
    return summary


def _merge_filter_options(base_options: List[str], selected: List[str]) -> List[str]:
    merged = list(base_options)
    for value in selected:
        if value not in merged:
            merged.append(value)
    return merged


_wikidata_client: Optional[WikidataClient] = None
_wikidata_client_error: Optional[str] = None


def _get_wikidata_client() -> Tuple[Optional[WikidataClient], Optional[str]]:
    global _wikidata_client, _wikidata_client_error
    if _wikidata_client:
        return _wikidata_client, None
    if _wikidata_client_error:
        return None, _wikidata_client_error
    try:
        _wikidata_client = WikidataClient()
    except Exception as exc:
        _wikidata_client_error = str(exc)
        return None, _wikidata_client_error
    return _wikidata_client, None


def _try_call(func, *args, **kwargs) -> Tuple[Optional[str], Optional[str]]:
    try:
        return func(*args, **kwargs), None
    except Exception as exc:
        return None, str(exc)


def _build_page_url(args, target_page: int) -> str:
    params = args.to_dict(flat=False)
    params["page"] = [str(target_page)]
    return f"{url_for('index')}?{urlencode(params, doseq=True)}"


app = create_app()
