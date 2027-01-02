MATCH (citing:Publication)-[:CITES]->(target:Publication {publication_id: $publication_id})
RETURN citing.publication_id AS publication_id, citing.title AS title,
       citing.year AS year, citing.citation_count AS citation_count
ORDER BY citing.year DESC, citing.title
