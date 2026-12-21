"""Commande lancée chaque nuit par la tâche planifiée du magasin.

    python -m emetteur <config.toml> installer
    python -m emetteur <config.toml> nuit --jour 2025-10-01

Codes de sortie : 0 tout est livré, 1 il reste une livraison ou un jour à reprendre, 2 une personne doit intervenir.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import random
import secrets
import sys
import time
import tomllib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import envoi
from .boite import CONSERVATION, Boite, Livraison
from .extraction import CAISSES, SortieAbsente, SortieIncomplete


class Emetteur:
    def __init__(self, config: Path):
        self.cfg = tomllib.loads(config.read_text("utf-8"))
        self.etat = Path(self.cfg["etat"])
        self.etat.mkdir(parents=True, exist_ok=True)
        self.boite = Boite(self.etat)
        self.depot = self.cfg["depot"] | {"cle_ssh": str(self.etat / "cle_ssh"), "cle_api": str(self.etat / "cle_api")}

    def journal(self, evenement: str, **details: object) -> None:
        """Aucune donnée de vente dans le journal, seulement des dates, des tailles et des erreurs."""
        ligne = {"heure": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "evenement": evenement, **details}
        with open(self.etat / "journal.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False, default=str) + "\n")

    def installer(self) -> str:
        """Crée les deux secrets dans le magasin. Seule la clé publique en sort."""
        chemin = self.etat / "cle_ssh"
        if not chemin.exists():
            _secret(chemin, Ed25519PrivateKey.generate().private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()))
        if not (self.etat / "cle_hmac").exists():
            _secret(self.etat / "cle_hmac", secrets.token_bytes(32))
        privee = serialization.load_ssh_private_key(chemin.read_bytes(), None)
        return privee.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH).decode()

    def nuit(self, jour: date) -> int:
        manquants = self._preparer(jour)
        code = self._vider()
        self.boite.purger(jour)
        return max(code, 1 if manquants else 0)

    def _preparer(self, jour: date) -> list[date]:
        """Prépare le jour demandé, les jours jamais préparés, et les 7 derniers jours si la caisse les a corrigés."""
        suivi = self.etat / "prepares.json"
        prepares = set(json.loads(suivi.read_text())) if suivi.exists() else set()
        premier = date.fromisoformat(self.cfg["premier_jour"])
        jours = [premier + timedelta(days=i) for i in range((jour - premier).days + 1)]
        a_lire = [j for j in jours if j.isoformat() not in prepares or j > jour - CONSERVATION]
        cle, manquants = (self.etat / "cle_hmac").read_bytes(), []
        for j in a_lire:
            try:
                extrait = self._extraire(j, cle)
            except (SortieAbsente, SortieIncomplete) as e:
                if j.isoformat() not in prepares:
                    manquants.append(j)
                    self.journal("sortie_manquante", jour=j, cause=type(e).__name__, detail=str(e))
                continue
            livraison = self.boite.preparer(self.cfg["code_editeur"], j, extrait)
            if livraison:
                self.journal("preparee", jour=j, envoi=livraison.dossier.name, correction=j.isoformat() in prepares)
            prepares.add(j.isoformat())
        provisoire = suivi.with_suffix(".tmp")
        provisoire.write_text(json.dumps(sorted(prepares)))
        os.replace(provisoire, suivi)
        return manquants

    def _extraire(self, jour: date, cle: bytes):
        lire = CAISSES[self.cfg["caisse"]]
        essais = self.cfg["reprise"]["essais"]
        for essai in range(1, essais + 1):
            try:
                return lire(Path(self.cfg["source"]), jour, cle, self.cfg.get("calme_s", 60))
            except SortieIncomplete:
                if essai == essais:
                    raise
                self._patienter(essai)

    def _vider(self) -> int:
        for livraison in self.boite.en_attente():
            try:
                if not self._livrer(livraison):
                    return 1  # le lien est coupé : inutile d'essayer les suivantes
            except envoi.Refus as e:
                self.journal("refus", jour=livraison.jour, detail=str(e))
                print(f"refus : {e}", file=sys.stderr)
                return 2
        return 0

    def _livrer(self, livraison: Livraison) -> bool:
        essais = self.cfg["reprise"]["essais"]
        for essai in range(1, essais + 1):
            try:
                voie = self._envoyer(livraison)
            except envoi.DejaOccupe as e:
                livraison = self.boite.refaire(livraison)
                self.journal("nouvel_envoi", jour=livraison.jour, envoi=livraison.dossier.name, cause=str(e))
            except envoi.Injoignable as e:
                self.journal("echec", jour=livraison.jour, essai=essai, detail=str(e))
                if essai < essais:
                    self._patienter(essai)
            else:
                livraison.marquer_envoyee(voie)
                self.journal("envoyee", jour=livraison.jour, envoi=livraison.dossier.name, voie=voie, essai=essai,
                             octets=livraison.fichiers()[0].stat().st_size)
                return True
        return False

    def _envoyer(self, livraison: Livraison) -> str:
        try:
            envoi.par_sftp(self.depot, livraison)
            return "sftp"
        except envoi.PortFerme:
            if "url_https" not in self.depot or not Path(self.depot["cle_api"]).exists():
                raise
        envoi.par_https(self.depot, livraison)
        return "https"

    def _patienter(self, essai: int) -> None:
        """Attente doublée à chaque essai, avec une part de hasard pour que 762 magasins ne reviennent pas ensemble."""
        reprise = self.cfg["reprise"]
        time.sleep(min(reprise["attente_s"] * 2 ** (essai - 1), reprise["attente_max_s"]) * random.uniform(0.5, 1))


def _secret(chemin: Path, contenu: bytes) -> None:
    with open(os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(contenu)


def main() -> int:
    analyse = argparse.ArgumentParser(prog="emetteur")
    analyse.add_argument("config", type=Path)
    commandes = analyse.add_subparsers(dest="commande", required=True)
    commandes.add_parser("installer")
    nuit = commandes.add_parser("nuit")
    nuit.add_argument("--jour", type=date.fromisoformat, default=date.today())
    args = analyse.parse_args()
    emetteur = Emetteur(args.config)
    if args.commande == "installer":
        print(emetteur.installer())
        return 0
    with open(emetteur.etat / "verrou", "w") as verrou:
        try:
            fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("un envoi est déjà en cours", file=sys.stderr)
            return 1
        return emetteur.nuit(args.jour)


if __name__ == "__main__":
    sys.exit(main())
