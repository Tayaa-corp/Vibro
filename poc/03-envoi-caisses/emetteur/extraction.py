"""Lit la sortie native d'une caisse pour un jour, retire l'opérateur et masque l'identifiant de ticket.

Le format de la caisse ne change pas : la lecture et les corrections se font au central.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import sqlite3
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Callable


class SortieAbsente(Exception):
    """La caisse n'a rien produit pour ce jour. Ce n'est pas un jour fermé."""


class SortieIncomplete(Exception):
    """La caisse écrit encore son fichier."""


@dataclass
class Extrait:
    contenu: bytes
    extension: str
    schema_version: str
    nb_tickets: int
    nb_lignes: int
    ca_ttc: Decimal


def masquer(cle: bytes, identifiant: str | bytes) -> str:
    if isinstance(identifiant, str):
        identifiant = identifiant.encode()
    return hmac.new(cle, identifiant, hashlib.sha256).hexdigest()[:32]


def _lire_stable(chemin: Path, calme_s: float) -> bytes:
    if not chemin.exists():
        raise SortieAbsente(chemin.name)
    avant = chemin.stat()
    if time.time() - avant.st_mtime < calme_s:
        raise SortieIncomplete(chemin.name)
    contenu = chemin.read_bytes()
    apres = chemin.stat()
    if (avant.st_size, avant.st_mtime_ns) != (apres.st_size, apres.st_mtime_ns):
        raise SortieIncomplete(chemin.name)
    return contenu


def alphacaisse(source: Path, jour: date, cle: bytes, calme_s: float) -> Extrait:
    """CSV 7.1. Travail en octets, parce que l'encodage varie d'un magasin à l'autre.

    Le ticket et l'opérateur se comptent depuis la gauche, le montant depuis la droite :
    un séparateur dans le libellé ne décale aucun des trois.
    """
    brut = _lire_stable(source / f"VENTES_{jour:%Y%m%d}.csv", calme_s)
    if not brut.endswith(b"\n"):
        raise SortieIncomplete("dernière ligne coupée")
    entete, *lignes = brut.splitlines(keepends=True)
    sortie, tickets, ca = [entete], set(), Decimal(0)
    for ligne in lignes:
        champs = ligne.split(b";")
        tickets.add(champs[0])
        ca += Decimal(champs[-3].decode("ascii").replace(",", "."))
        champs[0] = masquer(cle, champs[0]).encode()
        champs[5] = b""
        sortie.append(b";".join(champs))
    return Extrait(b"".join(sortie), "csv", "alphacaisse-7.1", len(tickets), len(lignes), ca)


def betapos(source: Path, jour: date, cle: bytes, calme_s: float) -> Extrait:
    """Base locale, ouverte en lecture seule. L'opérateur n'est même pas lu."""
    if not source.exists():
        raise SortieAbsente(source.name)
    colonnes = ["id_ticket", "code_magasin", "horodatage", "caisse", "'' AS vendeur", "code_article", "designation",
                "quantite", "prix", "remise_euros", "montant", "reglement", "carte"]
    cnx = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        curseur = cnx.execute(
            f"SELECT {', '.join(colonnes)} FROM LigneVente WHERE horodatage >= ? AND horodatage < ? ORDER BY num",
            (jour.isoformat(), (jour + timedelta(days=1)).isoformat()),
        )
        tampon = io.StringIO()
        ecrivain = csv.writer(tampon, lineterminator="\n")
        ecrivain.writerow(d[0] for d in curseur.description)
        tickets, nb, ca = set(), 0, Decimal(0)
        for ligne in curseur:
            tickets.add(ligne[0])
            nb += 1
            ca += Decimal(str(ligne[10]))
            ecrivain.writerow((masquer(cle, ligne[0]), *ligne[1:]))
    finally:
        cnx.close()
    return Extrait(tampon.getvalue().encode(), "csv", "betapos-4.2", len(tickets), nb, ca)


def gammasoft(source: Path, jour: date, cle: bytes, calme_s: float) -> Extrait:
    brut = _lire_stable(source / f"ventes-{jour.isoformat()}.xml", calme_s)
    try:
        racine = ET.fromstring(brut)
    except ET.ParseError as e:
        raise SortieIncomplete(f"XML illisible : {e}") from e
    tickets, nb, ca = set(), 0, Decimal(0)
    for ticket in racine.iter("ticket"):
        tickets.add(ticket.get("id"))
        ticket.set("id", masquer(cle, ticket.get("id")))
        ticket.set("operateur", "")
        for ligne in ticket.iter("ligne"):
            nb += 1
            ca += Decimal(ligne.get("montant"))
    contenu = ET.tostring(racine, encoding="utf-8", xml_declaration=True)
    return Extrait(contenu, "xml", "gammasoft-3.3", len(tickets), nb, ca)


CAISSES: dict[str, Callable[[Path, date, bytes, float], Extrait]] = {
    "alphacaisse": alphacaisse,
    "betapos": betapos,
    "gammasoft": gammasoft,
}
