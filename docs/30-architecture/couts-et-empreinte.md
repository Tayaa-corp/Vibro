---
title: Coûts et empreinte
type: architecture
scope: [cdp, dev]
status: draft
updated: 2026-12-17
description: Coût d'hébergement et de fonctionnement de la plateforme sur 5 ans, puis empreinte énergie, carbone et eau, pour cinq options d'architecture. POC 13, section 9 du DAT.
---

# Coûts et empreinte de la plateforme

Ce document répond au POC 13. Il alimente la section 9 du DAT, la section 8.1 du CDC et la contribution technique à la section 9 du CDC. La partie 1 traite des coûts, la partie 2 de l'empreinte écologique. L'architecture évaluée est l'[architecture cible](architecture-cible.md).

!!! abstract "En bref"
    - **Héberger Vibro coûte environ 17 000 € HT par an** telle que l'architecture est dessinée, et **environ 9 000 €** dans une version sobre.
    - **L'hébergement n'est pas le vrai sujet de coût.** Les connecteurs des éditeurs de caisse pourraient coûter de 42 000 à 250 000 € par an. Aucun éditeur n'a encore donné de prix.
    - **L'hébergement consomme environ 1,9 MWh par an**, soit 2 % des 96 MWh que le client paie déjà pour ses applications nationales.
    - **L'empreinte carbone de l'hébergement est d'environ 0,6 tCO2e par an**, dont 85 % viennent de la fabrication du matériel. La version sobre la divise par deux.
    - **Le premier levier est de ne pas réserver de machines inutiles.** Il réduit à la fois la facture, l'énergie et la part de fabrication.
    - Trois points de l'architecture sont à corriger : la durée de conservation du bronze, le type de sauvegarde et la compression des fichiers déposés ([§1.6](#16-trois-points-a-corriger-dans-larchitecture)).

## Méthode et fiabilité des chiffres

Chaque chiffre a l'un de ces trois niveaux de fiabilité :

| Niveau | Signification |
|---|---|
| **Source** | Document du client ou grille publique, relevée le 17 décembre 2026 |
| **Mesure** | Essai fait par l'équipe le 17 décembre 2026 |
| **Hypothèse** | Choix de l'équipe, à remplacer par une mesure ou un devis |

Tous les prix sont hors taxes. Le fournisseur cloud n'est pas choisi. **OVHcloud sert ici de grille de référence**, parce que c'est un fournisseur français à plusieurs régions qui publie ses prix. Ce n'est pas une recommandation.

### Volumes de départ

| Donnée | Valeur | Niveau |
|---|---|---|
| Lignes de vente | 34 M par jour, 12,4 milliards par an | Source : [volumétrie](../00-cadrage/reponses-client/volumetrie-et-contraintes.md) |
| Pic du 24 décembre | 2,6 fois la moyenne, soit 88 M de lignes | Source |
| Fichiers bruts | 6 Go par jour, 2,2 To par an | Source |
| Historique | 5 ans glissants | Source |

### Ce que l'essai de compression a donné

L'essai utilise ClickHouse 26.11 sur un poste de 6 cœurs. Il porte sur quatre fichiers de ventes du client (233 102 lignes), puis sur une journée synthétique de 34 M de lignes (762 magasins, 30 000 références).

| Couche | Octets par ligne | Retenu pour le calcul |
|---|---:|---:|
| CSV du client | 87 à 128 | 180 (valeur du client, plus prudente) |
| CSV compressé en gzip | divisé par 8,7 (synthétique), par 11 à 12 (client) | divisé par 8,7 |
| Bronze, texte brut, ZSTD | 11 à 14 | 15 |
| Silver, typé, ZSTD | 7,1 | 10,7 (marge de 50 %) |
| Gold, magasin × produit × jour | 2,8 | 4,1 (marge de 50 %) |

La journée de 34 M de lignes s'écrit et se compacte en silver en 70 secondes, puis s'agrège en gold en 12 secondes, avec 4 fils d'exécution.

!!! warning "Portée de cet essai"
    La journée est synthétique. L'essai ne contient ni le dédoublonnage, ni les jointures avec les référentiels, ni les tests dbt, ni les consultations du matin. Il indique que la machine de 16 vCPU est probablement trop grande. Les POC 7 (montée en charge) et 9 (pic de 7 h 30) doivent le confirmer avant toute réduction.

### Volume stocké par an

| Couche | Go par an |
|---|---:|
| Bronze | 186 |
| Silver | 132 |
| Gold | 51 |
| Stocks (hypothèse) | 20 |
| **Total** | **389** |

L'architecture cible annonce moins de 1 To sur 5 ans. Cette estimation tient **seulement si le bronze est purgé** : 1,1 To avec 90 jours de bronze, mais 1,9 To si le bronze est gardé 5 ans.

---

# Partie 1 · Coûts

## 1.1 Prix unitaires

| Ressource | Prix HT | Usage dans Vibro |
|---|---:|---|
| VM 16 vCPU, 64 Go (`b3-64`) | 298,72 € par mois | `ch-1` |
| VM 8 vCPU, 32 Go (`b3-32`) | 149,36 € par mois | `ch-1` en version sobre |
| VM 4 vCPU, 16 Go (`b3-16`) | 74,68 € par mois | `orchestration`, `supervision` |
| VM 4 vCPU, 8 Go (`c3-8`) | 66,65 € par mois | `restitution` |
| VM 2 vCPU, 8 Go (`b3-8`) | 37,38 € par mois | `supervision` en version sobre |
| VM 2 vCPU, 4 Go (`c3-4`) | 33,36 € par mois | `depot` |
| Disque rapide (High Speed Gen2) | 0,087 € par Go et par mois | Données ClickHouse |
| Disque classique | 0,043 € par Go et par mois | Systèmes, journaux |
| Stockage objet, une zone | 6,6 € par To et par mois | Landing, froid, sauvegardes |
| PostgreSQL managé, 2 nœuds | 138,55 € par mois | Métadonnées |
| PostgreSQL managé, 1 nœud | 54,46 € par mois | Métadonnées en version sobre |
| Adresse IPv4 publique | 1,97 € par mois | `depot`, `restitution`, passerelle |
| Support Business, 24 h/24 | 10 % de la facture, 250 € minimum par mois | Incident de nuit |

Sources : [tarifs Public Cloud][ovh-prix], [évolution du 1er octobre 2026][ovh-oct], [niveaux de support][ovh-sup]. Base de 730 heures par mois. Un engagement de 12 mois réduit le prix des VM de 15 %, un engagement de 36 mois de 30 %.

**Recoupement.** Chez Scaleway, une VM de 16 vCPU et 64 Go coûte environ 326 € par mois, et le stockage objet une zone environ 8 € par To. L'écart est de 10 à 20 %. Scaleway annonce une hausse au 1er janvier 2027, et OVHcloud a augmenté ses prix en octobre 2026 : **le marché monte**.

## 1.2 Les cinq options comparées

| Option | Description |
|---|---|
| **A. Référence** | L'architecture cible telle qu'elle est dessinée : 5 VM, PostgreSQL à 2 nœuds, recette permanente à demi-taille, bronze gardé 5 ans |
| **B. Sobre** | Même architecture. `ch-1` à 8 vCPU, `supervision` réduite, PostgreSQL à 1 nœud, recette allumée 100 heures par mois, fichiers déposés en gzip, bronze gardé 90 jours, engagement de 12 mois |
| **C. Haute disponibilité** | Option A avec une 2e réplique ClickHouse, une 2e VM `restitution`, un 3e nœud Keeper et un répartiteur de charge |
| **D. SecNumCloud** | Option A sur une offre qualifiée. Le client ne l'exige pas |
| **E. Base relationnelle unique** | L'orientation suggérée par le client : une seule grande base, toutes les lignes, un outil branché dessus |

L'option E est une estimation de taille : 115 octets par ligne, index compris, soit 7,1 To à 5 ans, sur une VM de 64 vCPU et 256 Go. Elle ne compte **aucune licence** et suppose une base open source.

## 1.3 Coût mensuel d'hébergement, en 5e année

| Poste, en € HT par mois | A. Référence | B. Sobre | C. Haute dispo. | D. SecNumCloud | E. Base unique |
|---|---:|---:|---:|---:|---:|
| Machines virtuelles | 548 | 307 | 951 | 1 113 | 1 299 |
| Disques | 65 | 56 | 116 | 104 | 812 |
| Stockage objet | 91 | 37 | 91 | 299 | 189 |
| PostgreSQL managé | 139 | 54 | 139 | dans les VM | sans objet |
| Réseau | 8 | 8 | 16 | 8 | 8 |
| Environnement de recette | 336 | 65 | 336 | 569 | 672 |
| Support 24 h/24 | 250 | 250 | 250 | 250 | 298 |
| **Total par mois** | **1 436** | **777** | **1 898** | **2 343** | **3 278** |
| **Total par an** | **17 200** | **9 300** | **22 800** | **28 100** | **39 300** |

Les totaux sont calculés avant arrondi. L'option D n'inclut pas le réseau privé SecNumCloud, facultatif, à 1 120 € par mois et par centre de données ([grille SecNumCloud][ovh-snc]).

**Lecture :**

- Une seule machine, `ch-1`, représente plus de la moitié du coût des VM de l'option A.
- La recette permanente coûte 23 % de la facture A pour un usage ponctuel.
- La haute disponibilité ajoute environ 5 500 € par an. C'est le prix à comparer à une matinée perdue, si un [seuil de passage](architecture-cible.md#pourquoi-un-seul-nud-clickhouse) est atteint.
- La base unique coûte plus du double de l'option A, et son coût augmente chaque année avec l'historique.

## 1.4 Trajectoire sur 5 ans

| En € HT par an | Année 1 | Année 2 | Année 3 | Année 4 | Année 5 | Cumul |
|---|---:|---:|---:|---:|---:|---:|
| A. Référence | 16 400 | 16 800 | 16 900 | 17 100 | 17 200 | **84 400** |
| B. Sobre | 9 000 | 9 100 | 9 200 | 9 200 | 9 300 | **45 800** |

Le calcul suppose les 762 magasins raccordés dès la première année : c'est un plafond. Le coût est presque plat, parce que l'historique va sur le stockage objet, peu cher. L'inflation n'est pas comptée. **Prévoyez une réserve de 20 %** pour les hausses de prix et les erreurs de dimensionnement, soit un budget de 11 000 à 21 000 € par an.

Pour situer : l'hébergement actuel des applications nationales coûte environ 140 000 € par an ([source](../00-cadrage/reponses-client/volumetrie-et-contraintes.md#6-sobriete-et-cout-dexploitation)). Vibro s'ajoute à cette dépense, il ne la remplace pas.

## 1.5 Coût de fonctionnement complet

L'hébergement n'est qu'une partie du coût annuel. Le client dit que ce coût l'inquiète plus que l'investissement ([besoin §4.8](../10-besoins/expression-de-besoin-client.md#48-moyens-financement-et-calendrier-de-decision)).

| Poste, en € par an | Bas | Central | Haut | Base de calcul |
|---|---:|---:|---:|---|
| Hébergement | 9 300 | 17 200 | 22 800 | Options B, A et C |
| Connecteurs éditeurs (voie 1) | 42 000 | 125 000 | 250 000 | **Hypothèse** : 5, 15 ou 30 € par mois pour 693 magasins |
| Informaticiens locaux (voie 2) | 8 600 | 8 600 | 25 700 | **Hypothèse** : 57 magasins, 1 à 3 interventions par an à 150 € |
| Exploitation | 35 000 | 35 000 | 70 000 | **Hypothèse** : 0,5 à 1 poste à 70 000 € chargés |
| Astreinte de nuit | 0 | 0 | 19 000 | **Hypothèse** : 250 € brut par semaine, hors interventions |
| **Total** | **95 000** | **186 000** | **388 000** | |

**Ce que montre ce tableau :**

- L'hébergement pèse **environ 9 %** du coût central. Diviser la facture cloud par deux fait gagner 8 000 € par an. Négocier 5 € de moins par magasin avec les éditeurs en fait gagner 42 000.
- **Le coût des connecteurs est l'inconnue principale du projet.** La question est déjà dans la liste [à obtenir des éditeurs](ingestion.md#a-obtenir-des-editeurs-par-ecrit). Elle est à poser avant le cahier des charges du 29 janvier 2027.
- Les deux exploitants font déjà partie de l'équipe du client. Leur temps est un coût réel, pas forcément une dépense nouvelle.
- Sans astreinte, une panne de nuit laisse les données de la veille en ligne avec un bandeau. Ce choix est à faire valider par écrit.

**D'où viennent les 57 magasins.** L'[annuaire](../00-cadrage/reponses-client/annuaire-magasins.md) compte 57 magasins en ALPHACAISSE 5.4, la version que l'éditeur ne maintient plus. Ils relèvent donc de la voie 2. Les 12 magasins à éditeur local sont exclus du calcul. Le nombre réel dépend de la réponse des éditeurs.

**Coût unique d'installation de la voie 2.** En 2023, le déploiement a coûté 48 000 € pour 43 magasins, soit 1 116 € par magasin ([clôture 2023](../00-cadrage/compte-rendu-cloture-projet-2023.md#5-depenses)). Au même prix, équiper 57 magasins coûterait environ 64 000 €, une seule fois.

**Non chiffré ici :** construction de la plateforme, formation, accompagnement des magasins, coût interne des éditeurs. Ces lignes relèvent du budget porté par le chef de projet. Le projet de 2023 n'avait prévu ni formation ni accompagnement.

## 1.6 Trois points à corriger dans l'architecture

| Constat | Effet | Correction proposée |
|---|---|---|
| **Le type de sauvegarde n'est pas précisé.** Le bucket garde 35 sauvegardes quotidiennes et 12 mensuelles, répliquées dans 2 régions | Des sauvegardes complètes occuperaient 183 To en 5e année et coûteraient 14 500 € par an, presque autant que tout l'hébergement. En incrémental : environ 600 € par an | Écrire « sauvegarde incrémentale » dans l'architecture et la tester au POC 8 |
| **La durée du bronze n'est pas fixée.** | Avec 13 mois de bronze sur disque, les données chaudes occupent 422 Go sur 500, soit 84 %. Il reste peu de place pour les fusions de ClickHouse | Garder 90 jours de bronze. Les données chaudes descendent à 266 Go. Le rejeu part du landing |
| **Les fichiers déposés ne sont pas compressés dans le contrat avec les éditeurs.** | Le landing occupe 4,4 To au lieu de 0,5 To. L'économie est faible (300 € par an), mais l'envoi est 8,7 fois plus court pour les magasins en cuivre | Ajouter gzip au format de livraison décrit dans [Ingestion](ingestion.md#livraison). La maquette du POC 3 envoie déjà en gzip |

!!! warning "Contradiction à trancher"
    L'[architecture cible](architecture-cible.md#pourquoi-un-seul-nud-clickhouse) prévoit de rejouer 5 ans depuis le landing. Le diagramme d'infrastructure supprime le landing après 24 mois. Ce calcul retient 24 mois. Garder 5 ans de fichiers en gzip ajouterait environ 60 € par an.

## 1.7 Leviers de réduction, pris un par un

| Levier, par rapport à l'option A | Gain par an | Contrepartie |
|---|---:|---|
| Recette allumée 100 heures par mois | 3 260 € | Démarrage automatique par OpenTofu |
| `ch-1` de 16 à 8 vCPU | 1 790 € | À valider aux POC 7 et 9 |
| PostgreSQL à 1 nœud | 1 010 € | Une panne bloque la connexion jusqu'à la restauration |
| Engagement de 12 mois sur les VM | 990 € | À prendre après 3 mois de mesures, pas avant |
| Gzip et bronze à 90 jours | 650 € | Aucune sur l'usage |
| `supervision` de 4 à 2 vCPU | 450 € | Surveiller la mémoire de Loki |

Les gains ne s'additionnent pas exactement.

---

# Partie 2 · Empreinte écologique

## 2.1 Périmètre

| Compris | Non compris |
|---|---|
| Serveurs, mémoire, disques et stockage objet : usage et fabrication | Construction des centres de données |
| Production, recette et sauvegardes dans 2 régions | Développement, CI et outils de l'équipe, IA comprise |
| Refroidissement et pertes électriques (PUE), eau (WUE) | Caisses et serveurs des magasins, déjà allumés |
| Envoi des fichiers et postes de consultation, comptés à part | Fin de vie du matériel, déplacements |

L'unité de comparaison est **un an de service pour 762 magasins, en 5e année**, quand le volume est au plus haut.

## 2.2 Facteurs de calcul

| Facteur | Valeur | Niveau |
|---|---|---|
| Électricité en France | 46,1 gCO2e par kWh | Source : Base Empreinte de l'ADEME, données 2025, [cité par Nos Gestes Climat][ngc] |
| PUE | 1,24 | Source : moyenne du groupe, [indicateurs OVHcloud 2025][ovh-kpi]. Sites français : 1,19 à 1,30 |
| WUE | 0,34 litre par kWh informatique | Source : même document |
| Processeur | 0,74 W à vide, 3,5 W à pleine charge, par vCPU | Source : [Cloud Carbon Footprint][ccf], moyenne AWS |
| Mémoire | 0,392 W par Go | Source : même méthode |
| Disques | SSD 1,2 W par To, disque dur 0,65 W par To, en 3 copies | Source : même méthode. Les 3 copies sont une hypothèse |
| Charge moyenne des processeurs | 30 % | **Hypothèse**. Prudente : le batch dure quelques heures |
| Fabrication d'un serveur | 1 313 kgCO2e, pour 64 vCPU et 5 ans | **Hypothèse**, d'après une [source secondaire][serveur] qui cite Dell. Les estimations publiées vont de 850 à 3 500 kg |
| Fabrication du stockage | SSD 0,16 kgCO2e par Go, disque dur 0,02 | Source : [Tannu et Nair, 2022][ssd]. Données anciennes, donc plutôt hautes |

**Pourquoi pas les 19,6 gCO2e par kWh de RTE.** Ce chiffre ne compte que les émissions directes de la production ([bilan 2025][rte]). Celui de l'ADEME compte aussi l'amont des combustibles et les pertes du réseau. Il convient mieux à un bilan complet.

## 2.3 Résultat par option

| Par an, en 5e année | A. Référence | B. Sobre | C. Haute dispo. | E. Base unique |
|---|---:|---:|---:|---:|
| Puissance informatique moyenne | 176 W | 86 W | 245 W | 400 W |
| Électricité, PUE compris | 1 917 kWh | 936 kWh | 2 657 kWh | 4 343 kWh |
| Équivalent au prix du client (0,14 € par kWh) | 268 € | 131 € | 372 € | 608 € |
| Eau de refroidissement | 530 litres | 260 litres | 730 litres | 1 190 litres |
| Carbone, usage | 88 kg | 43 kg | 123 kg | 200 kg |
| Carbone, fabrication | 516 kg | 266 kg | 668 kg | 1 743 kg |
| **Carbone, total (CO2e)** | **604 kg** | **309 kg** | **791 kg** | **1 943 kg** |

L'option D utilise les mêmes machines que A : son empreinte est du même ordre. Le coût de l'électricité est déjà compris dans la facture cloud, il n'est pas à ajouter.

**Lecture :**

- **Le matériel pèse plus que l'électricité.** En France, l'électricité est peu carbonée : 85 % de l'empreinte de A vient de la fabrication. Éteindre une machine réduit donc surtout l'empreinte si elle est rendue au fournisseur et sert à un autre client.
- **La mémoire consomme presque autant que le processeur** (66 W contre 78 W dans A). Elle consomme même quand la machine ne fait rien.
- **La base unique émet trois fois plus que A**, à cause de ses 7 To sans compression en colonnes, copiés plusieurs fois.

### Comparaison avec l'existant du client

| | Applications nationales actuelles | Vibro, option A | Vibro, option B |
|---|---:|---:|---:|
| Électricité par an | 96 000 kWh | 1 917 kWh | 936 kWh |
| PUE | 1,6 | 1,24 | 1,24 |
| Carbone lié à l'électricité | 4 430 kg | 88 kg | 43 kg |

Vibro ajoute **1 à 2 %** à la consommation actuelle. Les 96 MWh viennent d'une déclaration du prestataire B, alors que nos valeurs viennent d'un modèle. Le client ne dit pas si ses 96 MWh comprennent le PUE.

## 2.4 Incertitude

| Option A | Hypothèses basses | Central | Hypothèses hautes |
|---|---:|---:|---:|
| Charge moyenne, PUE | 10 %, 1,19 | 30 %, 1,24 | 60 %, 1,30 |
| Fabrication d'un serveur | 1 313 kg, 128 vCPU, 6 ans | 1 313 kg, 64 vCPU, 5 ans | 3 500 kg, 64 vCPU, 4 ans |
| Électricité | 1 550 kWh | 1 920 kWh | 2 480 kWh |
| **Carbone, total** | **470 kg** | **600 kg** | **1 110 kg** |

L'électricité est estimée à environ 30 % près. Le carbone peut varier du simple au double, surtout à cause de la fabrication. **Le classement des options ne change pas**, parce que les mêmes facteurs s'appliquent à toutes.

## 2.5 Réseau et postes de consultation

| Poste, par an | Électricité | Carbone | Base de calcul |
|---|---:|---:|---|
| Envoi des fichiers bruts | 131 kWh | 6 kg | **Hypothèse** : 0,06 kWh par Go |
| Envoi des fichiers en gzip | 15 kWh | 1 kg | Même hypothèse |
| Postes, usage | 2 250 kWh | 104 kg | **Hypothèse** : 1 500 personnes, 10 minutes par jour, 300 jours, 30 W |
| Postes, part de fabrication | — | 1 716 kg | **Hypothèse** : 183 kg par portable ([ADEME][ademe-pc]), 5 ans, 1 600 heures par an |

Les postes pèseraient donc **environ trois fois plus que l'hébergement**. Ces postes existent déjà : Vibro ne les fait pas fabriquer. Deux conséquences pour la conception :

- **Aucun poste ne doit être remplacé à cause de Vibro.** Fabriquer 4 portables émet plus que l'hébergement de l'option A pendant un an. Or 15 % des postes en magasin ont un système dont le support s'arrête en 2027. L'interface doit rester utilisable dessus tant que la sécurité le permet.
- **Une page courte et rapide est aussi une mesure écologique.** Chaque minute de consultation évitée compte plus que l'optimisation d'une requête.

Le nombre de 1 500 personnes vient du POC 9. Il n'a pas de source client et reste à confirmer.

## 2.6 Plan de sobriété

| Action | Électricité évitée par an | Carbone évité par an | Coût de mise en œuvre |
|---|---:|---:|---|
| Recette allumée 100 heures par mois | 409 kWh | 105 kg | 1 jour. Économise 3 260 € par an |
| Gzip et bronze à 90 jours | 173 kWh | 105 kg | 1 jour. Économise 650 € par an |
| `ch-1` de 16 à 8 vCPU | 273 kWh | 44 kg | Compris dans les POC 7 et 9. Économise 1 790 € par an |
| PostgreSQL à 1 nœud | 54 kWh | 17 kg | Aucun. Économise 1 010 € par an |
| `supervision` de 4 à 2 vCPU | 68 kWh | 11 kg | Aucun. Économise 450 € par an |
| Sauvegarde incrémentale (évite une dérive) | 3 714 kWh | 2 277 kg | Compris dans le POC 8. Évite 13 900 € par an |

La charge en jours est une hypothèse. **Chaque action réduit aussi la facture** : la sobriété ne demande pas de budget supplémentaire ici.

**Options low-tech à étudier :**

- Envoyer au directeur un résumé de quelques lignes le matin, sans ouvrir Superset.
- Calculer les pages du matin pendant la nuit et les servir depuis le cache.
- Afficher des tableaux simples plutôt que des graphiques lourds sur les postes de réserve.

**Critères pour choisir le fournisseur :** PUE et WUE publiés par site, durée de vie des serveurs, rapport d'empreinte par client, électricité au contrat. OVHcloud annonce un [outil de suivi d'impact][ovh-track] par client.

## 2.7 Suivi dans le temps

À reporter chaque mois dans le tableau de bord du projet (section 4.1) :

| Indicateur | Cible de départ | Source de la mesure |
|---|---|---|
| Électricité par mois | moins de 160 kWh, puis 80 | Rapport du fournisseur, sinon ce modèle |
| Coût d'hébergement par magasin et par an | moins de 23 €, puis 13 | Facture divisée par 762 |
| Charge moyenne du processeur de `ch-1` | plus de 20 % | Prometheus |
| Volume stocké, sauvegardes comprises | moins de 14 To en 5e année | Facture de stockage objet |
| Poids d'une page de tableau de bord | à fixer au POC 9 | Navigateur |

---

# Conclusion

## Recommandation

1. **Viser l'option B, et partir de l'option A pour les POC.** Mesurez d'abord, réduisez ensuite. Les données sont sur un disque séparé : pour passer de 16 à 8 vCPU, OpenTofu recrée la VM et y rattache le disque.
2. **Écarter la base unique.** Elle coûte 2,3 fois plus cher que A et émet 3,2 fois plus, avant même d'examiner le cloisonnement et les performances.
3. **Ne pas retenir SecNumCloud.** Le client ne l'exige pas, et l'offre coûte 63 % de plus que A.
4. **Demander un prix écrit aux trois éditeurs avant le 29 janvier 2027.** Aucun autre chiffre ne change autant le coût annuel.

## À mesurer avant de figer ces chiffres

| Question | POC | Effet sur ce document |
|---|---|---|
| 8 vCPU suffisent-ils pour la nuit du 24 décembre ? | 7 | 1 790 € et 273 kWh par an |
| 8 vCPU suffisent-ils pour le pic de 7 h 30 ? | 9 | Même effet |
| La compression tient-elle sur des données réelles à grande échelle ? | 6, 7 | Volumes, disques et sauvegardes |
| Quelle taille fait une sauvegarde incrémentale ? | 8 | Jusqu'à 13 900 € par an |
| Combien coûte un connecteur par magasin ? | 3 | 42 000 à 250 000 € par an |

## Limites

- Les prix sont des prix publics d'un seul fournisseur, sans négociation.
- L'empreinte vient d'un modèle, pas d'une mesure. Elle ne couvre que l'énergie, le carbone et l'eau de refroidissement, pas les métaux ni les autres ressources.
- Les facteurs de consommation des processeurs viennent de serveurs AWS, faute de données publiques sur OVHcloud.
- Les pages de Scaleway, de Dell et de l'ADEME (ordinateur portable) n'ont pas pu être lues directement, et l'étude sur les SSD n'a été lue qu'en extrait. Ces chiffres viennent de résultats de recherche ou de sources secondaires. Vérifiez-les avant de les citer devant le client.

## Sources

- [OVHcloud, tarifs Public Cloud][ovh-prix]
- [OVHcloud, évolution des prix au 1er octobre 2026][ovh-oct]
- [OVHcloud, grille SecNumCloud][ovh-snc]
- [OVHcloud, niveaux de support][ovh-sup]
- [OVHcloud, PUE et WUE 2025 par site][ovh-kpi]
- [Scaleway, tarifs des instances][scw-vm] et [tarifs du stockage][scw-st]
- [Cloud Carbon Footprint, méthode][ccf]
- [Nos Gestes Climat, facteur du mix électrique (Base Empreinte)][ngc]
- [RTE, bilan électrique 2025][rte]
- [GreenCalculus, fabrication d'un serveur (cite Dell et Boavizta)][serveur]
- [Tannu et Nair, empreinte de fabrication des SSD][ssd]
- [ADEME, empreinte carbone des usages numériques][ademe-pc]

[ovh-prix]: https://www.ovhcloud.com/fr/public-cloud/prices/
[ovh-oct]: https://blog.ovhcloud.com/en/posts/public-cloud-pricing-update-october-2026/
[ovh-snc]: https://www.ovhcloud.com/sites/default/files/external_files/snc-cloud-platform-price-list_fr_20261201_0.pdf
[ovh-sup]: https://www.ovhcloud.com/fr/support-levels/plans/
[ovh-kpi]: https://www.ovhcloud.com/sites/default/files/external_files/kpis_fy25.pdf
[ovh-track]: https://corporate.ovhcloud.com/en/newsroom/news/environmental-impact-tracker/
[scw-vm]: https://www.scaleway.com/en/pricing/virtual-instances/
[scw-st]: https://www.scaleway.com/en/pricing/storage/
[ccf]: https://www.cloudcarbonfootprint.org/docs/methodology/
[ngc]: https://nosgestesclimat.fr/documentation/commun/mix-électrique/empreinte-carbone
[rte]: https://analysesetdonnees.rte-france.com/en/annual-review-2025/ghg-emissions
[serveur]: https://greencalculus.com/changelog/2026-06-26-data/
[ssd]: https://arxiv.org/abs/2207.10793
[ademe-pc]: https://agirpourlatransition.ademe.fr/particuliers/evaluer-son-impact/calculer-empreinte-carbone/calculez-empreinte-carbone-usages-numeriques
