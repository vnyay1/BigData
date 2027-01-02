MATCH (r:Researcher)-[:AUTHORED]->(p:Publication)
WITH r, count(DISTINCT p) AS publication_count
ORDER BY publication_count DESC, r.name
LIMIT $limit
OPTIONAL MATCH (r)-[:AUTHORED]->(p:Publication)
WHERE p.pagerank IS NOT NULL
RETURN r.researcher_id AS researcher_id, r.name AS name,
       publication_count, max(p.pagerank) AS strongest_publication_pagerank
