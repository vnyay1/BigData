from django.shortcuts import render
from database.connections import graph


def communities(request):
    requested = request.GET.get("community", "").strip()
    with graph().session() as s:
        community_summaries = s.run(
            "MATCH (r:Researcher) WHERE r.community IS NOT NULL "
            "WITH r.community AS community, count(r) AS size "
            "OPTIONAL MATCH (member:Researcher {community: community})"
            "-[:AUTHORED]->(:Publication)-[:BELONGS_TO]->(f:Field) "
            "WITH community, size, collect(DISTINCT f.name) AS themes "
            "RETURN community, size, themes "
            "ORDER BY size DESC, community LIMIT 20"
        ).data()
        total_communities = s.run(
            "MATCH (r:Researcher) WHERE r.community IS NOT NULL "
            "RETURN count(DISTINCT r.community) AS total"
        ).single()["total"]
        selected = requested
        if not selected and community_summaries:
            selected = str(community_summaries[0]["community"])
        selected_id = int(selected) if selected.isdigit() else None
        members = []
        selected_themes = []
        selected_modularity = None
        edges = []
        if selected_id is not None:
            summary = s.run(
                "MATCH (r:Researcher {community: $community}) "
                "OPTIONAL MATCH (r)-[:AUTHORED]->(:Publication)-[:BELONGS_TO]->(f:Field) "
                "WITH count(DISTINCT r) AS size, collect(DISTINCT f.name) AS themes, "
                "max(r.modularity) AS modularity "
                "RETURN size, themes, modularity",
                community=selected_id,
            ).single()
            if summary:
                selected_themes = summary["themes"]
                selected_modularity = summary["modularity"]
            members = s.run(
                "MATCH (r:Researcher {community: $community}) "
                "OPTIONAL MATCH (r)-[:AUTHORED]->(:Publication)-[:BELONGS_TO]->(f:Field) "
                "WITH r, collect(DISTINCT f.name) AS themes "
                "RETURN r.researcher_id AS id, r.name AS name, themes "
                "ORDER BY r.name LIMIT 80",
                community=selected_id,
            ).data()
            member_ids = [r["id"] for r in members]
            edges = s.run(
                "MATCH (a:Researcher {community: $community})"
                "-[:AUTHORED]->(p:Publication)<-[:AUTHORED]-(b:Researcher {community: $community}) "
                "WHERE a.researcher_id < b.researcher_id "
                "AND a.researcher_id IN $member_ids AND b.researcher_id IN $member_ids "
                "RETURN a.researcher_id AS source, b.researcher_id AS target, "
                "count(DISTINCT p) AS weight "
                "ORDER BY weight DESC, source, target LIMIT 120",
                community=selected_id,
                member_ids=member_ids,
            ).data()
            edges = [
                edge for edge in edges
                if edge["source"] in member_ids and edge["target"] in member_ids
            ]
    elements = [
        {"data": {"id": r["id"], "name": r["name"], "community": selected_id}}
        for r in members
    ] + [{"data": edge} for edge in edges]
    return render(request, "communities.html", {
        "community_summaries": community_summaries,
        "total_communities": total_communities,
        "selected": selected_id,
        "selected_size": next((row["size"] for row in community_summaries if row["community"] == selected_id), len(members)),
        "selected_themes": selected_themes[:8],
        "selected_modularity": selected_modularity,
        "members": members,
        "elements": elements,
        "element_limit": 80,
    })


def citation_network(request):
    term = request.GET.get("q", "").strip()
    limit = request.GET.get("limit", "12")
    try:
        limit = max(1, min(30, int(limit)))
    except ValueError:
        limit = 12
    with graph().session() as session:
        if term:
            roots = session.run(
                "OPTIONAL MATCH (p:Publication) "
                "WHERE toLower(coalesce(p.title, '')) CONTAINS toLower($term) "
                "OR toLower(coalesce(p.doi, '')) CONTAINS toLower($term) "
                "OR EXISTS { MATCH (p)<-[:AUTHORED]-(r:Researcher) "
                "WHERE toLower(coalesce(r.name, '')) CONTAINS toLower($term) } "
                "WITH p WHERE p IS NOT NULL "
                "WITH p ORDER BY coalesce(p.citation_count, 0) DESC LIMIT $limit "
                "RETURN p.publication_id AS id",
                term=term, limit=limit,
            ).value()
        else:
            roots = session.run(
                "MATCH (p:Publication) "
                "RETURN p.publication_id AS id "
                "ORDER BY coalesce(p.citation_count, 0) DESC LIMIT $limit",
                limit=limit,
            ).value()
        elements = []
        edge_count = 0
        incoming_count = 0
        outgoing_count = 0
        if roots:
            rows = session.run(
                "MATCH (p:Publication) WHERE p.publication_id IN $roots "
                "OPTIONAL MATCH (p)-[:CITES]->(target:Publication) "
                "WHERE target.publication_id IN $roots "
                "RETURN p.publication_id AS source, target.publication_id AS target "
                "UNION "
                "MATCH (p:Publication) WHERE p.publication_id IN $roots "
                "OPTIONAL MATCH (source:Publication)-[:CITES]->(p) "
                "WHERE source.publication_id IN $roots "
                "RETURN source.publication_id AS source, p.publication_id AS target",
                roots=roots,
            ).data()
            edge_count = len(rows)
            incoming_count = session.run(
                "MATCH (source:Publication)-[:CITES]->(target:Publication) "
                "WHERE target.publication_id IN $roots "
                "AND source.publication_id IN $roots "
                "RETURN count(*) AS count",
                roots=roots,
            ).single()["count"]
            outgoing_count = incoming_count
            nodes = session.run(
                "MATCH (p:Publication) WHERE p.publication_id IN $roots "
                "RETURN p.publication_id AS id, p.title AS name,"
                " coalesce(p.citation_count, 0) AS citation_count",
                roots=roots,
            ).data()
            elements = [{"data": {"id": n["id"], "name": n["name"],
                                  "citation_count": n["citation_count"]}} for n in nodes]
            elements += [{"data": {"source": r["source"], "target": r["target"]}}
                         for r in rows if r["source"] and r["target"]]
        root_publications = []
        if roots:
            root_publications = session.run(
                "MATCH (p:Publication) WHERE p.publication_id IN $roots "
                "RETURN p.publication_id AS id, p.title AS title, p.year AS year, "
                "coalesce(p.citation_count, 0) AS citation_count, "
                "[(p)-[:CITES]->(target:Publication) WHERE target.publication_id IN $roots "
                "| target.publication_id] AS cited_ids, "
                "[(source:Publication)-[:CITES]->(p) WHERE source.publication_id IN $roots "
                "| source.publication_id] AS citing_ids "
                "ORDER BY citation_count DESC, title",
                roots=roots,
            ).data()
    return render(request, "citation_network.html", {
        "elements": elements,
        "root_publications": root_publications,
        "edge_count": edge_count,
        "limit": limit,
        "limit_options": (6, 12, 18, 24, 30),
        "term": term,
        "root_count": len(roots),
    })
