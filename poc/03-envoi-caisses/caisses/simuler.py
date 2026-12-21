"""Rejoue ce que chaque caisse produit, à partir des échantillons du client.

Le client décrit le mode de sortie de chaque solution (cartographie §3.1), pas le schéma exact.
Le CSV de Bel-Air, de Grand Large et du Marché est celui du client, découpé par jour.
La base BETAPOS (SQLite à la place de SQL Server) et le XML GAMMASOFT sont des reconstitutions.
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path

DONNEES = Path(os.environ.get("VIBRO_DATA", "/data"))

# fichier, séparateur, colonne de la date, format de la date
CSV_JOURNALIERS = {
    "MAG_BELAIR": ("ventes-bel-air.csv", b";", 2, "%d/%m/%Y"),
    "GL-07": ("ventes-grand-large.csv", b"|", 2, "%d/%m/%y"),
    "marche": ("ventes-le-marche.csv", b";", 1, "%d-%m-%Y"),
}


@lru_cache
def _csv_par_jour(code: str) -> tuple[bytes, dict[bytes, list[bytes]]]:
    """Découpe en octets : l'encodage d'origine n'est jamais interprété."""
    fichier, sep, col, _ = CSV_JOURNALIERS[code]
    entete, *lignes = (DONNEES / fichier).read_bytes().splitlines(keepends=True)
    jours: dict[bytes, list[bytes]] = defaultdict(list)
    for ligne in lignes:
        jours[ligne.split(sep)[col]].append(ligne)
    return entete, jours


def csv_du_jour(code: str, jour: date) -> bytes:
    entete, jours = _csv_par_jour(code)
    return entete + b"".join(jours.get(jour.strftime(CSV_JOURNALIERS[code][3]).encode(), []))


def deposer_csv(code: str, dossier: Path, jour: date, age: int = 3600) -> Path:
    """Export nocturne sur le partage réseau. Un jour fermé donne un fichier avec l'en-tête seul."""
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"VENTES_{jour:%Y%m%d}.csv"
    chemin.write_bytes(csv_du_jour(code, jour))
    vieillir(chemin, age)
    return chemin


def vieillir(chemin: Path, age: int) -> None:
    instant = time.time() - age
    os.utime(chemin, (instant, instant))


def creer_base_betapos(base: Path) -> Path:
    base.parent.mkdir(parents=True, exist_ok=True)
    cnx = sqlite3.connect(base)
    cnx.execute(
        "CREATE TABLE LigneVente (num INTEGER PRIMARY KEY, id_ticket, code_magasin, horodatage, caisse, vendeur,"
        " code_article, designation, quantite, prix, remise_euros, montant, reglement, carte)"
    )
    with open(DONNEES / "ventes-les-portes.csv", encoding="utf-8", newline="") as f:
        lecteur = csv.reader(f)
        next(lecteur)
        cnx.executemany(f"INSERT INTO LigneVente VALUES (NULL{',?' * 13})", lecteur)
    cnx.execute("CREATE INDEX ix_horodatage ON LigneVente (horodatage)")
    cnx.commit()
    cnx.close()
    return base


@lru_cache
def _tickets_gammasoft() -> dict[str, list[dict]]:
    jours: dict[str, list[dict]] = defaultdict(list)
    for ticket in json.loads((DONNEES / "ventes-centre-ville.json").read_text("utf-8")):
        jours[ticket["horodatage"][:10]].append(ticket)
    return jours


def deposer_xml(dossier: Path, jour: date, age: int = 3600) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    racine = ET.Element("ventes", magasin="CTV", date=jour.isoformat())
    for t in _tickets_gammasoft().get(jour.isoformat(), []):
        ticket = ET.SubElement(racine, "ticket", id=t["id_ticket"], horodatage=t["horodatage"], caisse=str(t["caisse"]),
                               operateur=t["operateur"] or "", fidelite=str(t["fidelite"]).lower(), paiement=t["paiement"] or "")
        for ligne in t["lignes"]:
            ET.SubElement(ticket, "ligne", {k: "" if v is None else str(v) for k, v in ligne.items()})
    chemin = dossier / f"ventes-{jour.isoformat()}.xml"
    ET.ElementTree(racine).write(chemin, encoding="utf-8", xml_declaration=True)
    vieillir(chemin, age)
    return chemin
