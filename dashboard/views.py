from django.http import JsonResponse
from django.shortcuts import render

from database.connections import graph, mongo


def health(request):
    mongo().command("ping")
    graph().verify_connectivity()
    return JsonResponse({"status": "ok"})


def dashboard(request):
    db = mongo()
    years = list(db.publications.aggregate([{"$match":{"status":"approved","year":{"$ne":None}}},
        {"$group":{"_id":"$year","total":{"$sum":1}}}, {"$sort":{"_id":1}}]))
    with graph().session() as session:
        top = session.run("MATCH (p:Publication) WHERE p.pagerank IS NOT NULL RETURN p.publication_id AS id, p.title AS title, "
                          "p.pagerank AS score, p.internal_citations AS internal, p.cited_by_count AS global_count "
                          "ORDER BY score DESC, id LIMIT 10").data()
    return render(request, "dashboard.html", dict(count=db.publications.count_documents({"status":"approved"}),
                  people=db.researchers.count_documents({}), years=[r["_id"] for r in years],
                  counts=[r["total"] for r in years], series=zip([r["_id"] for r in years],[r["total"] for r in years]), top=top))
