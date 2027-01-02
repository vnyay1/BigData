MATCH (a:Researcher)-[:AUTHORED]->(p:Publication)<-[:AUTHORED]-(b:Researcher)
WHERE a.researcher_id < b.researcher_id
RETURN a.researcher_id AS researcher_a, a.name AS researcher_a_name,
       b.researcher_id AS researcher_b, b.name AS researcher_b_name,
       count(DISTINCT p) AS shared_publications
ORDER BY shared_publications DESC, researcher_a_name, researcher_b_name
