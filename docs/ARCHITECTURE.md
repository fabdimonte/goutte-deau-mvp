# Architecture

## Vue d'ensemble

![Architecture](figures/architecture.png)

Le flux va de gauche à droite puis de haut en bas :

1. **Collecte** : `collecte.py` télécharge un fichier annuel de Météo-France (observations toutes
   les 3 heures), garde 12 colonnes utiles (sur une soixantaine) et les 7 stations d'Occitanie, convertit les unités
   (pascals en hectopascals, kelvins en degrés Celsius), écarte les valeurs physiquement
   impossibles, supprime les doublons et note ce qu'elle a corrigé dans un rapport.
2. **Base SQLite** : les données propres sont rangées dans 5 tables. Les tables `quotidien` et
   `climatologie` sont recalculées à chaque collecte.
3. **Variables et entraînement** : `features.py` construit 17 variables à partir de la veille et
   des jours précédents, `modele.py` compare 3 modèles légers et sauvegarde le meilleur.
4. **API** : `service.py` calcule la réponse, `api.py` l'expose. La base est ouverte en lecture
   seule et le modèle est chargé une seule fois au démarrage.
5. **Interface** : `app/streamlit_app.py` n'accède ni à la base ni au modèle, elle appelle
   uniquement l'API.

## Composants

![Composants](figures/composants.png)

Les dépendances vont toujours vers le bas : les points d'entrée (API, CLI, interface) dépendent de
la logique (service, modèle, collecte), qui dépend de `base.py` et `config.py`. Aucun module
du bas n'importe un module du haut, ce qui évite les dépendances circulaires et permet de tester
chaque couche seule.

## Base de données

![Schéma de la base](figures/base_de_donnees.png)

Choix de SQLite : aucun serveur à installer ni à surveiller, un seul fichier facile à
sauvegarder, suffisant pour environ 120 000 observations (20 Mo). Si le projet passe à toute la
France avec des capteurs IoT, il faudra passer à PostgreSQL (tâche T17 du planning).

## Choix techniques

| Choix | Raison |
|---|---|
| Source Météo-France (SYNOP, Licence Ouverte 2.0) | gratuite, sans clé ni compte, mesures officielles, historique depuis 2021 chargé en un fichier par an |
| Journée en UTC, de 00 h à 21 h | correspond aux 8 relevés de 3 heures ; la pluie du jour est la somme des 8 cumuls |
| Jour de pluie = au moins 1 mm | seuil courant en météorologie, évite de compter la rosée et les traces |
| Variables de la veille uniquement | la prévision pour le jour D est émise à la fin du jour D-1 : aucune donnée du futur ne sert à prévoir (pas de fuite de données) |
| Même fonction pour entraîner et pour servir | `construire_variables` est utilisée par l'entraînement et par l'API, les deux calculent exactement la même chose |
| Repli sur la climatologie | si les données de la veille manquent ou si la date est lointaine, l'API répond avec la probabilité moyenne de cette période et l'indique dans `methode` |
| Modèles légers (régression logistique, forêt aléatoire, gradient boosting) | s'entraînent en 3 secondes, modèle de 54 Ko, pas besoin de carte graphique |
| Pas d'apprentissage profond | pas de gain attendu sur 12 000 lignes et 17 variables, coût énergétique supérieur |
| Requêtes SQL paramétrées, base en lecture seule pour l'API | empêche les injections SQL et toute modification par l'API |

## Ce que le MVP ne fait pas

- Pas de prévision au-delà de J+1 par le modèle (au-delà, climatologie).
- Une seule région et 7 stations, pas de capteurs IoT.
- Pas de réentraînement automatique : la commande `entrainer` se lance à la main.
- Pas d'authentification sur l'API : à prévoir avant une mise en ligne publique.
