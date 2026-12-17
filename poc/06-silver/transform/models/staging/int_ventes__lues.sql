-- Toutes les lignes de vente, un seul schéma. `motif` est vide si la ligne est lisible.
{% set familles = ['alphacaisse_7', 'alphacaisse_5', 'betapos', 'gammasoft', 'local_marche'] %}
with toutes as (
    {% for f in familles %}
    select * from {{ ref('stg_ventes__' ~ f) }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)

select
    *,
    coalesce(toDate(horodatage, 'Europe/Paris'), _date_metier) as date_metier,
    multiIf(
        ticket_id = '', 'ticket_absent',
        horodatage is null, 'date_illisible',
        quantite is null, 'quantite_illisible',
        prix_unitaire is null, 'prix_illisible',
        montant is null, 'montant_illisible',
        '') as motif
from toutes
