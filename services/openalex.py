import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

from database.schema import IDS


def short(value):
    return value.rstrip("/").rsplit("/", 1)[-1] if value else None


def abstract(index):
    if not index:
        return None
    return " ".join(word for _, word in sorted((i, word) for word, indices in index.items() for i in indices))


def normalize(works):
    tables = {name: {} for name in IDS}
    for work in works:
        pid = short(work["id"])
        topics = {short(t["id"]): t for t in work.get("topics", []) if t.get("id")}
        for fid, topic in topics.items():
            tables["fields"][fid] = dict(field_id=fid, name=topic["display_name"],
                                          parent_id=short((topic.get("subfield") or {}).get("id")))
        authors = []
        for order, signature in enumerate(work["authorships"], 1):
            author = signature["author"]
            rid = short(author.get("id"))
            if not rid:
                continue
            profile = tables["researchers"].setdefault(rid, dict(researcher_id=rid, name=author["display_name"],
                orcid=author.get("orcid"), field_ids=[], affiliations=[]))
            profile["field_ids"] = sorted(set(profile["field_ids"]) | topics.keys())
            for inst in signature.get("institutions", []):
                affiliation = dict(institution_id=short(inst.get("id")), name=inst.get("display_name"))
                if all(affiliation.values()) and affiliation not in profile["affiliations"]:
                    profile["affiliations"].append(affiliation)
            authors.append(dict(researcher_id=rid, name=author["display_name"], position=order))
        source = (work.get("primary_location") or {}).get("source") or {}
        vid = short(source.get("id"))
        if vid:
            tables["venues"][vid] = dict(venue_id=vid, name=source.get("display_name") or vid,
                type=source.get("type"), publisher=source.get("host_organization_name"), issn=source.get("issn") or [])
        doi = (work.get("doi") or "").lower().strip().removeprefix("https://doi.org/") or None
        tables["publications"][pid] = dict(publication_id=pid, title=work.get("title") or pid,
            abstract=abstract(work.get("abstract_inverted_index")), year=work.get("publication_year"), doi=doi,
            authors=authors, venue_id=vid, field_ids=list(topics), keywords=[k["display_name"] for k in work.get("keywords", [])],
            references=sorted({short(ref) for ref in work.get("referenced_works", []) if ref}),
            cited_by_count=work.get("cited_by_count", 0), source="openalex", status="approved")
    return {name: list(rows.values()) for name, rows in tables.items()}


def collect(search, limit, extra):
    if limit < 1 or extra < 0:
        raise ValueError("Les limites doivent être positives (zéro permis pour les références).")
    params = {"api_key": os.environ["OPENALEX_API_KEY"]}
    if not params["api_key"]:
        raise ValueError("Configurer OPENALEX_API_KEY pour la collecte.")
    def page(**options):
        response = requests.get("https://api.openalex.org/works", params=params | options, timeout=45)
        if not response.ok:
            raise ValueError(f"OpenAlex a répondu HTTP {response.status_code}.")
        return response.json()

    cursor, works = "*", {}
    while cursor and len(works) < limit:
        result = page(search=search, cursor=cursor, per_page=min(100, limit - len(works)))
        works.update((short(w["id"]), w) for w in result["results"])
        cursor = result["meta"].get("next_cursor") if result["results"] else None
    missing = sorted({short(r) for w in works.values() for r in w.get("referenced_works", [])} - works.keys())[:extra]
    for start in range(0, len(missing), 50):
        result = page(filter="openalex:" + "|".join(missing[start:start + 50]), per_page=50)
        works.update((short(w["id"]), w) for w in result["results"])
    return normalize(works.values())


def export_bundle(directory, tables, parameters):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    metadata = dict(parameters, extracted_at=datetime.now(timezone.utc).isoformat())
    for name, value in (tables | {"manifest": metadata}).items():
        (directory / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def read_bundle(directory):
    return {name: json.loads((Path(directory) / f"{name}.json").read_text(encoding="utf-8")) for name in IDS}


def check_bundle(tables):
    keys = {}
    for name, field in IDS.items():
        keys[name] = {row[field] for row in tables[name]}
        if len(keys[name]) != len(tables[name]):
            raise ValueError(f"Identifiant dupliqué dans {name}")
    for row in tables["publications"]:
        if ({a["researcher_id"] for a in row["authors"]} - keys["researchers"]
                or set(row["field_ids"]) - keys["fields"]
                or row.get("venue_id") and row["venue_id"] not in keys["venues"]):
            raise ValueError(f"Référence de catalogue inconnue dans {row['publication_id']}")
    if any(set(r["field_ids"]) - keys["fields"] for r in tables["researchers"]):
        raise ValueError("Thème de chercheur inconnu")
