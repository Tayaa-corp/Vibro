---
title: Personas et parcours
type: besoin
scope: [cdp, dev]
status: draft
updated: 2026-12-09
description: Huit personas tirés des remontées terrain et trois parcours (directeur le matin, comité régional, chef de rayon). Section 6.1 du CDC.
---

# Personas et parcours

Ce document décrit les utilisateurs de Vibro : qui ils sont, ce qu'ils vivent aujourd'hui, ce qu'ils attendent de la plateforme et les limites qu'ils ne franchiront pas. Il les présente sous forme de huit personas, tirés des remontées terrain, puis les suit dans trois moments clés de leur travail : le directeur de magasin le matin, le comité régional et le chef de rayon. Il alimente la section 6.1 du cahier des charges (recherche utilisateur, personas et parcours, compétence C10.1).

!!! abstract "En bref"
    - 8 personas : 5 en magasin, 2 en région, 1 au national. Ce sont les utilisateurs directs de Vibro en année 1.
    - 3 parcours : le directeur de magasin le matin, le comité régional, le chef de rayon.
    - Les prénoms sont fictifs. Les verbatims sont ceux du terrain, sans correction.
    - Les conditions posées par chaque persona deviennent des exigences ; les chiffres cités dans les parcours, des indicateurs à définir.

## Contexte

Les personas viennent de la consultation interne de juin 2026 : 41 réponses à trois questions (ce qui prend du temps, ce qu'on apprend trop tard, ce qu'on voudrait voir).

Trois règles du client cadrent tous les personas :

- **Rien n'est imposé.** Aucun lien hiérarchique entre national, région et magasin : l'outil doit être adopté, pas prescrit.
- **Cloisonnement étanche.** Chaque adhérent ne voit que ses chiffres ; jamais de classement nominatif ; aucun agrégat sous 5 magasins ; la marge reste à l'adhérent, même face à la région.
- **Usage avant conformité.** Le RGAA sert de méthode : consultation debout, gants, éclairage faible, écrans anciens.

Sources : [remontées terrain](../00-cadrage/reponses-client/remontees-terrain.md), [organisation et gouvernance](../00-cadrage/reponses-client/organisation-gouvernance.md), [expression de besoin](expression-de-besoin-client.md), [cas d'utilisation](cas-utilisation.md), [volumétrie et fenêtres](../00-cadrage/reponses-client/volumetrie-et-contraintes.md).

## Les 8 personas en un coup d'œil

| # | Persona | Niveau | Périmètre visible | Moment d'usage | Besoin n° 1 | Condition posée |
|---|---|---|---|---|---|---|
| P1 | Marc, directeur d'hypermarché | Magasin | Son magasin au détail, sa marge | Chaque matin, 7 h 30 | Ses chiffres de la veille en arrivant | Que son voisin ne voie jamais les siens |
| P2 | Sylvie, directrice de supermarché | Magasin | Son magasin au détail, sa marge | Quelques fois par semaine | Ne plus produire de tableau | Zéro minute de travail par semaine |
| P3 | Philippe, adhérent multi-magasins | Magasin | Ses 2 à 4 magasins, ensemble et un par un, drive à part | Quotidien + décisions (banque, investissement) | Vue consolidée et par magasin | Aucun confrère ne compare ses magasins |
| P4 | Karim, chef de rayon frais | Magasin | Ce que l'adhérent lui ouvre | Avant la commande, sessions de moins de 2 min | Savoir le matin ce qui va manquer | Lisible debout, sur poste partagé |
| P5 | Julie, responsable drive | Magasin | Le drive de son magasin | En préparation, debout | Mesurer les substitutions | Utilisable sur terminal, sans s'asseoir |
| P6 | Nathalie, directrice régionale | Région | Détail de sa région, sans la marge | Hebdo + comité mensuel | Un seul chiffre en comité | Aucune comparaison nominative |
| P7 | Isabelle, assistante de direction régionale | Région | Détail de sa région, sans la marge | Mardi et mercredi | Ne plus refaire les classeurs | — |
| P8 | Laurent, responsable des achats | National | Agrégats par fournisseur et région | Avant chaque négociation | Volumes et ruptures par fournisseur | Agrégats seulement |

Parties prenantes non retenues comme personas : la responsable marketing (promotions et données porteur hors année 1), le responsable informatique national (exploitant, 2 personnes sur 12 disponibles), l'informaticien de magasin (aucune intervention non rémunérée) et la juriste (aucune donnée porteur sans base légale). Leurs contraintes sont reprises dans le catalogue des exigences.

## Fiches personas

Chaque fiche suit le même plan : une carte d'identité, ce que la personne vit aujourd'hui dans ses propres mots, puis ses demandes et besoins. Pour chaque besoin, le tableau indique ce que Vibro apporte et si cela entre dans l'année 1.

Légende de la colonne « Année 1 » : **Oui** = couvert en année 1 · **Partiel** = couvert en partie, la limite est indiquée · **Non** = reporté par le client à une étape suivante · **À vérifier** = dépend d'une donnée ou d'une décision pas encore confirmée.

### P1 — Marc, directeur d'hypermarché périurbain

| Carte d'identité | |
|---|---|
| Rôle | Adhérent, chef d'entreprise, employeur de 150 à 400 salariés |
| Équipement | Poste bureautique au bureau, parfois une tablette |
| Usage | Chaque matin avant l'ouverture, 10 minutes |
| Aisance numérique | Bonne ; à l'aise avec un tableur, qu'il remplit lui-même |
| Motivation | Savoir où il en est sans y passer ses soirées |
| Frein | La peur que ses chiffres circulent chez un concurrent |

> « Le vendredi soir je reste une heure et demie de plus pour refaire le tableau de la semaine. Je reprends les chiffres de la caisse, je les recopie dans mon fichier, je compare avec la semaine d'avant. Ce n'est pas mon métier et je le fais quand même. »

**Aujourd'hui :** 1 h 30 chaque vendredi à recopier la caisse ; découvre les ruptures quand un client les lui signale ou quand il voit le trou dans le rayon ; aucun point de comparaison avec d'autres magasins.

**Ses demandes et besoins**

| Besoin | Ce qu'il demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Des chiffres frais | « Mes chiffres frais le matin en arrivant, pas ceux de la semaine dernière » | Données de la veille publiées avant 6 h, consultables à 7 h 30 | Oui |
| Ne plus refaire son tableau | « Ce n'est pas mon métier et je le fais quand même » | Ventes et volumes par rayon comparés à N-1, sans saisie | Oui |
| Voir les ruptures avant le client | « Je les découvre quand un client me le dit » | Liste des ruptures et des produits en perte de vitesse, classés par impact | Partiel : J+1, définition de la rupture à arrêter par le comité |
| Suivre sa marge | Suivre « l'évolution des rayons, les pertes de marge » (expression de besoin) | Marge estimée au tarif de la centrale, avec la part du CA couverte par ce tarif | Oui |
| Se situer face aux autres | Savoir s'il est performant ou en difficulté | Moyenne anonyme d'au moins 5 magasins comparables, sans nom ni classement | Oui |
| Garder ses chiffres pour lui | « Je ne veux pas que mon voisin voie les miens » | Cloisonnement étanche ; marge visible de lui seul | Oui, non négociable |
| Ouvrir l'outil à ses équipes | Ses chefs de rayon doivent voir leurs rayons | Il ouvre et ferme lui-même les comptes de ses salariés | Oui |

### P2 — Sylvie, directrice de supermarché en périphérie

| Carte d'identité | |
|---|---|
| Rôle | Adhérente, employeuse de 30 à 120 salariés |
| Équipement | Un poste bureautique ; aucune fonction informatique interne |
| Usage | Quelques fois par semaine, quand elle le décide |
| Aisance numérique | Moyenne ; gère elle-même l'informatique faute de mieux |
| Motivation | Avoir ses chiffres sans rien changer à ses semaines |
| Frein | Le souvenir de l'export de 2023, abandonné au bout de deux mois |

> « La dernière fois qu'on nous a demandé d'envoyer des fichiers, ça tenait trois semaines et puis ça plantait, et il fallait que je relance à la main. J'ai arrêté au bout de deux mois. Je n'étais pas contre l'idée, j'étais contre le fait que ça me tombe dessus. »

**Aujourd'hui :** aucune remontée régulière ; chaque panne lui coûte un prestataire payé à l'heure ; elle est méfiante envers tout projet venu du national.

**Ses demandes et besoins**

| Besoin | Ce qu'elle demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Zéro minute de travail | « Si la réponse est zéro, je suis d'accord » | Le dépôt part seul depuis l'émetteur de caisse, chaque nuit | Oui |
| Rien à installer | « Un outil qui ne demande rien à installer » (annuaire des interlocuteurs) | Consultation par simple navigateur | Oui |
| Ne pas gérer les pannes | « Il fallait que je relance à la main » | Contrôles automatiques ; l'alerte va à l'exploitant, jamais à elle ; rejeu sans action du magasin | Oui |
| Aucun coût imprévu | « J'appelle un prestataire que je paie à l'heure » | Mise en place de l'émetteur prise en charge par le projet | À vérifier : qui paie l'intervention initiale du prestataire local |
| Voir ses chiffres simplement | Mêmes indicateurs qu'un hypermarché, en plus léger | Mêmes vues que Marc, adaptées à un assortiment plus court | Oui |
| Garder ses chiffres pour elle | Condition commune à tous les adhérents | Cloisonnement étanche | Oui, non négociable |

### P3 — Philippe, adhérent multi-magasins

| Carte d'identité | |
|---|---|
| Rôle | L'un des 140 adhérents qui exploitent 2 à 4 magasins |
| Structure | Trois magasins sur deux départements : un centre-ville, une périphérie avec un drive qui pèse un quart du chiffre, un petit format |
| Usage | Tous les jours magasin par magasin ; ponctuellement en consolidé pour sa banque ou un investissement |
| Aisance numérique | Bonne ; habitué aux tableaux de bord financiers |
| Motivation | Piloter chaque commerce sans perdre la vue d'ensemble |
| Frein | Qu'un confrère puisse comparer ses magasins |

> « Mes trois magasins, je les regarde de deux façons et j'ai besoin des deux. […] Si on me donne seulement le total, je ne vois plus rien. »

**Aujourd'hui :** reconstitue lui-même le consolidé ; compare ses magasins à la main ; ne sait pas si le drive prend des clients au magasin ou en amène de nouveaux.

**Ses demandes et besoins**

| Besoin | Ce qu'il demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Une vue consolidée | « Le total, la masse salariale globale, la marge consolidée » | Ventes, volumes et marge estimée de tous ses magasins réunis | Partiel : la masse salariale ne fait pas partie des flux collectés |
| Chaque magasin séparément | « Ce sont trois commerces différents » | Sélecteur de périmètre : tous, un magasin, le drive | Oui |
| Le drive à part | « Je veux pouvoir le regarder seul, et avec le magasin, parce que mon stock est commun » | Drive séparable et réunissable avec son magasin | Oui |
| Comparer ses magasins | « Comparer mes deux magasins entre eux, personne ne peut me l'interdire » | Comparaison libre entre ses propres magasins | Oui |
| Comprendre le report magasin vers drive | « Savoir si un client qui passait en magasin est passé au drive » | Suppose de suivre un client, donc les données porteur | Non : données porteur hors année 1 |
| Étanchéité vis-à-vis des confrères | « Qu'un confrère ne puisse pas faire la même chose avec les miens » | Aucun de ses magasins n'apparaît chez un autre adhérent | Oui, non négociable |

### P4 — Karim, chef de rayon frais

| Carte d'identité | |
|---|---|
| Rôle | Salarié de l'adhérent, l'un des 12 à 25 chefs de rayon d'un hypermarché |
| Équipement | Poste partagé en réserve, parfois aucun ; souvent ganté |
| Usage | Avant de passer sa commande, sessions de moins de 2 minutes, debout |
| Aisance numérique | Variable ; l'outil doit se comprendre du premier coup |
| Motivation | Moins de trous en rayon, moins de produits jetés |
| Frein | Tout écran qui demande de s'asseoir, de zoomer ou de chercher |

> « Je commande à l'instinct. […] Quand je me trompe dans un sens j'ai des trous, quand je me trompe dans l'autre je jette. »

**Aujourd'hui :** commande de mémoire ; jusqu'à 10 % d'écart entre le stock théorique et le stock réel (démarque, erreurs de réception, casse) ; aucune visibilité sur ce qui part vraiment.

**Ses demandes et besoins**

| Besoin | Ce qu'il demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Savoir ce qui va manquer dans la journée | « Pas la semaine prochaine, dans la journée » | Ruptures et produits en baisse de la veille (J+1) | Partiel : l'intrajournalier sur le frais est reporté, à acter par écrit |
| Savoir ce qui part vraiment | « Ne pas savoir ce qui part vraiment, c'est ce qui m'énerve le plus » | Ventes par produit de la veille et du même jour N-1 | Oui |
| Comprendre l'écart de stock | « Un stock théorique dans l'outil et un stock réel dans le rayon » | Stock théorique du back-office face aux ventes, dérive signalée | Partiel : stock réel inconnu ; 232 magasins sans logiciel de stock |
| Jeter moins | « Dans l'autre sens je jette » | Repérage des produits en perte de vitesse | Partiel : la prévision de la demande est reportée |
| Un écran utilisable en réserve | Conditions réelles de lecture en magasin | Liste courte, essentiel en premier, gros contrastes, zones larges, jamais la couleur seule | Oui |
| Voir ses rayons | Ce que l'adhérent lui ouvre | Accès ouvert par Marc, ses rayons par défaut | À vérifier : réglage par défaut à confirmer par le client |

### P5 — Julie, responsable drive

| Carte d'identité | |
|---|---|
| Rôle | Responsable du drive d'un hypermarché |
| Équipement | Terminal portable, debout en préparation ; pas de poste fixe |
| Usage | Pendant la préparation des commandes, par moments très courts |
| Aisance numérique | Bonne sur son terminal métier |
| Motivation | Garder ses clients drive |
| Frein | « Tout ce qui demande de s'asseoir, je ne le ferai pas » |

> « Quand je prépare une commande et que le produit n'est pas là, je remplace. […] Je n'ai aucune idée de ce que ça représente. Personne ne compte. »

**Aujourd'hui :** substitue à l'estime ; le client découvre le changement au retrait ; les substitutions et annulations pèsent, selon une estimation ancienne, 2 à 4 % du chiffre du canal.

**Ses demandes et besoins**

| Besoin | Ce qu'elle demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Compter les substitutions | « Personne ne compte » | Taux de substitution par produit et par jour | À vérifier : la substitution figure-t-elle dans les données transmises ? |
| Voir les produits qui manquent au drive | Les ruptures découvertes en préparation | Ruptures du drive de la veille, en vue séparée | Partiel : J+1 ; le drive en temps réel est reporté |
| Garder ses clients | « Les clients qui ont eu deux ou trois mauvaises substitutions ne reviennent pas » | Suppose de suivre un client, donc les données porteur | Non : données porteur hors année 1 |
| Comprendre le stock partagé | Le produit vendu en rayon manque au drive | Drive vu seul ou avec son magasin | Oui |
| Un écran sur terminal | « Je travaille debout avec un terminal dans la main » | Affichage lisible sur petit écran, sans saisie | Oui |

### P6 — Nathalie, directrice régionale

| Carte d'identité | |
|---|---|
| Rôle | Anime une région de 60 magasins avec 3 à 5 animateurs commerciaux |
| Équipement | Poste bureautique, au bureau et en déplacement |
| Usage | Chaque semaine, et en comité mensuel |
| Aisance numérique | Bonne |
| Motivation | Parler d'actions en comité, plus de chiffres |
| Frein | Aucune autorité sur les adhérents : « Je peux demander, je ne peux pas exiger » |

> « Ce qui me fatigue, ce sont les comités où on passe vingt minutes à savoir quel chiffre est le bon. »

**Aujourd'hui :** un magasin sur deux ne lui envoie rien ; son chiffre et celui du national divergent ; les écarts qu'elle signale sont contestés par les adhérents.

**Ses demandes et besoins**

| Besoin | Ce qu'elle demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Arrêter les classeurs | « Arrêter les classeurs du vendredi » | Vue régionale produite sans ressaisie | Oui |
| Un seul chiffre en comité | « Le national arrive avec un chiffre, j'arrive avec le mien » | Chiffres arrêtés la veille au soir, identiques pour la région et le national | Oui |
| Positionner un adhérent | « Voilà où tu en es par rapport à la région » | Écart d'un magasin à la moyenne régionale | Oui |
| Ne jamais exposer un voisin | « Sans le comparer nommément à son voisin » | Aucun classement nominatif, quel que soit le destinataire | Oui, non négociable |
| Des comparaisons incontestables | Écarts « remis en cause, parfois à juste titre » (expression de besoin) | Définitions partagées des indicateurs ; comparaison entre magasins de même format | Oui |
| Savoir sur quoi repose le chiffre | « Un magasin sur deux ne m'envoie rien » | Nombre de magasins contributeurs affiché | Oui |
| Voir la marge d'un magasin | — | Refusé : la marge reste à l'adhérent | Non, par règle du client |

### P7 — Isabelle, assistante de direction régionale

| Carte d'identité | |
|---|---|
| Rôle | Produit la consolidation hebdomadaire de la région et prépare les comités |
| Équipement | Poste bureautique |
| Usage | Aujourd'hui le mardi et le mercredi ; demain, la veille des comités |
| Aisance numérique | Bonne sur tableur : elle a écrit elle-même les formules du classeur régional |
| Motivation | Retrouver le travail pour lequel elle a été embauchée |
| Frein | Aucun ; elle est la première bénéficiaire |

> « Je reçois les fichiers des magasins par courriel, je les ouvre un par un, je recopie dans le classeur régional. Ceux qui n'ont rien envoyé, je les relance. Il y en a toujours une dizaine. »

**Aujourd'hui :** 1,5 jour par semaine ; quatre formats différents à ressaisir (tableur, corps de courriel, PDF, photo) ; une erreur de formule est passée inaperçue trois semaines.

**Ses demandes et besoins**

| Besoin | Ce qu'elle demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Ne plus ressaisir | « Ne plus refaire les fichiers » | Les données arrivent directement des caisses, sans copie | Oui |
| Ne plus relancer | « Ceux qui n'ont rien envoyé, je les relance » | Dépôt automatique ; liste des magasins contributeurs visible | Oui |
| Ne plus maintenir de formules | « Quand quelque chose change, je dois tout reprendre » | Annuaire et familles de produits gérés par la plateforme | Oui |
| Des chiffres sans erreur cachée | « Une fois j'ai eu une erreur et personne ne l'a vue pendant trois semaines » | Contrôles automatiques à chaque livraison, mise en quarantaine en cas d'écart | Oui |
| Un support de comité prêt | Préparer les comités | Export du support à partir des chiffres arrêtés | Oui |

### P8 — Laurent, responsable des achats

| Carte d'identité | |
|---|---|
| Rôle | Direction des achats du national (78 personnes) ; négocie pour 762 magasins |
| Équipement | Poste bureautique |
| Usage | Avant et pendant chaque négociation fournisseur |
| Aisance numérique | Bonne ; habitué aux données fournisseurs |
| Motivation | Arriver en négociation avec ses propres chiffres |
| Frein | N'a accès qu'à des agrégats, jamais au détail d'un magasin |

> « Je négocie pour 762 magasins et je ne sais pas précisément ce qu'ils vendent. […] Aujourd'hui je ne peux pas, et c'est lui qui a l'information. »

**Aujourd'hui :** dépend des chiffres du fournisseur et de remontées régionales partielles ; le gaspillage du frais est suivi par chaque magasin pour lui, jamais consolidé.

**Ses demandes et besoins**

| Besoin | Ce qu'il demande | Ce que Vibro apporte | Année 1 |
|---|---|---|---|
| Connaître les volumes | « Vous avez fait tant de volume chez nous l'an dernier, dont tant sur telle région » | Volumes par fournisseur et par région, sur N-1 | Oui |
| Connaître les ruptures | « Avec tant de ruptures de votre côté » | Ruptures agrégées par fournisseur et par région | Partiel : définition de la rupture à arrêter |
| Reprendre la main en négociation | « C'est lui qui a l'information » | Export des agrégats pour préparer la négociation | Oui |
| Chiffrer le gaspillage du frais | « Je n'ai jamais pu le chiffrer » | Consolidation de la mise au rebut | À vérifier : la démarque figure-t-elle dans les flux des magasins ? |
| Anticiper la demande | « Anticiper la demande » (annuaire des interlocuteurs) | Prévision de la demande | Non : reportée par le client |
| Respecter le cloisonnement | Agrégats seulement | Règle des 5 magasins appliquée à chaque agrégat | Oui, non négociable |

### Vue croisée des besoins

Le même besoin revient chez plusieurs personas : cette vue sert de point de départ au catalogue des exigences.

| Besoin | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 |
|---|---|---|---|---|---|---|---|---|
| Chiffres de la veille, sans ressaisie | ● | ● | ● | ● | | ● | ● | |
| Ruptures et produits en perte de vitesse | ● | | | ● | ● | | | ● |
| Comparaison à N-1 | ● | ● | ● | ● | | ● | | ● |
| Marge estimée | ● | ● | ● | | | | | |
| Comparaison anonyme (5 magasins minimum) | ● | ● | | | | ● | | ● |
| Changement de périmètre (magasins, drive, région) | | | ● | | ● | ● | | ● |
| Un seul chiffre, arrêté et daté | | | | | | ● | ● | ● |
| Usage debout, terminal ou poste partagé | | | | ● | ● | | | |
| Zéro effort côté magasin | ● | ● | ● | | | | ● | |
| Cloisonnement étanche | ● | ● | ● | | | ● | | ● |
| Besoin reporté après l'année 1 (prévision, temps réel, porteur) | | | ● | ● | ● | | | ● |

## Parcours 1 — Le directeur de magasin, le matin

Marc (P1) sait en 10 minutes, avant l'ouverture, comment s'est passée la veille et où agir ; il ne reste plus le vendredi soir. Les données sont publiées avant 6 h et attendues à 7 h 30 au plus tard.

| Heure | Étape | Ce que fait Marc | Ce que Vibro montre | Aujourd'hui |
|---|---|---|---|---|
| 23 h – 6 h | Alimentation de nuit | Rien | Le dépôt, les contrôles et la publication tournent seuls | Il exporte et recopie lui-même |
| 7 h 30 | Connexion | Se connecte depuis son bureau (SSO, double facteur) | Uniquement son magasin ; bandeau si la veille n'a pas pu être publiée | — |
| 7 h 32 | Lecture de la veille | Lit CA, volumes et marge estimée vs N-1, par rayon | Les écarts notables en tête ; marge visible de lui seul | Il attend le tableau du vendredi |
| 7 h 35 | Ruptures et perte de vitesse | Ouvre la liste des produits en rupture ou en baisse anormale | Produits classés par impact, rayon par rayon | Il les découvre quand le rayon est vide |
| 7 h 38 | Descente au détail | Clique un rayon, puis un produit | Historique du produit, stock théorique, N-1 | Impossible sans refaire un fichier |
| 7 h 40 | Se situer | Compare son magasin à la moyenne de magasins comparables | Moyenne anonyme d'au moins 5 magasins, sans nom ni classement | Aucun point de comparaison |
| 7 h 45 | Agir | Brief aux chefs de rayon concernés avant l'ouverture à 8 h 30 | Il partage l'écran ou l'export ; chaque chef de rayon a son propre accès | Pilotage à l'instinct |

Moments de vérité : une page lente ou vide à 7 h 30 casse l'habitude ; un chiffre d'un confrère visible, même une fois, met fin à l'adhésion (précédent de 2023).

## Parcours 2 — Le comité régional

Nathalie (P6) et Isabelle (P7) arrivent au comité avec le même chiffre que le national : les chiffres sont arrêtés la veille au soir, pour tous. Le comité discute des actions, plus de la source du chiffre ; Isabelle récupère sa journée et demie par semaine.

| Moment | Étape | Qui | Ce qui se passe | Ce que Vibro montre | Aujourd'hui |
|---|---|---|---|---|---|
| Semaine courante | Suivi | Nathalie | Suit les magasins de sa région, hors marge | Détail par magasin et par produit, sa région seulement | Un magasin sur deux n'envoie rien |
| Veille au soir | Arrêté des chiffres | Plateforme | Les chiffres sont figés pour le comité | Version figée, datée, nombre de magasins contributeurs | Mardi-mercredi de ressaisie par Isabelle |
| Veille au soir | Préparation | Isabelle | Exporte le support du comité | Support prêt, sans formule à maintenir | Classeur maison, erreur passée inaperçue 3 semaines |
| Jour J, 9 h | Projection | Nathalie | Projette la vue régionale vs N-1 | Évolution par rayon et par format ; taux de couverture affiché | 20 minutes à débattre du « bon chiffre » |
| Jour J | Analyse | Comité | Repère rayons et magasins en écart | Écart à la moyenne régionale, aucun classement nominatif | Comparaisons contestées par les adhérents |
| Jour J | Décision | Comité | Décide des actions d'animation | — | Décisions sur des faits vieux d'une semaine |
| Après le comité | Restitution | Animateurs | Montrent à chaque adhérent où il se situe | Son magasin face à la région, sans nom de confrère | Impossible sans exposer un voisin |

Moments de vérité : un chiffre différent de celui du national ruine la confiance du comité ; un classement nominatif, même interne, reproduit l'échec de 2023. Question ouverte : le national voit-il chaque magasin nommément, ou seulement des agrégats ?

## Parcours 3 — Le chef de rayon

Karim (P4) passe moins de 2 minutes debout sur le poste de la réserve et commande sur des faits, pas à l'instinct. En année 1, Vibro lui donne la veille (J+1) ; la prévision dans la journée sur le frais reste hors périmètre.

| Moment | Étape | Ce que fait Karim | Ce que Vibro montre | Contrainte d'usage | Aujourd'hui |
|---|---|---|---|---|---|
| Avant l'ouverture | Accès | Se connecte sur le poste partagé de la réserve | Uniquement ce que Marc lui a ouvert (ses rayons par défaut, à confirmer) | Poste ancien, éclairage faible | — |
| +30 s | Ce qui manque | Lit la liste courte des produits en rupture ou en baisse dans son rayon | 5 à 10 lignes, l'essentiel en premier, icône + texte (pas la couleur seule) | Lisible à bout de bras, debout | Découvre le trou en passant dans le rayon |
| +1 min | Vérifier un produit | Touche un produit | Ventes de la veille, même jour N-1, stock théorique | Zones larges, utilisable avec des gants | Se fie à sa mémoire de la semaine passée |
| +2 min | Commander | Ajuste sa commande dans l'outil de son éditeur | Rien : Vibro n'est pas un outil de commande | — | Commande à l'instinct |
| En rayon | Constater l'écart | Compare stock théorique et linéaire réel | Écart stock théorique vs ventes, signalé quand il dérive | 232 magasins n'ont pas de logiciel de stock | Jusqu'à 10 % d'écart non expliqué |

Moments de vérité : un écran qui demande de s'asseoir ou de zoomer est abandonné ; une liste trop longue n'est pas lue. Point à acter par écrit avec le client : J+1 ne répond pas à « ce qui va manquer dans la journée » sur le frais.

## Prochaines étapes

Les « conditions posées » et les « moments de vérité » alimentent le catalogue des exigences ; chaque chiffre cité dans les parcours devient une entrée du dictionnaire des indicateurs.

- [ ] Reprendre chaque condition posée comme exigence (cloisonnement, zéro minute, 7 h 30, RGAA en rayon)
- [ ] Définir les indicateurs des parcours : CA, volumes, marge estimée, rupture, perte de vitesse, écart de stock, taux de couverture, moyenne de pairs
- [ ] Soumettre les personas et parcours par écrit à la direction générale, pour relecture par un directeur volontaire
- [ ] Faire acter par écrit les questions ouvertes : maille vue par le national, rayons visibles par le chef de rayon, J+1 sur le frais
