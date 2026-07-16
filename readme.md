# GPU CLI

CLI pour rechercher et télécharger des documents d'urbanisme (PLU, PLUi, PSMV, CC, SCoT, SUP) depuis le [Géoportail de l'Urbanisme](https://www.geoportail-urbanisme.gouv.fr/), au format archive CNIG (zip).

Tape un code INSEE ou un SIREN d'EPCI, choisis le document dans un tableau interactif, l'archive se télécharge.


## Installation

```bash
pip install requests rich
```

Python ≥ 3.9 (utilise `str.removeprefix`).

## Usage

```bash
python gpu-cli.py <code> [-t TYPE] [-o DIR] [--all]
```

| Argument | Description |
|---|---|
| `code` | Code INSEE d'une commune (5 caractères) ou SIREN d'un EPCI (9 chiffres) |
| `-t, --type` | Filtrer par type de document : `PLU`, `PLUi`, `POS`, `CC`, `PSMV`, `SCoT`, `SUP` |
| `-o, --output` | Répertoire de sortie (défaut : répertoire courant) |
| `--all` | Inclure les documents supprimés/archivés (par défaut, seuls les documents en production sont listés) |

### Exemples

```bash
# Tous les documents en vigueur couvrant Rennes (commune + EPCI)
python gpu-cli.py 35238

# PLUi de la Métropole Aix-Marseille-Provence
python gpu-cli.py 200054807 -t PLUi

# Historique complet, téléchargement dans ~/data/plu
python gpu-cli.py 35238 --all -o ~/data/plu
```

## Pourquoi la résolution INSEE → EPCI ?

Dans l'API du GPU, la recherche par `grid` porte **uniquement** sur ce maillage exact : les documents publiés sur un maillage englobant ne remontent pas. Or les PLUi sont publiés sur la partition de l'EPCI (SIREN), pas sur celle des communes membres. Interroger `grid=35238` ne renvoie donc que le PSMV de Rennes, jamais le PLUi de Rennes Métropole.

Quand le code saisi est un INSEE, le script résout automatiquement l'EPCI de rattachement via [geo.api.gouv.fr](https://geo.api.gouv.fr/) et interroge les deux partitions, puis fusionne et dédoublonne les résultats.

## APIs utilisées

| Endpoint | Rôle |
|---|---|
| `GET geoportail-urbanisme.gouv.fr/api/document?grid=<code>` | Liste des documents publiés sur une partition |
| `GET geo.api.gouv.fr/communes/<insee>?fields=epci` | Résolution commune → SIREN de l'EPCI |
| `GET geoportail-urbanisme.gouv.fr/document/by-id/<id>/download-archive` | Téléchargement de l'archive CNIG |

Aucune clé d'API requise.

## Limites connues

- La Métropole Aix-Marseille-Provence publie ses PLUi **par territoire** : les partitions peuvent être suffixées et ne pas remonter avec le SIREN seul.
- Les SUP ont des syntaxes de partition variables (`<gestionnaire>_SUP_<dept>_<catégorie>`) ; la recherche par SIREN/INSEE ne les couvre que partiellement.
- Le contenu de l'archive suit le standard CNIG (shapefiles + pièces écrites PDF). Pour du zonage en GeoJSON/GPKG propre, préférer les portails open data des collectivités quand ils existent (ex. data.rennesmetropole.fr).
