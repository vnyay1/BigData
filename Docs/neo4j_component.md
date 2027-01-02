# Composant Neo4j

## Architecture

Le catalogue MongoDB reste la source opérationnelle importée depuis OpenAlex. Le
composant Neo4j synchronise les données approuvées dans un graphe avec les
identifiants métier MongoDB/Neo4j. Les contraintes et index sont définis dans
`neo4j_layer/schema.py`; la projection et la reconciliation sont dans
`services/graph.py`.

Les scripts Cypher paramétrés des dix analyses requises sont dans
`neo4j_layer/queries/`. Ils doivent être exécutés avec les paramètres indiqués
dans le tableau ci-dessous.

## Modèle

Les cinq catégories de nœuds sont `Researcher`, `Publication`, `Venue`, `Field`
et `Institution`. Les identifiants métier sont respectivement
`researcher_id`, `publication_id`, `venue_id`, `field_id` et
`institution_id`.

- `Researcher -> AUTHORED -> Publication`: relie un auteur à une œuvre.
- `Publication -> CITES -> Publication`: encode la direction citationnelle.
- `Publication -> PUBLISHED_IN -> Venue`: indique le lieu de publication.
- `Researcher -> INTERESTED_IN -> Field`: décrit les thématiques déclarées.
- `Researcher -> WORKS_IN -> Institution`: décrit l'affiliation.

Une collaboration n'est pas dupliquée par une relation stockée. Elle est
dérivée de deux chercheurs reliés à une même publication.

## Contraintes et index

Les cinq contraintes d'unicité utilisent des noms stables. Les index couvrent
les recherches courantes sur les noms, titres, années, citations, lieux,
domaines et institutions. `sync_neo4j` initialise ce schéma avant chaque
synchronisation.

## Dix requêtes requises

| # | Fichier | Objectif | Paramètres |
|---|---|---|---|
| 1 | `publications_by_researcher.cypher` | Publications d'un chercheur | `researcher_id` |
| 2 | `most_cited_publications.cypher` | Classement des publications les plus citées | `limit` |
| 3 | `publications_citing.cypher` | Publications qui citent une œuvre | `publication_id` |
| 4 | `references_of_publication.cypher` | Références d'une œuvre | `publication_id` |
| 5 | `most_productive_researchers.cypher` | Chercheurs les plus productifs | `limit` |
| 6 | `coauthors.cypher` | Paires de coauteurs et volumes de publications communes | aucun |
| 7 | `similar_topics.cypher` | Chercheurs partageant des domaines | `researcher_id`, `minimum_shared_fields` |
| 8 | `researcher_paths.cypher` | Plus court chemin entre deux chercheurs | `source_id`, `target_id` |
| 9 | `citation_paths.cypher` | Chemin citationnel entre deux publications | `source_id`, `target_id`, `max_hops` |
| 10 | `strong_collaboration_groups.cypher` | Liens forts de coécriture | `minimum_shared_publications` |

Les requêtes utilisent `MATCH`, `OPTIONAL MATCH`, `WHERE`, `WITH`, `UNWIND`,
`COLLECT`, l'agrégation, les chemins à longueur variable et des motifs complexes.
Les résultats sont utilisés pour explorer l'influence, les communautés et les
collaborations potentielles.

## Algorithmes

`run_algorithms` construit un graphe NetworkX dirigé pour PageRank et un graphe
non dirigé pondéré pour Louvain. Les arêtes de coécriture sont pondérées par le
nombre de publications communes. Ces calculs sont écrits sur les nœuds
Publication (`pagerank`, `internal_citations`) et Researcher (`community`,
`modularity`). Le plugin Neo4j Graph Data Science n'est pas requis.

PageRank mesure le rôle d'une publication dans le réseau de citations; le
nombre brut de citations mesure uniquement les liens entrants. Louvain privilégie
les liens de coécriture pondérés, tandis qu'un regroupement par thèmes peut
ignorer les collaborations réelles. Les résultats dépendent du périmètre du
catalogue et peuvent être instables sur un petit graphe.

### Comparaison explicite des approches

| Objectif | Approche A | Approche B | Résultat attendu |
|---|---|---|---|
| Influence des publications | PageRank sur le graphe dirigé `CITES` | Classement par `citation_count` | PageRank peut récompenser une publication citée par des œuvres elles-mêmes influentes; le compteur brut ne tient compte que des liens entrants directs. |
| Communautés scientifiques | Louvain sur un graphe pondéré de coécriture | Regroupement simple par thèmes déclarés | Louvain révèle les collaborations effectivement observées; le regroupement thématique peut fusionner des chercheurs qui ne collaborent jamais ou séparer des chercheurs partageant plusieurs thèmes. |
| Recommandations | Jaccard combiné thèmes/mots-clés/coauteurs | Voisinage dans le graphe de coécriture | Jaccard compare des profils; le graphe peut identifier des voisins proches ou des chercheurs reliés par des collaborateurs communs. |

Les différences sont attendues: PageRank est récursif et sensible à la structure
globale du graphe, alors que `citation_count` est une mesure locale. Louvain
optimise la modularité des liens de coécriture pondérés, alors qu'un
regroupement thématique utilise des attributs déclarés et ne mesure pas la
coécriture. Les recommandations Jaccard sont explicables mais peuvent manquer
des relations indirectes, tandis que le voisinage graph-based peut proposer des
personnes sans thème partagé direct.

Pour présenter la comparaison, conserver les trois éléments suivants:

1. La liste des paramètres et du périmètre du corpus.
2. Les deux classements ou partitions sur exactement le même corpus.
3. Les différences observées et leurs limites, sans présenter une approche comme
   systématiquement supérieure.

## Recommandations

Les recommandations combinent Jaccard thématique, mots-clés et voisins de
coécriture. Elles excluent les collaborateurs existants et proposent les raisons
de chaque score. Une seconde approche graph-based est disponible dans
`graph_suggestions`: elle privilégie les candidats reliés à la cible par des
collaborateurs communs, sans exiger un thème déclaré partagé. Le moteur Jaccard
reste intégré à la page de recommandations.

## Volume et validation

Le seuil de l'assignation est de 500 nœuds et 1500 relations. Le jeu de
démonstration local ne remplit pas ces seuils; il sert uniquement à valider le
pipeline.

Le corpus OpenAlex collecté et vérifié le 1er janvier 2027 contient 1 100
publications approuvées. La base Neo4j contient 6 736 nœuds et 23 733 relations.
Le détail est:

| Catégorie | Nombre |
|---|---:|
| Publications | 1 100 |
| Chercheurs | 3 504 |
| Lieux | 631 |
| Domaines | 283 |
| Institutions | 1 218 |
| AUTHORED | 3 946 |
| CITES | 907 |
| PUBLISHED_IN | 1 060 |
| BELONGS_TO | 3 297 |
| WORKS_IN | 3 620 |
| INTERESTED_IN | 10 903 |

Les seuils sont donc satisfaits dans la base synchronisée. Les 40 157 références
externes présentes dans OpenAlex ne sont pas importées comme nœuds lorsqu'elles
n'appartiennent pas au corpus choisi.

`python manage.py validate_data --require-minimums` vérifie les données
MongoDB, les projections prévues et les seuils minimums du rapport. Les comptes
Neo4j réels doivent être capturés avec une session administrateur et une requête
de comptage exécutée sur la base synchronisée.

## Performance

La mesure fiable exige `PROFILE` sur des requêtes représentatives avant et
après la création des index, avec le même jeu de données et les mêmes paramètres.
Ce dépôt ne fabrique pas ces mesures. Avant une soumission, enregistrer pour
chaque requête le temps d'exécution, les accès à la base, les lignes produites
et les opérateurs observés dans Neo4j.

## Exécution

```sh
docker compose up --build -d --wait
docker compose exec web python manage.py import_openalex --from-json data/demo
docker compose exec web python manage.py sync_neo4j
docker compose exec web python manage.py run_algorithms
docker compose exec web python manage.py validate_data
```

Pour une donnée réelle, remplacer l'import JSON par la commande OpenAlex
documentée dans `README.md`, puis relancer synchronisation, algorithmes et
validation.
