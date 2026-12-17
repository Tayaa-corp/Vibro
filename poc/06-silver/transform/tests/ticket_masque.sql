-- Un identifiant de ticket en clair ne doit jamais atteindre Silver.
select ticket_id from {{ ref('ventes_lignes') }} where not match(ticket_id, '^[0-9a-f]{32}$')
