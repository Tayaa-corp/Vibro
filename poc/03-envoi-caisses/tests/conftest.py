from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

from caisses import simuler
from passerelle.comptes import Passerelle
from tests import controle
from tests.ligne import Ligne

REGISTRE = {m["code_national"]: m for m in yaml.safe_load(Path("/poc/registre.yaml").read_text("utf-8"))["magasins"]}
CLE_HOTE = " ".join(Path("/sftpgo/id_ed25519.pub").read_text().split()[:2])
MESURES: dict[str, object] = {}


class Magasin:
    """Un magasin : sa caisse, son émetteur, sa ligne internet."""

    def __init__(self, code: str, racine: Path, premier_jour: str, passerelle: Passerelle, secours: bool = False):
        self.fiche, self.code, self.racine, self.passerelle = dict(REGISTRE[code]), code, racine, passerelle
        self.premier_jour, self.export, self.etat = premier_jour, racine / "export", racine / "vibro"
        self.sftp, self.https = Ligne("depot", 2022), Ligne("depot", 8443)
        self.cle_hote, self.calme, self.essais = CLE_HOTE, 1, 3
        self.source = self.export
        self.secours = secours

    def configurer(self) -> Path:
        url = f'url_https = "https://localhost:{self.https.port}"' if self.secours else ""
        texte = f'''code_editeur = "{self.fiche["code_editeur"]}"
caisse = "{self.fiche["caisse"]}"
source = "{self.source}"
etat = "{self.etat}"
premier_jour = "{self.premier_jour}"
calme_s = {self.calme}
[depot]
hote = "127.0.0.1"
port = {self.sftp.port}
compte = "{self.code}"
cle_hote = "{self.cle_hote}"
delai_s = 5
autorite = "/tls/ac.pem"
{url}
[reprise]
essais = {self.essais}
attente_s = 0.1
attente_max_s = 1
'''
        chemin = self.racine / "emetteur.toml"
        chemin.write_text(texte, "utf-8")
        return chemin

    def commande(self, *args: str) -> list[str]:
        return [sys.executable, "-m", "emetteur", str(self.configurer()), *args]

    def lancer(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(self.commande(*args), capture_output=True, text=True, cwd="/poc", timeout=600)

    def installer(self) -> None:
        resultat = self.lancer("installer")
        assert resultat.returncode == 0, resultat.stderr
        self.inscrire([resultat.stdout.strip()])
        if self.secours:
            (self.etat / "cle_api").write_text(self.passerelle.creer_cle_api(self.code))

    def inscrire(self, cles: list[str], **autres: object) -> None:
        self.passerelle.appliquer(self.fiche | {"cles_publiques": cles, "secours_https": self.secours} | autres)

    def vendre(self, jour: str) -> None:
        j = date.fromisoformat(jour)
        match self.fiche["caisse"]:
            case "alphacaisse":
                simuler.deposer_csv(self.fiche["code_editeur"], self.export, j)
            case "gammasoft":
                simuler.deposer_xml(self.export, j)
            case "betapos":
                self.source = self.racine / "base" / "caisse.db"
                if not self.source.exists():
                    simuler.creer_base_betapos(self.source)
            case _:
                simuler.deposer_csv(self.fiche["code_editeur"], self.export, j)

    def nuit(self, jour: str) -> int:
        resultat = self.lancer("nuit", "--jour", jour)
        self.erreur = resultat.stderr
        assert "Traceback" not in resultat.stderr, resultat.stderr
        return resultat.returncode

    def journal(self, evenement: str) -> list[dict]:
        chemin = self.etat / "journal.jsonl"
        lignes = [json.loads(l) for l in chemin.read_text("utf-8").splitlines()] if chemin.exists() else []
        return [l for l in lignes if l["evenement"] == evenement]

    def recues(self, jour: str = "*") -> list[Path]:
        return controle.livraisons(self.code, jour)

    def verdicts(self, jour: str = "*") -> list[str]:
        versions = {"alphacaisse-7.1", "betapos-4.2", "gammasoft-3.3"}
        return [controle.verifier(d, self.fiche["code_editeur"], versions) for d in self.recues(jour)]


def jours(debut: str, nombre: int) -> list[str]:
    return [(date.fromisoformat(debut) + timedelta(days=i)).isoformat() for i in range(nombre)]


@pytest.fixture(scope="session")
def passerelle() -> Passerelle:
    return Passerelle("https://depot:8443", "admin", os.environ["ADMIN"], "/tls/ac.pem")


@pytest.fixture
def magasin(tmp_path, passerelle):
    ouverts = []

    def creer(code: str, premier_jour: str = "2025-10-01", **options) -> Magasin:
        m = Magasin(code, tmp_path / code, premier_jour, passerelle, **options)
        m.racine.mkdir()
        # la maquette garde un seul landing : on repart d'un dossier vide à chaque test
        passerelle.appliquer(m.fiche | {"etat": "retire", "cles_publiques": []})
        vider(code)
        ouverts.append(m)
        return m

    yield creer
    for m in ouverts:
        m.sftp.fermer()
        m.https.fermer()


def vider(code: str) -> None:
    shutil.rmtree(controle.LANDING / code, ignore_errors=True)


def pytest_sessionfinish(session):
    if MESURES:
        Path("/resultats/mesures.json").write_text(json.dumps(MESURES, ensure_ascii=False, indent=1), "utf-8")
