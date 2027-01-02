MATCH (r:Researcher {researcher_id: $researcher_id})-[:AUTHORED]->(p:Publication)
OPTIONAL MATCH (p)-[:PUBLISHED_IN]->(v:Venue)
RETURN p.publication_id AS publication_id, p.title AS title, p.year AS year,
       p.citation_count AS citation_count, v.name AS venue
ORDER BY p.year DESC, p.title
