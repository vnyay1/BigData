MATCH (a:Researcher {researcher_id: $researcher_id})-[:INTERESTED_IN]->(f:Field)
MATCH (b:Researcher)-[:INTERESTED_IN]->(f)
WHERE b.researcher_id <> a.researcher_id
WITH b, count(DISTINCT f) AS shared_fields
WHERE shared_fields >= $minimum_shared_fields
RETURN b.researcher_id AS researcher_id, b.name AS name,
       shared_fields
ORDER BY shared_fields DESC, name
