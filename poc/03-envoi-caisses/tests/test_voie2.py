"""Voie 2 : rclone copie le dossier d'export, sans connecteur. Grand Large (latin-1) et Le Marché."""
from __future__ import annotations

import os
import subprocess
import time
from datetime import date

import pytest

from caisses import simuler
from tests import controle
from tests.conftest import CLE_HOTE, jours

JOUR = "2025-10-01"
RETENUES = ["--inplace", "--update", "--min-age", "2s", "--sftp-set-modtime=false", "--sftp-disable-hashcheck"]


def copier(m, *options: str) -> subprocess.CompletedProcess:
    connus = m.racine / "known_hosts"
    connus.write_text(f"[127.0.0.1]:{m.sftp.port} {CLE_HOTE}\n")
    return subprocess.run(
        ["rclone", "copy", str(m.export), ":sftp:brut", "--config", "/dev/null", "-v",
         "--sftp-host", "127.0.0.1", "--sftp-port", str(m.sftp.port), "--sftp-user", m.code,
         "--sftp-key-file", str(m.etat / "cle_ssh"), "--sftp-known-hosts-file", str(connus),
         "--retries", "3", "--retries-sleep", "200ms", "--low-level-retries", "2", *options],
        capture_output=True, text=True, timeout=120)


def recus(m) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in (controle.LANDING / m.code / "brut").glob("*")}


@pytest.fixture(params=["1217", "1136"])
def m(request, magasin):
    m = magasin(request.param)
    m.installer()
    return m


def test_copie_identique_octet_pour_octet(m):
    for jour in jours(JOUR, 5):
        m.vendre(jour)
    assert copier(m, *RETENUES).returncode == 0
    assert recus(m) == {p.name: p.read_bytes() for p in m.export.iterdir()}


def test_deuxieme_passage_ne_renvoie_rien(m):
    m.vendre(JOUR)
    copier(m, *RETENUES)
    time.sleep(2.1)
    avant = (controle.LANDING / m.code / "brut" / "VENTES_20251001.csv").stat().st_mtime_ns
    r = copier(m, *RETENUES)
    assert r.returncode == 0 and "Copied" not in r.stderr
    assert (controle.LANDING / m.code / "brut" / "VENTES_20251001.csv").stat().st_mtime_ns == avant


def test_repassage_immediat_renvoie_le_fichier(m):
    """Piège : --min-age filtre aussi les fichiers distants. Un dépôt trop récent paraît absent et repart."""
    m.vendre(JOUR)
    copier(m, *RETENUES)
    assert "Copied (new)" in copier(m, *RETENUES).stderr
    assert recus(m)["VENTES_20251001.csv"] == (m.export / "VENTES_20251001.csv").read_bytes()


def corriger_sans_changer_la_taille(m) -> bytes:
    fichier = m.export / "VENTES_20251001.csv"
    contenu = fichier.read_bytes()
    corrige = contenu.replace(b"1,", b"2,", 1)
    assert corrige != contenu and len(corrige) == len(contenu)
    fichier.write_bytes(corrige)
    return corrige


def test_correction_de_meme_taille_est_renvoyee(m):
    m.vendre(JOUR)
    copier(m, *RETENUES)
    time.sleep(1.1)
    corrige = corriger_sans_changer_la_taille(m)
    time.sleep(2.1)  # --min-age
    assert copier(m, *RETENUES).returncode == 0
    assert recus(m)["VENTES_20251001.csv"] == corrige


def test_taille_seule_rate_la_correction(m):
    """Pourquoi --size-only est écarté : un prix corrigé ne change pas la taille du fichier."""
    m.vendre(JOUR)
    copier(m, *RETENUES)
    corrige = corriger_sans_changer_la_taille(m)
    assert copier(m, "--inplace", "--size-only", "--sftp-set-modtime=false", "--sftp-disable-hashcheck").returncode == 0
    assert recus(m)["VENTES_20251001.csv"] != corrige


def test_options_par_defaut_echouent(m):
    """rclone écrit un .partial puis le renomme : le compte n'a pas ce droit."""
    m.vendre(JOUR)
    r = copier(m)
    assert r.returncode != 0 and "VENTES_20251001.csv" not in recus(m)
    assert "denied" in r.stderr.lower()


def test_fichier_en_cours_decriture_est_ignore(m):
    m.vendre(JOUR)
    simuler.vieillir(m.export / "VENTES_20251001.csv", 0)
    assert copier(m, *RETENUES).returncode == 0
    assert recus(m) == {}
    time.sleep(2.1)
    assert copier(m, *RETENUES).returncode == 0
    assert list(recus(m)) == ["VENTES_20251001.csv"]


def test_horloge_du_magasin_en_retard(m):
    """Limite connue : si l'horloge du magasin retarde, --update croit le fichier distant plus récent."""
    m.vendre(JOUR)
    copier(m, *RETENUES)
    corrige = corriger_sans_changer_la_taille(m)
    simuler.vieillir(m.export / "VENTES_20251001.csv", 3600)
    time.sleep(2.1)
    assert copier(m, *RETENUES).returncode == 0
    assert recus(m)["VENTES_20251001.csv"] != corrige


def test_coupure_reprise(m):
    m.vendre(JOUR)
    m.sftp.couper_apres = 6000
    assert copier(m, *RETENUES).returncode == 0
    assert m.sftp.connexions >= 2
    assert recus(m)["VENTES_20251001.csv"] == (m.export / "VENTES_20251001.csv").read_bytes()


def test_voie_2_transporte_operateur_et_ticket(m):
    """Rappel RGPD : le fichier brut garde l'identifiant de ticket, à retirer au chargement."""
    m.vendre(JOUR)
    copier(m, *RETENUES)
    assert f"{m.fiche['code_editeur']}-20251001-".encode() in recus(m)["VENTES_20251001.csv"]
