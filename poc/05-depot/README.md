# POC 5 : dépôt rclone vers SFTPGo, puis S3 verrouillé

## 1. Objectif

Chaque nuit, 762 magasins doivent envoyer leurs fichiers de ventes au central, soit environ 6 Go. Quand un magasin n'a pas de connecteur d'éditeur, une tâche planifiée copie son dossier d'export avec rclone. La passerelle SFTPGo reçoit les fichiers et les écrit dans un stockage S3. C'est la « voie 2 » de l'[ingestion](../../docs/30-architecture/ingestion.md).

Ce POC répond à une question : **cette chaîne peut-elle recevoir les fichiers de tous les magasins sans en perdre, sans les dupliquer et sans se laisser piéger ?**

Il est réussi si :

- un fichier reçu ne peut être ni supprimé ni perdu par écrasement ;
- un même envoi rejoué plusieurs fois ne crée pas de doublon, et une correction est bien prise en compte (idempotence) ;
- un fichier hostile est écarté sans bloquer les autres ;
- la passerelle absorbe une nuit complète, et on connaît sa limite.

## 2. Ce qui est fait dans le POC

### La maquette

Tout tourne en local, dans Docker.

| Élément réel | Dans la maquette |
|---|---|
| Magasin | Un client Linux avec rclone 1.76.1 et le script `envoi.sh` |
| Passerelle | SFTPGo 2.8.0 |
| Stockage S3 | Versity S3 Gateway 1.12.0, avec versions et verrou |
| Chargeur du central | Le script `reception.py`, à la place de Dagster |

### Les étapes

1. **Envoi.** `envoi.sh` fige la liste des fichiers, les copie en deux passes, puis envoie leurs empreintes SHA-256. En cas d'échec, il recommence jusqu'à 10 fois.
2. **Dépôt.** La passerelle identifie le magasin par sa clé SSH et l'enferme dans son dossier. Elle filtre l'extension et la taille des fichiers.
3. **Verrou.** Dès la réception, le central verrouille chaque version du fichier pour 390 jours.
4. **Contrôle.** Le central écarte les doublons et met les fichiers dangereux en quarantaine. Il compare ensuite les empreintes du magasin avec ce qu'il a reçu.

### Les vérifications

| Thème | Ce qui est essayé |
|---|---|
| Droits et verrou | Lire, supprimer, renommer, sortir de son dossier, utiliser la clé d'un autre magasin, lever le verrou |
| Idempotence | 30 nuits identiques, fichiers corrigés, deux envois en même temps, liaison coupée en plein transfert |
| Fichiers hostiles | 19 fichiers piégés : programme ou archive déguisés, XML piégé, fichier tronqué, nom dangereux. Aussi : fichier trop gros, quota d'envoi dépassé, trop de sessions |
| Charge | De 10 à 100 envois simultanés, puis une nuit complète de 762 magasins |

Les 71 tests automatiques passent. Les 10 fichiers de ventes et de stock de 2025 fournis par le client sont aussi contrôlés. La charge est mesurée à part, avec des magasins simulés en Python.

### Relancer le POC

Il faut Docker et 2 Go de mémoire disponible. La commande `python3` crée les mots de passe de la maquette.

```bash
cd poc/05-depot
python3 -c 'import secrets
for k in ("S3_ROOT_ACCESS", "S3_ROOT_SECRET", "S3_GW_SECRET", "SFTPGO_ADMIN_PASSWORD"): print(f"{k}={secrets.token_hex(16)}")' > .env
docker compose up -d --build
docker compose exec -T client pytest -q -p no:cacheprovider
```

Pour mesurer la charge :

```bash
GOMEMLIMIT=350MiB docker compose up -d
./mesurer.sh --magasins 40 --mo 8 --simultanes 40 --debit-ko 200
```

`mesurer.sh` refuse de démarrer s'il reste moins de 1,8 Go de mémoire. Ne retirez pas ce contrôle : un essai à 100 envois simultanés a bloqué toute la machine.

Pour tout effacer : `docker compose down -v --rmi local`.

### Les fichiers à reprendre

| Fichier | Usage prévu |
|---|---|
| `envoi.sh` | Paquet d'installation du magasin |
| `reception.py` | Chargeur Dagster |
| `maquette.py` | Droits S3 et comptes SFTPGo, à traduire en OpenTofu et Ansible |
| `tests/` | À rejouer chez chaque fournisseur S3 envisagé |

## 3. Observations

Mesures du 17 décembre 2026, sur un poste de développement (6 cœurs, 7,6 Go de mémoire).

### Résultats

| Question | Résultat |
|---|---|
| Un fichier reçu est-il protégé ? | Oui. Ni le magasin ni la passerelle ne peuvent le supprimer. Un renvoi crée une nouvelle version et garde l'ancienne. Un administrateur le peut avec une dérogation, pour une purge juridique |
| Un magasin peut-il accéder à un autre ? | Non, toutes les tentatives échouent |
| Un renvoi crée-t-il un doublon ? | Non. Après 30 nuits, il y a une seule version par fichier |
| Une correction est-elle transmise ? | Oui, sauf si elle a la même taille et une date ancienne. Les empreintes signalent alors l'écart |
| Une coupure laisse-t-elle un fichier incomplet ? | Non. Rien n'apparaît dans S3, et la reprise envoie le fichier entier |
| Un fichier hostile bloque-t-il la chaîne ? | Non. Les 19 vont en quarantaine et les fichiers sains sont acceptés |
| Les fichiers du client sont-ils rejetés à tort ? | Non, les 10 passent |

| Charge (fichiers de 8 Mo) | Mémoire maximale de SFTPGo | Échecs |
|---|---:|---:|
| 10 envois simultanés | 219 Mo | 0 |
| 20 envois simultanés | 338 Mo | 0 |
| 40 envois simultanés | 635 Mo | 0 |
| 40, avec `GOMEMLIMIT=350MiB` | 398 Mo | 0 |
| 100, avec 1,5 Go de mémoire au plus | Passerelle arrêtée, mémoire épuisée | 97 |
| **762 magasins, 20 à la fois** | **377 Mo** | **0** |

La nuit complète, soit 5,95 Go, passe en 154 secondes sur un réseau local.

### Ce que nous avons appris

- **SFTPGo ne peut pas écrire dans un bucket verrouillé par défaut.** Amazon exige une somme de contrôle que SFTPGo 2.8.0 n'envoie pas, et aucun réglage ne le corrige. Le central pose donc le verrou lui-même, juste après la réception. Certains serveurs S3 n'appliquent pas cette règle : le résultat dépend du fournisseur.
- **Les options par défaut de rclone ne conviennent pas.** rclone veut renommer le fichier après l'envoi, ce que le compte n'a pas le droit de faire. D'autres réglages renvoient tout chaque nuit ou manquent une correction. D'où les deux passes et les empreintes.
- **`--min-age` filtre aussi le dépôt.** Un fichier reçu à l'instant devient invisible, donc rclone le renvoie. `envoi.sh` fige la liste avant d'envoyer.
- **rclone ne réessaie pas une connexion refusée.** `envoi.sh` s'en charge : quand la passerelle sature ou redémarre, tous les fichiers finissent par arriver.
- **La limite est la mémoire, pas le débit.** Chaque envoi simultané coûte environ 14 Mo. Les 762 magasins ensemble en demanderaient environ 11 Go (calcul, pas une mesure).
- **Une passerelle arrêtée en plein envoi laisse des restes dans S3.** Aucun fichier n'est tronqué, mais 97 envois inachevés sont restés. Ils sont facturés et n'apparaissent pas dans la liste des fichiers.
- **Sans quota, une clé volée peut remplir le stockage.** Comme les fichiers sont verrouillés, les supprimer demande une dérogation.

### Ce que le POC ne prouve pas

- **Le vrai fournisseur S3.** Il n'est pas encore choisi.
- **Un vrai magasin.** Poste Windows, antivirus et ligne lente n'ont pas été testés.
- **Le secours en HTTPS, si le port SFTP est fermé.** rclone ne sait pas utiliser l'API HTTP de SFTPGo. Le [POC 3](../03-envoi-caisses/README.md) étudie ce secours.
- **Une passerelle piratée.** Elle ne peut rien supprimer, mais elle peut déposer de faux fichiers au nom d'un magasin.
- **Le vrai chargement.** `reception.py` remplace Dagster et lit chaque fichier en mémoire.
- **Le 24 décembre.** Le volume est 2,6 fois plus élevé. Au même débit, il faudrait environ 7 minutes (calcul, pas une mesure).

## 4. Conclusion

**L'objectif est atteint sur la maquette, à condition de modifier l'architecture prévue.** Avec `envoi.sh`, les fichiers arrivent complets et sans doublon, même après une coupure. Les fichiers hostiles sont écartés sans bloquer les autres. La passerelle absorbe une nuit complète en moins de 3 minutes, si 20 magasins au plus envoient en même temps.

rclone et SFTPGo peuvent être retenus pour la voie 2.

**Changements à apporter à l'architecture :**

1. Faire poser le verrou par le central à la réception, et non par défaut sur le bucket.
2. Utiliser `envoi.sh` et ses empreintes, pas une simple commande rclone.
3. Donner à chaque magasin une heure de départ entre 22 h et 23 h 30. Limiter la passerelle à 150 connexions, sur une machine de 4 Go (proposition, à tester).
4. Supprimer automatiquement les envois S3 inachevés après 1 jour.
5. Fixer un quota d'envoi et un nombre de sessions par magasin.

**Suites à donner :**

1. Valider ces cinq changements en équipe, puis les reporter dans la documentation.
2. Rejouer les tests chez chaque fournisseur S3 envisagé, avant de choisir.
3. Aligner les options de rclone avec le POC 3, qui a testé une seule passe, sans empreintes et avec `--min-age`.
4. Essayer `envoi.sh` sur un poste Windows. C'est un script Linux, il faudra l'adapter.

Le détail des mesures est dans la [page de résultats](../../docs/30-architecture/poc-05-depot.md).
