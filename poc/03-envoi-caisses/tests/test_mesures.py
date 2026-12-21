"""Mesures pour le DAT : taille, durée sur ligne lente, réidentification."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import time
from collections import Counter
from datetime import date
from decimal import Decimal

from caisses import simuler
from tests.conftest import MESURES

CUIVRE = 1_000_000 / 8  # 1 Mbit/s montant, plancher donné par la note de volumétrie §3


def test_veille_de_noel_sur_cuivre(magasin):
    """Journée du 24 décembre à l'échelle réelle : 116 000 lignes, moyenne du réseau (34 M / 762) x 2,6."""
    m = magasin("1144", "2025-12-24")
    m.installer()
    m.vendre("2025-12-24")
    fichier = m.export / "VENTES_20251224.csv"
    entete, *lignes = fichier.read_bytes().splitlines(keepends=True)
    copies = []
    for i in range(116_000 // len(lignes) + 1):  # tickets distincts, pour ne pas flatter la compression
        copies += [l.replace(b"-20251224-", b"-20251224-%02d" % i, 1) for l in lignes]
    fichier.write_bytes(entete + b"".join(copies[:116_000]))
    simuler.vieillir(fichier, 3600)
    m.sftp.debit = int(CUIVRE)
    debut = time.monotonic()
    assert m.nuit("2025-12-24") == 0
    duree = time.monotonic() - debut
    brut, envoye = fichier.stat().st_size, m.journal("envoyee")[0]["octets"]
    MESURES["noel_cuivre_1_mbit"] = {"lignes": 116_000, "octets_bruts": brut, "octets_envoyes": envoye,
                                     "compression": round(brut / envoye, 1), "secondes": round(duree, 1),
                                     "secondes_sans_compression": round(brut / CUIVRE, 1)}
    assert duree < 600


def test_compression_par_caisse(magasin):
    """Sur les vrais jours de l'échantillon, sans duplication."""
    for code in ("MAG_BELAIR", "GL-07", "marche"):
        brut = b"".join(simuler.csv_du_jour(code, date(2025, 12, j)) for j in range(15, 21))
        MESURES.setdefault("compression_echantillon", {})[code] = round(len(brut) / len(gzip.compress(brut, 6)), 1)


def test_masquer_le_ticket_ne_suffit_pas():
    """Part des tickets encore uniques sans leur identifiant. FIDELIS reçoit les tickets des porteurs (flux F6)."""
    with open("/data/ventes-bel-air.csv", encoding="utf-8") as f:
        tickets: dict[str, list] = {}
        for l in csv.DictReader(f, delimiter=";"):
            t = tickets.setdefault(l["Ticket"], [l["Date"], l["Heure"], l["Caisse"], Decimal(0)])
            t[3] += Decimal(l["Total"].replace(",", "."))

    def uniques(cle) -> float:
        compte = Counter(cle(t) for t in tickets.values())
        return round(100 * sum(n == 1 for n in compte.values()) / len(tickets), 1)

    MESURES["tickets_uniques_pct"] = {
        "date_minute_caisse_montant": uniques(tuple),
        "date_minute_caisse": uniques(lambda t: tuple(t[:3])),
        "date_heure_montant": uniques(lambda t: (t[0], t[1][:2], t[3])),
        "date_montant": uniques(lambda t: (t[0], t[3])),
        "date_heure": uniques(lambda t: (t[0], t[1][:2])),
    }
    assert MESURES["tickets_uniques_pct"]["date_minute_caisse_montant"] > 99


def test_une_empreinte_sans_cle_se_retourne():
    """Les identifiants se devinent (magasin-jour-numéro). D'où HMAC avec une clé gardée au magasin."""
    cible = hashlib.sha256(b"MAG_BELAIR-20251224-13579").hexdigest()
    debut = time.monotonic()
    trouve = next(n for n in range(100_000) if hashlib.sha256(b"MAG_BELAIR-20251224-%05d" % n).hexdigest() == cible)
    assert trouve == 13579
    MESURES["sha256_sans_cle_retourne_en_s"] = round(time.monotonic() - debut, 3)
