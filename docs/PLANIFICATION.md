# Planification et budget

Le projet complet dure 26 semaines. Le MVP occupe les 10 premières. La liste des 23 tâches est
dans `planning_taches.csv` et le budget par rôle dans `budget_previsionnel.csv`.

Les coûts journaliers sont des hypothèses, à faire valider.

## Méthode

Scrum adapté, avec des sprints de 2 semaines (5 pour le MVP, 13 pour le projet). Le client voit une
démonstration à la fin de chaque sprint. La date du MVP (semaine 10) est fixée dès le départ.

## Planning

![Diagramme de Gantt](figures/gantt.png)

| Phase | Semaines | Jours-personnes | Personnel (€) |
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

## Budget prévisionnel

| | MVP (semaines 1 à 10) | Projet complet |
|---|---|---|
| Jours-personnes | 103 | 258 |
| Personnel | 54 510 € | 135 360 € |
| Frais hors personnel | 30 € | 7 000 € |
| Imprévus (10 % MVP, 15 % projet) | 5 454 € | 21 354 € |
| **Total** | **59 994 €** | **163 714 €** |

## Risques

- Source de données indisponible : on garde les fichiers téléchargés.
- Modèle insuffisant : on affiche des repères de comparaison et un avertissement.
- Capteurs de qualité inconnue : on commence par un pilote de 10 capteurs.
- Accessibilité traitée trop tard : les règles sont écrites dès le MVP.
