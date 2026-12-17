-- JSON ou XML, tickets imbriqués, horodatage ISO avec T, remise en pourcentage, prix avant remise.
select
    {{ techniques() }},
    'gammasoft' as famille,
    toUInt32(rang_ticket) as rang_ticket,
    id_ticket as ticket_id,
    {{ horodatage('horodatage', '%Y-%m-%dT%H:%i:%s') }} as horodatage,
    caisse,
    trimBoth(ean) as code_source,
    {{ texte('designation') }} as libelle,
    {{ decimal('quantite', 3) }} as quantite,
    {{ decimal('prix_unitaire', 4) }} as prix_unitaire,
    round(quantite * prix_unitaire * {{ decimal('remise_pct') }} / 100, 2) as remise,
    {{ decimal('montant') }} as montant,
    paiement as code_paiement,
    {{ oui_non('fidelite', 'true', 'false') }} as carte_fidelite
from {{ source('bronze', 'ventes_gammasoft') }}
