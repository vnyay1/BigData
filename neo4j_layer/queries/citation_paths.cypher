MATCH path = (source:Publication {publication_id: $source_id})-[:CITES*1..$max_hops]->(target:Publication)
WHERE target.publication_id = $target_id
RETURN [node IN nodes(path) | node.publication_id] AS publication_ids,
       length(path) AS hops
ORDER BY hops
LIMIT 1
