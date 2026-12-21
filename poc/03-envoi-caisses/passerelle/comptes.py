"""Crée les comptes SFTPGo depuis le registre. Tient la place du rôle Ansible prévu par l'architecture."""
from __future__ import annotations

import base64
import json
import ssl
import urllib.error
import urllib.request

# Voie 1 : un fichier déposé ne se remplace pas. Voie 2 : rclone réécrit un export corrigé sous le même nom.
DROITS = {1: ["list", "upload", "create_dirs"], 2: ["list", "upload", "create_dirs", "overwrite"]}


class Passerelle:
    def __init__(self, url: str, admin: str, mot_de_passe: str, autorite: str):
        self.url, self.contexte = url, ssl.create_default_context(cafile=autorite)
        jeton = base64.b64encode(f"{admin}:{mot_de_passe}".encode()).decode()
        self.entetes = {"Authorization": f"Basic {jeton}"}
        self.entetes = {"Authorization": f"Bearer {self.appeler('GET', 'token')['access_token']}"}

    def appeler(self, methode: str, route: str, corps: dict | None = None) -> dict:
        requete = urllib.request.Request(f"{self.url}/api/v2/{route}", method=methode, headers=self.entetes,
                                         data=json.dumps(corps).encode() if corps is not None else None)
        with urllib.request.urlopen(requete, context=self.contexte, timeout=15) as reponse:
            return json.loads(reponse.read() or b"{}")

    def appliquer(self, magasin: dict) -> None:
        code = magasin["code_national"]
        existe = self._existe(code)
        if magasin["etat"] == "retire":
            if existe:
                self.appeler("DELETE", f"users/{code}")
            return
        secours = magasin.get("secours_https", False)
        # SFTPGo range la clé d'API dans la méthode « password ». L'interdire fermerait aussi le secours HTTPS.
        # Le compte n'a aucun mot de passe : la méthode est permise, mais seule la clé d'API l'ouvre.
        interdites = ["password-over-SSH", "keyboard-interactive"] + ([] if secours else ["password"])
        compte = {
            "username": code,
            "description": magasin["nom"],
            "status": 1,
            "home_dir": f"/srv/sftpgo/landing/{code}",
            "public_keys": magasin["cles_publiques"],
            "permissions": {"/": DROITS[magasin["voie"]]},
            "filters": {
                "denied_login_methods": interdites,
                "denied_protocols": ["FTP", "DAV"],
                "allow_api_key_auth": secours,
            },
        }
        self.appeler("PUT" if existe else "POST", f"users/{code}" if existe else "users", compte)

    def creer_cle_api(self, code: str) -> str:
        return self.appeler("POST", "apikeys", {"name": f"secours-{code}", "scope": 2, "user": code})["key"]

    def _existe(self, code: str) -> bool:
        try:
            self.appeler("GET", f"users/{code}")
            return True
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            raise
