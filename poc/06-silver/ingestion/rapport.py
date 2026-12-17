"""Écrit le bilan de l'échantillon en Markdown. Les magasins fictifs des tests (9001 et plus) sont exclus."""
from ingestion.bronze import connexion

VUES = {
    "Ventes par magasin et par année": """
        SELECT magasin_id AS magasin, toYear(date_metier) AS annee, sum(lues) AS lues, sum(ecrites) AS ecrites,
               sum(doublons) AS doublons, sum(illisibles) AS illisibles, sum(ca_ttc) AS ca_ttc, sum(ca_doublons_ttc) AS ca_doublons
        FROM silver.ventes_controle WHERE magasin_id < 9000 GROUP BY 1, 2 ORDER BY 1, 2""",
    "Lignes gardées mais signalées": """
        SELECT anomalie, countIf(an = 2024) AS lignes_2024, countIf(an = 2025) AS lignes_2025, sum(montant_ttc) AS ca_ttc
        FROM (SELECT arrayJoin(anomalies) AS anomalie, toYear(date_metier) AS an, montant_ttc
              FROM silver.ventes_lignes WHERE magasin_id < 9000) GROUP BY 1 ORDER BY 1""",
    "Part du CA 2025 par type de code": """
        SELECT magasin_id AS magasin, round(100 * sumIf(montant_ttc, type_code = 'ean') / sum(montant_ttc), 1) AS pct_ean,
               round(100 * sumIf(montant_ttc, type_code = 'interne') / sum(montant_ttc), 1) AS pct_interne,
               round(100 * sumIf(montant_ttc, type_code = 'sans_code') / sum(montant_ttc), 1) AS pct_sans_code
        FROM silver.ventes_lignes WHERE magasin_id < 9000 AND toYear(date_metier) = 2025 GROUP BY 1 ORDER BY 1""",
    "Stock": """
        SELECT magasin_id AS magasin, count() AS lignes, uniqExact(_livraison_id, releve_no) AS releves,
               countIf(has(anomalies, 'date_maj_absente')) AS sans_date_maj, countIf(has(anomalies, 'releve_sans_date')) AS releve_sans_date,
               countIf(has(anomalies, 'stock_negatif')) AS negatifs
        FROM silver.stock_releves WHERE magasin_id < 9000 GROUP BY 1 ORDER BY 1""",
}

if __name__ == "__main__":
    ch = connexion()
    for titre, sql in VUES.items():
        r = ch.query(sql)
        print(f"\n## {titre}\n\n| {' | '.join(r.column_names)} |\n|{'---|' * len(r.column_names)}")
        for ligne in r.result_rows:
            print(f"| {' | '.join(map(str, ligne))} |")
