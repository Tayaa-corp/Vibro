{{ config(order_by='(magasin_id, raison, _fichier, _ligne)') }}
-- Tout ce qui n'est pas dans ventes_lignes, avec la raison. Rien n'est supprimé en silence.

select
    _magasin as magasin_id, date_metier, if(sort = 'rejetee', motif, sort) as raison, sort = 'rejetee' as illisible,
    montant, _livraison_id, _fichier, _ligne
from {{ ref('int_ventes__classees') }}
where sort != 'ecrite'

union all

select _magasin, _date_metier, motif, true, null, _livraison_id, _fichier, _ligne
from {{ source('bronze', 'lignes_illisibles') }}
where _format not like 'stock%'
