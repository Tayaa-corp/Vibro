{{ config(materialized='table', engine='MergeTree()', order_by='(_magasin, _livraison_id, _ligne)') }}
-- Donne un seul sort à chaque ligne lue : ecrite, rejetee, remplacee, doublon_renvoi ou doublon_bloc.
-- Le doublon se juge au ticket. Deux lignes identiques dans un ticket peuvent être deux articles.

with lues as (
    select * from {{ ref('int_ventes__lues') }}
),

-- Une livraison plus récente remplace l'ancienne, jour par jour.
lisibles as (
    select
        *,
        (_recu_le, _livraison_id) = max((_recu_le, _livraison_id)) over (partition by _magasin, date_metier) as courante,
        cityHash64(code_source, libelle, quantite, prix_unitaire, montant) as empreinte
    from lues
    where motif = ''
),

-- Un bloc = des lignes qui se suivent avec le même ticket.
ruptures as (
    select
        *,
        (ticket_id, rang_ticket) != lagInFrame((ticket_id, rang_ticket)) over (
            partition by _livraison_id order by _ligne rows between unbounded preceding and current row) as debut
    from lisibles
    where courante
),

numerotees as (
    select *, sum(debut) over (partition by _livraison_id order by _ligne) as bloc
    from ruptures
),

blocs as (
    select
        _magasin, _livraison_id, bloc, ticket_id, horodatage, caisse,
        arrayMap(x -> x.2, arraySort(groupArray((_ligne, empreinte)))) as contenu,
        min(_ligne) as premiere_ligne,
        length(contenu) as n,
        -- Le ticket écrit deux fois de suite forme un seul bloc, dont les deux moitiés sont identiques.
        -- À partir de 4 lignes : sur 2 lignes, on ne distingue pas ce cas de deux articles identiques.
        n >= 4 and n % 2 = 0 and arraySlice(contenu, 1, intDiv(n, 2)) = arraySlice(contenu, intDiv(n, 2) + 1) as moities,
        if(moities, arraySlice(contenu, 1, intDiv(n, 2)), contenu) as utile
    from numerotees
    group by _magasin, _livraison_id, bloc, ticket_id, horodatage, caisse
),

-- Même ticket, même heure, même caisse : on garde la copie la plus complète, puis la dernière.
choix as (
    select
        _livraison_id, bloc, n, moities,
        row_number() over w = 1 as garde,
        uniqExact(utile) over (partition by _magasin, ticket_id, horodatage, caisse) > 1 as divergent
    from blocs
    window w as (partition by _magasin, ticket_id, horodatage, caisse order by length(utile) desc, premiere_ligne desc)
),

rangs as (
    select _livraison_id, _ligne, bloc, row_number() over (partition by _livraison_id, bloc order by _ligne) as rang,
        row_number() over (partition by _livraison_id, bloc, empreinte order by _ligne) > 1 as repetee
    from numerotees
),

jugees as (
    select r._livraison_id as _livraison_id, r._ligne as _ligne, r.rang as rang, r.repetee as repetee, c.divergent as divergent,
        multiIf(not c.garde, 'doublon_renvoi', c.moities and r.rang > c.n / 2, 'doublon_bloc', 'ecrite') as sort
    from rangs as r
    inner join choix as c on r._livraison_id = c._livraison_id and r.bloc = c.bloc
)

select
    l.*,
    multiIf(l.motif != '', 'rejetee', j.sort = '', 'remplacee', j.sort) as sort,
    toUInt16(j.rang) as ligne_ticket,
    j.repetee as repetee,
    j.divergent as divergent
from lues as l
left join jugees as j on l._livraison_id = j._livraison_id and l._ligne = j._ligne
