-- CSV ; UTF-8, date JJ/MM/AAAA, virgule décimale, remise en pourcentage, prix avant remise.
select
    {{ techniques() }},
    'alphacaisse_7' as famille,
    toUInt32(0) as rang_ticket,
    ticket as ticket_id,
    {{ horodatage("concat(date, ' ', heure)", '%d/%m/%Y %H:%i') }} as horodatage,
    caisse,
    trimBoth(ean) as code_source,
    {{ texte('libelle') }} as libelle,
    {{ decimal('qte', 3) }} as quantite,
    {{ decimal('prixunit', 4) }} as prix_unitaire,
    round(quantite * prix_unitaire * {{ decimal('remisepct') }} / 100, 2) as remise,
    {{ decimal('total') }} as montant,
    paiement as code_paiement,
    {{ oui_non('fidelite', 'O', 'N') }} as carte_fidelite
from {{ source('bronze', 'ventes_alphacaisse_7') }}
