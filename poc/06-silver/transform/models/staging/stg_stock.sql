-- Six colonnes identiques partout. Seuls le séparateur, l'encodage et la date changent.
select
    {{ techniques() }},
    trimBoth(code) as code_source,
    if(_format = 'stock-barre', {{ texte('libelle', 'CP1252') }}, {{ texte('libelle') }}) as libelle,
    {{ decimal('stock', 3) }} as stock_theorique,
    {{ decimal('seuil_alerte', 3) }} as seuil,
    toDate(coalesce(
        parseDateTimeOrNull(maj, '%d/%m/%Y', 'UTC'),
        parseDateTimeOrNull(maj, '%d/%m/%y', 'UTC'),
        parseDateTimeOrNull(maj, '%Y-%m-%d', 'UTC'),
        parseDateTimeOrNull(maj, '%Y-%m-%dT%H:%i:%s', 'UTC')), 'UTC') as date_maj,
    maj != '' and date_maj is null as date_illisible
from {{ source('bronze', 'stock') }}
