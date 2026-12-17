"""Charge une livraison dans Bronze : texte brut, sans interprétation, rejouable sans doublon."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import clickhouse_connect
from clickhouse_connect.driver.client import Client

from ingestion.formats import FORMATS, Illisible, LivraisonRefusee

TECHNIQUES = ("_magasin", "_format", "_livraison_id", "_fichier", "_recu_le", "_date_metier", "_ligne")
DDL_TECHNIQUES = """_magasin UInt16, _format LowCardinality(String), _livraison_id FixedString(16), _fichier String,
    _recu_le DateTime('UTC'), _date_metier Nullable(Date), _ligne UInt32"""


@dataclass(frozen=True)
class Livraison:
    magasin: int                     # code national, déduit du compte de dépôt et non du contenu
    code_editeur: str
    format: str
    fichier: str
    recu_le: datetime
    contenu: bytes
    date_metier: date | None = None  # connue pour une livraison d'un jour, absente de l'échantillon
    deja_masquee: bool = False       # voie 1 : l'éditeur a déjà masqué le ticket

    @property
    def identifiant(self) -> str:
        return hashlib.sha256(self.fichier.encode() + b"\0" + self.contenu).hexdigest()[:16]


def connexion() -> Client:
    return clickhouse_connect.get_client(
        host=os.environ["CLICKHOUSE_HOST"], username=os.environ["CLICKHOUSE_USER"],
        password=os.environ["CLICKHOUSE_PASSWORD"])


def creer_tables(ch: Client) -> None:
    ch.command("CREATE DATABASE IF NOT EXISTS bronze")
    for f in {f.table: f for f in FORMATS.values()}.values():
        colonnes = ", ".join(f"`{c}` String" for c in f.colonnes)
        ch.command(f"CREATE TABLE IF NOT EXISTS bronze.{f.table} ({DDL_TECHNIQUES}, {colonnes}) "
                   "ENGINE = MergeTree ORDER BY (_magasin, _livraison_id, _ligne)")
    # Le contenu d'une ligne illisible n'est pas recopié : il peut contenir l'opérateur.
    # Le fichier et le numéro de ligne suffisent pour la retrouver dans le landing.
    ch.command(f"CREATE TABLE IF NOT EXISTS bronze.lignes_illisibles ({DDL_TECHNIQUES}, motif LowCardinality(String)) "
               "ENGINE = MergeTree ORDER BY (_magasin, _livraison_id, _ligne)")
    ch.command("""CREATE TABLE IF NOT EXISTS bronze.livraisons (
        livraison_id FixedString(16), magasin UInt16, format LowCardinality(String), fichier String,
        recu_le DateTime('UTC'), etat Enum8('chargee' = 1, 'refusee' = 2), motif LowCardinality(String),
        lignes_lues UInt32, lignes_illisibles UInt32
    ) ENGINE = MergeTree ORDER BY (magasin, livraison_id)""")


def charger(ch: Client, l: Livraison) -> str:
    """Rend `chargee`, `refusee` ou `deja_vue`."""
    if ch.query("SELECT count() FROM bronze.livraisons WHERE livraison_id = {i:String}",
                parameters={"i": l.identifiant}).result_rows[0][0]:
        return "deja_vue"

    f = FORMATS[l.format]
    technique = (l.magasin, l.format, l.identifiant.encode(), l.fichier, l.recu_le, l.date_metier)
    cle = None if l.deja_masquee else os.environ["VIBRO_CLE_TICKET"].encode()
    lues, illisibles, etat, motif = [], [], "chargee", ""
    try:
        for element in f.lire(l.contenu, l.code_editeur, cle):
            if isinstance(element, Illisible):
                illisibles.append((*technique, element.ligne, element.motif))
            else:
                lues.append((*technique, element.ligne, *element.valeurs))
    except LivraisonRefusee as e:
        lues, illisibles, etat, motif = [], [], "refusee", str(e)

    # Un chargement interrompu a pu laisser des lignes. La livraison n'est notée qu'à la fin.
    for table, colonnes, lignes in ((f.table, f.colonnes, lues), ("lignes_illisibles", ("motif",), illisibles)):
        ch.command(f"DELETE FROM bronze.{table} WHERE _livraison_id = {{i:String}}", parameters={"i": l.identifiant})
        if lignes:
            ch.insert(f"bronze.{table}", lignes, column_names=[*TECHNIQUES, *colonnes])
    ch.insert("bronze.livraisons",
              [(l.identifiant.encode(), l.magasin, l.format, l.fichier, l.recu_le, etat, motif,
                len(lues) + len(illisibles), len(illisibles))],
              column_names=["livraison_id", "magasin", "format", "fichier", "recu_le", "etat", "motif", "lignes_lues",
                            "lignes_illisibles"])
    return etat


MAGASINS = {  # nom du fichier : (code national, code éditeur, format des ventes, format du stock)
    "bel-air": (1144, "MAG_BELAIR", "alphacaisse-7.1", "stock-point-virgule"),
    "les-portes": (1139, "0042", "betapos-4.2", "stock-virgule"),
    "centre-ville": (1154, "CTV", "gammasoft-3.3-json", "stock-point-virgule"),
    "grand-large": (1217, "GL-07", "alphacaisse-5.4", "stock-barre"),
    "le-marche": (1136, "marche", "local-marche-1", "stock-point-virgule"),
}


def echantillon(racine: Path) -> list[Livraison]:
    livraisons = []
    for chemin in sorted([*racine.glob("*.*"), *racine.glob("annee-precedente/*.*")]):
        flux, _, nom = chemin.stem.partition("-")
        if flux in ("ventes", "stock") and nom in MAGASINS:
            code, editeur, ventes, stock = MAGASINS[nom]
            livraisons.append(Livraison(code, editeur, ventes if flux == "ventes" else stock,
                                        str(chemin.relative_to(racine)), datetime(2026, 1, 2, tzinfo=timezone.utc),
                                        chemin.read_bytes()))
    return livraisons
