select magasin_id, horodatage, caisse, ticket_id, ligne_ticket from {{ ref('ventes_lignes') }}
group by all having count() > 1
