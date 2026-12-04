# Goutte d'eau (MVP)

Ce projet estime le risque de pluie pour demain, dans 7 stations météo d'Occitanie. Il utilise les
données publiques de Météo-France.

Le dépôt contient la collecte des données, une base SQLite, un modèle de machine learning léger,
une API FastAPI et une interface Streamlit.

![Interface Streamlit](docs/figures/interface_streamlit.png)

## Installation

Il faut Python 3.11 ou plus récent.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e .
```

## Utilisation

1. Télécharger les données et entraîner le modèle (environ 75 Mo, quelques minutes) :

   ```powershell
   python -m goutte_deau initialiser
   ```

2. Lancer l'API (documentation sur http://127.0.0.1:8000/docs) :

   ```powershell
   python -m goutte_deau api
   ```

3. Dans un autre terminal, lancer l'interface :

   ```powershell
   streamlit run app/streamlit_app.py
   ```

## API

| Requête | Rôle |
|---|---|
| `GET /sante` | état du service |
| `GET /stations` | les 7 stations |
| `GET /risque-pluie?date=AAAA-MM-JJ&station=07630` | risque de pluie d'une station pour un jour |
| `GET /risque-pluie/region?date=AAAA-MM-JJ` | risque pour toutes les stations |
| `GET /historique?station=07630&jours=14` | pluie des derniers jours |

## Tests et qualité

```powershell
pytest --cov
ruff check .
python -m goutte_deau qualite
```

La dernière commande calcule les indicateurs qualité et les compare à des objectifs.

## Résultats du modèle (année de test 2025)

| | AUC | Erreur de Brier | Gain sur la climatologie |
|---|---|---|---|
| Climatologie (repère) | 0,592 | 0,187 | 0 % |
| Persistance (repère) | 0,655 | 0,172 | 8 % |
| Gradient boosting (retenu) | 0,808 | 0,142 | 24 % |

Le modèle fait mieux que les repères. Il ne trouve pourtant que 47 % des jours de pluie. Il ne
remplace pas une prévision officielle.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Planification et budget](docs/PLANIFICATION.md)

## Données et licence

Observations SYNOP de Météo-France (data.gouv.fr, Licence Ouverte 2.0).

## Réalisation

Projet fait pour la formation ISCOD (Bloc 2), avec l'aide d'un assistant IA (Claude). Le formateur
a accepté cet usage.
