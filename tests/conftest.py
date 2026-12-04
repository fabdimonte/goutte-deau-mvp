"""Outils communs aux tests : une petite base météo synthétique et un modèle entraîné dessus.

Les données sont fabriquées : la pluie y dépend de la pression de la veille, ce qui donne au
modèle un signal à apprendre. Aucun test ne nécessite de connexion Internet.
"""

import numpy as np
import pandas as pd
import pytest

from goutte_deau import base, features, modele
from goutte_deau.api import create_app

STATIONS = [("11111", "Nordville", 44.0, 1.0), ("22222", "Sudville", 43.0, 2.0)]


def fabriquer_observations(debut="2021-01-01", fin="2024-12-31", graine=0) -> pd.DataFrame:
    """Relevés toutes les 3 heures : une pression qui varie et une pluie qui en dépend."""
    hasard = np.random.default_rng(graine)
    jours = pd.date_range(debut, fin, freq="D")
    lignes = []
    for station_id, *_ in STATIONS:
        anomalie = 0.0
        for jour in jours:
            anomalie = 0.7 * anomalie + hasard.normal(0, 1)
            saison = np.sin(2 * np.pi * jour.dayofyear / 365.25)
            pluie = hasard.random() < 1 / (1 + np.exp(1.2 * anomalie + 1.0 + 0.3 * saison))
            quantite = hasard.uniform(1.5, 12) if pluie else hasard.uniform(0, 0.4)
            for heure in range(0, 24, 3):
                lignes.append(
                    {
                        "station_id": station_id,
                        "instant": jour + pd.Timedelta(hours=heure),
                        "pmer_hpa": 1013 + 6 * anomalie + hasard.normal(0, 0.5),
                        "tend_hpa": hasard.normal(0, 1),
                        "t_c": 12 + 8 * saison + hasard.normal(0, 1),
                        "td_c": 8 + 8 * saison - (0 if pluie else 3) + hasard.normal(0, 1),
                        "u_pct": float(np.clip(70 - 10 * anomalie + hasard.normal(0, 5), 5, 100)),
                        "ff_ms": abs(hasard.normal(3, 1)),
                        "rr3_mm": round(quantite / 8, 1),
                    }
                )
    return pd.DataFrame(lignes)


def remplir_base(conn, observations: pd.DataFrame) -> None:
    base.creer_schema(conn)
    base.ecrire_stations(conn, pd.DataFrame(STATIONS, columns=["id", "nom", "latitude", "longitude"]))
    base.ecrire_observations(conn, observations)
    features.recalculer_tables_derivees(conn)


@pytest.fixture(scope="session")
def observations():
    return fabriquer_observations()


@pytest.fixture(scope="session")
def environnement(tmp_path_factory, observations):
    """Base SQLite et modèle entraînés une seule fois pour toute la session de tests."""
    dossier = tmp_path_factory.mktemp("goutte_deau")
    chemin_base, chemin_modele = dossier / "test.db", dossier / "modeles" / "modele.joblib"
    conn = base.connecter(chemin_base)
    remplir_base(conn, observations)
    rapport = modele.entrainer(conn, chemin_modele=chemin_modele)
    conn.close()
    return {"base": chemin_base, "modele": chemin_modele, "rapport": rapport, "dossier": dossier}


@pytest.fixture()
def conn(environnement):
    connexion = base.connecter(environnement["base"], lecture_seule=True)
    yield connexion
    connexion.close()


@pytest.fixture(scope="session")
def artefact(environnement):
    return modele.charger(environnement["modele"])


@pytest.fixture()
def client(environnement):
    from fastapi.testclient import TestClient

    app = create_app(environnement["base"], environnement["modele"])
    with TestClient(app) as c:
        yield c
