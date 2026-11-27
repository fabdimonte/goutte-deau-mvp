# Planification et budget

Ce document planifie le projet complet (26 semaines) et en isole le MVP (10 semaines). Les
tableaux sont calculés par `scripts/planning.py` à partir d'une seule liste de tâches : si une
tâche change, le planning, le Gantt et le budget changent ensemble. Les sorties sont dans
`docs/planning_taches.csv` et `docs/budget_previsionnel.csv`.

**Tous les coûts journaliers et frais sont des hypothèses de travail**, à faire valider par la
direction financière avant engagement.

## Méthode : Scrum adapté

- Sprints de 2 semaines : 5 sprints pour le MVP, 13 pour le projet complet.
- Un chef de projet qui joue aussi le rôle de Product Owner (priorise le backlog avec le client).
- Réunion de lancement de sprint (1 h), point quotidien de 10 minutes, revue de sprint avec le
  client (démonstration du MVP qui fonctionne), rétrospective (45 min).
- Définition de « terminé » : code relu en pull request, tests et `ruff` passent, documentation à
  jour, fonctionnalité démontrée.
- Adaptation : le périmètre du MVP et sa date (semaine 10) sont fixés au départ, parce que le
  client attend une démonstration datée. Ce qui bouge, c'est le contenu des sprints.

## Outils collaboratifs

| Besoin | Outil | Usage |
|---|---|---|
| Code et revue | Dépôt Git (GitHub ou GitLab), pull requests | une branche par ticket, une relecture avant fusion |
| Suivi des tâches | Tableau Kanban du dépôt (colonnes À faire, En cours, En revue, Terminé) | un ticket par tâche, modèles d'issues fournis dans `.github/` |
| Intégration continue | GitHub Actions (`.github/workflows/ci.yml`) | `ruff` et `pytest` à chaque push et pull request |
| Documentation | Dossier `docs/` versionné avec le code | la documentation évolue avec le code |
| Communication | Messagerie d'équipe et visioconférence | échanges courants, revue de sprint |

## Planning

![Diagramme de Gantt](figures/gantt.png)

| Phase | Semaines | Jours-personnes | Coût du personnel (€) |
|---|---|---|---|
| Cadrage | 1 à 2 | 12 | 6 690 |
| Architecture | 2 à 3 | 6 | 3 180 |
| Données | 2 à 5 | 22 | 11 480 |
| Modèle | 5 à 8 | 18 | 9 950 |
| API | 7 à 9 | 15 | 7 620 |
| Interface | 8 à 10 | 13 | 6 340 |
| Recette | 9 à 10 | 17 | 9 250 |
| Industrialisation | 11 à 19 | 76 | 40 250 |
| Interface complète | 15 à 22 | 43 | 21 000 |
| Mise en service | 20 à 26 | 36 | 19 600 |

La liste détaillée des 23 tâches avec leurs dates est dans `planning_taches.csv`.

## Équipe et coût journalier (hypothèses)

| Rôle | Coût journalier chargé (€) | Jours MVP | Jours projet |
|---|---|---|---|
| Chef de projet / Product Owner | 600 | 12 | 22 |
| Data scientist | 550 | 25 | 54 |
| Data engineer | 520 | 15 | 47 |
| Développeur back-end | 500 | 26 | 52 |
| Designer UX/UI et développeur front-end | 480 | 9 | 38 |
| DevOps | 540 | 11 | 32 |
| Expert accessibilité et éco-conception (temps partiel) | 500 | 5 | 13 |

![Coût par rôle](figures/budget_par_role.png)

## Budget prévisionnel

| | MVP (semaines 1 à 10) | Projet complet (26 semaines) |
|---|---|---|
| Jours-personnes | 103 | 258 |
| Personnel | 54 510 € | 135 360 € |
| Frais hors personnel | 30 € | 7 000 € |
| Imprévus (10 % MVP, 15 % projet) | 5 454 € | 21 354 € |
| **Total** | **59 994 €** | **163 714 €** |

Frais hors personnel du projet complet : hébergement de la machine du MVP (30 €), abonnement
d'équipe sur la plateforme de dépôt (170 €), 10 capteurs IoT pour le pilote (1 500 €), audit
d'accessibilité externe (3 000 €), formation de l'équipe (2 000 €), hébergement de production sur
12 mois (300 €). Le taux d'imprévus du projet complet est plus élevé car les capteurs IoT et
l'extension nationale comportent plus d'inconnues que le MVP.

## Risques principaux

| Risque | Probabilité | Effet | Réponse prévue |
|---|---|---|---|
| Source de données indisponible ou modifiée | moyenne | bloque la collecte | fichiers bruts conservés localement, API de repli à étudier |
| Modèle insuffisant pour les agriculteurs | moyenne | perte de confiance | repères de comparaison affichés, avertissement dans chaque réponse, objectifs chiffrés suivis |
| Qualité des capteurs IoT inconnue | forte | retard de la phase d'industrialisation | pilote réduit (10 capteurs), validation avant extension |
| Accessibilité traitée trop tard | moyenne | coût de reprise élevé | règles écrites dès le MVP, audit externe avant mise en service |
| Dérive du périmètre du MVP | moyenne | MVP en retard | périmètre figé au départ, nouveautés placées dans le backlog |
| Dérive du modèle dans le temps | moyenne | prévisions moins bonnes | suivi du gain sur les données récentes, réentraînement planifié |
