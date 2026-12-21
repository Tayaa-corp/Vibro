"""Réception côté central : verrouille, dédoublonne et contrôle chaque version déposée.

Tient la place du sensor Dagster. Lit le bucket, jamais la passerelle.
"""

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from xml.parsers import expat

# Purge obligatoire à 13 mois pour la voie 2 : le verrou doit tomber avant.
VERROU_JOURS = 390
TAILLE_MAX = 200 * 1024 * 1024
LIGNE_MAX = 64 * 1024
PROFONDEUR_MAX = 32
CLE_VALIDE = re.compile(r"[0-9]{4}/brut/[A-Za-z0-9][A-Za-z0-9._-]{0,119}")
EMPREINTES = "empreintes.sha256"
SIGNATURES = {b"MZ": "exécutable Windows", b"\x7fELF": "exécutable Linux", b"PK\x03\x04": "archive ZIP",
              b"\x1f\x8b": "archive gzip", b"%PDF": "PDF", b"\xd0\xcf\x11\xe0": "document Office"}
FORMULE = re.compile(rb'(?:^|[;,|\t\n"])(?:[=@]|[+-][^0-9.,;|\t\r\n"])')
JETON_JSON = re.compile(rb'"(?:[^"\\]|\\.)*"|[\[\]{}]', re.S)


class Hostile(Exception):
    """Fichier que le chargeur ne doit pas lire. Le message est le motif."""


@dataclass(frozen=True)
class Verdict:
    cle: str
    version: str
    etat: str  # accepte, doublon, quarantaine
    motif: str = ""


def _xml(donnees: bytes) -> None:
    profondeur = 0

    def dtd(*_: object) -> None:
        raise Hostile("XML avec DTD (entités externes ou récursives)")

    def ouvre(*_: object) -> None:
        nonlocal profondeur
        profondeur += 1
        if profondeur > PROFONDEUR_MAX:
            raise Hostile("XML trop imbriqué")

    def ferme(_: str) -> None:
        nonlocal profondeur
        profondeur -= 1

    p = expat.ParserCreate()
    p.StartDoctypeDeclHandler, p.StartElementHandler, p.EndElementHandler = dtd, ouvre, ferme
    try:
        p.Parse(donnees, True)
    except expat.ExpatError as e:
        raise Hostile(f"XML illisible : {e}") from e


def _json(donnees: bytes) -> None:
    # La profondeur se mesure avant json.loads : le décodeur est récursif.
    profondeur = 0
    for m in JETON_JSON.finditer(donnees):
        c = m.group()[:1]
        if c in b"[{":
            profondeur += 1
            if profondeur > PROFONDEUR_MAX:
                raise Hostile("JSON trop imbriqué")
        elif c in b"]}":
            profondeur -= 1
    try:
        json.loads(donnees)
    except (ValueError, RecursionError) as e:
        raise Hostile("JSON illisible") from e


def controler(cle: str, donnees: bytes) -> str:
    """Lève Hostile si le fichier est dangereux à lire. Renvoie une remarque, ou une chaîne vide."""
    if not CLE_VALIDE.fullmatch(cle):
        raise Hostile("nom de fichier interdit")
    if not donnees:
        raise Hostile("fichier vide")
    for debut, nature in SIGNATURES.items():
        if donnees.startswith(debut):
            raise Hostile(f"contenu inattendu : {nature}")
    if b"\x00" in donnees:
        raise Hostile("octets nuls (binaire ou UTF-16)")
    if cle.endswith(".xml"):
        _xml(donnees)
    elif cle.endswith(".json"):
        _json(donnees)
    else:
        if max(map(len, donnees.split(b"\n"))) > LIGNE_MAX:
            raise Hostile("ligne démesurée")
        # Pas un rejet : un libellé peut commencer par « = ». À neutraliser à l'export.
        if n := len(FORMULE.findall(donnees)):
            return f"{n} champ(s) à allure de formule"
    return ""


def journal(chemin: str = ":memory:") -> sqlite3.Connection:
    db = sqlite3.connect(chemin)
    db.execute("""CREATE TABLE IF NOT EXISTS livraison (
        cle TEXT, version TEXT, sha256 TEXT, recu TEXT, etat TEXT, motif TEXT,
        PRIMARY KEY (cle, version))""")
    return db


def _derniere(db: sqlite3.Connection, cle: str) -> str | None:
    """Empreinte en vigueur. Comparer à elle seule : A, B puis A n'est pas un doublon."""
    r = db.execute("SELECT sha256 FROM livraison WHERE cle=? AND etat='accepte' "
                   "ORDER BY rowid DESC LIMIT 1", (cle,)).fetchone()
    return r[0] if r else None


def _versions(s3, bucket: str, prefixe: str) -> Iterable[dict]:
    lot = [v for page in s3.get_paginator("list_object_versions").paginate(Bucket=bucket, Prefix=prefixe)
           for v in page.get("Versions", []) if not v["Key"].endswith("/")]
    # S3 liste de la plus récente à la plus ancienne, avec des dates à la seconde.
    return sorted(reversed(lot), key=lambda v: v["LastModified"])


def receptionner(s3, db: sqlite3.Connection, bucket: str, prefixe: str = "") -> list[Verdict]:
    """Traite les versions encore inconnues. Relancer ne change rien."""
    sortie = []
    for v in _versions(s3, bucket, prefixe):
        cle, version = v["Key"], v["VersionId"]
        if db.execute("SELECT 1 FROM livraison WHERE cle=? AND version=?", (cle, version)).fetchone():
            continue
        # Verrouiller d'abord, même un fichier hostile : c'est une pièce à conserver.
        s3.put_object_retention(
            Bucket=bucket, Key=cle, VersionId=version,
            Retention={"Mode": "GOVERNANCE",
                       "RetainUntilDate": datetime.now(UTC) + timedelta(days=VERROU_JOURS)})
        empreinte, etat, motif = "", "accepte", ""
        if v["Size"] > TAILLE_MAX:
            etat, motif = "quarantaine", "fichier trop gros"
        else:
            donnees = s3.get_object(Bucket=bucket, Key=cle, VersionId=version)["Body"].read()
            empreinte = hashlib.sha256(donnees).hexdigest()
            if cle.endswith("/" + EMPREINTES):
                etat = "empreintes"
            elif empreinte == _derniere(db, cle):
                etat = "doublon"
            else:
                try:
                    motif = controler(cle, donnees)
                except Hostile as e:
                    etat, motif = "quarantaine", str(e)
        with db:
            db.execute("INSERT INTO livraison VALUES (?,?,?,?,?,?)",
                       (cle, version, empreinte, v["LastModified"].isoformat(), etat, motif))
        sortie.append(Verdict(cle, version, etat, motif))
    return sortie


def ecarts(s3, bucket: str, magasin: str) -> dict[str, str]:
    """Compare les empreintes annoncées par le magasin au contenu reçu."""
    racine = f"{magasin}/brut/"
    texte = s3.get_object(Bucket=bucket, Key=racine + EMPREINTES)["Body"].read().decode()
    manques = {}
    for ligne in texte.splitlines():
        attendue, nom = ligne.split(maxsplit=1)
        try:
            recu = s3.get_object(Bucket=bucket, Key=racine + nom)["Body"].read()
        except s3.exceptions.NoSuchKey:
            manques[nom] = "absent"
            continue
        if hashlib.sha256(recu).hexdigest() != attendue:
            manques[nom] = "différent"
    return manques
