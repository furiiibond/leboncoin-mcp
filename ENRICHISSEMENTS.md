# Market Edition — extension du MCP Leboncoin

Extension sous Apache-2.0, conservant la licence et les outils d'origine.
Les fonctionnalités sont réimplémentées sans copier le code de BPiroga ou lbc-finder.

## Nouvel outil `search_market`

Mêmes filtres que `search_ads` (texte, catégorie, villes, départements, régions,
prix, type de vendeur, livraison, tri, URL exclusive).

| Paramètre | Valeur par défaut | Limites |
|---|---:|---|
| max_pages | 3 | 1–5 |
| max_ads | 100 | 1–200 |
| limit | 35 | 1–50 par page |
| page | 1 | Première page |
| delay_seconds | 2 | 2–15 secondes |
| output | ads | ads, summary, csv, json |

Exemple :

```json
{"text":"Sony A7 IV","price_max":1800,"max_pages":3,"output":"summary"}
```

Le résultat indique le total annoncé par Leboncoin, les pages consultées, la
raison de l'arrêt, la prochaine page éventuelle et les erreurs partielles.
Les annonces sont dédoublonnées par identifiant. Les statistiques (minimum,
maximum, moyenne, médiane, Q1, Q3) excluent les prix absents, nuls, négatifs
et non finis. Ce sont des prix affichés, pas des prix de vente réalisés.
Une page partiellement consommée peut être rejouée : dédoublonner côté client
entre appels et augmenter max_ads ou réduire limit pour avancer.

Les exports CSV (séparateur point-virgule, protection des cellules contre les
formules) et JSON sont retournés en mémoire, sans écrire sur le serveur.
Les recherches multipages sont séquentielles, espacées et sérialisées par
instance. Arrêt sans relance automatique en cas de blocage ou d'erreur.
Le verrou ne s'applique pas aux autres outils ni aux autres instances.

## Installation et validation

```bash
uv sync --locked
uv run pytest
docker compose up -d --build
```

Python 3.14 requis comme dans le projet d'origine. Endpoint local :
http://127.0.0.1:8000/mcp. Ne pas exposer sans authentification.
La bibliothèque Leboncoin est non officielle : respecter les conditions
d'utilisation et les restrictions d'accès. Aucune surveillance persistante,
alerte Telegram ni comparaison du neuf n'est intégrée dans cette version.
Les tests réels auprès de Leboncoin et la CI complète restent à valider.
