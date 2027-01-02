MATCH (a:Researcher)-[:AUTHORED]->(p:Publication)<-[:AUTHORED]-(b:Researcher)
WHERE a.researcher_id < b.researcher_id
WITH a, b, count(DISTINCT p) AS shared_publications
WHERE shared_publications >= $minimum_shared_publications
MATCH (a)-[:AUTHORED]->(pa:Publication)<-[:AUTHORED]-(b)
WITH a, b, shared_publications, collect(DISTINCT pa.publication_id) AS shared_publication_ids
RETURN a.researcher_id AS researcher_a, b.researcher_id AS researcher_b,
       shared_publications, shared_publication_ids
ORDER BY shared_publications DESC
