# Observatoire des publications scientifiques

Application Django pour explorer un catalogue scientifique, suivre les citations à l’intérieur d’un corpus et identifier des collaborations potentielles. Le premier parcours utilise six publications fictives. L’import OpenAlex permet ensuite de constituer et d’archiver un corpus réel. [Architecture détaillée](Docs/architecture_plateforme_scientifique.md)

Le composant Neo4j (modèle, contraintes, index, dix requêtes Cypher, algorithmes,
recommandations et interfaces) est décrit dans
[Docs/neo4j_component.md](Docs/neo4j_component.md).

## Démarrer en local

Installer Docker avec Docker Compose et démarrer le moteur Linux de Docker Desktop sous Windows. Exécuter les commandes à la racine du dépôt. La première construction télécharge les images, les dépendances Python et les bibliothèques graphiques.

Un fichier `.env` local avec des secrets générés est fourni dans cet espace de travail et ignoré par Git. Sur une nouvelle copie du projet, créer ce fichier avec `Copy-Item .env.example .env` sous PowerShell ou `cp .env.example .env` sous Linux, puis remplacer `DJANGO_SECRET_KEY` et `NEO4J_PASSWORD` par des valeurs aléatoires. Neo4j utilise le mot de passe lors de la création du volume. Conserver la même valeur lors des redémarrages.

```sh
docker compose up --build -d --wait
docker compose ps
```

Ouvrir [le tableau de bord](http://localhost:8000). Au premier démarrage, le catalogue est vide. L’application prépare automatiquement les tables Django, les validateurs et les index MongoDB. Le point [de vérification des connexions](http://localhost:8000/sante/) renvoie `{"status":"ok"}` si les deux bases répondent. Le port HTTP est configurable avec `WEB_PORT` dans `.env`.

### Si le téléchargement des images expire

Le projet télécharge MongoDB, Neo4j, Node et Python depuis les dépôts d’images officielles Docker sur Amazon ECR Public. La commande de démarrage reste la même. Pour utiliser Docker Hub sur un réseau où il est accessible, définir `IMAGE_REGISTRY=docker.io/library` dans `.env`. [Dépôt Neo4j sur ECR Public](https://gallery.ecr.aws/docker/library/neo4j)

Pour isoler une erreur réseau, exécuter `docker compose pull mongo` depuis le terminal qui lance le projet. Si ce téléchargement expire aussi sur `public.ecr.aws`, vérifier dans Docker Desktop les paramètres de proxy utilisés pour les téléchargements d’images. Sur un réseau qui impose un proxy, utiliser la configuration fournie par l’administrateur réseau, puis relancer le téléchargement. [Paramètres réseau de Docker Desktop](https://docs.docker.com/desktop/features/networking/)

### Charger la démonstration hors ligne

```sh
docker compose exec web python manage.py import_openalex --from-json data/demo
docker compose exec web python manage.py sync_neo4j
docker compose exec web python manage.py run_algorithms
docker compose exec web python manage.py validate_data
```

Sur des volumes neufs, le jeu fourni représente **14 documents, 16 nœuds et 47 relations**, dont 8 citations internes. Une référence est externe et un résumé manque volontairement. Ces totaux sont calculés à partir des fichiers JSON. La dernière commande compare les identifiants, les propriétés projetées et les liens au contenu réel de Neo4j. Pour vérifier la répétabilité, relancer les quatre commandes puis comparer les bilans.

Dans **Explorer les publications**, rechercher « contours ». La fiche *Mesurer la stabilité des contours* permet de retrouver les travaux qui la citent. Dans **Chercheurs**, ouvrir le profil d’Inès Morel puis ses collaborations suggérées. Le classement affiche les thèmes, mots-clés et coauteurs partagés. L’écran **Communautés** présente les groupes de coécriture obtenus après le calcul. Chart.js et Cytoscape.js sont servis par le conteneur.

### Tester une contribution et sa validation

1. Créer un compte depuis **Inscription**. Dans **Mes publications**, soumettre une notice. Elle apparaît dans l’espace de son propriétaire avec le statut `pending`.
2. Créer un administrateur avec `docker compose exec web python manage.py createsuperuser`. Se connecter avec ce compte, ouvrir **Catalogue**, puis approuver ou rejeter la soumission. Le menu **Comptes** ouvre Django Admin.
3. Relancer `sync_neo4j`, puis `run_algorithms` pour actualiser le graphe et les scores. Une modification par le propriétaire replace la notice en attente. Sa suppression est prise en compte à la prochaine synchronisation.

Le propriétaire est le compte Django qui a créé la contribution. Les signatures OpenAlex et la sélection d’un coauteur ne donnent aucun droit d’édition. L’administration du catalogue permet également de gérer les chercheurs, les lieux de publication et les thèmes. Les opérations de collecte et de calcul se lancent depuis les commandes Django.

## Collecter un corpus OpenAlex

Renseigner `OPENALEX_API_KEY` dans `.env`, puis recréer le service web pour lui transmettre la clé. La collecte demande un accès réseau. Les limites ci-dessous portent sur les articles trouvés par recherche et les références supplémentaires à récupérer.

```sh
docker compose up -d web
docker compose exec web python manage.py import_openalex --search "machine learning medical imaging" --limit 1000 --references 100 --output /exports/imagerie
docker compose exec web python manage.py sync_neo4j
docker compose exec web python manage.py run_algorithms
docker compose exec web python manage.py validate_data --require-minimums
```

Les quatre collections JSON et le manifeste daté se trouvent dans `exports/imagerie/` sur l’hôte. Choisir un répertoire de sortie différent pour conserver chaque extraction. Pour rejouer cette extraction, utiliser `import_openalex --from-json /exports/imagerie`, puis relancer la synchronisation et les calculs. Un import met à jour ou insère les identifiants présents dans les fichiers. Il conserve les autres notices du catalogue. Utiliser un déploiement vierge pour mesurer exclusivement le corpus OpenAlex.

Le contrôle optionnel `--require-minimums` exige 1 000 documents, 500 nœuds et 1 500 relations. Le jeu fictif sert aux essais fonctionnels. Les volumes, les performances et les résultats scientifiques du corpus OpenAlex sont à mesurer après la collecte réelle.

## Architecture et persistance

| Composant | Rôle | Persistance |
|---|---|---|
| Django, Gunicorn, SQLite | Interface, comptes, groupes et sessions | Volume `accounts` |
| MongoDB 7 | Notices, profils, lieux, thèmes et modération | Volume `catalog` |
| Neo4j 5.26 | Publications approuvées, citations, signatures, affiliations, scores et communautés | Volume `graph` |
| NetworkX | PageRank des citations orientées et Louvain sur les coécritures pondérées | Résultats écrits dans Neo4j |
| OpenAlex | Collecte paginée, reconstruction des résumés et normalisation des DOI | Répertoire hôte `exports/` |

Les trois services utilisent le réseau Compose. Seul Django publie un port sur l’interface locale. La synchronisation réconcilie les nœuds et les liens dans une transaction Neo4j. La projection exclut les références hors corpus. PageRank utilise uniquement les citations internes. Le compteur OpenAlex est présenté séparément lorsqu’il existe. Le score de recommandation combine trois similarités de Jaccard, avec 50 % pour les thèmes, 30 % pour les mots-clés et 20 % pour les coauteurs.

## Organisation du dépôt

| Emplacement | Contenu |
|---|---|
| `config/`, `accounts/` | Paramètres Django, routes, inscription et association au profil |
| `publications/`, `researchers/`, `administration/` | Consultation, contributions, profils et gestion du catalogue |
| `analytics/`, `dashboard/`, `recommendations/` | Communautés, indicateurs et suggestions |
| `database/`, `services/` | Connexions, quatre schémas MongoDB, import, projection et algorithmes |
| `core/management/commands/` | Commandes d’initialisation et de traitement |
| `data/demo/`, `queries/` | Corpus fictif réimportable et 18 requêtes commentées |
| `templates/`, `static/`, `tests/` | Interface, ressources et tests automatisés |
| `Dockerfile`, `compose.yaml`, `docker/` | Construction et démarrage |

## Vérifications et exploitation

```sh
docker compose config --quiet
docker compose exec web python manage.py check
docker compose exec web python manage.py test tests
docker compose logs --tail=100 web mongo neo4j
```

Les tests couvrent la normalisation OpenAlex, les références externes, les doublons, le retrait de publications ou de signatures, les exclusions des recommandations et les contrôles de propriété. Pour contrôler le stockage et le graphe en fonctionnement, exécuter aussi le parcours de démonstration et `validate_data`.

Les scripts ci-dessous utilisent les identifiants du jeu fictif. Sous PowerShell, depuis la racine du projet :

```powershell
Get-Content -Raw -Encoding UTF8 queries/catalogue.js | docker compose exec -T mongo mongosh --quiet science
Get-Content -Raw -Encoding UTF8 queries/graphe.cypher | docker compose exec -T neo4j sh -c 'cypher-shell -u neo4j -p "${NEO4J_AUTH#*/}"'
```

Pour arrêter les services en conservant les données, exécuter `docker compose down`. Pour reprendre, exécuter `docker compose up -d --wait`.
