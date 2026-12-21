"""Rejouer, couper, corriger : une seule version utile par contenu, aucune perte."""

import subprocess
import time

import pytest
import reception
from conftest import ecrire
from coupure import Relais
from maquette import BUCKET, env_magasin, envoyer, s3_admin, versions


def nb(code, nom="ventes.csv"):
    cle = f"{code}/brut/{nom}"
    return len(versions(cle).get(cle, []))


def recevoir(s3, db, code):
    return [v.etat for v in reception.receptionner(s3, db, BUCKET, f"{code}/")
            if not v.cle.endswith(reception.EMPREINTES)]


def test_trente_nuits_sans_changement(magasin, export, s3):
    for j in range(3):
        ecrire(export / f"ventes_{j}.csv", f"jour;{j}\n")
    for _ in range(30):
        assert envoyer(magasin, export, age_min="5m").returncode == 0
    assert [nb(magasin, f"ventes_{j}.csv") for j in range(3)] == [1, 1, 1]
    db = reception.journal()
    assert recevoir(s3, db, magasin) == ["accepte"] * 3
    assert recevoir(s3, db, magasin) == []


@pytest.mark.parametrize("contenu, age_s", [
    ("a;b\n1;3\n", 0),        # même taille, fichier modifié ensuite
    ("a;b\n1;33\n", 0),       # autre taille
    ("a;b\n1;33\n", 86_400),  # autre taille, date ancienne : copie qui garde la date, horloge en retard
], ids=["même taille", "autre taille", "date ancienne"])
def test_correction_transmise(magasin, export, s3, contenu, age_s):
    db = reception.journal()
    ecrire(export / "ventes.csv", "a;b\n1;2\n")
    envoyer(magasin, export)
    assert recevoir(s3, db, magasin) == ["accepte"]
    time.sleep(1.1)
    ecrire(export / "ventes.csv", contenu, age_s)
    envoyer(magasin, export)
    assert nb(magasin) == 2 and recevoir(s3, db, magasin) == ["accepte"]


def test_correction_invisible_signalee_par_les_empreintes(magasin, export, s3):
    """Même taille et date ancienne : rclone ne voit rien, le central doit le savoir."""
    ecrire(export / "ventes.csv", "a;b\n1;2\n")
    envoyer(magasin, export)
    assert reception.ecarts(s3, BUCKET, magasin) == {}
    ecrire(export / "ventes.csv", "a;b\n1;9\n", 86_400)
    envoyer(magasin, export)
    assert nb(magasin) == 1
    assert reception.ecarts(s3, BUCKET, magasin) == {"ventes.csv": "différent"}


def test_retour_a_une_ancienne_version(magasin, export, s3):
    db = reception.journal()
    for c in ("A", "B", "A"):
        ecrire(export / "ventes.csv", f"{c}\n", 0)
        envoyer(magasin, export)
        assert recevoir(s3, db, magasin) == ["accepte"]
        time.sleep(1.1)


def test_deux_envois_en_meme_temps(magasin, export, s3):
    ecrire(export / "ventes.csv", b"1;2\n" * (2 << 20))
    env = env_magasin(magasin, AGE_MIN="0s", PAUSE="1")
    p = [subprocess.Popen(["/poc/envoi.sh", str(export)], env=env, stderr=subprocess.DEVNULL) for _ in range(2)]
    assert [x.wait() for x in p] == [0, 0]
    etats = recevoir(s3, reception.journal(), magasin)
    assert etats.count("accepte") == 1 and set(etats) <= {"accepte", "doublon"}


@pytest.mark.parametrize("apres_mo", [1, 8, 25])
def test_liaison_coupee_puis_reprise(magasin, export, s3, apres_mo):
    ecrire(export / "ventes.csv", b"0123456789;abcde\n" * (30 * 61_681))
    relais = Relais(couper_apres=apres_mo << 20)
    kh = export.parent / "kh"
    kh.write_text(open("/cles/known_hosts").read().replace("[sftpgo]:2022", f"[127.0.0.1]:{relais.port}"))
    r = envoyer(magasin, export, hote="127.0.0.1", port=relais.port, RCLONE_CONFIG_DEPOT_KNOWN_HOSTS_FILE=str(kh))
    relais.fermer()
    time.sleep(1)
    assert relais.coupures and r.returncode != 0
    assert nb(magasin) == 0, "aucun fichier tronqué ne doit apparaître"
    assert envoyer(magasin, export).returncode == 0
    assert nb(magasin) == 1 and reception.ecarts(s3, BUCKET, magasin) == {}
    assert not s3_admin().list_multipart_uploads(Bucket=BUCKET, Prefix=magasin).get("Uploads")


def test_export_en_cours_d_ecriture_attendu(magasin, export):
    ecrire(export / "ventes.csv", "a;b\n", age_s=10)
    assert envoyer(magasin, export, age_min="5m").returncode == 0
    assert nb(magasin) == 0
    ecrire(export / "ventes.csv", "a;b\n1;2\n", age_s=600)
    envoyer(magasin, export, age_min="5m")
    assert nb(magasin) == 1


def test_dossier_vide_donne_un_signal_de_vie(magasin, export, s3):
    assert envoyer(magasin, export).returncode == 0
    assert nb(magasin, reception.EMPREINTES) == 1 and reception.ecarts(s3, BUCKET, magasin) == {}
