-- Chaque ligne entrée dans Bronze est écrite ou écartée, une seule fois.
with entrees as (
    select magasin as magasin_id, sum(lignes_lues) as lues from {{ source('bronze', 'livraisons') }}
    where format not like 'stock%' group by magasin
),
sorties as (
    select magasin_id, sum(lues) as lues, sum(ecrites + doublons + remplacees + illisibles) as somme
    from {{ ref('ventes_controle') }} group by magasin_id
)
select * from entrees as e full outer join sorties as s on e.magasin_id = s.magasin_id
where e.lues != s.lues or s.lues != s.somme
