"""Outils de la maquette : bucket verrouillé, compte S3 de la passerelle, comptes magasins."""

import json
import os
import subprocess
from pathlib import Path

import boto3
import requests
from botocore.config import Config
from botocore.exceptions import ClientError

BUCKET = "landing"
ENDPOINT = os.environ["S3_ENDPOINT"]
API = os.environ["SFTPGO_URL"] + "/api/v2"
CLES = Path("/cles")
GW_ACCESS = "sftpgo-depot"
GW_SECRET = os.environ["S3_GW_SECRET"]

# Le compte liste, crée des dossiers, dépose et remplace. Il ne lit pas, ne
# supprime pas, ne renomme pas.
DROITS = ["list", "upload", "overwrite", "create_dirs"]
MOTIFS = ["*.csv", "*.xml", "*.json", "*.txt", "*.sha256"]
TAILLE_MAX = 200 * 1024 * 1024


def s3(access: str, secret: str):
    return boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id=access,
        aws_secret_access_key=secret,
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
    )


def s3_admin():
    return s3(os.environ["S3_ROOT_ACCESS"], os.environ["S3_ROOT_SECRET"])


def s3_passerelle():
    return s3(GW_ACCESS, GW_SECRET)


def preparer_bucket(bucket: str = BUCKET, verrou_par_defaut: bool = False) -> None:
    """Crée le bucket verrouillable et le compte S3 de la passerelle, au moindre droit.

    Pas de rétention par défaut : S3 exige alors une somme de contrôle à chaque
    dépôt, et SFTPGo 2.8.0 n'en envoie pas (s3fs.go, RequestChecksumCalculation).
    `reception.py` pose la rétention sur chaque version reçue.
    """
    admin = s3_admin()
    try:
        admin.create_bucket(Bucket=bucket, ObjectLockEnabledForBucket=True)
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
            raise
    verrou: dict = {"ObjectLockEnabled": "Enabled"}
    if verrou_par_defaut:
        verrou["Rule"] = {"DefaultRetention": {"Mode": "GOVERNANCE", "Days": 1}}
    admin.put_object_lock_configuration(Bucket=bucket, ObjectLockConfiguration=verrou)
    subprocess.run(
        ["versitygw", "admin", "--access", os.environ["S3_ROOT_ACCESS"],
         "--secret", os.environ["S3_ROOT_SECRET"], "--endpoint-url", ENDPOINT,
         "create-user", "--access", GW_ACCESS, "--secret", GW_SECRET, "--role", "user"],
        capture_output=True, text=True, check=False,
    )
    arn = f"arn:aws:s3:::{bucket}"
    admin.put_bucket_policy(Bucket=bucket, Policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {"Effect": "Allow", "Principal": {"AWS": [GW_ACCESS]},
             "Action": ["s3:ListBucket"], "Resource": [arn]},
            # GetObject sert aux HEAD de SFTPGo. DeleteObject est absent : un
            # marqueur de suppression masquerait un fichier malgré le verrou.
            {"Effect": "Allow", "Principal": {"AWS": [GW_ACCESS]},
             "Action": ["s3:PutObject", "s3:GetObject", "s3:AbortMultipartUpload",
                        "s3:ListMultipartUploadParts"],
             "Resource": [arn + "/*"]},
        ],
    }))


def _entetes() -> dict:
    r = requests.get(API + "/token", auth=("admin", os.environ["SFTPGO_ADMIN_PASSWORD"]), timeout=10)
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def creer_magasin(code: str, entetes: dict | None = None, cle_de: str | None = None,
                  part_mo: int = 5, concurrence: int = 1, motifs: list[str] | None = None,
                  bucket: str = BUCKET, **champs) -> Path:
    """Crée ou remplace le compte d'un magasin. Renvoie le chemin de sa clé privée."""
    cle = CLES / (cle_de or code)
    if not cle.exists():
        import asyncssh
        k = asyncssh.generate_private_key("ssh-ed25519")
        cle.write_bytes(k.export_private_key())
        cle.chmod(0o600)
        Path(f"{cle}.pub").write_bytes(k.export_public_key())
    compte = {
        "username": code,
        "status": 1,
        "public_keys": [Path(f"{cle}.pub").read_text().strip()],
        "permissions": {"/": DROITS},
        "home_dir": f"/var/lib/sftpgo/vide/{code}",
        "filesystem": {"provider": 1, "s3config": {
            "bucket": bucket, "region": "us-east-1", "endpoint": ENDPOINT,
            "access_key": GW_ACCESS,
            "access_secret": {"status": "Plain", "payload": GW_SECRET},
            "key_prefix": f"{code}/", "force_path_style": True,
            "upload_part_size": part_mo, "upload_concurrency": concurrence}},
        "filters": {
            "denied_login_methods": ["password", "keyboard-interactive",
                                     "publickey+password", "publickey+keyboard-interactive"],
            "denied_protocols": ["FTP", "DAV"],
            "max_upload_file_size": TAILLE_MAX,
            # Le filtre vaut aussi pour les noms de dossiers : la racine n'accepte
            # que `brut`, et les extensions se filtrent à l'intérieur.
            "file_patterns": [{"path": "/", "allowed_patterns": ["brut"]},
                              {"path": "/brut", "allowed_patterns": motifs or MOTIFS}],
        },
        **champs,
    }
    h = entetes or _entetes()
    r = requests.put(f"{API}/users/{code}", json=compte, headers=h, timeout=20)
    if r.status_code == 404:
        r = requests.post(API + "/users", json=compte, headers=h, timeout=20)
    if r.status_code >= 300:
        raise RuntimeError(f"{code}: {r.status_code} {r.text}")
    return cle


def env_magasin(code: str, hote: str = "sftpgo", port: int = 2022,
                cle: Path | None = None, **extra: str) -> dict[str, str]:
    """Configuration rclone d'un magasin. Le distant s'appelle `depot:`."""
    return {
        "PATH": os.environ["PATH"], "HOME": "/tmp",
        "RCLONE_CONFIG": "/dev/null",
        "RCLONE_CONFIG_DEPOT_TYPE": "sftp",
        "RCLONE_CONFIG_DEPOT_HOST": hote,
        "RCLONE_CONFIG_DEPOT_PORT": str(port),
        "RCLONE_CONFIG_DEPOT_USER": code,
        "RCLONE_CONFIG_DEPOT_KEY_FILE": str(cle or CLES / code),
        "RCLONE_CONFIG_DEPOT_SHELL_TYPE": "none",
        # Le magasin refuse un serveur dont la clé d'hôte n'est pas la bonne.
        "RCLONE_CONFIG_DEPOT_KNOWN_HOSTS_FILE": str(CLES / "known_hosts"),
        # Une seule clé est enregistrée : sans ceci, rclone peut en négocier une
        # autre et refuser le bon serveur.
        "RCLONE_CONFIG_DEPOT_HOST_KEY_ALGORITHMS": "ssh-ed25519",
        **extra,
    }


def noter_cle_hote() -> None:
    """Enregistre la clé d'hôte de la passerelle, comme le ferait le paquet d'installation."""
    import asyncio

    import asyncssh
    k = asyncio.run(asyncssh.get_server_host_key("sftpgo", 2022, server_host_key_algs=["ssh-ed25519"]))
    ligne = k.export_public_key().decode().strip()
    (CLES / "known_hosts").write_text(f"[sftpgo]:2022 {ligne}\n")


def rclone(code: str, *args: str, delai: int = 120, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run(["rclone", *args], env=env_magasin(code, **env), capture_output=True, text=True, timeout=delai)


def envoyer(code: str, dossier: Path, age_min: str = "0s", delai: int = 300,
            **env: str) -> subprocess.CompletedProcess:
    """Lance la tâche du magasin, `envoi.sh`."""
    return subprocess.run(["/poc/envoi.sh", str(dossier)], capture_output=True, text=True, timeout=delai,
                          env=env_magasin(code, AGE_MIN=age_min, PAUSE="1", ESSAIS="3", **env))


def versions(prefixe: str, bucket: str = BUCKET) -> dict[str, list[dict]]:
    """Versions de chaque objet sous un préfixe, de la plus récente à la plus ancienne."""
    sortie: dict[str, list[dict]] = {}
    for page in s3_admin().get_paginator("list_object_versions").paginate(Bucket=bucket, Prefix=prefixe):
        for v in page.get("Versions", []):
            sortie.setdefault(v["Key"], []).append(v)
    return sortie
