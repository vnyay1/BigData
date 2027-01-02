from uuid import uuid4

from database.connections import graph, mongo
from database.schema import IDS

LABELS = dict(Publication="publication_id", Researcher="researcher_id", Venue="venue_id", Field="field_id", Institution="institution_id")
LINKS = dict(AUTHORED=("Researcher", "Publication"), CITES=("Publication", "Publication"),
             PUBLISHED_IN=("Publication", "Venue"), BELONGS_TO=("Publication", "Field"),
             WORKS_IN=("Researcher", "Institution"), INTERESTED_IN=("Researcher", "Field"))


def catalog():
    return {name: list(mongo()[name].find({}, {"_id": 0})) for name in IDS}


def projection(tables):
    nodes = {label: {} for label in LABELS}
    links = {kind: set() for kind in LINKS}
    for name, label in [("researchers", "Researcher"), ("venues", "Venue"), ("fields", "Field")]:
        for row in tables[name]:
            properties = {"name": row["name"]}
            if label == "Researcher":
                properties.update(
                    orcid=row.get("orcid"),
                    research_interests=row.get("field_ids", []),
                )
            elif label == "Venue":
                properties.update(
                    type=row.get("type"),
                    publisher=row.get("publisher"),
                )
            elif label == "Field":
                properties.update(description=row.get("description"))
            nodes[label][row[IDS[name]]] = properties
    for r in tables["researchers"]:
        rid = r["researcher_id"]
        links["INTERESTED_IN"].update((rid, f) for f in r["field_ids"])
        for i in r["affiliations"]:
            nodes["Institution"][i["institution_id"]] = {
                "name": i["name"],
                "country": i.get("country"),
            }
            links["WORKS_IN"].add((rid, i["institution_id"]))
    approved = {p["publication_id"]: p for p in tables["publications"] if p["status"] == "approved"}
    for pid, p in approved.items():
        nodes["Publication"][pid] = {
            "title": p["title"],
            "year": p.get("year"),
            "doi": p.get("doi"),
            "abstract": p.get("abstract"),
            "citation_count": p.get("cited_by_count", 0),
            "keywords": p.get("keywords", []),
        }
        links["CITES"].update((pid, ref) for ref in p["references"] if ref in approved)
        links["BELONGS_TO"].update((pid, fid) for fid in p["field_ids"])
        links["AUTHORED"].update((a["researcher_id"], pid) for a in p["authors"])
        if p.get("venue_id"):
            links["PUBLISHED_IN"].add((pid, p["venue_id"]))
    return nodes, links


def reconcile(tx, nodes, links, marker):
    for label, rows in nodes.items():
        key = LABELS[label]
        tx.run(f"UNWIND $rows AS row MERGE (n:{label} {{{key}: row.id}}) SET n += row.props, n.sync = $marker",
               rows=[dict(id=i, props=p) for i, p in rows.items()], marker=marker).consume()
    for kind, pairs in links.items():
        a, b = LINKS[kind]
        tx.run(f"UNWIND $rows AS pair MATCH (a:{a} {{{LABELS[a]}:pair[0]}}), (b:{b} {{{LABELS[b]}:pair[1]}}) "
               f"MERGE (a)-[r:{kind}]->(b) SET r.sync=$marker", rows=list(map(list, pairs)), marker=marker).consume()
    tx.run("MATCH ()-[r]->() WHERE type(r) IN $types AND coalesce(r.sync,'') <> $m DELETE r",
           types=list(LINKS), m=marker).consume()
    tx.run("MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) AND coalesce(n.sync,'') <> $m DETACH DELETE n",
           labels=list(LABELS), m=marker).consume()
    tx.run("MATCH (n {sync:$m}) REMOVE n.sync", m=marker).consume()
    tx.run("MATCH ()-[r {sync:$m}]->() REMOVE r.sync", m=marker).consume()


def sync():
    from services.openalex import check_bundle
    tables = catalog()
    check_bundle(tables)
    nodes, links = projection(tables)
    from neo4j_layer.schema import create_schema
    with graph().session() as session:
        create_schema(session)
        session.execute_write(reconcile, nodes, links, uuid4().hex)
    return sum(map(len, nodes.values())), sum(map(len, links.values()))


def validate():
    from services.openalex import check_bundle
    tables = catalog()
    check_bundle(tables)
    nodes, links = projection(tables)
    with graph().session() as session:
        for label, rows in nodes.items():
            key = LABELS[label]
            records = list(session.run(f"MATCH (n:{label}) RETURN n.{key} AS id, properties(n) AS props"))
            actual = {r["id"]: r["props"] for r in records}
            if actual.keys() != rows.keys() or any(actual[i].get(k) != v for i, props in rows.items() for k, v in props.items()):
                raise ValueError(f"Nœuds divergents : {label}")
        for kind, pairs in links.items():
            a, b = LINKS[kind]
            actual = list(session.run(f"MATCH (a)-[:{kind}]->(b) RETURN a.{LABELS[a]}, b.{LABELS[b]}").values())
            if len(actual) != len(pairs) or set(map(tuple, actual)) != pairs:
                raise ValueError(f"Relations divergentes : {kind}")
    approved = [p for p in tables["publications"] if p["status"] == "approved"]
    return {"documents": {k: len(v) for k, v in tables.items()}, "nodes": {k: len(v) for k, v in nodes.items()},
            "relations": {k: len(v) for k, v in links.items()}, "missing_abstracts": sum(not p.get("abstract") for p in approved),
            "external_references": sum(len(set(p["references"]) - nodes["Publication"].keys()) for p in approved)}
