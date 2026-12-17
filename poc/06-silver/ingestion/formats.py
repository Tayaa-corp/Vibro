"""Un format de caisse = une description explicite. Rien n'est deviné.

La lecture rend les valeurs en octets, telles que la caisse les a écrites. Le typage et l'encodage
se règlent en Silver (dbt). Deux exceptions, pour la protection des données : l'opérateur n'est jamais
rendu, et l'identifiant de ticket est remplacé par une empreinte HMAC.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass

from defusedxml import ElementTree


class LivraisonRefusee(Exception):
    """Le fichier entier est écarté. Les autres magasins continuent."""


@dataclass(frozen=True)
class Illisible:
    ligne: int
    motif: str


@dataclass(frozen=True)
class Lue:
    ligne: int
    valeurs: tuple[bytes, ...]


def masquer(cle: bytes, identifiant: bytes) -> bytes:
    """Même calcul que l'émetteur du POC 3 : un ticket garde la même empreinte par les deux voies."""
    return hmac.new(cle, identifiant, hashlib.sha256).hexdigest()[:32].encode()


def ticket_protege(cle: bytes | None, identifiant: bytes) -> bytes:
    """Sans clé, l'éditeur a déjà masqué le ticket : on le vérifie, sinon la livraison est refusée."""
    if not identifiant:
        return identifiant
    if cle is not None:
        return masquer(cle, identifiant)
    if not re.fullmatch(rb"[0-9a-f]{32}", identifiant):
        raise LivraisonRefusee("ticket_en_clair")
    return identifiant


@dataclass(frozen=True)
class FormatCsv:
    table: str
    separateur: str
    entete: tuple[str, ...]
    guillemets: bool = False
    ticket: str | None = None
    operateur: str | None = None
    magasin: str | None = None

    @property
    def colonnes(self) -> tuple[str, ...]:
        return tuple(c.lower() for c in self.entete if c != self.operateur)

    def lire(self, contenu: bytes, code_editeur: str, cle: bytes | None) -> Iterator[Lue | Illisible]:
        # latin-1 associe un caractère à chaque octet : l'aller-retour rend les octets d'origine.
        lignes = contenu.decode("latin-1").split("\n")
        quoting = csv.QUOTE_MINIMAL if self.guillemets else csv.QUOTE_NONE

        def decouper(ligne: str) -> list[str]:
            # Ligne par ligne : un guillemet non fermé n'avale pas la suite du fichier.
            return next(csv.reader([ligne.removesuffix("\r")], delimiter=self.separateur, quoting=quoting), [])

        if tuple(decouper(lignes[0])) != self.entete:
            raise LivraisonRefusee("entete_inconnu")
        i_ticket = self.entete.index(self.ticket) if self.ticket else None
        i_magasin = self.entete.index(self.magasin) if self.magasin else None
        garde = [i for i, c in enumerate(self.entete) if c != self.operateur]
        for numero, ligne in enumerate(lignes[1:], start=2):
            if not ligne.strip():
                continue
            champs = decouper(ligne)
            if len(champs) != len(self.entete):
                yield Illisible(numero, "nombre_de_colonnes")
                continue
            if i_magasin is not None and champs[i_magasin] != code_editeur:
                raise LivraisonRefusee("magasin_inattendu")
            octets = [c.encode("latin-1") for c in champs]
            if i_ticket is not None:
                octets[i_ticket] = ticket_protege(cle, octets[i_ticket])
            yield Lue(numero, tuple(octets[i] for i in garde))


ENTETE_GAMMASOFT = ("id_ticket", "magasin", "horodatage", "caisse", "fidelite", "paiement")
LIGNE_GAMMASOFT = ("ean", "code", "designation", "quantite", "prix_unitaire", "remise_pct", "montant")


def _texte(valeur: object) -> str:
    if valeur is None:
        return ""
    return str(valeur).lower() if isinstance(valeur, bool) else str(valeur)


@dataclass(frozen=True)
class FormatGammasoft:
    """Tickets imbriqués. `rang_ticket` garde la frontière entre deux tickets de même identifiant."""

    xml: bool
    table: str = "ventes_gammasoft"
    colonnes: tuple[str, ...] = ("rang_ticket", *ENTETE_GAMMASOFT, *LIGNE_GAMMASOFT)

    def _tickets(self, contenu: bytes) -> Iterator[tuple[dict, list[dict]]]:
        try:
            if self.xml:
                for ticket in ElementTree.fromstring(contenu).iter("ticket"):
                    yield ticket.attrib, [ligne.attrib for ligne in ticket.iter("ligne")]
            else:
                # parse_float=str : un prix ne passe jamais par un nombre flottant.
                for ticket in json.loads(contenu, parse_float=str, parse_int=str):
                    yield ticket, ticket["lignes"]
        except (ValueError, KeyError, TypeError, ElementTree.ParseError) as e:
            raise LivraisonRefusee("fichier_illisible") from e

    def lire(self, contenu: bytes, code_editeur: str, cle: bytes | None) -> Iterator[Lue | Illisible]:
        numero = 0
        for rang, (ticket, lignes) in enumerate(self._tickets(contenu), start=1):
            if "magasin" in ticket and ticket["magasin"] != code_editeur:
                raise LivraisonRefusee("magasin_inattendu")
            entete = [_texte(ticket.get(c)).encode() for c in ENTETE_GAMMASOFT]
            entete[1] = code_editeur.encode()
            entete[0] = ticket_protege(cle, entete[0])
            for ligne in lignes:
                numero += 1
                if not set(LIGNE_GAMMASOFT) <= ligne.keys():
                    yield Illisible(numero, "champ_absent")
                    continue
                yield Lue(numero, (str(rang).encode(), *entete, *(_texte(ligne[c]).encode() for c in LIGNE_GAMMASOFT)))


ENTETE_STOCK = ("magasin", "code", "libelle", "stock", "seuil_alerte", "maj")

FORMATS: dict[str, FormatCsv | FormatGammasoft] = {
    "alphacaisse-7.1": FormatCsv(
        "ventes_alphacaisse_7", ";",
        ("Ticket", "Magasin", "Date", "Heure", "Caisse", "Operateur", "EAN", "Libelle", "Qte", "PrixUnit", "RemisePct",
         "Total", "Paiement", "Fidelite"),
        ticket="Ticket", operateur="Operateur", magasin="Magasin"),
    "alphacaisse-5.4": FormatCsv(
        "ventes_alphacaisse_5", "|",
        ("NOTICKET", "MAG", "DATE", "HEURE", "CAISSE", "CODE", "DESIGNATION", "QTE", "PU", "MONTANT", "PAIEMENT", "FID"),
        ticket="NOTICKET", magasin="MAG"),
    "betapos-4.2": FormatCsv(
        "ventes_betapos", ",",
        ("id_ticket", "code_magasin", "horodatage", "caisse", "vendeur", "code_article", "designation", "quantite", "prix",
         "remise_euros", "montant", "reglement", "carte"),
        guillemets=True, ticket="id_ticket", operateur="vendeur", magasin="code_magasin"),
    "local-marche-1": FormatCsv(
        "ventes_local_marche", ";",
        ("ticket", "date", "heure", "caisse", "article", "libelle", "qte", "prix", "montant", "paiement", "fidelite"),
        ticket="ticket"),
    "gammasoft-3.3-json": FormatGammasoft(xml=False),
    "gammasoft-3.3": FormatGammasoft(xml=True),
    "stock-point-virgule": FormatCsv("stock", ";", ENTETE_STOCK, magasin="magasin"),
    "stock-barre": FormatCsv("stock", "|", ENTETE_STOCK, magasin="magasin"),
    "stock-virgule": FormatCsv("stock", ",", ENTETE_STOCK, guillemets=True, magasin="magasin"),
}
