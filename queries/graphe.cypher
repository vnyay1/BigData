// Paramètres pour cypher-shell, à adapter au corpus.
:param auteur => 'demo-r1'
:param partenaire => 'demo-r4'
:param publication => 'demo-p1'
:param articles => ['demo-p3','demo-p4']

// C1. Travaux d’un chercheur, même si le lieu manque.
MATCH (:Researcher {researcher_id:$auteur})-[:AUTHORED]->(p)
OPTIONAL MATCH (p)-[:PUBLISHED_IN]->(v) RETURN p.title,v.name;

// C2. Quels travaux du corpus citent cet article ?
MATCH (p)-[:CITES]->(:Publication {publication_id:$publication}) RETURN p.title;

// C3. Références internes de plusieurs articles.
UNWIND $articles AS id MATCH (p:Publication {publication_id:id})-[:CITES]->(q) RETURN id,q.title;

// C4. Classement par nombre de citations entrantes, zéros inclus.
MATCH (p:Publication) OPTIONAL MATCH ()-[c:CITES]->(p)
RETURN p.title,count(c) AS citations ORDER BY citations DESC,p.title LIMIT 10;

// C5. Nombre de publications distinctes signées.
MATCH (r:Researcher) OPTIONAL MATCH (r)-[:AUTHORED]->(p)
RETURN r.name,count(DISTINCT p) AS total ORDER BY total DESC,r.name;

// C6. Quels travaux justifient chaque lien de coécriture ?
MATCH (a)-[:AUTHORED]->(p)<-[:AUTHORED]-(b) WHERE a.researcher_id<b.researcher_id
WITH a,b,collect(DISTINCT p.title) AS travaux RETURN a.name,b.name,travaux;

// C7. Thèmes partagés par deux chercheurs.
MATCH (a)-[:INTERESTED_IN]->(f)<-[:INTERESTED_IN]-(b) WHERE a.researcher_id<b.researcher_id
RETURN a.name,b.name,collect(DISTINCT f.name) AS themes;

// C8. Chaîne de coécriture la plus courte, au plus quatre publications intermédiaires.
MATCH (a:Researcher {researcher_id:$auteur}),(b:Researcher {researcher_id:$partenaire}),
      chemin=shortestPath((a)-[:AUTHORED*..8]-(b))
RETURN [n IN nodes(chemin) | coalesce(n.name,n.title)] AS etapes;

// C9. Chaînes dirigées de un à trois sauts depuis les articles sélectionnés.
UNWIND $articles AS id MATCH chemin=(:Publication {publication_id:id})-[:CITES*1..3]->(:Publication)
RETURN [p IN nodes(chemin) | p.publication_id] AS chaine;

// C10. Partenaires inédits avec coauteur et thème communs.
MATCH (a:Researcher {researcher_id:$auteur})-[:AUTHORED]->()<-[:AUTHORED]-(c)-[:AUTHORED]->()<-[:AUTHORED]-(b),
      (a)-[:INTERESTED_IN]->(f)<-[:INTERESTED_IN]-(b)
WHERE a<>b AND NOT EXISTS { MATCH (a)-[:AUTHORED]->()<-[:AUTHORED]-(b) }
RETURN b.name,collect(DISTINCT f.name) AS themes,collect(DISTINCT c.name) AS intermediaires;
