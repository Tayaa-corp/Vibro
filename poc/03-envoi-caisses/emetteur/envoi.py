"""Envoi vers depot.<domaine> : SFTP avec la clé du magasin, HTTPS si le port SFTP est fermé."""
from __future__ import annotations

import json
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import paramiko

from .boite import Livraison


class Injoignable(Exception):
    """Panne passagère : on réessaie."""


class Refus(Exception):
    """Réessayer ne sert à rien : serveur inconnu, clé refusée, droit manquant."""


class DejaOccupe(Exception):
    """Un fichier différent existe déjà sous ce nom : il faut un nouvel horodatage d'envoi."""


class PortFerme(Injoignable):
    """La connexion SFTP ne s'ouvre pas du tout."""


def par_sftp(depot: dict, livraison: Livraison) -> None:
    delai = depot.get("delai_s", 30)
    try:
        prise = socket.create_connection((depot["hote"], depot["port"]), timeout=delai)
    except OSError as e:
        raise PortFerme(str(e)) from e
    transport = None
    try:
        transport = paramiko.Transport(prise)
        transport.banner_timeout = transport.auth_timeout = delai
        type_cle, _ = depot["cle_hote"].split()[:2]
        transport.get_security_options().key_types = (type_cle,)
        transport.start_client(timeout=delai)
        recue = transport.get_remote_server_key()
        if f"{recue.get_name()} {recue.get_base64()}" != " ".join(depot["cle_hote"].split()[:2]):
            raise Refus("la clé d'hôte du serveur n'est pas celle attendue")
        transport.auth_publickey(depot["compte"], paramiko.Ed25519Key.from_private_key_file(depot["cle_ssh"]))
        sftp = paramiko.SFTPClient.from_transport(transport)
        sftp.get_channel().settimeout(delai)
        _creer_dossiers(sftp, livraison.chemin_distant)
        for fichier in livraison.fichiers():
            _deposer(sftp, fichier, f"{livraison.chemin_distant}/{fichier.name}")
    except paramiko.AuthenticationException as e:
        # paramiko lève la même erreur pour une clé refusée et pour une ligne coupée pendant l'authentification
        if "transport shut down" in str(e) or "timeout" in str(e).lower():
            raise Injoignable(str(e)) from e
        raise Refus(f"{type(e).__name__} : {e}") from e
    except PermissionError as e:
        raise Refus(f"{type(e).__name__} : {e}") from e
    except (paramiko.SSHException, EOFError, OSError) as e:
        raise Injoignable(f"{type(e).__name__} : {e}") from e
    finally:
        if transport:
            transport.close()
        prise.close()


def _taille(sftp: paramiko.SFTPClient, chemin: str) -> int | None:
    try:
        return sftp.stat(chemin).st_size
    except FileNotFoundError:
        return None


def _creer_dossiers(sftp: paramiko.SFTPClient, chemin: str) -> None:
    courant = ""
    for partie in chemin.strip("/").split("/"):
        courant += "/" + partie
        if _taille(sftp, courant) is None:
            sftp.mkdir(courant)


def _deposer(sftp: paramiko.SFTPClient, local: Path, distant: str) -> None:
    attendue, presente = local.stat().st_size, _taille(sftp, distant)
    if presente == attendue:
        return  # la coupure précédente est arrivée après l'écriture, avant l'accusé de réception
    if presente is not None:
        raise DejaOccupe(distant)
    sftp.put(str(local), distant, confirm=False)
    if _taille(sftp, distant) != attendue:
        raise Injoignable(f"taille reçue différente pour {distant}")


def par_https(depot: dict, livraison: Livraison) -> None:
    """API de SFTPGo. Elle n'accepte pas la clé SSH : il faut une clé d'API par magasin."""
    contexte = ssl.create_default_context(cafile=depot.get("autorite"))
    entetes = {"X-SFTPGO-API-KEY": Path(depot["cle_api"]).read_text().strip(), "Content-Type": "application/octet-stream"}

    def appeler(methode: str, route: str, corps: bytes | None = None, **parametres: str) -> bytes:
        url = f"{depot['url_https']}/api/v2/user/{route}?{urllib.parse.urlencode(parametres)}"
        requete = urllib.request.Request(url, data=corps, method=methode, headers=entetes)
        try:
            with urllib.request.urlopen(requete, timeout=depot.get("delai_s", 30), context=contexte) as reponse:
                return reponse.read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise Refus(f"HTTPS {e.code} sur {route}") from e
            if e.code == 404:
                return b"[]"
            raise Injoignable(f"HTTPS {e.code} sur {route}") from e
        except ssl.SSLCertVerificationError as e:
            raise Refus(f"certificat refusé : {e.reason}") from e
        except (urllib.error.URLError, OSError) as e:
            if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
                raise Refus(f"certificat refusé : {e.reason}") from e
            raise Injoignable(str(e)) from e

    presents = {f["name"]: f.get("size", 0) for f in json.loads(appeler("GET", "dirs", path=livraison.chemin_distant)) or []}
    for fichier in livraison.fichiers():
        if fichier.name in presents:
            if presents[fichier.name] != fichier.stat().st_size:
                raise DejaOccupe(fichier.name)
            continue
        appeler("POST", "files/upload", fichier.read_bytes(),
                path=f"{livraison.chemin_distant}/{fichier.name}", mkdir_parents="true")
