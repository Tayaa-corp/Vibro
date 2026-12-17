{{ config(order_by='(magasin_id, code_source, releve_no)') }}
-- Stock théorique du back-office, ce n'est pas un inventaire. Un relevé = un passage sur tous les produits.

with numerotees as (
    select *, toUInt16(row_number() over (partition by _livraison_id, code_source order by _ligne)) as releve_no
    from {{ ref('stg_stock') }}
),

datees as (
    select
        *,
        -- La caisse peut laisser `maj` vide. Le relevé prend alors la date des autres produits du même passage.
        coalesce(_date_metier, max(date_maj) over (partition by _livraison_id, releve_no)) as date_releve
    from numerotees
),

courantes as (
    select *, (_recu_le, _livraison_id) = max((_recu_le, _livraison_id)) over (partition by _magasin, date_releve) as courante
    from datees
)

select
    _magasin as magasin_id,
    date_releve,
    releve_no,
    code_source,
    multiIf(code_source = '', 'sans_code', {{ cle_ean_valide('code_source') }} and not match(code_source, '^(02|2)'), 'ean', 'interne') as type_code,
    multiIf(type_code = 'ean', leftPad(code_source, 13, '0'), type_code = 'interne', concat(toString(_magasin), ':', code_source), '') as produit_cle,
    libelle as libelle_source,
    stock_theorique,
    seuil as seuil_alerte,
    date_maj,
    arrayFilter(x -> x != '', [
        if(stock_theorique is null, 'stock_illisible', ''),
        if(stock_theorique < 0, 'stock_negatif', ''),
        if(date_illisible, 'date_illisible', if(date_maj is null, 'date_maj_absente', '')),
        if(date_releve is null, 'releve_sans_date', '')
    ]) as anomalies,
    _livraison_id, _fichier, _ligne
from courantes
where courante
