# Qualité et évaluation du modèle

Les indicateurs sont mesurés par `python -m goutte_deau qualite` et enregistrés dans
`docs/rapport_qualite.json` (mesures du 27/11/2026). Chaque indicateur a un objectif chiffré fixé
avant la mesure.

## Indicateurs qualité

| Famille | Indicateur | Objectif | Mesure | Atteint |
|---|---|---|---|---|
| Données | Relevés dont les précipitations sont renseignées | au moins 95 % | 99,25 % | oui |
| Données | Jours-stations avec une pluie calculable | au moins 90 % | 96,28 % | oui |
| Données | Âge de la dernière observation | au plus 3 jours | 1 jour | oui |
| Modèle | AUC sur l'année de test | au moins 0,75 | 0,808 | oui |
| Modèle | Gain d'erreur de Brier sur la climatologie | au moins 10 % | 23,7 % | oui |
| Modèle | Écart de calibration (ECE) | au plus 0,05 | 0,015 | oui |
| Modèle | Gain sur les données de 2026 (suivi) | au moins 10 % | 25,6 % | oui |
| Service | Temps de réponse de l'API, 95e centile | au plus 200 ms | 19 ms | oui |
| Sobriété | Durée de sélection et d'entraînement | au plus 60 s | 2,7 s | oui |
| Sobriété | Taille du modèle | au plus 1 024 Ko | 53,5 Ko | oui |

Les latences sont mesurées sans réseau (client de test, 100 requêtes, 0 erreur serveur) : en
conditions réelles, elles s'ajoutent au temps de transport.

Indicateurs de code : 78 tests automatiques, couverture de 97 % du paquet, `ruff` sans
avertissement. L'intégration continue refuse une couverture sous 90 %.

## Protocole d'évaluation du modèle

L'ordre chronologique est toujours respecté : mélanger les jours au hasard laisserait le modèle
« voir » des jours proches de ceux qu'il doit prévoir et gonflerait les résultats.

| Étape | Apprentissage | Mesure | Rôle |
|---|---|---|---|
| Sélection | 2021 à 2023 | 2024 | choisir parmi les 3 modèles (meilleure erreur de Brier) |
| Évaluation | 2021 à 2024 | 2025 | chiffre annoncé, année jamais utilisée pour choisir |
| Production | 2021 à 2025 | 2026 (jusqu'au 26/11) | modèle livré, suivi sur des données encore plus récentes |

### Résultats sur l'année de test 2025 (2 246 jours-stations, 25 % de jours de pluie)

![Comparaison des modèles](figures/comparaison_modeles.png)

| | AUC | Brier | Gain sur climatologie | Précision | Rappel |
|---|---|---|---|---|---|
| Climatologie | 0,592 | 0,187 | 0 % | 50 % | 1 % |
| Persistance (« il pleut demain s'il a plu aujourd'hui ») | 0,655 | 0,172 | 8 % | non définie | 0 % |
| Régression logistique | 0,787 | 0,149 | 20 % | 63 % | 37 % |
| Forêt aléatoire | 0,806 | 0,143 | 23 % | 65 % | 42 % |
| **Gradient boosting (retenu)** | **0,808** | **0,142** | **24 %** | **65 %** | **47 %** |

Lecture :
- L'erreur de Brier mesure l'écart entre la probabilité annoncée et ce qui s'est passé (plus bas
  est mieux). Le gain est calculé par rapport à la climatologie, qui est notre « modèle bête ».
- Les trois modèles sont proches. Le gradient boosting est retenu pour la meilleure erreur de
  Brier, mais l'écart avec la forêt aléatoire est faible.
- Précision et rappel sont calculés avec un seuil de 50 % : le modèle annonce de la pluie quand la
  probabilité dépasse 50 %. Il rate donc plus de la moitié des jours de pluie (rappel de 47 %).
  Pour un agriculteur, c'est la probabilité annoncée qui compte, pas ce seuil, d'où l'affichage
  en trois niveaux (faible, modéré, élevé).

### Calibration

![Calibration](figures/calibration.png)

Quand le modèle annonce 60 %, il pleut effectivement environ 6 jours sur 10. La courbe suit la
diagonale de près (écart moyen de 1,5 point). Les tranches élevées contiennent peu de jours (25
jours entre 80 et 90 %), les points de droite sont donc moins sûrs.

### Variables utiles

![Importance des variables](figures/importance_variables.png)

La variable la plus utile est la pression au niveau de la mer le soir de la veille, ce qui est
cohérent avec la météorologie (basse pression, perturbation). Vient ensuite la pluie de la veille.
La longitude arrive troisième : elle distingue les stations de l'ouest (Pyrénées, océan) de celles
de l'est (méditerranéennes), ce qui peut aussi traduire un effet propre aux 7 stations.

## Limites à connaître

- Le modèle n'utilise que des mesures de surface en 7 points. Il ne voit pas les fronts qui
  arrivent. Il ne remplace pas une prévision numérique officielle.
- La pluie mesurée en un point (station) n'est pas la pluie sur la parcelle de l'agriculteur.
- Le seuil de 1 mm est un choix : un seuil à 0,2 ou à 5 mm donnerait d'autres résultats.
- Une seule région a été évaluée : rien ne garantit les mêmes résultats ailleurs.
- 5 ans d'historique : les années rares (sécheresses, tempêtes) y sont peu représentées.
