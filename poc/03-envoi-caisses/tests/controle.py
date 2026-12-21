"""Contrôle à l'arrivée, écrit à part de l'émetteur. Reprend les règles 1 à 5 de docs/30-architecture/ingestion.md."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA = Draft202012Validator(json.loads(Path("/poc/schema/manifeste.schema.json").read_text("utf-8")))
LANDING = Path("/landing/landing")


def lire(nom: str, contenu: bytes) -> list[dict]:
    """Lignes normalisées : ticket, opérateur, montant."""
    if ".xml" in nom:
        return [{"ticket": t.get("id"), "operateur": t.get("operateur"), "montant": Decimal(l.get("montant"))}
                for t in ET.fromstring(contenu).iter("ticket") for l in t.iter("ligne")]
    texte = contenu.decode("utf-8")
    sep = ";" if texte.split("\n", 1)[0].count(";") > 3 else ","
    lignes = []
    for l in csv.DictReader(io.StringIO(texte), delimiter=sep):
        lignes.append({
            "ticket": l.get("Ticket") or l.get("id_ticket"),
            "operateur": l.get("Operateur", l.get("vendeur")),
            "montant": Decimal((l.get("Total") or l.get("montant")).replace(",", ".")),
        })
    return lignes


def verifier(dossier: Path, code_attendu: str, versions: set[str]) -> str:
    """Renvoie « attente », « rejet : … », « quarantaine : … » ou « accepte »."""
    if not (dossier / "manifeste.json").exists():
        return "attente"
    manifeste = json.loads((dossier / "manifeste.json").read_bytes())
    if erreurs := [e.message for e in SCHEMA.iter_errors(manifeste)]:
        return f"rejet : {erreurs[0]}"
    if manifeste["magasin"] != code_attendu:
        return "rejet : magasin"
    donnees = (dossier / manifeste["fichier"]).read_bytes()
    if hashlib.sha256(donnees).hexdigest() != manifeste["sha256"]:
        return "rejet : empreinte"
    if manifeste["schema_version"] not in versions:
        return "quarantaine : version"
    lignes = lire(manifeste["fichier"], gzip.decompress(donnees))
    lus = (len({l["ticket"] for l in lignes}), len(lignes), sum((l["montant"] for l in lignes), Decimal(0)))
    if lus != (manifeste["nb_tickets"], manifeste["nb_lignes"], Decimal(manifeste["ca_ttc"])):
        return "quarantaine : totaux"
    return "accepte"


def livraisons(code: str, jour: str = "*") -> list[Path]:
    return sorted(p for p in LANDING.glob(f"{code}/ventes/{jour}/*") if p.is_dir())


def contenu(dossier: Path) -> bytes:
    return gzip.decompress(next(dossier.glob("ventes.*.gz")).read_bytes())
