# Goutte d'eau (MVP)

Estimation du risque de pluie pour les agriculteurs d'Occitanie, à partir des observations
météo publiques de Météo-France. Ce dépôt contient le MVP : collecte et nettoyage des données,
base SQLite, modèle de machine learning léger, API FastAPI et interface Streamlit.

Le MVP répond à une question : **quelle est la probabilité qu'il pleuve (au moins 1 mm) demain
à la station choisie ?** Au-delà de demain, il donne la probabilité moyenne observée à cette
période de l'année, et il le dit dans la réponse.

![Interface Streamlit](docs/figures/interface_streamlit.png)

## Contenu du dépôt

```
src/goutte_deau/    code Python (collecte, base, variables, modèle, service, API, CLI, qualité)
app/                interface Streamlit
tests/              tests automatiques (pytest)
scripts/            planning et budget, génération des figures
docs/               documentation, figures, rapport qualité
data/               base SQLite (générée) et fichiers bruts téléchargés (non versionnés)
modeles/            modèle entraîné et rapport d'évaluation (générés)
.github/            intégration continue, modèles d'issues et de pull request
```

## Installation

Python 3.11 ou plus récent.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e .
```

Sous Linux ou macOS, remplacer l'activation par `source .venv/bin/activate`.

## Utilisation

1. Préparer les données et le modèle (télécharge environ 75 Mo, dure quelques minutes la première fois) :

   ```powershell
   python -m goutte_deau initialiser
   ```

2. Lancer l'API (documentation interactive sur http://127.0.0.1:8000/docs) :

   ```powershell
   python -m goutte_deau api
   ```

3. Dans un autre terminal, lancer l'interface :

   ```powershell
   streamlit run app/streamlit_app.py
   ```

Autres commandes : `collecter`, `entrainer`, `qualite`, `resume` (voir `python -m goutte_deau --help`).

## API

| Méthode et chemin | Rôle |
|---|---|
| `GET /sante` | État du service, version, date de la dernière observation |
| `GET /stations` | Les 7 stations de la région |
| `GET /risque-pluie?date=AAAA-MM-JJ&station=07630` | Probabilité de pluie d'une station pour un jour |
| `GET /risque-pluie/region?date=AAAA-MM-JJ` | Même calcul pour toutes les stations |
| `GET /historique?station=07630&jours=14` | Pluie des derniers jours observés |

Exemple de réponse de `/risque-pluie` : `probabilite`, `pourcentage`, `niveau` (faible, modéré,
élevé), `methode` (`modele_j1`, `modele_retrospectif` ou `climatologie`), `fiabilite` en clair,
`avertissement`. Codes d'erreur : 404 station inconnue, 422 paramètre invalide, 503 modèle ou
base absents.

## Tests et qualité

```powershell
pytest --cov
ruff check .
python -m goutte_deau qualite
```

78 tests, couverture de 97 % du code du paquet. Les indicateurs qualité (données, modèle, API,
sobriété) sont comparés à des objectifs chiffrés, voir [docs/QUALITE.md](docs/QUALITE.md).

## Résultats du modèle (année de test 2025)

| | AUC | Erreur de Brier | Gain sur la climatologie |
|---|---|---|---|
| Climatologie (repère) | 0,592 | 0,187 | 0 % |
| Persistance (repère) | 0,655 | 0,172 | 8 % |
| Gradient boosting (retenu) | 0,808 | 0,142 | 24 % |

Le modèle prévoit mieux que les repères, mais il reste un modèle à partir des seules
observations de surface : il rate une partie des jours de pluie (rappel de 47 %). Il ne remplace
pas une prévision météo officielle. Détails dans [docs/QUALITE.md](docs/QUALITE.md).

## Documentation

- [Architecture](docs/ARCHITECTURE.md) : schémas, choix techniques, flux de données
- [Planification et budget](docs/PLANIFICATION.md) : planning, Gantt, budget, risques, outils collaboratifs
- [Qualité et évaluation du modèle](docs/QUALITE.md)
- [Éco-responsabilité et hébergement](docs/ECO_RESPONSABILITE.md)
- [Accessibilité de l'interface complète](docs/ACCESSIBILITE.md)
- [Contribuer](CONTRIBUTING.md)

## Données et licence

Observations SYNOP de Météo-France, jeu « Archive Synop OMM » publié sur data.gouv.fr sous
Licence Ouverte 2.0. La source doit être citée, l'interface l'affiche en pied de page.

## Réalisation

Projet réalisé dans le cadre de la formation ISCOD (Bloc 2), avec l'aide d'un assistant IA (Claude), utilisation acceptée par le formateur. Le code, les choix et les résultats ont été relus et validés par l'auteur.
