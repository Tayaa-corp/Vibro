"""Boîte d'envoi sur le disque du magasin : préparer une livraison, la garder 7 jours, savoir ce qui reste à envoyer."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from . import VERSION
from .extraction import Extrait

CONSERVATION = timedelta(days=7)
FLUX = "ventes"


def _ecrire(chemin: Path, contenu: bytes) -> None:
    """Écriture atomique : une coupure de courant ne laisse jamais un fichier à moitié écrit sous son vrai nom."""
    temporaire = chemin.with_name(chemin.name + ".tmp")
    with open(temporaire, "wb") as f:
        f.write(contenu)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporaire, chemin)


@dataclass(frozen=True)
class Livraison:
    dossier: Path

    @property
    def manifeste(self) -> dict:
        return json.loads((self.dossier / "manifeste.json").read_bytes())

    @property
    def jour(self) -> date:
        return date.fromisoformat(self.dossier.parent.name)

    @property
    def envoyee(self) -> bool:
        return (self.dossier / ".envoyee").exists()

    @property
    def chemin_distant(self) -> str:
        return f"/{FLUX}/{self.dossier.parent.name}/{self.dossier.name}"

    def fichiers(self) -> list[Path]:
        """Ordre d'envoi : les données, puis le manifeste."""
        return [self.dossier / self.manifeste["fichier"], self.dossier / "manifeste.json"]

    def marquer_envoyee(self, voie: str) -> None:
        _ecrire(self.dossier / ".envoyee", voie.encode())


class Boite:
    def __init__(self, racine: Path):
        self.racine = racine / "boite" / FLUX
        self.racine.mkdir(parents=True, exist_ok=True)

    def livraisons(self, jour: date | None = None) -> list[Livraison]:
        motif = f"{jour.isoformat() if jour else '*'}/*/manifeste.json"
        return sorted((Livraison(p.parent) for p in self.racine.glob(motif)), key=lambda l: l.dossier)

    def en_attente(self) -> list[Livraison]:
        """Seule la dernière livraison d'un jour compte : inutile d'envoyer une version déjà remplacée."""
        dernieres = {l.jour: l for l in self.livraisons()}
        return [l for _, l in sorted(dernieres.items()) if not l.envoyee]

    def preparer(self, magasin: str, jour: date, extrait: Extrait) -> Livraison | None:
        """Crée une livraison si le contenu a changé depuis la dernière. Renvoie None sinon."""
        donnees = gzip.compress(extrait.contenu, compresslevel=6, mtime=0)  # mtime fixe : même contenu, même empreinte
        empreinte = hashlib.sha256(donnees).hexdigest()
        existantes = self.livraisons(jour)
        if existantes and existantes[-1].manifeste["sha256"] == empreinte:
            return None
        return self._ecrire_livraison(jour, donnees, {
            "magasin": magasin,
            "flux": FLUX,
            "date_metier": jour.isoformat(),
            "schema_version": extrait.schema_version,
            "fichier": f"{FLUX}.{extrait.extension}.gz",
            "nb_tickets": extrait.nb_tickets,
            "nb_lignes": extrait.nb_lignes,
            "ca_ttc": str(extrait.ca_ttc.quantize(Decimal("0.01"))),
            "sha256": empreinte,
            "connecteur": VERSION,
        })

    def refaire(self, livraison: Livraison) -> Livraison:
        """Même contenu, nouvel horodatage d'envoi."""
        donnees, manifeste = livraison.fichiers()[0].read_bytes(), livraison.manifeste
        return self._ecrire_livraison(livraison.jour, donnees, manifeste)

    def _ecrire_livraison(self, jour: date, donnees: bytes, manifeste: dict) -> Livraison:
        envoi = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        dossier = self.racine / jour.isoformat() / envoi
        dossier.mkdir(parents=True)
        _ecrire(dossier / manifeste["fichier"], donnees)
        _ecrire(dossier / "manifeste.json", json.dumps(manifeste, ensure_ascii=False, indent=1).encode())
        return Livraison(dossier)

    def purger(self, aujourd_hui: date) -> int:
        """Supprime les livraisons envoyées de plus de 7 jours. Une livraison en attente n'est jamais supprimée."""
        attente = set(self.en_attente())
        vieilles = [l for l in self.livraisons() if l.jour < aujourd_hui - CONSERVATION and l not in attente]
        for livraison in vieilles:
            shutil.rmtree(livraison.dossier)
        return len(vieilles)
