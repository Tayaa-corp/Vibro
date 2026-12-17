-- CSV | CP1252, date JJ/MM/AA, heure sur 12 h, paiement codé. La remise n'est pas fournie :
-- le prix unitaire est déjà remisé.
select
    {{ techniques() }},
    'alphacaisse_5' as famille,
    toUInt32(0) as rang_ticket,
    noticket as ticket_id,
    {{ horodatage("concat(date, ' ', heure)", '%d/%m/%y %h:%i %p') }} as horodatage,
    caisse,
    trimBoth(code) as code_source,
    {{ texte('designation', 'CP1252') }} as libelle,
    {{ decimal('qte', 3) }} as quantite,
    {{ decimal('pu', 4) }} as prix_unitaire,
    cast(null as Nullable(Decimal(18, 2))) as remise,
    {{ decimal('montant') }} as montant,
    paiement as code_paiement,
    {{ oui_non('fid', 'OUI', 'NON') }} as carte_fidelite
from {{ source('bronze', 'ventes_alphacaisse_5') }}
