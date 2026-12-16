# Compte rendu – Point Hebdo Projet d'étude

* **Date :** Mercredi 9 décembre 2026 (18h15)

* **Présents :** Antoine Leray, Antoine J., Timéo

* **Absents :** Alex, Arthur, Youn

## 1. Avancement de l'équipe & POCs d'architecture

* **Cadrage technique (Antoine J.) :** Définition d'une liste de **14 POC (Proof of Concept) / tests** visant à valider l'architecture technique, identifier les points de blocage et éprouver la robustesse du système (charges, idempotence, fichiers malveillants, etc.). La liste a été partagée sur Discord et les tâches ont été réparties entre les membres de l'équipe.

* **Déploiement / Démo (Timéo & Youn) :** Échanges informels sur le sujet au travail, mais pas d'avancée concrète cette semaine en raison d'une forte charge.

* **Développement (Alex) :** A indiqué avoir avancé sur sa partie.

### Répartition des 14 POCs à réaliser

| \# | Sujet du POC / Test | Responsables | 
| ----- | ----- | ----- | 
| **1** | Cloisonnement des données (`ROW POLICY`) | Alex, Antoine J. | 
| **2** | Contournement de l'agrégat (minimum 5 adhérents) | Antoine J., Youn | 
| **3** | Envoi des données depuis les logiciels de caisse | Antoine L., Arthur | 
| **4** | Correspondance produits | Youn | 
| **5** | `rclone` vers SFTPGo puis S3 verrouillé (charges, idempotence, fichiers hostiles) | Arthur, Alex | 
| **6** | Normalisation des formats vers la couche *Silver* | Arthur, Youn | 
| **7** | Montée en charge (scénario 24 décembre, 100 millions de lignes) | Youn, Timéo | 
| **8** | Backups & *cold storage* | Youn, Antoine L. | 
| **9** | Pic de consultation à 7h30 (+1 500 utilisateurs simultanés) | Timéo, Alex | 
| **10** | Accessibilité mobile & normes (clavier, NVDA, vieux navigateurs, RGAA) | Alex, Antoine L. | 
| **11** | Migration vers une nouvelle plateforme | Timéo | 
| **12** | Gestion des comptes salariés | Alex | 
| **13** | Empreinte et coût d'hébergement / fonctionnement | Arthur | 
| **14** | Mise à jour et sécurité du système | Antoine J. | 

## 2. Organisation & Documentation

* **Suivi des compétences :** Mise en place d'un formulaire (type *Forms* ou tableau) par Antoine L. pour recueillir les informations et compétences de chacun en vue du dossier projet.

## 3. Prochaines étapes & Calendrier

### Actions à mener

* **Antoine L. :** Rédiger et pousser le présent compte rendu sur le repo GitHub via une *Pull Request* ; créer le formulaire de recueil des compétences pour le prochain point ; relancer l'équipe sur Discord.

* **Toute l'équipe :** Démarrer les POCs assignés et signaler impérativement ses indisponibilités avant les points hebdomadaires.

### Planning des prochaines réunions (période de fêtes)

* **Mercredi 16 décembre :** Maintenu (point hebdo classique).

* **Mercredi 23 décembre :** Annulé (indisponibilité de Timéo).

* **Mercredi 30 décembre :** Maintenu.

* **Mercredi 6 janvier :** Annulé (absence d'Antoine L.).

* **Mercredi 13 janvier :** Reprise normale du rythme hebdomadaire.