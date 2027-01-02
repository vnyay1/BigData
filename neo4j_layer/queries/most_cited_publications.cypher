MATCH (p:Publication)
WITH p ORDER BY coalesce(p.citation_count, 0) DESC, p.title
LIMIT $limit
OPTIONAL MATCH (p)<-[:AUTHORED]- (r:Researcher)
RETURN p.publication_id AS publication_id, p.title AS title,
       p.citation_count AS citation_count, collect(DISTINCT r.name) AS authors
