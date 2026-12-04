# Architecture

## Diagramme d'architecture

![Architecture](figures/architecture.png)

1. **Collecte** : `collecte.py` télécharge un fichier par année chez Météo-France. Il garde 12
   colonnes utiles et les 7 stations. Il corrige les unités et supprime les valeurs impossibles et
   les doublons.
2. **Base SQLite** : les données propres sont rangées dans 5 tables.
3. **Modèle** : `features.py` calcule 17 variables à partir de la veille et des jours d'avant.
   `modele.py` compare 3 modèles et garde le meilleur.
4. **API** : `service.py` calcule la réponse et `api.py` l'expose. La base est ouverte en lecture
   seule.
5. **Interface** : `app/streamlit_app.py` appelle seulement l'API.

## Diagramme de composants

![Composants](figures/composants.png)

Les modules du haut (API, ligne de commande, interface) utilisent ceux du milieu (service, modèle,
collecte). Ceux-ci utilisent la base et la configuration. Un module du bas n'utilise jamais un
module du haut.

## Base de données

![Schéma de la base](figures/base_de_donnees.png)

SQLite ne demande aucun serveur. Il suffit pour environ 120 000 observations (20 Mo).

## Choix importants

- Un jour de pluie est un jour avec au moins 1 mm de pluie.
- Le modèle n'utilise que des mesures de la veille et d'avant. Sinon il tricherait.
- Si les données de la veille manquent, l'API répond avec la probabilité moyenne de la période et
  elle le dit.
- Il n'y a pas d'apprentissage profond : un modèle léger suffit.

## Limites

- Le modèle prévoit seulement demain.
- Une seule région, pas de capteurs.
- Pas d'authentification sur l'API.
