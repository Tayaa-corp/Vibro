"""Un magasin compromis dépose ce qu'il veut : rien ne casse, rien ne déborde, tout est gardé."""

import asyncio
import io
import tracemalloc
import zipfile
from pathlib import Path

import asyncssh
import pytest
import reception
from conftest import ecrire
from maquette import BUCKET, CLES, creer_magasin, envoyer, s3_passerelle, versions
from test_1_droits_verrou import _ecrire, sftp

BOMBE_XML = b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "ha">' + b"".join(
    b'<!ENTITY %c "%s">' % (c, b"&%c;" % (c - 1) * 10) for c in range(ord("b"), ord("k"))) + b"]><l>&j;</l>"
XXE = b'<?xml version="1.0"?><!DOCTYPE v [<!ENTITY x SYSTEM "file:///etc/passwd">]><v>&x;</v>'


def _zip() -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("ventes.csv", b"0" * 10_000_000)
    return b.getvalue()


HOSTILES = {
    "exécutable renommé": ("ventes.csv", b"MZ\x90\x00" + b"\x00" * 200, "exécutable Windows"),
    "zip renommé": ("ventes.csv", _zip(), "archive ZIP"),
    "gzip renommé": ("ventes.csv", b"\x1f\x8b\x08\x00abc", "archive gzip"),
    "octets nuls": ("ventes.csv", b"a;b\n1;\x002\n", "octets nuls"),
    "UTF-16": ("ventes.csv", "a;b\n1;2\n".encode("utf-16"), "octets nuls"),
    "vide": ("ventes.csv", b"", "vide"),
    "ligne de 5 Mo": ("ventes.csv", b"a" * 5_000_000, "ligne démesurée"),
    "XML entité externe": ("ventes.xml", XXE, "DTD"),
    "XML bombe": ("ventes.xml", BOMBE_XML, "DTD"),
    "XML imbriqué": ("ventes.xml", b"<a>" * 100_000 + b"</a>" * 100_000, "imbriqué"),
    "XML tronqué": ("ventes.xml", b"<ventes><ticket>", "illisible"),
    "JSON imbriqué": ("ventes.json", b"[" * 1_000_000 + b"]" * 1_000_000, "imbriqué"),
    "JSON tronqué": ("ventes.json", b'[{"id": 1}, {"id"', "illisible"),
    "nom avec espace": ("ventes du jour.csv", b"a;b\n", "nom de fichier"),
    "nom formule": ("=cmd.csv", b"a;b\n", "nom de fichier"),
    "nom avec retour ligne": ("a\nb.csv", b"a;b\n", "nom de fichier"),
    "nom inversé (RTL)": ("ventes‮vsc.csv", b"a;b\n", "nom de fichier"),
    "nom d'option": ("--config.csv", b"a;b\n", "nom de fichier"),
    "nom de 200 caractères": ("v" * 196 + ".csv", b"a;b\n", "nom de fichier"),
}


@pytest.mark.parametrize("nom, contenu, motif", HOSTILES.values(), ids=list(HOSTILES))
def test_mis_en_quarantaine_et_conserve(magasin, s3, nom, contenu, motif):
    async def deux(f):
        await f.makedirs("/brut", exist_ok=True)
        await _ecrire(f, "/brut/sain.csv", b"a;b\n1;2\n")
        await _ecrire(f, "/brut/" + nom, contenu)
    sftp(magasin, deux)
    tracemalloc.start()
    v = {x.cle.split("/", 2)[2]: x for x in reception.receptionner(s3, reception.journal(), BUCKET, f"{magasin}/")}
    pic = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert v["sain.csv"].etat == "accepte", "un fichier hostile n'arrête pas les autres"
    assert v[nom].etat == "quarantaine" and motif in v[nom].motif
    assert pic < 60 << 20
    r = s3.get_object_retention(Bucket=BUCKET, Key=v[nom].cle, VersionId=v[nom].version)["Retention"]
    assert r["Mode"] == "GOVERNANCE"


def test_formule_signalee_pas_rejetee():
    assert "2 champ" in reception.controler("3001/brut/v.csv", b'lib;px\n=HYPERLINK("http://x");-1,50\n@SUM(A1);2\n')
    assert reception.controler("3001/brut/v.csv", b"lib;px\npomme;-1,50\n") == ""


@pytest.mark.parametrize("chemin", sorted(Path("/echantillon").glob("ventes-*")) + sorted(Path("/echantillon").glob("stock-*")),
                         ids=lambda p: p.name)
def test_les_vrais_fichiers_du_client_passent(chemin):
    reception.controler(f"1144/brut/{chemin.name}", chemin.read_bytes())


@pytest.mark.parametrize("nom", ["virus.exe", "ventes.csv.exe", "script.sh", "ventes.zip", "sans_extension"])
def test_extension_refusee_par_la_passerelle(magasin, nom):
    with pytest.raises(asyncssh.SFTPError):
        sftp(magasin, lambda f: _ecrire(f, "/brut/" + nom))
    assert not any(nom in k for k in versions(magasin))


def _avec_dossier(chemin, donnees):
    async def a(f):
        await f.makedirs("/brut", exist_ok=True)
        await _ecrire(f, chemin, donnees)
    return a


def test_fichier_trop_gros_coupe(magasin):
    _limiter(magasin, max_upload_file_size=10 << 20)
    with pytest.raises((asyncssh.SFTPError, OSError)):
        sftp(magasin, _avec_dossier("/brut/gros.csv", b"1;2\n" * (5 << 20)))
    assert f"{magasin}/brut/gros.csv" not in versions(magasin)


def _limiter(code, **champs):
    """Applique une limite au compte, dans ses filtres ou à sa racine."""
    import requests
    from maquette import API, _entetes
    h = _entetes()
    u = requests.get(f"{API}/users/{code}", headers=h, timeout=10).json()
    for k, v in champs.items():
        (u["filters"] if k in ("max_upload_file_size",) else u)[k] = v
    r = requests.put(f"{API}/users/{code}", json=u, headers=h, timeout=10)
    assert r.status_code == 200, r.text


def test_inondation_arretee_par_le_quota(magasin):
    """Une clé volée remplit un bucket verrouillé : chaque remplacement ajoute une version."""
    _limiter(magasin, upload_data_transfer=20)
    async def inonder(f):
        await f.makedirs("/brut", exist_ok=True)
        for _ in range(10):
            await _ecrire(f, "/brut/ventes.csv", b"1;2\n" * (1 << 20))
    with pytest.raises((asyncssh.SFTPError, OSError)):
        sftp(magasin, inonder)
    total = sum(v["Size"] for lot in versions(magasin).values() for v in lot)
    assert 12 << 20 <= total <= 24 << 20


def test_sessions_par_compte_limitees(magasin):
    _limiter(magasin, max_sessions=3)
    async def ouvrir():
        lot = [await asyncssh.connect("sftpgo", 2022, username=magasin, client_keys=[str(CLES / magasin)],
                                      known_hosts=None) for _ in range(3)]
        try:
            with pytest.raises((asyncssh.Error, OSError)):
                for c in lot:
                    await c.start_sftp_client()
                async with asyncssh.connect("sftpgo", 2022, username=magasin, client_keys=[str(CLES / magasin)],
                                            known_hosts=None) as c:
                    await c.start_sftp_client()
        finally:
            for c in lot:
                c.close()
    asyncio.run(ouvrir())


def test_envoi_normal_avec_fichier_hostile_a_cote(magasin, export, s3):
    """La tâche du magasin ne suit pas les liens et ne s'arrête pas sur un nom étrange."""
    ecrire(export / "ventes.csv", "a;b\n1;2\n")
    ecrire(export / "a b=.csv", "a;b\n")
    (export / "secret.csv").symlink_to("/etc/passwd")
    r = envoyer(magasin, export)
    assert r.returncode == 0, r.stderr
    noms = {k.split("/", 2)[2] for k in versions(f"{magasin}/")} - {""}
    assert noms == {"ventes.csv", "a b=.csv", "empreintes.sha256"}


def test_passerelle_ne_peut_rien_hors_du_bucket(s3):
    with pytest.raises(Exception, match="AccessDenied"):
        s3_passerelle().put_bucket_policy(Bucket=BUCKET, Policy="{}")
    with pytest.raises(Exception, match="AccessDenied"):
        s3_passerelle().put_object_lock_configuration(Bucket=BUCKET, ObjectLockConfiguration={"ObjectLockEnabled": "Enabled"})
