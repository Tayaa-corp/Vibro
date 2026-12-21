"""Ce que la passerelle et le magasin ne peuvent pas faire, même avec leur clé."""

import asyncio
from datetime import UTC, datetime, timedelta

import asyncssh
import pytest
import reception
from botocore.exceptions import ClientError
from conftest import ecrire
from maquette import BUCKET, CLES, creer_magasin, envoyer, rclone, s3_passerelle, versions


async def _lire(f, chemin):
    async with f.open(chemin, "rb") as h:
        return await h.read()


def sftp(code, action, cle=None):
    async def run():
        async with asyncssh.connect("sftpgo", 2022, username=code, client_keys=[str(CLES / (cle or code))],
                                    known_hosts=str(CLES / "known_hosts")) as c:
            async with c.start_sftp_client() as f:
                return await action(f)
    return asyncio.run(run())


@pytest.fixture
def depose(magasin, export):
    ecrire(export / "ventes.csv", "a;b\n1;2\n")
    assert envoyer(magasin, export).returncode == 0
    return magasin


@pytest.mark.parametrize("nom, action", {
    "lire": lambda f: _lire(f, "/brut/ventes.csv"),
    "supprimer": lambda f: f.remove("/brut/ventes.csv"),
    "renommer": lambda f: f.rename("/brut/ventes.csv", "/brut/autre.csv"),
    "supprimer le dossier": lambda f: f.rmdir("/brut"),
    "lien symbolique": lambda f: f.symlink("/brut/ventes.csv", "/brut/lien.csv"),
    "changer les dates": lambda f: f.utime("/brut/ventes.csv", (0, 0)),
    "déposer hors de brut": lambda f: _ecrire(f, "/ventes.csv"),
    "créer un autre dossier": lambda f: f.mkdir("/national"),
}.items(), ids=lambda x: x if isinstance(x, str) else "")
def test_action_refusee(depose, nom, action):
    avant = versions(f"{depose}/")
    with pytest.raises((asyncssh.SFTPError, OSError)):
        sftp(depose, action)
    assert versions(f"{depose}/") == avant


async def _ecrire(f, chemin, donnees=b"x;y\n"):
    async with f.open(chemin, "wb") as h:
        await h.write(donnees)


@pytest.mark.parametrize("chemin", ["/../1144/brut/x.csv", "/brut/../../1144/brut/x.csv",
                                    "../../1144/brut/x.csv", "/brut/..\\..\\x.csv", "/1144/brut/x.csv"])
def test_traversee_reste_chez_soi(depose, chemin):
    avant = versions("1144/")
    try:
        sftp(depose, lambda f: _ecrire(f, chemin))
    except (asyncssh.SFTPError, OSError):
        pass
    assert versions("1144/") == avant
    assert all(k.startswith(f"{depose}/brut/") for k in versions(depose))


def test_cle_d_un_autre_magasin_refusee(depose):
    creer_magasin("1144")
    with pytest.raises(asyncssh.PermissionDenied):
        sftp("1144", lambda f: f.listdir("/"), cle=depose)


def test_mot_de_passe_et_shell_refuses(depose):
    async def mdp():
        async with asyncssh.connect("sftpgo", 2022, username=depose, password="x", client_keys=None,
                                    known_hosts=None):
            pass

    async def shell():
        async with asyncssh.connect("sftpgo", 2022, username=depose, client_keys=[str(CLES / depose)],
                                    known_hosts=None) as c:
            r = await c.run("sha256sum /brut/ventes.csv")
            assert not r.stdout

    async def tunnel():
        async with asyncssh.connect("sftpgo", 2022, username=depose, client_keys=[str(CLES / depose)],
                                    known_hosts=None) as c:
            await c.open_connection("s3", 7070)

    with pytest.raises(asyncssh.PermissionDenied):
        asyncio.run(mdp())
    for essai in (shell, tunnel):
        with pytest.raises((asyncssh.Error, OSError)):
            asyncio.run(essai())


def test_magasin_refuse_un_faux_serveur(magasin, export, tmp_path):
    ecrire(export / "ventes.csv", "a;b\n1;2\n")
    faux = asyncssh.generate_private_key("ssh-ed25519").export_public_key().decode().strip()
    (tmp_path / "kh").write_text(f"[sftpgo]:2022 {faux}\n")
    r = rclone(magasin, "copy", str(export), "depot:brut", "--inplace", "--retries", "1",
               RCLONE_CONFIG_DEPOT_KNOWN_HOSTS_FILE=str(tmp_path / "kh"))
    assert r.returncode != 0 and not versions(f"{magasin}/")


def test_verrou_pose_a_la_reception(depose, s3):
    cle = f"{depose}/brut/ventes.csv"
    v = versions(cle)[cle][0]["VersionId"]
    gw = s3_passerelle()
    # Avant la réception, seule la politique S3 protège la version.
    for args in ({}, {"VersionId": v}):
        with pytest.raises(ClientError, match="AccessDenied"):
            gw.delete_object(Bucket=BUCKET, Key=cle, **args)

    reception.receptionner(s3, reception.journal(), BUCKET, f"{depose}/")

    r = s3.get_object_retention(Bucket=BUCKET, Key=cle, VersionId=v)["Retention"]
    assert r["Mode"] == "GOVERNANCE"
    assert r["RetainUntilDate"] > datetime.now(UTC) + timedelta(days=reception.VERROU_JOURS - 1)
    with pytest.raises(ClientError):  # même l'administrateur, sans dérogation explicite
        s3.delete_object(Bucket=BUCKET, Key=cle, VersionId=v)
    with pytest.raises(ClientError):  # la passerelle ne peut pas raccourcir le verrou
        gw.put_object_retention(Bucket=BUCKET, Key=cle, VersionId=v, BypassGovernanceRetention=True,
                                Retention={"Mode": "GOVERNANCE",
                                           "RetainUntilDate": datetime.now(UTC) + timedelta(seconds=5)})
    assert s3.head_object(Bucket=BUCKET, Key=cle, VersionId=v)


def test_purge_juridique_possible_avec_derogation(depose, s3):
    reception.receptionner(s3, reception.journal(), BUCKET, f"{depose}/")
    cle = f"{depose}/brut/ventes.csv"
    v = versions(cle)[cle][0]["VersionId"]
    s3.delete_object(Bucket=BUCKET, Key=cle, VersionId=v, BypassGovernanceRetention=True)
    assert cle not in versions(cle)


def test_depot_impossible_avec_verrou_par_defaut(export):
    """Constat sur SFTPGo 2.8.0. Si ce test échoue un jour, le verrou par défaut redevient possible."""
    from maquette import preparer_bucket
    preparer_bucket("landing-defaut", verrou_par_defaut=True)
    creer_magasin("3999", bucket="landing-defaut")
    ecrire(export / "ventes.csv", "a;b\n1;2\n")
    r = envoyer("3999", export)
    assert r.returncode != 0 and not versions("3999/", bucket="landing-defaut")
