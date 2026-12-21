"""Autorité et certificat TLS jetables, pour la maquette seulement. En production : une autorité publique."""
import datetime
import os
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

dossier = Path(sys.argv[1])
maintenant = datetime.datetime.now(datetime.timezone.utc)


def signer(nom: str, cle, emetteur: str, cle_emetteur, autorite: bool):
    constructeur = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, nom)]))
        .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, emetteur)]))
        .public_key(cle.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(maintenant - datetime.timedelta(hours=1))
        .not_valid_after(maintenant + datetime.timedelta(days=2))
        .add_extension(x509.BasicConstraints(ca=autorite, path_length=None), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(cle.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(cle_emetteur.public_key()), critical=False)
        .add_extension(x509.KeyUsage(not autorite, False, False, False, False, autorite, autorite, False, False), critical=True)
    )
    if not autorite:
        constructeur = constructeur.add_extension(x509.SubjectAlternativeName([x509.DNSName(nom), x509.DNSName("localhost")]), critical=False)
    return constructeur.sign(cle_emetteur, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)


cle_ac, cle = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
(dossier / "ac.pem").write_bytes(signer("AC maquette Vibro", cle_ac, "AC maquette Vibro", cle_ac, True))
(dossier / "depot.pem").write_bytes(signer("depot", cle, "AC maquette Vibro", cle_ac, False))
(dossier / "depot.key").write_bytes(cle.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
for fichier in dossier.iterdir():
    os.chown(fichier, 1000, 1000)
(dossier / "depot.key").chmod(0o600)
