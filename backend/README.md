# MoMA Linked Data Backend

This lightweight backend links the MoMA collection datasets on Wikidata IDs and exposes a small Wikidata API client for enrichment.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt  # installs qwikidata
```

## Joining the datasets

```python
from pathlib import Path
from backend import load_and_join, iter_joined_entities

joined = load_and_join(
    Path("collection/Artists.csv"),
    Path("exhibitions/MoMAExhibitions1929to1989.csv"),
    Path("collection/Artworks.csv"),
)

for entity in iter_joined_entities(joined):
    print(entity.wikidata_id, len(entity.artists), len(entity.exhibitions))
```

`joined` is a dictionary keyed by Wikidata QID. Every entry contains all matching artist rows, joined artworks (via `ConstituentID`), and matching exhibition rows, so QIDs that appear in only one dataset are still represented (a full outer join).

## Enriching with Wikidata

```python
from backend import WikidataClient

client = WikidataClient()
entity = client.fetch("Q5582")
print(client.get_label("Q5582"))  # Vincent van Gogh
print(client.get_image_url("Q5582"))  # Wikimedia image URL (property P18)
print(client.get_signature_url("Q5582"))  # Signature image (property P109)
image_url, artwork_qid = client.find_artwork_image("Campbell's Soup Cans", "Andy Warhol")
print(image_url, artwork_qid)
```

The client caches responses in-memory, gracefully falls back to Wikidata’s HTTP endpoints if `qwikidata` fails, and raises a clear error if the dependency itself is missing.
