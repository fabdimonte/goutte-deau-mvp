"""Indicateurs qualité du MVP : mesure automatique et comparaison à des objectifs chiffrés.

Quatre familles : données, modèle, service (API) et sobriété numérique. Les indicateurs de
code (tests, couverture, style) sont mesurés par pytest et ruff, voir docs/QUALITE.md.
"""

from __future__ import annotations

import json
import random
import time
from datetime import date, timedelta
from pathlib import Path

from . import base, config

# Puissance supposée d'un ordinateur portable sous charge : hypothèse, à remplacer par une mesure.
PUISSANCE_HYPOTHESE_W = 45.0
# Intensité carbone de l'électricité française, ordre de grandeur (kg CO2e par kWh).
INTENSITE_CARBONE_KG_KWH = 0.05

# nom : (comparaison, seuil, description)
OBJECTIFS = {
    "completude_precipitations_pct": (">=", 95.0, "Relevés dont les précipitations sont renseignées (%)"),
    "jours_exploitables_pct": (">=", 90.0, "Jours-stations avec une pluie calculable (%)"),
    "fraicheur_jours": ("<=", 3, "Jours entre aujourd'hui et la dernière observation"),
    "auc_test": (">=", 0.75, "AUC sur l'année de test (0,5 = hasard)"),
    "gain_brier_test_pct": (">=", 10.0, "Gain de l'erreur de Brier sur la climatologie (%)"),
    "calibration_ece_test": ("<=", 0.05, "Écart moyen entre probabilité annoncée et fréquence observée"),
    "gain_brier_suivi_pct": (">=", 10.0, "Même gain sur les données plus récentes que l'apprentissage (%)"),
    "latence_api_p95_ms": ("<=", 200.0, "Temps de réponse de l'API, 95e centile (ms)"),
    "duree_entrainement_s": ("<=", 60.0, "Durée totale de sélection et d'entraînement (s)"),
    "taille_modele_ko": ("<=", 1024.0, "Poids du modèle sauvegardé (Ko)"),
}


def _comparer(valeur, operateur: str, seuil) -> bool:
    return {">=": valeur >= seuil, "<=": valeur <= seuil, ">": valeur > seuil}[operateur]


def indicateurs_donnees(conn) -> dict:
    ligne = conn.execute("SELECT COUNT(*), SUM(rr3_mm IS NOT NULL) FROM observations").fetchone()
    total, avec_pluie = ligne[0], ligne[1] or 0
    jours = conn.execute("SELECT COUNT(*), SUM(pluie IS NOT NULL) FROM quotidien").fetchone()
    derniere = conn.execute("SELECT MAX(jour) FROM quotidien").fetchone()[0]
    return {
        "observations": total,
        "jours_stations": jours[0],
        "completude_precipitations_pct": round(100 * avec_pluie / total, 2) if total else 0.0,
        "jours_exploitables_pct": round(100 * (jours[1] or 0) / jours[0], 2) if jours[0] else 0.0,
        "fraicheur_jours": (date.today() - date.fromisoformat(derniere)).days if derniere else None,
        "derniere_observation": derniere,
    }


def indicateurs_modele(chemin_rapport: Path) -> dict:
    rapport = json.loads(Path(chemin_rapport).read_text(encoding="utf-8"))
    test = rapport["test"]["modele"]
    suivi = rapport.get("suivi_donnees_recentes") or {}
    return {
        "modele": rapport["modele_retenu"],
        "annee_test": rapport["periodes"]["test"],
        "auc_test": round(test["auc"], 3),
        "gain_brier_test_pct": round(100 * test["bss"], 1),
        "calibration_ece_test": round(test["ece"], 3),
        "gain_brier_suivi_pct": round(100 * suivi["bss"], 1) if suivi else None,
        "duree_entrainement_s": rapport["duree_totale_s"],
        "taille_modele_ko": rapport["taille_modele_ko"],
    }


def mesurer_latence_api(app, nb_requetes: int = 100) -> dict:
    """Interroge l'API (sans réseau) avec des dates et stations variées, et mesure les temps."""
    from fastapi.testclient import TestClient

    hasard = random.Random(0)
    with TestClient(app) as client:
        stations = [s["id"] for s in client.get("/stations").json()]
        demain = date.today() + timedelta(days=1)
        durees, erreurs = [], 0
        for _ in range(nb_requetes):
            jour = demain - timedelta(days=hasard.randint(-40, 40))
            debut = time.perf_counter()
            reponse = client.get("/risque-pluie", params={"date": jour.isoformat(), "station": hasard.choice(stations)})
            durees.append((time.perf_counter() - debut) * 1000)
            erreurs += reponse.status_code >= 500
    durees.sort()
    return {
        "requetes": nb_requetes,
        "latence_api_mediane_ms": round(durees[len(durees) // 2], 1),
        "latence_api_p95_ms": round(durees[int(0.95 * len(durees)) - 1], 1),
        "erreurs_serveur": erreurs,
    }


def indicateurs_sobriete(chemin_rapport: Path, chemin_base: Path, dossier_brut: Path) -> dict:
    rapport = json.loads(Path(chemin_rapport).read_text(encoding="utf-8"))
    energie_wh = rapport["duree_totale_s"] * PUISSANCE_HYPOTHESE_W / 3600
    telechargements = (
        sum(f.stat().st_size for f in Path(dossier_brut).glob("*.csv.gz")) / 1e6 if Path(dossier_brut).exists() else 0.0
    )
    return {
        "energie_entrainement_wh": round(energie_wh, 3),
        "co2e_entrainement_mg": round(energie_wh / 1000 * INTENSITE_CARBONE_KG_KWH * 1e6, 2),
        "taille_base_mo": round(Path(chemin_base).stat().st_size / 1e6, 1),
        "telechargements_mo": round(telechargements, 1),
        "variables_utilisees": rapport["nb_variables"],
    }


def bilan(app=None, sortie: Path | None = None) -> dict:
    """Calcule tous les indicateurs, les compare aux objectifs et enregistre le rapport."""
    from .api import create_app

    conn = base.connecter(lecture_seule=True)
    try:
        mesures = {
            **indicateurs_donnees(conn),
            **indicateurs_modele(config.CHEMIN_RAPPORT_MODELE),
            **mesurer_latence_api(app or create_app()),
            **indicateurs_sobriete(config.CHEMIN_RAPPORT_MODELE, config.CHEMIN_BASE, config.DOSSIER_BRUT),
        }
    finally:
        conn.close()

    verdicts = {}
    for nom, (operateur, seuil, description) in OBJECTIFS.items():
        valeur = mesures.get(nom)
        verdicts[nom] = {
            "description": description,
            "valeur": valeur,
            "objectif": f"{operateur} {seuil}",
            "atteint": None if valeur is None else bool(_comparer(valeur, operateur, seuil)),
        }
    rapport = {"date": date.today().isoformat(), "mesures": mesures, "objectifs": verdicts}
    if sortie:
        Path(sortie).parent.mkdir(parents=True, exist_ok=True)
        Path(sortie).write_text(json.dumps(rapport, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return rapport


def afficher(rapport: dict) -> str:
    lignes = [f"{'Indicateur':58s} {'Valeur':>10s}  {'Objectif':>10s}  Statut"]
    for v in rapport["objectifs"].values():
        statut = "n/a" if v["atteint"] is None else ("OK" if v["atteint"] else "A SURVEILLER")
        lignes.append(f"{v['description']:58s} {str(v['valeur']):>10s}  {v['objectif']:>10s}  {statut}")
    return "\n".join(lignes)
