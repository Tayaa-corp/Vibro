-- CSV ; UTF-8, date JJ-MM-AAAA, heure HHMM, libellé coupé à 20 caractères, aucun code magasin.
-- La remise n'est pas fournie : le prix unitaire est déjà remisé.
select
    {{ techniques() }},
    'local_marche' as famille,
    toUInt32(0) as rang_ticket,
    ticket as ticket_id,
    {{ horodatage("concat(date, ' ', leftPad(heure, 4, '0'))", '%d-%m-%Y %H%i') }} as horodatage,
    caisse,
    trimBoth(article) as code_source,
    {{ texte('libelle') }} as libelle,
    {{ decimal('qte', 3) }} as quantite,
    {{ decimal('prix', 4) }} as prix_unitaire,
    cast(null as Nullable(Decimal(18, 2))) as remise,
    {{ decimal('montant') }} as montant,
    paiement as code_paiement,
    {{ oui_non('fidelite', 'o', 'n') }} as carte_fidelite
from {{ source('bronze', 'ventes_local_marche') }}
