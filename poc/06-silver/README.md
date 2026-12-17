# POC 6 : normalisation des formats vers Silver

## 1. Objectif

Chaque magasin choisit son logiciel de caisse. Les fichiers de ventes n'ont donc ni le même format, ni les mêmes codes, ni la même façon d'écrire une date ou une remise. Le client ne peut imposer aucun standard.

Ce POC répond à une question : **peut-on réunir ces fichiers dans un seul format fiable, sans rien demander aux magasins et sans perdre de ventes ?**

Il est réussi si :

- les cinq magasins de l'échantillon arrivent dans la même table ;
- chaque ligne reçue est retrouvée, soit retenue, soit écartée avec une raison ;
- le chiffre d'affaires obtenu se rapproche d'un chiffre connu du client ;
- un fichier défectueux ne bloque pas les autres magasins.

## 2. Ce qui est fait dans le POC

### Les données utilisées

Les fichiers du client, sans modification : ventes et stocks du quatrième trimestre 2025 pour cinq magasins, et du quatrième trimestre 2024 pour Bel-Air et Les Portes.

| Magasin | Fichier | Date et heure | Remise | Codes produits |
|---|---|---|---|---|
| Bel-Air | CSV | `01/10/2025` `10:39` | en % | codes-barres |
| Les Portes | CSV | `2025-10-01 19:25:37` | en euros | codes-barres et codes internes |
| Centre-Ville | JSON | `2025-10-01T17:27:52` | en % | codes-barres |
| Grand Large | CSV, ancien encodage | `01/10/25` `06:36 PM` | non fournie | codes-barres et codes internes |
| Le Marché | CSV | `01-10-2025` `1949` | non fournie | codes-barres et codes internes |

### Les étapes

1. **Réception (Bronze).** Le fichier est enregistré tel quel. Seules deux données sont protégées dès l'entrée : le numéro de ticket est masqué et l'opérateur de caisse est retiré.
2. **Mise au même format.** Dates, prix, remises, moyens de paiement et libellés sont convertis vers un format commun.
3. **Tri des lignes.** Les tickets en double et les lignes illisibles sont mis de côté, avec la raison. Les lignes douteuses mais lisibles, comme un prix à 0, sont gardées et signalées.
4. **Résultat (Silver).** Une table des ventes, une table des lignes écartées, un bilan par magasin et par jour, et une table des stocks.

### Les vérifications

Les résultats sont comparés à un calcul indépendant et au chiffre fourni par le client. Des fichiers volontairement défectueux sont aussi envoyés : mauvais magasin, colonnes modifiées, lignes coupées, envoi corrigé, fichier malveillant, chargement interrompu. Les 23 tests passent.

### Relancer le POC

```bash
./lancer.sh
```

Docker suffit. `./lancer.sh stop` supprime tout.

## 3. Observations

### Résultats

| Magasin | Année | Lignes lues | Lignes en double | CA TTC retenu |
|---|---|---:|---:|---:|
| Bel-Air | 2025 | 69 703 | 258 | 522 586,82 € |
| Bel-Air | 2024 | 69 164 | 101 | 506 056,03 € |
| Les Portes | 2025 | 39 374 | 161 | 258 732,77 € |
| Les Portes | 2024 | 37 783 | 73 | 248 178,51 € |
| Centre-Ville | 2025 | 18 937 | 73 | 128 667,03 € |
| Grand Large | 2025 | 110 884 | 448 | 809 774,45 € |
| Le Marché | 2025 | 13 141 | 53 | 76 660,73 € |
| **Total** | | **358 986** | **1 167** | |

Aucune ligne n'est illisible. Les doublons représentent 0,3 % des lignes.

### Ce que nous avons appris

- **Le chiffre de référence du client contient des doublons.** Pour Bel-Air en octobre 2025, il annonce 117 864,41 €. Nous retrouvons ce montant au centime près, mais 367,79 € viennent de tickets présents deux fois. Le montant retenu est 117 496,62 €.
- **Un doublon se juge sur le ticket entier, pas sur une ligne.** Un client peut acheter deux fois le même article. Supprimer toutes les lignes identiques retirerait à tort près de 19 000 € à Bel-Air en 2024.
- **Les données 2024 de Bel-Air sont à vérifier.** 3,7 % des lignes répètent une autre ligne du même ticket, contre 0,4 % en 2025. La comparaison avec l'année précédente peut en être faussée.
- **Beaucoup de ventes portent un code propre au magasin.** C'est 72 % du CA à Grand Large, 69 % aux Portes et 56 % au Marché. Ces ventes ne peuvent pas encore être comparées entre magasins, ni servir au calcul de la marge.
- **Deux magasins ne donnent pas la remise.** À Grand Large et au Marché, le prix est déjà remisé. Le montant des remises y est inconnu.
- **740 lignes ont un prix à 0.** Leur signification n'est pas connue.
- **Le stock est incomplet.** Le Marché ne donne aucune date, et certains stocks sont négatifs.

### Ce que le POC ne prouve pas

- **La tenue en charge.** Le POC traite environ 360 000 lignes, contre 34 millions par jour en production.
- **Les erreurs réelles.** L'échantillon ne contient aucune ligne illisible : les rejets sont testés avec nos propres fichiers défectueux.
- **Le vrai export de GAMMASOFT.** Le client a fourni du JSON, alors que l'export de nuit est en XML. Nous l'avons reconstitué.
- **Les moyens de paiement de Grand Large.** Le fichier contient des codes de 1 à 4. Leur sens est déduit des autres magasins.

## 4. Conclusion

**L'objectif est atteint sur l'échantillon.** Les cinq formats tiennent dans une seule table, sans action des magasins et sans perte de ligne. Le CA se rapproche du chiffre du client, et l'écart s'explique. Un fichier défectueux est écarté sans bloquer les autres.

L'approche peut être retenue pour la suite : garder le fichier d'origine, convertir au central, et ne jamais supprimer une ligne sans en garder la trace.

**Suites à donner :**

1. Annoncer au client l'écart dû aux doublons avant la première restitution. En 2023, des chiffres contestés et non expliqués ont pesé dans l'arrêt du projet.
2. Avancer la correspondance des produits (POC 4) : sans elle, une grande partie du CA reste inexploitable entre magasins.
3. Tester le volume réel (POC 7) et traiter les données jour par jour plutôt qu'en une fois.
4. Brancher l'entrée sur les fichiers déposés par les POC 3 et 5.
5. Obtenir un vrai export XML de GAMMASOFT.

**Questions à poser au client :**

1. Pourquoi des tickets apparaissent-ils deux fois, et le chiffre de référence doit-il les exclure ?
2. Quand les deux copies d'un ticket diffèrent (23 cas), laquelle est la bonne ?
3. Pourquoi les tickets 2024 de Bel-Air répètent-ils autant d'articles ?
4. Que signifient les codes de paiement 1, 2, 3 et 4 à Grand Large ?
5. Que signifie un prix à 0 : article offert, annulation ou erreur ?
