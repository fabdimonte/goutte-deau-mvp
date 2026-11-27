"""Configuration centrale du MVP : chemins, source de données et paramètres métier.

Les chemins peuvent être remplacés par des variables d'environnement
(GOUTTE_DEAU_DONNEES, GOUTTE_DEAU_BASE, GOUTTE_DEAU_MODELE), ce qui sert aux tests
et au déploiement.
"""

from __future__ import annotations

import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOSSIER_DONNEES = Path(os.getenv("GOUTTE_DEAU_DONNEES", RACINE / "data"))
DOSSIER_BRUT = DOSSIER_DONNEES / "brut"
CHEMIN_BASE = Path(os.getenv("GOUTTE_DEAU_BASE", DOSSIER_DONNEES / "goutte_deau.db"))
CHEMIN_MODELE = Path(os.getenv("GOUTTE_DEAU_MODELE", RACINE / "modeles" / "modele_pluie.joblib"))
CHEMIN_RAPPORT_MODELE = CHEMIN_MODELE.with_name("rapport_modele.json")

# Source : observations SYNOP de Météo-France (Licence Ouverte 2.0), un fichier par année.
URL_SYNOP = "https://meteofrance.s3.sbg.io.cloud.ovh.net/data/OBS/SYNOP/synop_{annee}.csv.gz"
PREMIERE_ANNEE = 2021

# Périmètre du MVP : une seule région, 7 stations présentes sans interruption depuis 2021.
REGION = "Occitanie"
STATIONS_REGION = ("07535", "07558", "07621", "07627", "07630", "07643", "07747")
STATION_PAR_DEFAUT = "07630"  # Toulouse-Blagnac

# Seules 7 colonnes de mesure sur la soixantaine du fichier source sont conservées.
COLONNES_SOURCE = (
    "geo_id_wmo",
    "name",
    "lat",
    "lon",
    "validity_time",
    "pmer",
    "tend",
    "t",
    "td",
    "u",
    "ff",
    "rr3",
)

# Un jour de pluie est un jour avec au moins 1 mm de précipitations.
SEUIL_PLUIE_MM = 1.0
# Une journée compte 8 relevés (toutes les 3 h) : on en exige au moins 7 pour calculer la pluie.
NB_OBS_MIN = 7
# Fenêtre (en jours, de part et d'autre) de lissage de la climatologie.
FENETRE_CLIMATO_JOURS = 15
# Horizon maximal accepté par l'API, en jours après aujourd'hui.
HORIZON_MAX_JOURS = 366

NIVEAUX_RISQUE = ((0.25, "faible"), (0.60, "modéré"), (1.01, "élevé"))


def niveau_risque(probabilite: float) -> str:
    """Traduit une probabilité en niveau lisible : faible, modéré ou élevé."""
    for limite, nom in NIVEAUX_RISQUE:
        if probabilite < limite:
            return nom
    return NIVEAUX_RISQUE[-1][1]
