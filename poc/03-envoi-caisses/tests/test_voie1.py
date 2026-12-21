"""Voie 1 : l'émetteur de référence, sur les trois caisses du réseau."""
from __future__ import annotations

import csv
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import threading
import time
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import paramiko
import pytest

from caisses import simuler
from tests import controle
from tests.conftest import CLE_HOTE, MESURES, jours

VOIE1 = ["1144", "1139", "1154"]
JOUR = "2025-10-01"


def attendu(code: str) -> dict[str, tuple[int, int, Decimal]]:
    """Totaux par jour lus directement dans les fichiers du client, sans passer par le simulateur ni par l'émetteur."""
    lignes: list[tuple[str, str, str]] = []
    if code == "1144":
        with open("/data/ventes-bel-air.csv", encoding="utf-8") as f:
            for l in csv.DictReader(f, delimiter=";"):
                j, m, a = l["Date"].split("/")
                lignes.append((f"{a}-{m}-{j}", l["Ticket"], l["Total"].replace(",", ".")))
    elif code == "1139":
        with open("/data/ventes-les-portes.csv", encoding="utf-8") as f:
            lignes = [(l["horodatage"][:10], l["id_ticket"], l["montant"]) for l in csv.DictReader(f)]
    else:
        for t in json.loads(Path("/data/ventes-centre-ville.json").read_text("utf-8")):
            lignes += [(t["horodatage"][:10], t["id_ticket"], str(l["montant"])) for l in t["lignes"]]
    totaux: dict[str, tuple[set, int, Decimal]] = {}
    for jour, ticket, montant in lignes:
        tickets, nb, ca = totaux.get(jour, (set(), 0, Decimal(0)))
        totaux[jour] = (tickets | {ticket} if ticket not in tickets else tickets, nb + 1, ca + Decimal(montant))
    return {j: (len(t), n, ca) for j, (t, n, ca) in totaux.items()}


@pytest.mark.parametrize("code", VOIE1)
def test_une_nuit_normale(magasin, code):
    m = magasin(code)
    m.installer()
    m.vendre(JOUR)
    assert m.nuit(JOUR) == 0
    assert m.verdicts() == ["accepte"]
    manifeste = json.loads((m.recues()[0] / "manifeste.json").read_bytes())
    assert (manifeste["nb_tickets"], manifeste["nb_lignes"], Decimal(manifeste["ca_ttc"])) == attendu(code)[JOUR]


@pytest.mark.parametrize("code", VOIE1)
def test_trimestre_entier_avec_coupures(magasin, code):
    """92 nuits de suite, une ligne coupée une nuit sur trois, aucune action humaine."""
    m, periode, totaux = magasin(code), jours("2025-10-01", 92), attendu(code)
    m.installer()
    codes = Counter()
    for i, jour in enumerate(periode):
        m.vendre(jour)
        if i % 3 == 1:
            m.sftp.couper_apres = 2000 + (i * 977) % 9000
        codes[m.nuit(jour)] += 1
    assert codes == {0: 92}
    assert m.verdicts() == ["accepte"] * 92
    for dossier in m.recues():
        manifeste = json.loads((dossier / "manifeste.json").read_bytes())
        lus = (manifeste["nb_tickets"], manifeste["nb_lignes"], Decimal(manifeste["ca_ttc"]))
        assert lus == totaux.get(dossier.parent.name, (0, 0, Decimal(0))), dossier.parent.name
    coupures = len(m.journal("echec"))
    assert coupures >= 20
    MESURES[f"trimestre_{code}"] = {
        "nuits": 92, "coupures": coupures, "livraisons": len(m.recues()),
        "lignes": sum(t[1] for t in totaux.values()), "ca_ttc": str(sum(t[2] for t in totaux.values())),
        "octets_envoyes": sum(e["octets"] for e in m.journal("envoyee")),
    }


@pytest.mark.parametrize("code", VOIE1)
def test_aucun_operateur_ni_ticket_en_clair(magasin, code):
    m = magasin(code)
    m.installer()
    m.vendre(JOUR)
    m.nuit(JOUR)
    dossier = m.recues()[0]
    contenu = controle.contenu(dossier)
    lignes = controle.lire(next(dossier.glob("ventes.*")).name, contenu)
    assert {l["operateur"] for l in lignes} == {""}
    assert all(len(l["ticket"]) == 32 for l in lignes)
    prefixe = {"1144": b"MAG_BELAIR-2025", "1139": b"0042-2025", "1154": b"CTV-2025"}[code]
    assert prefixe not in contenu
    assert prefixe.decode() not in (m.etat / "journal.jsonl").read_text()


def test_bel_air_le_reste_du_fichier_est_intact(magasin):
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    m.nuit(JOUR)
    source = simuler.csv_du_jour("MAG_BELAIR", date.fromisoformat(JOUR)).splitlines()
    recu = controle.contenu(m.recues()[0]).splitlines()
    sans = lambda l: [c for i, c in enumerate(l.split(b";")) if i not in (0, 5)]
    assert [sans(l) for l in recu] == [sans(l) for l in source]


def test_jour_ferme_livre_un_manifeste_a_zero(magasin):
    """25 décembre : aucun ticket. Le central doit pouvoir distinguer « fermé » et « absent »."""
    m = magasin("1144", "2025-12-25")
    m.installer()
    m.vendre("2025-12-25")
    assert m.nuit("2025-12-25") == 0
    assert m.verdicts() == ["accepte"]
    assert json.loads((m.recues()[0] / "manifeste.json").read_bytes())["nb_lignes"] == 0


def test_export_absent_puis_rattrape(magasin):
    m = magasin("1144")
    m.installer()
    assert m.nuit(JOUR) == 1
    assert m.recues() == [] and len(m.journal("sortie_manquante")) == 1
    for jour in jours(JOUR, 2):
        m.vendre(jour)
    assert m.nuit("2025-10-02") == 0
    assert [d.parent.name for d in m.recues()] == jours(JOUR, 2)


def test_serveur_eteint_trois_nuits(magasin):
    m = magasin("1154")
    m.installer()
    for jour in jours(JOUR, 4):
        m.vendre(jour)
    assert m.nuit("2025-10-04") == 0  # seule la quatrième nuit a tourné
    assert [d.parent.name for d in m.recues()] == jours(JOUR, 4)
    assert m.verdicts() == ["accepte"] * 4


def test_passerelle_injoignable_dix_nuits(magasin):
    """Plus long que les 7 jours de conservation : rien ne doit être purgé avant l'envoi."""
    m = magasin("1144")
    m.installer()
    m.sftp.fermer()
    for jour in jours(JOUR, 10):
        m.vendre(jour)
        assert m.nuit(jour) == 1
    m.sftp.ouvrir()
    m.vendre("2025-10-11")
    assert m.nuit("2025-10-11") == 0
    assert [d.parent.name for d in m.recues()] == jours(JOUR, 11)
    assert m.verdicts() == ["accepte"] * 11


@pytest.mark.parametrize("part", [p / 100 for p in range(3, 99, 5)])
def test_coupure_a_tout_moment(magasin, part):
    """Un premier envoi donne la taille totale. Le deuxième, identique, est coupé à une part de cette taille."""
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    assert m.nuit(JOUR) == 0
    total = m.sftp.montant
    shutil.rmtree(controle.LANDING / m.code / "ventes")
    shutil.rmtree(m.etat / "boite")
    for fichier in ("prepares.json", "journal.jsonl"):
        (m.etat / fichier).unlink()
    m.sftp.couper_apres = int(total * part)
    assert m.nuit(JOUR) == 0
    assert len(m.journal("echec")) == 1 and m.sftp.connexions == 3
    arrives = [sorted(f.name for f in d.iterdir()) for d in m.recues()]
    MESURES.setdefault("coupures", {})[f"{part:.0%}"] = {"octets": int(total * part), "sur": total, "dossiers": arrives}
    assert [v for v in m.verdicts() if v != "attente"] == ["accepte"]


def test_coupure_pendant_lauthentification(magasin):
    """Défaut trouvé par ce POC : la coupure passait pour une clé refusée, et l'émetteur demandait une intervention."""
    cle_serveur = paramiko.ECDSAKey.generate()
    ecoute = socket.create_server(("127.0.0.1", 0))

    class Raccroche(paramiko.ServerInterface):
        def get_allowed_auths(self, username):
            return "publickey"

        def check_auth_publickey(self, username, key):
            transports[-1].close()
            return paramiko.AUTH_FAILED

    transports: list[paramiko.Transport] = []

    def servir() -> None:
        while True:
            try:
                client, _ = ecoute.accept()
            except OSError:
                return
            transports.append(paramiko.Transport(client))
            transports[-1].add_server_key(cle_serveur)
            transports[-1].start_server(server=Raccroche(), event=threading.Event())

    threading.Thread(target=servir, daemon=True).start()
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    bonne_ligne = m.sftp
    m.sftp = SimpleNamespace(port=ecoute.getsockname()[1], fermer=ecoute.close)
    m.cle_hote = f"{cle_serveur.get_name()} {cle_serveur.get_base64()}"
    assert m.nuit(JOUR) == 1, m.erreur  # à reprendre, pas d'intervention demandée
    assert len(m.journal("echec")) == 3 and m.journal("refus") == []
    m.sftp.fermer()
    m.sftp, m.cle_hote = bonne_ligne, CLE_HOTE
    assert m.nuit(JOUR) == 0
    assert m.verdicts() == ["accepte"]


def test_coupure_sans_reprise_reste_invisible_au_central(magasin):
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    m.essais, m.sftp.couper_apres = 1, 9000
    assert m.nuit(JOUR) == 1
    assert set(m.verdicts()) <= {"attente"}


def test_processus_tue_pendant_envoi(magasin):
    """Coupure de courant : le processus meurt sans prévenir, la nuit suivante rattrape."""
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    m.sftp.debit = 4000
    p = subprocess.Popen(m.commande("nuit", "--jour", JOUR), cwd="/poc")
    while m.sftp.montant < 6000:
        time.sleep(0.05)
    os.kill(p.pid, signal.SIGKILL)
    p.wait()
    assert "accepte" not in m.verdicts()
    m.sftp.debit = None
    m.vendre("2025-10-02")
    assert m.nuit("2025-10-02") == 0
    assert m.verdicts(JOUR)[-1] == "accepte" and m.verdicts("2025-10-02") == ["accepte"]


def test_relancer_ne_renvoie_rien(magasin):
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    for _ in range(3):
        assert m.nuit(JOUR) == 0
    assert len(m.recues()) == 1 and m.sftp.connexions == 1


def test_ticket_arrive_en_retard(magasin):
    """La caisse corrige un jour déjà livré : une deuxième livraison part, la première reste."""
    m = magasin("1144")
    m.installer()
    complet = simuler.csv_du_jour("MAG_BELAIR", date.fromisoformat(JOUR))
    m.vendre(JOUR)
    fichier = m.export / "VENTES_20251001.csv"
    fichier.write_bytes(b"".join(complet.splitlines(keepends=True)[:-5]))
    simuler.vieillir(fichier, 3600)
    assert m.nuit(JOUR) == 0
    m.vendre(JOUR)
    m.vendre("2025-10-02")
    assert m.nuit("2025-10-02") == 0
    assert m.verdicts(JOUR) == ["accepte", "accepte"]
    nb = [json.loads((d / "manifeste.json").read_bytes())["nb_lignes"] for d in m.recues(JOUR)]
    assert nb[1] - nb[0] == 5


def test_export_en_cours_decriture(magasin):
    """La caisse écrit encore à l'heure de l'envoi : l'émetteur attend la fin."""
    m = magasin("1144")
    m.installer()
    m.essais = 8
    m.export.mkdir()
    complet = simuler.csv_du_jour("MAG_BELAIR", date.fromisoformat(JOUR)).splitlines(keepends=True)
    fichier = m.export / "VENTES_20251001.csv"

    def ecrire() -> None:
        with open(fichier, "wb", buffering=0) as f:
            for i in range(0, len(complet), len(complet) // 6):
                f.write(b"".join(complet[i:i + len(complet) // 6]))
                time.sleep(0.4)

    ecriture = threading.Thread(target=ecrire)
    ecriture.start()
    time.sleep(0.2)
    assert m.nuit(JOUR) == 0
    ecriture.join()
    assert m.verdicts() == ["accepte"]
    assert len(controle.contenu(m.recues()[0]).splitlines()) == len(complet)


def test_deux_envois_en_meme_temps(magasin):
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    m.sftp.debit = 8000
    premier = subprocess.Popen(m.commande("nuit", "--jour", JOUR), cwd="/poc")
    while m.sftp.montant < 1000:
        time.sleep(0.05)
    assert m.nuit(JOUR) == 1 and "déjà en cours" in m.erreur
    assert premier.wait() == 0
    assert m.verdicts() == ["accepte"]


def test_livraison_alteree_est_rejetee(magasin):
    """Le contrôle à l'arrivée voit un fichier modifié et un manifeste d'un autre magasin."""
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    m.nuit(JOUR)
    dossier = m.recues()[0]
    assert controle.verifier(dossier, "CTV", {"alphacaisse-7.1"}) == "rejet : magasin"
    assert controle.verifier(dossier, "MAG_BELAIR", {"alphacaisse-6.0"}) == "quarantaine : version"
    donnees = dossier / "ventes.csv.gz"
    donnees.write_bytes(donnees.read_bytes()[:-1] + b"x")
    assert controle.verifier(dossier, "MAG_BELAIR", {"alphacaisse-7.1"}) == "rejet : empreinte"
