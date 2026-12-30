from django.shortcuts import render
from database.connections import graph


def communities(request):
    with graph().session() as s:
        rows = s.run("MATCH (r:Researcher) WHERE r.community IS NOT NULL OPTIONAL MATCH (r)-[:AUTHORED]->(:Publication)-[:BELONGS_TO]->(f) "
                     "RETURN r.researcher_id AS id,r.name AS name,r.community AS community,r.modularity AS modularity,collect(f.name) AS themes "
                     "ORDER BY community,name").data()
        edges = s.run("MATCH (a:Researcher)-[:AUTHORED]->(p)<-[:AUTHORED]-(b:Researcher) WHERE a.researcher_id<b.researcher_id "
                      "AND a.community IS NOT NULL AND b.community IS NOT NULL RETURN a.researcher_id AS source,b.researcher_id AS target,count(DISTINCT p) AS weight").data()
    from collections import Counter
    groups = {}
    for r in rows:
        group = groups.setdefault(r["community"], {"members":[], "themes":Counter()})
        group["members"].append(r)
        group["themes"].update(r["themes"])
    for group in groups.values():
        group["themes"] = group["themes"].most_common(3)
    elements = [{"data": {"id":r["id"], "name":r["name"], "community":r["community"]}} for r in rows] + [{"data":e} for e in edges]
    return render(request, "communities.html", dict(groups=groups, elements=elements, modularity=rows[0]["modularity"] if rows else None))
