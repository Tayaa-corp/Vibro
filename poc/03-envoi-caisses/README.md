# POC 3 : envoi des données depuis les logiciels de caisse

> Responsables : Antoine L., Arthur. Essais du 17 décembre 2026.

## 1. Objectif

Aujourd'hui, les magasins envoient leurs chiffres à la main. En 2023, un module d'envoi automatique tombait en panne, et le directeur devait le relancer lui-même. Plusieurs magasins ont alors arrêté d'envoyer leurs fichiers.

Ce POC répond à une question : **un magasin peut-il envoyer ses ventes chaque nuit, sans que personne n'intervienne, même si sa ligne internet est instable ?**

Il est réussi si :

- les ventes reçues sont identiques à celles de la caisse, sans perte ;
- une panne se rattrape toute seule, et un envoi incomplet n'est jamais pris pour un envoi complet ;
- un magasin ne peut ni lire ni modifier ce qui est déposé, et ne voit pas les autres magasins ;
- l'opérateur de caisse et le numéro de ticket ne sortent pas du magasin quand un connecteur est installé.

## 2. Ce qui est fait dans le POC

### Les magasins simulés

Les ventes sont celles du client, au quatrième trimestre 2025. Le POC rejoue la façon dont chaque caisse les produit.

| Magasin | Caisse | Sortie de la caisse dans le POC | Envoi |
|---|---|---|---|
| Bel-Air | ALPHACAISSE 7.1 | Fichier CSV du client, découpé par jour | Connecteur |
| Les Portes | BETAPOS | Base de données reconstituée (SQLite au lieu de SQL Server) | Connecteur |
| Centre-Ville | GAMMASOFT | Fichier XML reconstitué depuis le JSON du client | Connecteur |
| Grand Large | ALPHACAISSE 5.4, non maintenue | Fichier CSV du client, découpé par jour | rclone |
| Le Marché | Éditeur local | Fichier CSV du client, découpé par jour | rclone |

### Les étapes d'un envoi

**Avec un connecteur (voie 1) :**

1. **Lecture.** L'émetteur lit les ventes du jour. Si la caisse écrit encore son fichier, il attend.
2. **Protection.** Il retire l'opérateur et remplace le numéro de ticket par un code. La clé de ce code reste dans le magasin.
3. **Préparation.** Il compresse le fichier et écrit un manifeste : nombre de tickets, nombre de lignes, chiffre d'affaires et empreinte du fichier.
4. **Envoi.** Il dépose les données, puis le manifeste en dernier. Sans manifeste, l'envoi est considéré comme incomplet.
5. **Reprise.** En cas d'échec, il réessaie, puis recommence la nuit suivante. Il garde chaque envoi 7 jours, et plus longtemps s'il n'est pas encore parti.

**Sans connecteur (voie 2) :** rclone copie les fichiers de la caisse tels quels.

Les fichiers arrivent sur une passerelle SFTPGo, comme dans l'architecture cible. L'émetteur du POC sert de modèle : en production, chaque éditeur écrit le sien, à partir du [schéma du manifeste](schema/manifeste.schema.json).

### Les vérifications

Un contrôle écrit à part compare les envois reçus aux fichiers du client. Les tests provoquent aussi des pannes : ligne coupée ou fermée, serveur éteint, processus tué, export absent ou en retard, faux serveur, mauvaise clé. Les 77 tests passent.

### Relancer le POC

```bash
./lancer.sh
```

Docker suffit. La suite dure environ 5 minutes et supprime ses conteneurs à la fin. Pour un seul sujet : `./lancer.sh -k coupure`.

## 3. Observations

### Résultats

Chaque connecteur a tourné 92 nuits de suite. La ligne est coupée une nuit sur trois.

| Magasin | Nuits | Coupures | Envois acceptés | Lignes | CA TTC |
|---|---:|---:|---:|---:|---:|
| Bel-Air | 92 | 31 | 92 | 69 703 | 524 891,10 € |
| Les Portes | 92 | 31 | 92 | 39 374 | 259 671,72 € |
| Centre-Ville | 92 | 30 | 92 | 18 937 | 129 259,41 € |

Les lignes et le CA sont identiques à ceux des fichiers du client, jour par jour. Ils comprennent les tickets en double, écartés ensuite par le POC 6.

| Situation | Ce qui se passe |
|---|---|
| Ligne coupée, à 20 moments différents de l'envoi | L'envoi reprend seul. Aucun envoi incomplet n'est accepté |
| Passerelle injoignable pendant 10 nuits | Tous les jours arrivent au retour de la ligne |
| Serveur du magasin éteint pendant 3 nuits | Les jours manqués partent au redémarrage |
| Ticket ajouté à un jour déjà envoyé | Un deuxième envoi part, le premier est conservé |
| Faux serveur à la place de la passerelle | L'émetteur refuse, rien n'est envoyé |
| Accès d'un magasin à la passerelle | Il dépose et liste ses fichiers. Il ne peut ni les lire, ni les supprimer, ni voir ceux des autres |
| Envoi par rclone | Les fichiers reçus sont identiques à l'octet près |

**Durée.** Le 24 décembre, un magasin moyen produit environ 116 000 lignes. Sur la ligne la plus lente (1 Mbit/s), l'envoi prend 15 secondes. Sans compression, il prendrait environ 2 minutes. La compression mesurée (×9) est optimiste, car l'échantillon ne contient qu'environ 120 produits.

### Ce que nous avons appris

- **Une coupure peut passer pour une clé refusée.** Notre émetteur abandonnait et demandait une intervention quand la ligne tombait pendant la connexion. C'est corrigé, mais le connecteur d'un éditeur peut avoir le même défaut.
- **Masquer le numéro de ticket ne suffit pas à le rendre anonyme.** À Bel-Air, la date, l'heure à la minute, la caisse et le montant désignent toujours un seul ticket. Si FIDELIS reçoit ces informations, un ticket avec carte peut être relié à son porteur.
- **L'envoi de secours en HTTPS demande un deuxième secret.** Il sert quand le port SFTP est fermé chez le magasin. SFTPGo n'y accepte pas la clé SSH : il faut une clé d'API. La règle « clé SSH seulement » de la documentation ne tient donc pas pour ces magasins.
- **rclone ne marche pas avec ses réglages par défaut.** Il lui faut des options précises et le droit d'écraser un fichier, dont les connecteurs n'ont pas besoin. Le POC 5 détaille les réglages.
- **La passerelle doit présenter une seule clé d'hôte.** Avec plusieurs clés, rclone peut refuser le bon serveur.
- **Un jour de fermeture doit quand même donner un envoi, à zéro.** Sinon, le 25 décembre ressemble à une panne dans tous les magasins.
- **Le manifeste doit dire ce qu'il compte.** Les caisses produisent des tickets en double. Ici, les lignes et le CA sont comptés avec les doublons, et les tickets sans.

### Ce que le POC ne prouve pas

- **Le fonctionnement avec un vrai logiciel de caisse.** Aucun n'a été testé. La base BETAPOS et le XML GAMMASOFT sont des reconstitutions.
- **L'envoi d'un connecteur vers S3.** Ici, la passerelle écrit sur un disque. Le POC 5 a testé S3, mais avec rclone.
- **Le fonctionnement sous Windows.** L'émetteur a tourné sous Linux seulement.
- **L'envoi des stocks.** Seules les ventes sont traitées.
- **La protection des données avec rclone.** Le fichier part tel quel, avec le numéro de ticket et, selon la caisse, l'opérateur. Ils sont retirés à l'arrivée.

## 4. Conclusion

**L'objectif est atteint en maquette.** Un magasin équipé d'un connecteur envoie ses ventes chaque nuit sans intervention et sans perte, même avec une ligne instable. Un magasin sans connecteur peut passer par rclone, avec moins de protection sur les données.

L'approche peut être retenue : le magasin envoie, le manifeste part en dernier, et le contrôle se fait à l'arrivée. **Le principal risque n'est plus technique : il dépend des éditeurs de caisse**, qui doivent accepter d'écrire et de maintenir ce connecteur.

**Suites à donner :**

1. Mettre à jour la page [Ingestion](../../docs/30-architecture/ingestion.md) : secours HTTPS, droits de rclone, clé d'hôte unique, jours de fermeture et contenu du manifeste.
2. Soumettre la question de l'anonymat des tickets à la direction juridique.
3. Tester un vrai connecteur dans un magasin volontaire, pendant 30 nuits.
4. Faire passer ces tests à chaque connecteur d'éditeur avant son installation.
5. Rejouer les envois de connecteur vers S3, avec la passerelle du POC 5.

**Questions à poser aux éditeurs :**

1. Que produit la caisse un jour de fermeture : un fichier vide, ou rien ?
2. Comment savoir que l'export de la nuit est terminé ?
3. Un jour déjà exporté peut-il encore changer, et pendant combien de temps ?
4. Sur quel système tourne le serveur du magasin ?
5. Quelles informations du ticket partent vers FIDELIS ?
