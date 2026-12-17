-- CSV , UTF-8 avec guillemets, horodatage ISO, point décimal, remise en euros, prix avant remise.
select
    {{ techniques() }},
    'betapos' as famille,
    toUInt32(0) as rang_ticket,
    id_ticket as ticket_id,
    {{ horodatage('horodatage', '%Y-%m-%d %H:%i:%s') }} as horodatage,
    caisse,
    trimBoth(code_article) as code_source,
    {{ texte('designation') }} as libelle,
    {{ decimal('quantite', 3) }} as quantite,
    {{ decimal('prix', 4) }} as prix_unitaire,
    {{ decimal('remise_euros') }} as remise,
    {{ decimal('montant') }} as montant,
    reglement as code_paiement,
    {{ oui_non('carte', '1', '0') }} as carte_fidelite
from {{ source('bronze', 'ventes_betapos') }}
