from django.http import JsonResponse
from django.shortcuts import render

from database.connections import graph, mongo


def health(request):
    mongo().command("ping")
    graph().verify_connectivity()
    return JsonResponse({"status": "ok"})


def landing(request):
    with graph().session() as session:
        counts = session.run(
            "OPTIONAL MATCH (r:Researcher) WITH count(DISTINCT r) AS researchers "
            "OPTIONAL MATCH (p:Publication) WITH researchers, count(DISTINCT p) AS publications "
            "OPTIONAL MATCH (i:Institution) "
            "RETURN researchers, publications, count(DISTINCT i) AS institutions"
        ).single()
        relationships = session.run("MATCH ()-[r]->() RETURN count(r) AS relationships").single()
    return render(request, "landing.html", {
        "researchers": counts["researchers"] if counts else 0,
        "publications": counts["publications"] if counts else 0,
        "institutions": counts["institutions"] if counts else 0,
        "relationships": relationships["relationships"] if relationships else 0,
    })


def dashboard(request):
    db = mongo()
    years = list(db.publications.aggregate([{"$match":{"status":"approved","year":{"$ne":None}}},
        {"$group":{"_id":"$year","total":{"$sum":1}}}, {"$sort":{"_id":1}}]))
    with graph().session() as session:
        graph_counts = session.run(
            "OPTIONAL MATCH (r:Researcher) WITH count(DISTINCT r) AS researchers "
            "OPTIONAL MATCH (p:Publication) WITH researchers, count(DISTINCT p) AS publications "
            "OPTIONAL MATCH (v:Venue) WITH researchers, publications, count(DISTINCT v) AS venues "
            "OPTIONAL MATCH (f:Field) WITH researchers, publications, venues, count(DISTINCT f) AS fields "
            "OPTIONAL MATCH (i:Institution) "
            "RETURN researchers, publications, venues, fields, count(DISTINCT i) AS institutions"
        ).single()
        top = session.run("MATCH (p:Publication) WHERE p.pagerank IS NOT NULL RETURN p.publication_id AS id, p.title AS title, "
                          "p.pagerank AS score, p.internal_citations AS internal, p.citation_count AS global_count "
                          "ORDER BY score DESC, id LIMIT 10").data()
        productive = session.run(
            "MATCH (r:Researcher)-[:AUTHORED]->(p:Publication) "
            "WITH r, count(DISTINCT p) AS publications "
            "RETURN r.researcher_id AS id, r.name AS name, publications "
            "ORDER BY publications DESC, name LIMIT 8"
        ).data()
        communities = session.run(
            "MATCH (r:Researcher) WHERE r.community IS NOT NULL "
            "RETURN count(DISTINCT r.community) AS community_count"
        ).single()
        collaboration_edges = session.run(
            "MATCH (a:Researcher)-[:AUTHORED]->(p:Publication)<-[:AUTHORED]-(b:Researcher) "
            "WHERE a.researcher_id < b.researcher_id "
            "RETURN count(DISTINCT p) AS shared_publications"
        ).single()
    graph_counts = graph_counts.data() if graph_counts else {}
    return render(request, "dashboard.html", dict(count=graph_counts.get("publications", 0),
                  people=graph_counts.get("researchers", 0), venues=graph_counts.get("venues", 0),
                  fields=graph_counts.get("fields", 0), institutions=graph_counts.get("institutions", 0),
                  years=[r["_id"] for r in years],
                  counts=[r["total"] for r in years], series=zip([r["_id"] for r in years],[r["total"] for r in years]),
                  top=top, productive=productive,
                  community_count=communities["community_count"] if communities else 0,
                  shared_publications=collaboration_edges["shared_publications"] if collaboration_edges else 0))
