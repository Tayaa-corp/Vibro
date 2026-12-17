"""Deux parties : l'échantillon réel du client, puis des livraisons piégées sur des magasins fictifs (9001 et plus)."""
import json
import os
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from decimal import Decimal as D

import pytest

from conftest import DONNEES, dbt
from ingestion import bronze
from ingestion.bronze import Livraison, charger
from ingestion.formats import FORMATS, Illisible, masquer

ENTETE = "Ticket;Magasin;Date;Heure;Caisse;Operateur;EAN;Libelle;Qte;PrixUnit;RemisePct;Total;Paiement;Fidelite"
JOUR = date(2026, 3, 2)
CAFE, RIZ = "3024500020556", "3024500026039"


def ligne(ticket, ean=CAFE, libelle="CAFE", qte="1", prix="2,00", total=None, heure="10:00", jour="02/03/2026", remise="0"):
    total = total or f"{D(qte.replace(',', '.')) * D(prix.replace(',', '.')):.2f}".replace(".", ",")
    return f"T-{ticket};MAG;{jour};{heure};1;OP-SECRET;{ean};{libelle};{qte};{prix};{remise};{total};CB;O"


def livraison(magasin, lignes, heure=23, entete=ENTETE, **k):
    contenu = k.pop("contenu", None) or ("\n".join([entete, *lignes]) + "\n").encode()
    return Livraison(magasin, k.pop("code_editeur", "MAG"), k.pop("format", "alphacaisse-7.1"),
                     f"landing/{magasin}/ventes/{JOUR}/{heure}/ventes.csv",
                     datetime(2026, 3, 2, heure, tzinfo=timezone.utc), contenu, JOUR, **k)


CENT = [ligne(i) for i in range(100)]
PIEGES = {
    # 1 ligne illisible sur 101 : la journée sort. 5 sur 105 : elle est retenue.
    "un_rejet": livraison(9001, [*CENT, "T-999;MAG;02/03/2026;10:0"]),
    "cinq_rejets": livraison(9002, [
        *CENT, "T-1;MAG;02/0", ligne(201, jour="31/02/2026"), ligne(202, prix="2,00", total="deux"),
        ligne(203, qte="1,0,0", total="2,00"), ligne(204, libelle="CAFE; MOULU")]),
    "entete_change": livraison(9003, CENT, entete=ENTETE.replace("PrixUnit", "PU")),
    "autre_magasin": livraison(9004, [*CENT, ligne(500).replace(";MAG;", ";VOISIN;")]),
    "avant_correction": livraison(9005, [ligne(1), ligne(2), ligne(3)], heure=22),
    "corrigee": livraison(9005, [ligne(1), ligne(2, prix="5,00")], heure=23),
    "tickets": livraison(9006, [
        ligne(1), ligne(1),                                          # deux articles identiques : gardés
        ligne(2, heure="09:00"), ligne(3), ligne(2, heure="18:00"),  # numéro réutilisé à une autre heure : deux tickets
        ligne(4), ligne(4, ean=RIZ), ligne(5), ligne(4), ligne(4, ean=RIZ),  # ticket renvoyé plus loin
        ligne(6), ligne(6, ean=RIZ), ligne(6), ligne(6, ean=RIZ),    # ticket écrit deux fois de suite
        ligne(7), ligne(8), ligne(7), ligne(7, ean="", libelle="DIVERS"),  # copies différentes : la plus complète
    ]),
    "valeurs": livraison(9007, [
        ligne(1, ean="2012345005327", libelle="POMMES", qte="0,532", prix="2,50", total="1,33"),  # pesée en magasin
        ligne(2, ean="3024500020557"),                               # clé de contrôle fausse
        ligne(3, prix="10,00", total="7,00"),                        # 10 € sans remise, 7 € encaissés
        ligne(4, qte="-1"),
        ligne(5, prix="0,00", total="0,00")]),
    "mauvais_encodage": livraison(9008, [], contenu=(ENTETE + "\n" + ligne(1, libelle="PÂTÉ") + "\n").encode("cp1252")),
    "deja_masquee": livraison(9009, [ligne(1).replace("T-1", "a" * 32)], deja_masquee=True),
    "ticket_en_clair": livraison(9011, [ligne(1)], deja_masquee=True),
    "xml_piege": livraison(9010, [], contenu=b"<!DOCTYPE v [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><ventes><ticket id='&x;'/></ventes>",
                                 format="gammasoft-3.3"),
}


@pytest.fixture(scope="session", autouse=True)
def charges(ch):
    etats = {l.fichier: charger(ch, l) for l in bronze.echantillon(DONNEES)}
    etats |= {nom: charger(ch, l) for nom, l in PIEGES.items()}
    dbt("build", "--exclude-resource-type", "seed")
    return etats


# --- Échantillon du client. Valeurs attendues calculées hors de ce code, en Python standard, lors du profilage.

@pytest.mark.parametrize("magasin, an, lues, doublons, ca_brut", [
    (1136, 2025, 13141, 53, "77095.14"),
    (1139, 2024, 37783, 73, "248486.94"),
    (1139, 2025, 39374, 161, "259671.72"),
    (1144, 2024, 69164, 101, "507140.94"),
    (1144, 2025, 69703, 258, "524891.10"),
    (1154, 2025, 18937, 73, "129259.41"),
    (1217, 2025, 110884, 448, "813225.16"),
])
def test_rien_ne_se_perd(lignes, magasin, an, lues, doublons, ca_brut):
    assert lignes("""SELECT sum(lues), sum(doublons), sum(illisibles), sum(ca_ttc) + sum(ca_doublons_ttc)
                     FROM silver.ventes_controle WHERE magasin_id = {m:UInt16} AND toYear(date_metier) = {a:UInt16}""",
                  m=magasin, a=an) == [(lues, doublons, 0, D(ca_brut))]


def test_chiffre_du_client_bel_air_octobre(lignes):
    """Le client annonce 22 032 lignes et 117 864,41 € : ses doublons y sont compris."""
    (lues, ecrites, net, doublons), = lignes("""
        SELECT sum(lues), sum(ecrites), sum(ca_ttc), sum(ca_doublons_ttc) FROM silver.ventes_controle
        WHERE magasin_id = 1144 AND toYYYYMM(date_metier) = 202510""")
    assert (lues, net + doublons) == (22032, D("117864.41"))
    assert (ecrites, net) == (21966, D("117496.62"))


def test_bronze_garde_les_octets_et_perd_l_operateur(ch, lignes):
    assert lignes("SELECT count() FROM bronze.ventes_alphacaisse_5 WHERE position(designation, unhex('C8')) > 0")[0][0] > 0
    colonnes = {c.lower() for c, in lignes("SELECT name FROM system.columns WHERE database IN ('bronze', 'staging', 'silver')")}
    assert not colonnes & {"operateur", "vendeur"}


def test_accents_et_paiements(lignes):
    assert lignes("SELECT count() FROM silver.ventes_lignes WHERE magasin_id = 1217 AND libelle_source LIKE 'MARQUE REPÈRE%'")[0][0] > 0
    assert lignes("SELECT count() FROM silver.ventes_lignes WHERE magasin_id < 9000 AND hasAny(anomalies, "
                  "['libelle_mal_encode', 'paiement_inconnu', 'carte_inconnue', 'caisse_illisible', 'montant_incoherent', 'ean_invalide'])") == [(0,)]


def test_stock(lignes):
    # 262 lignes sans date retrouvent celle de leur relevé : 14 relevés par magasin, comme dans le fichier.
    assert lignes("SELECT magasin_id, countIf(has(anomalies, 'date_maj_absente')), uniqExact(date_releve), "
                  "countIf(date_releve IS NULL) FROM silver.stock_releves WHERE magasin_id IN (1154, 1217) "
                  "GROUP BY magasin_id ORDER BY magasin_id") == [(1154, 123, 14, 0), (1217, 139, 14, 0)]
    assert lignes("SELECT count() FROM silver.stock_releves WHERE magasin_id = 1136 AND has(anomalies, 'releve_sans_date')") == [(44,)]
    assert lignes("SELECT count() FROM silver.stock_releves WHERE stock_theorique < 0 AND NOT has(anomalies, 'stock_negatif')") == [(0,)]


# --- Livraisons piégées

def controle(lignes, magasin):
    return lignes("SELECT lues, ecrites, doublons, remplacees, illisibles, publiable FROM silver.ventes_controle "
                  "WHERE magasin_id = {m:UInt16}", m=magasin)


def test_seuil_des_lignes_illisibles(lignes):
    assert controle(lignes, 9001) == [(101, 100, 0, 0, 1, True)]
    assert controle(lignes, 9002) == [(105, 100, 0, 0, 5, False)]
    raisons = {r for r, in lignes("SELECT raison FROM silver.ventes_ecartees WHERE magasin_id = 9002")}
    assert raisons == {"nombre_de_colonnes", "date_illisible", "montant_illisible", "quantite_illisible"}


@pytest.mark.parametrize("nom, magasin, motif", [
    ("entete_change", 9003, "entete_inconnu"),
    ("autre_magasin", 9004, "magasin_inattendu"),
    ("xml_piege", 9010, "fichier_illisible"),
    ("ticket_en_clair", 9011, "ticket_en_clair"),
])
def test_livraison_refusee_en_entier(charges, lignes, nom, magasin, motif):
    assert charges[nom] == "refusee"
    assert lignes("SELECT motif FROM bronze.livraisons WHERE magasin = {m:UInt16}", m=magasin) == [(motif,)]
    assert controle(lignes, magasin) == []


def test_livraison_corrigee_remplace_l_ancienne(lignes):
    assert controle(lignes, 9005) == [(5, 2, 0, 3, 0, True)]
    assert lignes("SELECT sum(montant_ttc) FROM silver.ventes_lignes WHERE magasin_id = 9005") == [(D("7.00"),)]


def test_doublons_juges_au_ticket(lignes):
    cle = os.environ["VIBRO_CLE_TICKET"].encode()
    nb = dict(lignes("SELECT ticket_id, count() FROM silver.ventes_lignes WHERE magasin_id = 9006 GROUP BY ticket_id"))
    attendu = {1: 2, 2: 2, 3: 1, 4: 2, 5: 1, 6: 2, 7: 2, 8: 1}
    assert nb == {masquer(cle, f"T-{t}".encode()).decode(): n for t, n in attendu.items()}
    assert dict(lignes("SELECT raison, count() FROM silver.ventes_ecartees WHERE magasin_id = 9006 GROUP BY raison")) == {
        "doublon_renvoi": 3, "doublon_bloc": 2}


def test_valeurs_signalees(lignes):
    r = lignes("SELECT code_source, toString(type_code), quantite, toString(sens), anomalies FROM silver.ventes_lignes "
               "WHERE magasin_id = 9007 ORDER BY _ligne")
    assert r[0] == ("2012345005327", "interne", D("0.532"), "vente", [])
    assert r[1][1] == "interne" and r[1][4] == ["ean_invalide"]
    assert r[2][4] == ["montant_incoherent"]
    assert r[3][3] == "retour"
    assert r[4][4] == ["prix_nul"]
    assert lignes("SELECT anomalies, montant_ttc FROM silver.ventes_lignes WHERE magasin_id = 9008") == [(["libelle_mal_encode"], D("2.00"))]


def test_ticket_deja_masque_reste_tel_quel(lignes):
    assert lignes("SELECT ticket_id FROM silver.ventes_lignes WHERE magasin_id = 9009") == [("a" * 32,)]


def test_xml_et_json_gammasoft_donnent_les_memes_lignes():
    """Le client fournit du JSON, mais l'export de nuit est en XML. Le XML est reconstitué, comme dans le POC 3."""
    tickets = json.loads((DONNEES / "ventes-centre-ville.json").read_text("utf-8"), parse_float=str)[:500]
    racine = ET.Element("ventes", magasin="CTV")
    for t in tickets:
        e = ET.SubElement(racine, "ticket", {c: "" if t[c] is None else str(t[c]).lower() if c == "fidelite" else str(t[c])
                                             for c in t if c not in ("lignes", "magasin")})
        for l in t["lignes"]:
            ET.SubElement(e, "ligne", {c: str(v) for c, v in l.items()})
    en_json = json.dumps(tickets).encode()
    lire = lambda f, contenu: list(FORMATS[f].lire(contenu, "CTV", b"cle"))
    assert lire("gammasoft-3.3", ET.tostring(racine)) == lire("gammasoft-3.3-json", en_json)


def test_guillemet_ouvert_n_avale_pas_la_suite():
    f = FORMATS["betapos-4.2"]
    bonne = "t,0042,2025-10-01 10:00:00,1,9,,cafe,1,2.00,0.00,2.00,CARD,0"
    r = list(f.lire("\n".join([",".join(f.entete), bonne.replace("cafe", '"cafe'), bonne]).encode(), "0042", b"cle"))
    assert [type(x) is Illisible for x in r] == [True, False]


def test_rejeu_et_reprise_apres_coupure(ch, lignes):
    """Dernier test : il recharge tout, après avoir simulé un chargement coupé avant la fin."""
    somme = "SELECT count(), sum(cityHash64(toString(tuple(*)))) FROM silver."
    avant = [lignes(somme + t) for t in ("ventes_lignes", "stock_releves", "ventes_ecartees")]
    coupee = PIEGES["tickets"]
    ch.command("DELETE FROM bronze.livraisons WHERE livraison_id = {i:String}", parameters={"i": coupee.identifiant})
    etats = [charger(ch, l) for l in [*bronze.echantillon(DONNEES), *PIEGES.values()]]
    assert etats.count("chargee") == 1 and etats.count("deja_vue") == len(etats) - 1
    dbt("build", "--exclude-resource-type", "seed")
    assert [lignes(somme + t) for t in ("ventes_lignes", "stock_releves", "ventes_ecartees")] == avant
