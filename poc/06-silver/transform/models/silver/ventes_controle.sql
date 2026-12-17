{{ config(order_by='(magasin_id, date_metier)') }}
-- Un magasin × jour. `publiable` est faux au-delà de 2 % de lignes illisibles (règle d'ingestion).
-- Une ligne illisible sans jour connu garde la date 1970-01-01 : elle reste visible dans le contrôle.

with lignes as (
    select magasin_id, toNullable(date_metier) as jour, 'ecrite' as sort, toNullable(montant_ttc) as montant
    from {{ ref('ventes_lignes') }}
    union all
    select magasin_id, date_metier, multiIf(illisible, 'illisible', raison = 'remplacee', 'remplacee', 'doublon'), montant
    from {{ ref('ventes_ecartees') }}
)

select
    magasin_id,
    coalesce(jour, toDate(0)) as date_metier,
    count() as lues,
    countIf(sort = 'ecrite') as ecrites,
    countIf(sort = 'doublon') as doublons,
    countIf(sort = 'remplacee') as remplacees,
    countIf(sort = 'illisible') as illisibles,
    sumIf(montant, sort = 'ecrite') as ca_ttc,
    sumIf(montant, sort = 'doublon') as ca_doublons_ttc,
    illisibles <= 0.02 * (lues - remplacees) and ecrites > 0 as publiable
from lignes
group by magasin_id, date_metier
