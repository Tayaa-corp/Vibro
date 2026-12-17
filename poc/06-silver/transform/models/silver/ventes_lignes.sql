{{ config(order_by='(magasin_id, date_metier, ticket_id, ligne_ticket)', partition_by='toYYYYMM(date_metier)') }}
-- Une ligne = un article d'un ticket, dans le même format pour tous les magasins.

select
    v._magasin as magasin_id,
    assumeNotNull(v.date_metier) as date_metier,
    assumeNotNull(v.horodatage) as horodatage,
    toUInt16OrNull(v.caisse) as caisse,
    v.ticket_id as ticket_id,
    v.ligne_ticket as ligne_ticket,
    cast(if(v.quantite < 0, 'retour', 'vente'), 'Enum8(\'vente\' = 1, \'retour\' = 2)') as sens,

    v.code_source as code_source,
    -- Un EAN qui commence par 02 ou 2 est réservé à l'usage interne du magasin (pesée).
    cast(multiIf(
        v.code_source = '', 'sans_code',
        {{ cle_ean_valide('v.code_source') }} and not (length(v.code_source) = 13 and match(v.code_source, '^(02|2)')), 'ean',
        'interne'), 'Enum8(\'ean\' = 1, \'interne\' = 2, \'sans_code\' = 3)') as type_code,
    -- Un code interne n'a de sens que dans son magasin.
    multiIf(type_code = 'ean', leftPad(v.code_source, 13, '0'), type_code = 'interne', concat(toString(v._magasin), ':', v.code_source), '')
        as produit_cle,
    v.libelle as libelle_source,

    cast(v.quantite as Decimal(12, 3)) as quantite,
    cast(v.prix_unitaire as Decimal(12, 4)) as prix_unitaire_ttc,
    cast(v.remise as Nullable(Decimal(12, 2))) as remise_ttc,  -- null : la caisse ne la donne pas
    cast(v.montant as Decimal(12, 2)) as montant_ttc,

    cast(if(p.moyen = '', 'inconnu', p.moyen) as LowCardinality(String)) as moyen_paiement,
    v.carte_fidelite as carte_fidelite,

    arrayFilter(x -> x != '', [
        if(type_code = 'sans_code', 'sans_code', ''),
        if(match(v.code_source, '^([0-9]{8}|[0-9]{13})$') and not {{ cle_ean_valide('v.code_source') }}, 'ean_invalide', ''),
        if(v.prix_unitaire = 0, 'prix_nul', ''),
        if(abs(v.quantite * v.prix_unitaire - coalesce(v.remise, 0) - v.montant) > 0.02, 'montant_incoherent', ''),
        if(v.repetee, 'repetee_dans_ticket', ''),
        if(v.divergent, 'copies_divergentes', ''),
        if(match(v.libelle, 'Ã|\\x{FFFD}'), 'libelle_mal_encode', ''),
        if(p.moyen = '', 'paiement_inconnu', ''),
        if(v.carte_fidelite is null, 'carte_inconnue', ''),
        if(caisse is null, 'caisse_illisible', '')
    ]) as anomalies,

    v._livraison_id as _livraison_id,
    v._fichier as _fichier,
    v._ligne as _ligne
from {{ ref('int_ventes__classees') }} as v
left join {{ ref('moyens_paiement') }} as p on v.famille = p.famille and v.code_paiement = p.code
where v.sort = 'ecrite'
