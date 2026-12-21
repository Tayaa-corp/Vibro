"""Droits, clés et secours HTTPS sur la passerelle."""
from __future__ import annotations

import base64
import ssl
import urllib.error
import urllib.request

import paramiko
import pytest

from tests.conftest import CLE_HOTE

JOUR = "2025-10-01"


def ouvrir(compte: str, cle: str | None = None, mot_de_passe: str | None = None) -> paramiko.SFTPClient:
    transport = paramiko.Transport(("depot", 2022))
    transport.connect(username=compte, password=mot_de_passe,
                      pkey=paramiko.Ed25519Key.from_private_key_file(cle) if cle else None)
    return paramiko.SFTPClient.from_transport(transport)


@pytest.fixture
def livre(magasin):
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    assert m.nuit(JOUR) == 0
    return m


def test_le_compte_depose_et_liste_seulement(livre):
    sftp = ouvrir("1144", str(livre.etat / "cle_ssh"))
    dossier = f"/ventes/{JOUR}/{livre.recues()[0].name}"
    assert sorted(sftp.listdir(dossier)) == ["manifeste.json", "ventes.csv.gz"]
    manifeste = f"{dossier}/manifeste.json"
    for action in (
        lambda: sftp.open(manifeste, "r").read(),
        lambda: sftp.open(manifeste, "w").write(b"{}"),
        lambda: sftp.remove(manifeste),
        lambda: sftp.rename(manifeste, f"{dossier}/autre.json"),
        lambda: sftp.rmdir(dossier),
        lambda: sftp.truncate(manifeste, 0),
    ):
        with pytest.raises(PermissionError):
            action()
    assert livre.verdicts() == ["accepte"]


def test_un_magasin_ne_voit_pas_les_autres(livre, magasin):
    voisin = magasin("1154")
    voisin.installer()
    sftp = ouvrir("1154", str(voisin.etat / "cle_ssh"))
    assert sftp.listdir("/") == []
    for chemin in ("/../1144", "/../../landing/1144", "../1144/ventes"):
        with pytest.raises(FileNotFoundError):
            sftp.listdir(chemin)


def test_cle_dun_autre_magasin_et_mot_de_passe_refuses(livre, magasin):
    voisin = magasin("1154")
    voisin.installer()
    with pytest.raises(paramiko.AuthenticationException):
        ouvrir("1144", str(voisin.etat / "cle_ssh"))
    with pytest.raises(paramiko.SSHException):
        ouvrir("1144", mot_de_passe="1144")


def test_faux_serveur_rien_nest_envoye(magasin):
    m = magasin("1144")
    m.installer()
    m.vendre(JOUR)
    m.cle_hote = "ssh-ed25519 " + CLE_HOTE.split()[1][:-6] + "AAAAAA"
    assert m.nuit(JOUR) == 2
    assert "clé d'hôte" in m.erreur and m.recues() == []
    assert m.sftp.connexions == 1  # pas d'insistance


def test_changement_de_cle_sans_interruption(livre):
    """Procédure de docs/30-architecture/ingestion.md : ajouter la nouvelle, livrer, retirer l'ancienne."""
    cle = livre.etat / "cle_ssh"
    ancienne_publique = livre.lancer("installer").stdout.strip()
    ancienne = livre.racine / "ancienne"
    cle.rename(ancienne)
    nouvelle_publique = livre.lancer("installer").stdout.strip()
    assert nouvelle_publique != ancienne_publique
    livre.inscrire([ancienne_publique, nouvelle_publique])
    livre.vendre("2025-10-02")
    assert livre.nuit("2025-10-02") == 0
    livre.inscrire([nouvelle_publique])
    with pytest.raises(paramiko.AuthenticationException):
        ouvrir("1144", str(ancienne))
    livre.vendre("2025-10-03")
    assert livre.nuit("2025-10-03") == 0


def test_magasin_retire(livre):
    livre.passerelle.appliquer(livre.fiche | {"etat": "retire", "cles_publiques": []})
    livre.vendre("2025-10-02")
    assert livre.nuit("2025-10-02") == 2
    assert livre.recues("2025-10-02") == []


def test_port_22_ferme_secours_https(magasin):
    m = magasin("1144", secours=True)
    m.installer()
    m.sftp.fermer()
    for jour in (JOUR, "2025-10-02"):
        m.vendre(jour)
    assert m.nuit("2025-10-02") == 0
    assert m.verdicts() == ["accepte", "accepte"]
    assert {e["voie"] for e in m.journal("envoyee")} == {"https"}


def test_https_coupe_puis_repris(magasin):
    m = magasin("1144", secours=True)
    m.installer()
    m.sftp.fermer()
    m.vendre(JOUR)
    m.https.couper_apres = 6000
    assert m.nuit(JOUR) == 0
    assert len(m.journal("echec")) == 1
    assert [v for v in m.verdicts() if v != "attente"] == ["accepte"]


def test_https_exige_une_cle_api(magasin):
    """L'API de SFTPGo ne connaît pas la clé SSH : sans clé d'API, le port 22 fermé bloque le magasin."""
    m = magasin("1144", secours=True)
    m.installer()
    (m.etat / "cle_api").unlink()
    m.sftp.fermer()
    m.vendre(JOUR)
    assert m.nuit(JOUR) == 1 and m.recues() == []


def test_secours_https_nouvre_pas_de_mot_de_passe(magasin):
    m = magasin("1144", secours=True)
    m.installer()
    for essai in ("", "1144", "admin"):
        with pytest.raises(paramiko.SSHException):
            ouvrir("1144", mot_de_passe=essai)
        jeton = base64.b64encode(f"1144:{essai}".encode()).decode()
        requete = urllib.request.Request("https://depot:8443/api/v2/user/token", headers={"Authorization": f"Basic {jeton}"})
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(requete, context=ssl.create_default_context(cafile="/tls/ac.pem"))
        assert e.value.code == 401


def test_cle_api_a_les_memes_droits_que_sftp(magasin):
    m = magasin("1144", secours=True)
    m.installer()
    m.vendre(JOUR)
    m.nuit(JOUR)
    contexte = ssl.create_default_context(cafile="/tls/ac.pem")
    chemin = f"/ventes/{JOUR}/{m.recues()[0].name}/manifeste.json"
    cle = (m.etat / "cle_api").read_text()
    for methode, route in (("GET", "files"), ("DELETE", "files"), ("POST", "files/upload")):
        requete = urllib.request.Request(f"https://depot:8443/api/v2/user/{route}?path={chemin}", method=methode,
                                         data=b"{}" if methode == "POST" else None, headers={"X-SFTPGO-API-KEY": cle})
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(requete, context=contexte)
        assert e.value.code == 403, (methode, e.value.code)
    assert m.verdicts() == ["accepte"]
