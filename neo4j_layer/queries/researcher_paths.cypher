MATCH path = shortestPath(
  (a:Researcher {researcher_id: $source_id})-[*..6]-(b:Researcher {researcher_id: $target_id})
)
UNWIND relationships(path) AS relationship
WITH path, collect(type(relationship)) AS relationship_types
RETURN [node IN nodes(path) | {id: coalesce(node.researcher_id, node.publication_id),
                              label: head(labels(node)), name: coalesce(node.name, node.title)}] AS path_nodes,
       relationship_types
