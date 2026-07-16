# gpu-cli

CLI pour rechercher et télécharger des documents d'urbanisme (PLU, PLUi, PSMV, CC, SCoT, SUP) depuis le [Géoportail de l'Urbanisme](https://www.geoportail-urbanisme.gouv.fr/), au format archive CNIG (zip).

Tape un code INSEE ou un SIREN d'EPCI, choisis le document dans un tableau interactif, l'archive se télécharge.

![](./screenshot.png)

## Installation

Python ≥ 3.9. Depuis la racine du projet (**fortement conseillé dans un venv**) :

```bash
pip install .
```

En développement, installation éditable :

```bash
pip install -e .
```

La commande `gpu-cli` est ensuite disponible dans le PATH (du venv actif, le cas échéant). Les dépendances (`requests`, `rich`) sont installées automatiquement via le `pyproject.toml`.

## Usage

```bash
gpu-cli <code> [-t TYPE] [-o DIR] [--all]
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
gpu-cli 35238

# PLUi de la Métropole Aix-Marseille-Provence (un par territoire)
gpu-cli 200054807 -t PLUi

# Historique complet, téléchargement dans ~/data/plu
gpu-cli 35238 --all -o ~/data/plu
```

## Pourquoi la résolution INSEE → EPCI ?

Dans l'API du GPU, la recherche par `grid` porte **uniquement** sur ce maillage exact : les documents publiés sur un maillage englobant ne remontent pas. Or les PLUi sont publiés sur la partition de l'EPCI (SIREN), pas sur celle des communes membres. Interroger `grid=35238` ne renvoie donc que le PSMV de Rennes, jamais le PLUi de Rennes Métropole.

Quand le code saisi est un INSEE, le script résout automatiquement l'EPCI de rattachement via [geo.api.gouv.fr](https://geo.api.gouv.fr/) et interroge les deux partitions, puis fusionne et dédoublonne les résultats.

## APIs utilisées

| Endpoint | Rôle |
|---|---|
| `GET geoportail-urbanisme.gouv.fr/api/document?grid=<code>` | Liste des documents publiés sur une partition (paginée : `limit=1000`, boucle sur `page` ; filtre `status` côté serveur) |
| `GET geo.api.gouv.fr/communes/<insee>?fields=epci` | Résolution commune → SIREN de l'EPCI |
| `GET geoportail-urbanisme.gouv.fr/document/by-id/<id>/download-archive` | Téléchargement de l'archive CNIG |

Aucune clé d'API requise. Référence : [swagger de l'API GPU](https://www.geoportail-urbanisme.gouv.fr/api/swagger.yaml).
