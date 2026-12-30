from itertools import combinations

from database.connections import graph


def calculate(tx):
    import networkx as nx
    citations = nx.DiGraph()
    citations.add_nodes_from(sorted(r[0] for r in tx.run("MATCH (p:Publication) RETURN p.publication_id")))
    citations.add_edges_from(sorted(map(tuple, tx.run("MATCH (a)-[:CITES]->(b) RETURN a.publication_id,b.publication_id").values())))
    ranks = nx.pagerank(citations)
    authors = nx.Graph()
    authors.add_nodes_from(sorted(r[0] for r in tx.run("MATCH (r:Researcher) RETURN r.researcher_id")))
    for record in tx.run("MATCH (r)-[:AUTHORED]->(p) RETURN p.publication_id, collect(DISTINCT r.researcher_id) AS ids ORDER BY p.publication_id"):
        for a, b in combinations(sorted(record["ids"]), 2):
            weight = authors.get_edge_data(a, b, {}).get("weight", 0)
            authors.add_edge(a, b, weight=weight + 1)
    groups = nx.community.louvain_communities(authors, seed=42) if authors.number_of_edges() else [{a} for a in authors]
    modularity = nx.community.modularity(authors, groups, weight="weight") if authors.number_of_edges() else 0.0
    tx.run("UNWIND $rows AS x MATCH (p:Publication {publication_id:x.id}) SET p.pagerank=x.score, p.internal_citations=x.count",
           rows=[dict(id=p, score=s, count=citations.in_degree(p)) for p, s in ranks.items()]).consume()
    tx.run("UNWIND $rows AS x MATCH (r:Researcher {researcher_id:x.id}) SET r.community=x.group, r.modularity=$q",
           rows=[dict(id=r, group=i) for i, group in enumerate(sorted(groups, key=min), 1) for r in group], q=modularity).consume()
    return f"{len(ranks)} publications, {len(groups)} communautés, modularité {modularity:.4f}"


def analyze():
    with graph().session() as session:
        return session.execute_write(calculate)
