#!/usr/bin/env python3
"""gpu-dl : recherche et téléchargement de documents d'urbanisme du Géoportail de l'Urbanisme.

Usage :
    python gpu_dl.py 35238            # code INSEE (commune) — interroge aussi l'EPCI
    python gpu_dl.py 243500139        # SIREN d'un EPCI
    python gpu_dl.py 200054807 -t PLUi
    python gpu_dl.py 35238 -o ~/data/plu

Dépendances : pip install requests rich
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import requests
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TransferSpeedColumn,
)
from rich.prompt import Prompt
from rich.table import Table

GPU_API = "https://www.geoportail-urbanisme.gouv.fr"
GEO_API = "https://geo.api.gouv.fr"
TIMEOUT = 30

console = Console()


def fetch_documents(grid: str, status: str | None = None) -> list[dict]:
    """Interroge l'API document du GPU pour une partition donnée (INSEE ou SIREN).

    L'API pagine (20 par défaut, max 1000) : on boucle sur `page` jusqu'à
    épuisement. Le filtre `status` est appliqué côté serveur quand fourni.
    """
    docs: list[dict] = []
    page = 0
    while True:
        params: dict = {"grid": grid, "limit": 1000, "page": page}
        if status:
            params["status"] = status
        r = requests.get(f"{GPU_API}/api/document", params=params, timeout=TIMEOUT)
        r.raise_for_status()
        batch = r.json()
        docs += batch
        if len(batch) < 1000:
            return docs
        page += 1


def resolve_epci(insee: str) -> tuple[str, str] | None:
    """Code INSEE -> (SIREN, nom) de l'EPCI via geo.api.gouv.fr."""
    try:
        r = requests.get(
            f"{GEO_API}/communes/{insee}", params={"fields": "epci"}, timeout=TIMEOUT
        )
        r.raise_for_status()
        epci = r.json().get("epci")
        if epci:
            return epci["code"], epci["nom"]
    except requests.RequestException:
        pass
    return None


def collect(code: str, status: str | None = None) -> list[dict]:
    """Récupère les documents de la partition demandée.

    Si le code est un INSEE (5 caractères), interroge aussi la partition de
    l'EPCI : les PLUi y sont publiés, pas sur la commune.
    """
    docs = fetch_documents(code, status)
    if len(code) == 5:  # code INSEE
        epci = resolve_epci(code)
        if epci:
            siren, nom = epci
            console.print(f"[dim]EPCI de rattachement : {nom} ({siren})[/dim]")
            docs += fetch_documents(siren, status)
    # Dédoublonnage par id, tri par date de publication décroissante
    seen: dict[str, dict] = {d["id"]: d for d in docs}
    return sorted(
        seen.values(),
        key=lambda d: to_sortable(d.get("publicationDate") or ""),
        reverse=True,
    )


def to_sortable(fr_date: str) -> str:
    """'22/02/2024 10:46:39' -> '2024-02-22 10:46:39' (tri lexicographique)."""
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})(.*)", fr_date)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}{m.group(4)}" if m else ""


def show_table(docs: list[dict]) -> None:
    table = Table(title="Documents publiés sur le GPU", show_lines=False)
    table.add_column("#", justify="right", style="bold")
    table.add_column("Type", style="cyan")
    table.add_column("Nom")
    table.add_column("Partition", style="dim")
    table.add_column("Publié le")
    table.add_column("Statut")

    for i, d in enumerate(docs, start=1):
        status = d.get("status", "")
        style = {
            "document.production": "green",
            "document.deleted": "red",
        }.get(status, "yellow")
        table.add_row(
            str(i),
            d.get("type", ""),
            d.get("originalName", d.get("name", "")),
            f"{d['grid']['name']} ({d['grid']['title']})" if d.get("grid") else "",
            (d.get("publicationDate") or "").split(" ")[0],
            f"[{style}]{status.removeprefix('document.')}[/{style}]",
        )
    console.print(table)


def pick(docs: list[dict]) -> dict | None:
    choices = [str(i) for i in range(1, len(docs) + 1)] + ["q"]
    answer = Prompt.ask("Numéro du document à télécharger ([b]q[/b] pour quitter)", choices=choices, show_choices=False)
    if answer == "q":
        return None
    return docs[int(answer) - 1]


def download(doc: dict, outdir: Path) -> Path:
    url = f"{GPU_API}/document/by-id/{doc['id']}/download-archive"
    outdir.mkdir(parents=True, exist_ok=True)
    dest = outdir / f"{doc.get('originalName', doc['id'])}.zip"

    with requests.get(url, stream=True, timeout=TIMEOUT) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length", 0)) or None
        with Progress(
            "[progress.description]{task.description}",
            BarColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(dest.name, total=total)
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 16):
                    f.write(chunk)
                    progress.update(task, advance=len(chunk))
    return dest


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="gpu-dl",
        description="Télécharge un document d'urbanisme (archive CNIG) depuis le GPU.",
    )
    parser.add_argument("code", help="Code INSEE (commune) ou SIREN (EPCI)")
    parser.add_argument("-t", "--type", help="Filtrer par type (PLU, PLUi, PSMV, CC, SCoT, SUP...)")
    parser.add_argument("-o", "--output", type=Path, default=Path("."), help="Répertoire de sortie (défaut : .)")
    parser.add_argument("--all", action="store_true", help="Inclure les documents supprimés/archivés")
    args = parser.parse_args()

    try:
        docs = collect(args.code, status=None if args.all else "document.production")
    except requests.RequestException as exc:
        console.print(f"[red]Erreur API : {exc}[/red]")
        return 1

    if args.type:
        docs = [d for d in docs if d.get("type", "").lower() == args.type.lower()]

    if not docs:
        console.print("[yellow]Aucun document trouvé pour cette partition.[/yellow]")
        return 1

    show_table(docs)
    doc = pick(docs)
    if doc is None:
        return 0

    try:
        dest = download(doc, args.output)
    except requests.RequestException as exc:
        console.print(f"[red]Erreur de téléchargement : {exc}[/red]")
        return 1

    console.print(f"[green]OK :[/green] {dest.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())