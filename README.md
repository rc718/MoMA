# MoMA Linked Data Explorer

This codebase links the MoMA collection datasets (artists, artworks, and exhibitions) on shared identifiers (Wikidata IDs and `ConstituentID`), exposes the joined data as reusable Python helpers, and ships a small Flask UI for exploration.

## Prerequisites

- Python 3.10+ with `venv` available
- Access to the MoMA CSV datasets already included in this repo (`collection/` and `exhibitions/`)

## Setup (.venv)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The requirements file installs `Flask` for the web UI and `qwikidata` for optional Wikidata enrichment from within the app.

## Running the Flask explorer

```bash
export FLASK_APP=app.py
export FLASK_ENV=development  # optional autoreload
flask run
```

Open `http://127.0.0.1:5000` to browse the linked entities, search by QID or name, and inspect individual artists, artworks, and exhibition participants. The landing page now features dynamic summary stats and multi-select filters (Nationality, Gender, Medium, Department, exhibition dates, etc.), plus thumbnail portraits for every entity. Detail pages link out to MoMA/Wikidata, show higher-resolution portraits, artist signatures (**P109**), live Wikidata JSON, and auto-fetched artwork thumbnails (via Wikidata search, falling back to MoMA images when needed). Access to Wikidata requires `qwikidata` plus network connectivity.

## Programmatic usage

The `backend` package can be imported from any script to load, join, and iterate over the linked data. See `backend/README.md` for examples.
