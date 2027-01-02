from itertools import combinations

from database.connections import graph


def build_graph_models(citation_edges, authorships, publication_ids=None, researcher_ids=None):
    import networkx as nx

    citations = nx.DiGraph()
    citations.add_edges_from(citation_edges)
    citations.add_nodes_from(publication_ids or [])
    ranks = nx.pagerank(citations)

    authors = nx.Graph()
    for ids in authorships:
        for author in ids:
            authors.add_node(author)
        for a, b in combinations(sorted(ids), 2):
            weight = authors.get_edge_data(a, b, {}).get("weight", 0)
            authors.add_edge(a, b, weight=weight + 1)
    authors.add_nodes_from(researcher_ids or [])
    groups = (
        nx.community.louvain_communities(authors, seed=42)
        if authors.number_of_edges()
        else [{author} for author in authors]
    )
    modularity = (
        nx.community.modularity(authors, groups, weight="weight")
        if authors.number_of_edges()
        else 0.0
    )
    return citations, ranks, authors, groups, modularity


def calculate(tx):
    citation_edges = sorted(map(tuple, tx.run(
        "MATCH (a:Publication)-[:CITES]->(b:Publication) "
        "RETURN a.publication_id,b.publication_id"
    ).values()))
    authorships = [
        record["ids"] for record in tx.run(
            "MATCH (r:Researcher)-[:AUTHORED]->(p:Publication) "
            "RETURN p.publication_id, collect(DISTINCT r.researcher_id) AS ids "
            "ORDER BY p.publication_id"
        )
    ]
    publication_ids = [r[0] for r in tx.run(
        "MATCH (p:Publication) RETURN p.publication_id"
    )]
    researcher_ids = [r[0] for r in tx.run(
        "MATCH (r:Researcher) RETURN r.researcher_id"
    )]

    citations, ranks, authors, groups, modularity = build_graph_models(
        citation_edges, authorships, publication_ids, researcher_ids
    )
    tx.run("UNWIND $rows AS x MATCH (p:Publication {publication_id:x.id}) SET p.pagerank=x.score, p.internal_citations=x.count",
           rows=[dict(id=p, score=s, count=citations.in_degree(p)) for p, s in ranks.items()]).consume()
    tx.run("UNWIND $rows AS x MATCH (r:Researcher {researcher_id:x.id}) SET r.community=x.group, r.modularity=$q",
           rows=[dict(id=r, group=i) for i, group in enumerate(sorted(groups, key=min), 1) for r in group], q=modularity).consume()
    return f"{len(ranks)} publications, {len(groups)} communautés, modularité {modularity:.4f}"


def analyze():
    with graph().session() as session:
        return session.execute_write(calculate)
