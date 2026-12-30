# Architecture de la plateforme d’analyse des publications scientifiques

**Problématique.** Comment identifier les publications influentes, les communautés scientifiques et les collaborations potentielles à partir des publications, de leurs auteurs et de leurs références ?

Un chercheur peut rechercher un article, lire son résumé, consulter ses citations et découvrir des partenaires à partir de ses propres travaux. Il peut aussi créer, consulter, modifier et supprimer ses contributions. L’administrateur gère le catalogue et valide les soumissions. Cette architecture décrit le système à réaliser. Les volumes et les résultats seront mesurés après l’import.

## 1. Architecture générale

```mermaid
flowchart TD
    OA["API OpenAlex"] --> IMP["Import Python et fichiers JSON"]
    IMP --> M[("MongoDB")]
    UI["Interface chercheur et administration"] --> DJ["Application Django"]
    DJ -->|"CRUD avec PyMongo"| M
    DJ -->|"Comptes et permissions"| SQL[("SQLite")]
    M --> SY["Synchronisation Python"]
    SY -->|"MERGE et mise à jour des liens"| N[("Neo4j")]
    DJ -->|"Requêtes Cypher"| N
    N -->|"Citations et coécritures"| ALG["Analyses avec NetworkX"]
    ALG -->|"Scores et communautés"| N
```

MongoDB conserve les notices de référence. Neo4j en représente les relations et reçoit les résultats des algorithmes. Les vues Django interrogent les deux bases via PyMongo et le pilote Python Neo4j. Les comptes, groupes, permissions et sessions Django peuvent utiliser SQLite. Le tableau de bord utilise les templates Django, Chart.js pour les indicateurs et Cytoscape.js pour l’exploration du réseau.

## 2. Constituer le jeu de démonstration

La source principale est OpenAlex. La collecte est automatique et produit des fichiers JSON que l’on peut réimporter pour reproduire la démonstration.

| Données | Source OpenAlex | Utilisation |
|---|---|---|
| Articles, résumés, années, DOI, mots-clés et références | `/works` | Notices MongoDB et réseau de citations |
| Auteurs et ordre de signature | `authorships` des travaux, puis `/authors` si nécessaire | Profils et coécritures |
| Affiliations | Institutions des signatures et `/institutions` | Liens entre chercheurs et institutions |
| Revues et conférences | Source du travail et `/sources` | Lieu de publication et filtre de recherche |
| Thématiques | Topics des travaux et `/topics` | Classification, description des communautés et recommandations |

1. Sélectionner un domaine cohérent, par exemple l’apprentissage automatique appliqué à l’imagerie médicale. Enregistrer les filtres et la date d’extraction.
2. Interroger les travaux par pages. Compléter la sélection avec une partie des publications référencées afin d’obtenir des citations internes au corpus.
3. Dédupliquer par identifiant OpenAlex, normaliser les DOI et reconstituer les résumés disponibles à partir de leur index inversé. Conserver une valeur absente lorsque la source ne fournit aucun résumé.
4. Exporter les quatre collections en JSON. Distinguer les identifiants OpenAlex des identifiants locaux attribués aux contributions saisies dans Django.
5. Importer par identifiant stable et produire un bilan des documents, des références externes, des coécritures et des citations internes.

| Mesure | Minimum imposé | Cible de démonstration |
|---|---:|---:|
| Documents MongoDB, toutes collections confondues | 1 000 | 1 000 à 2 000 publications, plus les collections associées |
| Nœuds Neo4j | 500 | 1 500 ou plus |
| Relations Neo4j | 1 500 | 5 000 ou plus |

## 3. Justifier le choix des modèles

| Besoin | Relationnel | MongoDB | Neo4j | Choix retenu |
|---|---|---|---|---|
| Lire et modifier une notice | Jointures entre publication, signatures et mots-clés | Lecture d’un document avec ses auteurs ordonnés et ses champs facultatifs | Reconstruction de la notice à partir du graphe | MongoDB |
| Rechercher et filtrer | Index SQL efficaces sur les critères structurés | Index composés et filtres sur champs imbriqués | Index de propriétés possibles | MongoDB, qui contient déjà la notice |
| Produire des statistiques descriptives | Agrégations et jointures SQL | Pipelines sur les notices et leurs tableaux | Agrégations adaptées aux voisinages | MongoDB pour les statistiques du catalogue |
| Suivre une chaîne de citations | Requête récursive sur une table d’association | Références à parcourir entre documents | Parcours orienté de profondeur variable | Neo4j |
| Détecter les communautés | Extraction des paires de coauteurs par jointure | Extraction des paires depuis les signatures imbriquées | Projection pondérée du réseau de coécriture | Neo4j et NetworkX |
| Recommander des collaborateurs | Jointures successives entre chercheurs, thèmes et coauteurs | Comparaison directe des listes thématiques | Combinaison de thèmes et de voisins à plusieurs sauts | Neo4j |
| Gérer les comptes | Tables et permissions intégrées au système d’authentification Django | Liaison possible par identifiant utilisateur | Le graphe scientifique contient les profils des chercheurs | Django ORM et SQLite |

## 4. Modéliser MongoDB

| Collection | Contenu principal | Imbrication ou référence |
|---|---|---|
| `publications` | Identifiant, titre, résumé, année, DOI, mots-clés, auteurs, lieu, thèmes, références, citations OpenAlex, source et statut | Imbriquer les mots-clés et les signatures avec nom, identifiant et ordre. Référencer le lieu, les thèmes et les travaux cités. |
| `researchers` | Identifiant, nom, ORCID, biographie, affiliations, intérêts et éventuel compte Django associé | Imbriquer les affiliations avec identifiant et nom de l’institution. Référencer les thèmes. |
| `venues` | Identifiant, nom, type, éditeur, ISSN et site si disponibles | Partager une seule fiche de revue ou de conférence entre les publications. |
| `fields` | Identifiant, libellé, description et éventuel parent | Référencer les sujets partagés et leur hiérarchie. |

Le nom signé et la position de l’auteur appartiennent à la notice. La biographie et les données de profil restent dans la fiche du chercheur. Pour une soumission locale, enregistrer également le compte propriétaire afin de contrôler le CRUD.

**Intégrité.** Créer un validateur `$jsonSchema` par collection et un index unique sur chaque identifiant métier. Valider les types, les champs obligatoires, les tableaux imbriqués et les statuts. Créer un index unique partiel sur les DOI normalisés renseignés et un index composé sur l’année et les thèmes. Le service Python contrôle l’existence des entités référencées et distingue les références bibliographiques externes.

## 5. Modéliser Neo4j

Le graphe comprend cinq catégories de nœuds et six types de relations.

```mermaid
flowchart TD
    R["Researcher"] -->|"AUTHORED"| P["Publication"]
    P -->|"CITES"| Q["Publication citée"]
    P -->|"PUBLISHED_IN"| V["Venue"]
    P -->|"BELONGS_TO"| F["Field"]
    R -->|"WORKS_IN"| I["Institution"]
    R -->|"INTERESTED_IN"| F
```

Construire les nœuds Institution à partir des affiliations identifiées dans MongoDB. Créer une contrainte d’unicité par catégorie et des index de recherche adaptés aux requêtes. Chaque relation CITES va de la publication citante vers la publication citée. Deux chercheurs reliés à une même publication par AUTHORED sont coauteurs. Le nombre de publications distinctes partagées donne le poids de leur collaboration.

## 6. Synchroniser les bases

| Commande Django à développer | Rôle |
|---|---|
| `python manage.py import_openalex` | Collecter les métadonnées, sauvegarder les JSON et alimenter MongoDB |
| `python manage.py sync_neo4j` | Construire ou actualiser le graphe à partir du catalogue validé |
| `python manage.py run_algorithms` | Recalculer PageRank et les communautés |
| `python manage.py validate_data` | Vérifier volumes, identifiants, références et cohérence des deux bases |

Synchroniser les nœuds par identifiant métier avant les relations. Utiliser `MERGE` pour l’identité et `SET` pour les propriétés modifiables.

```cypher
MERGE (r:Researcher {researcher_id: $id})
SET r.name = $name
```

```cypher
MATCH (r:Researcher {researcher_id: $researcher_id})
MATCH (p:Publication {publication_id: $publication_id})
MERGE (r)-[:AUTHORED]->(p)
```

À chaque synchronisation complète, comparer le graphe attendu au graphe existant. Retirer les liens devenus obsolètes et les nœuds du catalogue supprimés ou retirés. Par exemple, retirer un auteur d’une notice supprime son lien AUTHORED avec cette publication et conserve son profil. Vérifier que deux exécutions successives sur les mêmes données produisent les mêmes identifiants, propriétés et relations.

## 7. Répondre aux trois questions scientifiques

| Question | Calcul | Résultat présenté |
|---|---|---|
| Quelles publications sont influentes ? | Appliquer PageRank au graphe orienté CITES. Comparer au nombre de citations reçues dans le même corpus. | Classement avec titre, PageRank et citations internes. Afficher séparément le compteur global OpenAlex. |
| Quelles communautés scientifiques observe-t-on ? | Construire le réseau non orienté de coécriture, pondéré par le nombre de publications communes. Appliquer Louvain et extraire les thèmes dominants de chaque groupe. | Graphe coloré par communauté, membres, thèmes dominants et modularité. |
| Avec qui un chercheur pourrait-il collaborer ? | Extraire les thèmes, mots-clés et coauteurs de ses publications. Exclure son propre profil et ses coauteurs existants puis classer les candidats. | Liste de chercheurs avec des raisons vérifiables, par exemple deux thèmes communs et un coauteur partagé. |

Pour deux ensembles, la similarité de Jaccard est la taille de leur intersection divisée par celle de leur union. Deux chercheurs partageant deux thèmes sur quatre thèmes distincts ont donc une similarité de 0,5. Comparer le classement thématique seul à un score combiné expérimental de 50 % pour les thèmes, 30 % pour les mots-clés et 20 % pour les coauteurs. Lorsque les données sont insuffisantes, l’interface l’indique. Ce score exprime une proximité, pas une probabilité de collaboration.

## 8. Documenter les requêtes

Pour chaque requête, fournir la question métier, le code, les paramètres, un résultat obtenu sur le corpus et son interprétation.

| Nº | Requête MongoDB | Opérations à illustrer |
|---|---|---|
| M1 | Rechercher un article par titre | Index texte, `find`, `$text` |
| M2 | Filtrer les articles par année et thème | Filtre composé |
| M3 | Retrouver les publications d’un auteur | `authors.researcher_id` |
| M4 | Classer les publications par citations OpenAlex | `sort`, `limit` |
| M5 | Compter les publications par année | Pipeline avec `$group`, `$sort` |
| M6 | Classer les auteurs par nombre de publications | Pipeline avec `$unwind`, `$group` |
| M7 | Calculer les statistiques par revue | Pipeline avec `$lookup`, `$unwind`, `$group` |
| M8 | Produire les indicateurs du tableau de bord | Pipeline avec `$facet` pour calculer plusieurs distributions |

| Nº | Requête Cypher | Éléments à illustrer |
|---|---|---|
| C1 | Publications d’un chercheur et lieu éventuel | `MATCH`, `OPTIONAL MATCH` |
| C2 | Articles qui citent une publication donnée | Liens CITES entrants |
| C3 | Références d’une liste d’articles | `UNWIND` des identifiants, liens sortants |
| C4 | Publications les plus citées dans le corpus | `COUNT`, tri décroissant |
| C5 | Nombre de publications par chercheur | `COUNT(DISTINCT p)` |
| C6 | Paires de coauteurs et publications partagées | Motif de coécriture, `WITH`, `COLLECT` |
| C7 | Chercheurs partageant des thèmes | Thèmes communs et distincts |
| C8 | Plus court chemin de coécriture entre deux chercheurs | `shortestPath`, parcours borné via AUTHORED |
| C9 | Chaînes de citations de un à trois sauts | `[:CITES*1..3]` |
| C10 | Partenaires thématiquement proches avec un coauteur commun | Motif multi-sauts, `WHERE`, exclusion des collaborations existantes |

## 9. Application Django, pages et CRUD

| Page | Contenu et actions |
|---|---|
| Connexion et inscription | Authentification et association au profil chercheur |
| Tableau de bord | Indicateurs, évolution des publications, articles influents et suggestions |
| Explorer les publications | Recherche, filtres, tri et pagination |
| Fiche publication | Résumé, auteurs, mots-clés, DOI, références et citations |
| Annuaire des chercheurs | Recherche par nom, institution et domaine |
| Profil chercheur | Biographie, thèmes, publications et coauteurs |
| Mes publications | Création, lecture, modification, suppression et suivi de validation |
| Recommandations | Partenaires suggérés, thèmes et relations qui justifient le classement |
| Communautés | Réseau interactif, membres et thèmes d’une communauté |
| Administration | Gestion du catalogue, validation, import, synchronisation et contrôles |

Le chercheur peut modifier son profil et gérer ses propres soumissions. Le contrôle de propriété est effectué côté serveur à partir du compte connecté. La signature d’un article importé ne confère aucun droit de modification.

L’administrateur dispose du CRUD complet sur les publications, chercheurs, revues ou conférences et thématiques. Django Admin gère les comptes et permissions. Les collections accédées avec PyMongo nécessitent des vues et formulaires administratifs personnalisés.

**Cycle de publication.** Une contribution saisie entre dans MongoDB avec le statut « en attente ». L’administrateur peut l’approuver ou la rejeter. La synchronisation intègre les notices approuvées dans Neo4j. Après modification ou suppression, elle réconcilie les relations et permet d’actualiser les analyses.

## 10. Mesurer les performances

Conserver les contraintes d’intégrité pendant les essais. Faire varier uniquement l’index secondaire étudié. Exécuter la même requête sur le même corpus avant et après sa création, répéter les mesures et comparer le nombre de résultats.

**MongoDB.** Analyser un filtre par année et thématique avec `explain("executionStats")`, puis créer l’index composé et répéter l’essai.

```javascript
db.publications.find({ year: 2024, field_ids: "F001" }).explain("executionStats")
db.publications.createIndex({ year: 1, field_ids: 1 })
```

**Neo4j.** Exécuter la requête suivante avec PROFILE, créer l’index sur Publication(year), attendre sa disponibilité et relancer la même requête.

```cypher
PROFILE
MATCH (p:Publication {year: 2024})<-[:AUTHORED]-(r:Researcher)
RETURN r.name, p.title
```

| Base | Indicateurs à relever avant et après |
|---|---|
| MongoDB | Temps, résultats renvoyés, documents et clés examinés, COLLSCAN ou IXSCAN |
| Neo4j | Temps, lignes, accès à la base (DB Hits) et opérateurs du plan |

Expliquer les écarts à partir du plan observé et de la sélectivité du filtre.

## 11. Valider les résultats et analyser les limites

- **Volumes et intégrité.** Compter les documents par collection, les nœuds par catégorie et les relations par type. Tester un identifiant dupliqué et une notice invalide.
- **CRUD et synchronisation.** Créer, lire, modifier puis supprimer une publication de démonstration. Vérifier les permissions avec deux comptes distincts, puis comparer les données attendues aux nœuds et relations après chaque changement.
- **Influence.** Comparer les premiers rangs de PageRank aux citations internes et examiner un cas où les classements divergent. Le résultat dépend du périmètre du corpus et de l’ancienneté des articles.
- **Communautés.** Examiner la modularité, la taille des groupes et leurs thèmes dominants. Une communauté de coécriture décrit des collaborations observées.
- **Recommandations.** Construire les profils avec les travaux antérieurs à une date de coupure. Tester si les premières collaborations observées ensuite figurent dans les suggestions. Comparer les deux méthodes à l’aide de la proportion de suggestions correctes parmi les cinq premières.
- **Couverture.** Quantifier les résumés absents, les références hors corpus et les chercheurs ayant trop peu de publications pour recevoir des recommandations étayées.

## 12. Organisation du code et livrables

| Emplacement ou module | Responsabilité |
|---|---|
| `config/`, `accounts/` | Configuration Django, authentification et permissions |
| `publications/`, `researchers/`, `administration/` | Vues, formulaires et contrôles de propriété |
| `dashboard/`, `analytics/`, `recommendations/` | Présentation des analyses et exploration interactive |
| `database/` | Connexions, validateurs, index et contraintes |
| `services/` | Import OpenAlex, synchronisation et algorithmes |
| `core/management/commands/` | Commandes reproductibles d’import, de synchronisation et de validation |
| `data/`, `queries/` | Jeu JSON, huit requêtes MongoDB et dix requêtes Cypher documentées |
| `templates/`, `static/`, `tests/`, `docs/` | Interface, tests, résultats expérimentaux et rapport |

La démonstration réunit le jeu JSON réimportable, les quatre schémas MongoDB, les contraintes Neo4j, les 18 requêtes, l’application Django et les deux algorithmes. Le rapport présente les volumes réellement obtenus, le contrôle de synchronisation, les mesures avant et après indexation ainsi que l’interprétation des résultats scientifiques.

## Sources de données et documentation

- Catalogue scientifique, accès aux données et description des notices — [OpenAlex](https://openalex.org/), [API OpenAlex](https://help.openalex.org/api/), [publications](https://help.openalex.org/data/works/), [pagination](https://help.openalex.org/api/paging/).
- Modèles et langages de requêtes — [MongoDB](https://www.mongodb.com/docs/), [Neo4j et Cypher](https://neo4j.com/docs/).
- Application et analyses — [Django](https://docs.djangoproject.com/), [NetworkX](https://networkx.org/documentation/stable/), [Cytoscape.js](https://js.cytoscape.org/), [Chart.js](https://www.chartjs.org/docs/latest/).
