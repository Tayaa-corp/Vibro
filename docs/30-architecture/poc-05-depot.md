---
title: "POC 5 : dépôt rclone, SFTPGo, S3 verrouillé"
type: architecture
scope: [dev]
status: draft
updated: 2026-12-17
description: Résultats du POC 5 sur la voie 2 de l'ingestion. Verrou S3, idempotence, fichiers hostiles, charge, et changements à apporter à l'architecture.
---

# POC 5 : dépôt rclone vers SFTPGo, puis S3 verrouillé

Ce POC teste la voie 2 de l'[ingestion](ingestion.md) : le magasin envoie ses fichiers avec rclone, la passerelle SFTPGo les écrit dans le bucket `landing`. Le code et le mode d'emploi sont dans `poc/05-depot/`.

!!! abstract "En bref"
    - La chaîne fonctionne, à condition de changer cinq points de l'architecture.
    - **SFTPGo 2.8.0 ne peut pas écrire dans un bucket qui a un verrou par défaut**, si le fournisseur S3 applique la règle d'Amazon. Le chargeur pose donc le verrou à la réception.
    - Avec ses options par défaut, rclone échoue ou renvoie tout chaque nuit. Il faut deux passes et un fichier d'empreintes.
    - 762 fichiers de 8 Mo passent en 154 s avec 377 Mo de mémoire, si 20 magasins au plus envoient en même temps.
    - Chaque envoi simultané coûte environ 14 Mo de mémoire. Les départs doivent être étalés.

## Résultats

Mesures du 17 décembre 2026 sur un poste de développement partagé (6 cœurs, 7,6 Go de mémoire). Versions : rclone 1.76.1, SFTPGo 2.8.0, Versity S3 Gateway 1.12.0. 71 tests automatiques, tous réussis.

| Question | Résultat |
|---|---|
| Un fichier reçu est-il protégé ? | Oui. Le magasin et la passerelle ne peuvent ni supprimer ni lever le verrou. L'administrateur le peut avec une dérogation explicite, ce qui permet une purge juridique |
| Un magasin peut-il lire ou écrire chez un autre ? | Non. Traversée de chemin, clé d'un autre magasin, mot de passe, shell et tunnel sont refusés |
| Un renvoi crée-t-il un doublon ? | Non. 30 nuits de suite donnent une seule version par fichier |
| Une correction est-elle transmise ? | Oui, sauf si elle a la même taille et une date plus ancienne que l'envoi. Dans ce cas, les empreintes la signalent |
| Une coupure laisse-t-elle un fichier tronqué ? | Non. Liaison coupée à 1, 8 et 25 Mo sur 30 : rien n'apparaît dans S3, et la reprise envoie le fichier complet |
| Un fichier hostile bloque-t-il la chaîne ? | Non. Les 19 cas vont en quarantaine, les fichiers sains du même lot sont acceptés |
| Les vrais fichiers du client passent-ils ? | Oui, les 10 fichiers de ventes et de stock de 2025, sans faux positif |

## Verrou S3

Amazon S3 exige une somme de contrôle pour tout dépôt soumis à une rétention ([documentation AWS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html)). SFTPGo 2.8.0 n'en envoie pas, et ce choix est fixé dans son code (`internal/vfs/s3fs.go`, ligne 157). Aucun réglage ne le change.

Sur un bucket avec verrou par défaut, Versity refuse donc chaque fichier avec une erreur 400. RustFS, un autre serveur S3, l'accepte. Le résultat dépend du fournisseur : **testez ce point avant de choisir le fournisseur cloud.**

La maquette contourne le problème :

1. Le bucket est verrouillable et versionné, sans rétention par défaut.
2. La passerelle a un compte S3 qui dépose et lit, mais ne supprime pas.
3. Le chargeur pose le verrou sur chaque version dès la réception, avant tout contrôle.

Entre le dépôt et la réception, la politique S3 protège seule le fichier. En échange, chaque voie peut avoir sa durée de verrou. La maquette utilise le mode gouvernance et 390 jours pour la voie 2, dont les fichiers doivent disparaître à 13 mois.

## Idempotence

| Options de rclone | Envoi identique | Correction, même taille | Correction, autre taille |
|---|---|---|---|
| Par défaut | Échec : le compte n'a pas le droit de renommer | Échec | Échec |
| `--inplace --sftp-set-modtime=false` | **Renvoyé chaque nuit** | Transmise | Transmise |
| Avec `--size-only` | Ignoré | **Perdue** | Transmise |
| Avec `--update` | Ignoré | Transmise | Transmise, sauf date ancienne |
| `envoi.sh` : les deux passes et les empreintes | Ignoré | Transmise, ou signalée | Transmise |

Trois pièges trouvés en route :

- `--min-age` filtre aussi le dépôt. Un fichier reçu à l'instant devient invisible et repart. `envoi.sh` fige donc la liste des fichiers avant d'envoyer.
- `--retries` ne couvre pas un échec de connexion. `envoi.sh` rejoue un cycle complet, 10 fois au plus.
- Si le magasin n'enregistre qu'une clé d'hôte, fixez aussi `host_key_algorithms`. Sinon, rclone refuse le bon serveur.

Le fichier `empreintes.sha256` part en dernier, même vide. Il donne à la voie 2 le contrôle d'intégrité qui lui manquait, et un signal de vie du magasin.

## Fichiers hostiles

| Étage | Ce qu'il arrête |
|---|---|
| Passerelle | Extension interdite, dépôt hors de `brut`, fichier trop gros, trop de sessions, quota d'envoi dépassé |
| Réception | Exécutable ou archive renommés, octets nuls, ligne démesurée, XML avec DTD (entité externe, bombe), XML et JSON trop imbriqués ou tronqués, nom de fichier dangereux, fichier vide |

- Un fichier en quarantaine reste verrouillé dans le landing, avec son motif.
- Un libellé qui commence par `=` est signalé, pas rejeté. Neutralisez-le à l'export CSV.
- Sans quota, une clé volée remplit un bucket que personne ne peut vider sans dérogation. Fixez un quota d'envoi par compte et remettez-le à zéro chaque nuit.

## Charge

Besoin : environ 6 Go par nuit, et 2,6 fois plus le 24 décembre ([volumétrie](../00-cadrage/reponses-client/volumetrie-et-contraintes.md)). Cela fait environ 8 Mo par magasin, 21 Mo le 24 décembre.

| Essai | Mémoire maximale de SFTPGo | Échecs |
|---|---:|---:|
| 10 envois simultanés de 8 Mo | 219 Mo | 0 |
| 20 | 338 Mo | 0 |
| 40 | 635 Mo | 0 |
| 40, avec `GOMEMLIMIT=350MiB` | 398 Mo | 0 |
| 100, mémoire limitée à 1,5 Go | Passerelle tuée par le système | 97 fichiers non reçus |
| **762 magasins, 20 à la fois, 2 vCPU** | **377 Mo** | **0** |

- **Méthode** : `charge.py` simule les magasins avec un client SFTP en Python. `envoi.sh` et rclone ont servi aux autres essais.
- **Débit** : 5,95 Go en 154 s, soit 39,7 Mo/s. Au même débit, le 24 décembre demande environ 7 minutes. Ce dernier chiffre est calculé, pas mesuré.
- **Mémoire** : la pente est d'environ 14 Mo par envoi. Les 762 magasins ensemble demanderaient environ 11 Go. Ce chiffre est extrapolé.
- **Passerelle tuée en plein envoi** : aucun fichier tronqué, mais 97 envois multipart orphelins dans S3. Ils sont facturés et n'apparaissent pas dans la liste des objets.
- **Passerelle saturée ou redémarrée** : `envoi.sh` réessaie, et tous les fichiers arrivent.

## Changements à apporter

| # | Document | Changement proposé |
|---|---|---|
| 1 | [Architecture](architecture-cible.md), couche landing | Le chargeur pose le verrou sur chaque version, en mode gouvernance. Pas de rétention par défaut sur le bucket |
| 2 | [Ingestion](ingestion.md), livraison | La voie 2 envoie `empreintes.sha256`. La phrase « rclone ne renvoie pas un fichier déjà copié » n'est vraie qu'avec les options d'`envoi.sh` |
| 3 | [Ingestion](ingestion.md), point de dépôt | Heure de départ propre à chaque magasin entre 22 h et 23 h 30. Limite de connexions et `GOMEMLIMIT` sur la passerelle. Proposition : VM de 4 Go, 150 connexions |
| 4 | [Architecture](architecture-cible.md), infrastructure | Règle de cycle de vie sur `landing` : supprimer les envois multipart inachevés après 1 jour |
| 5 | [Ingestion](ingestion.md), point de dépôt | Quota d'envoi et nombre de sessions par compte |

## Ce que le POC ne prouve pas

- **Le fournisseur S3 réel.** Rejouez `tests/` chez chaque candidat, verrou par défaut compris.
- **Le repli en HTTPS.** rclone ne connaît pas l'API HTTP de SFTPGo, prévue quand le port 22 est fermé. Il faut une autre solution, par exemple WebDAV, dont l'authentification reste à étudier.
- **Un vrai magasin** : poste Windows, antivirus, liaison cuivre, adresse IP propre.
- **Une passerelle compromise.** Son compte S3 écrit pour tous les magasins. Il ne peut rien supprimer, mais il peut déposer de faux fichiers.
- **Le chargement réel.** `reception.py` tient la place du sensor Dagster et lit les fichiers en mémoire.
