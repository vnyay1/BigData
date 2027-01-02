MATCH (source:Publication {publication_id: $publication_id})-[:CITES]->(reference:Publication)
RETURN reference.publication_id AS publication_id, reference.title AS title,
       reference.year AS year, reference.citation_count AS citation_count
ORDER BY reference.year DESC, reference.title
