"""Service : calcule le risque de pluie d'une station pour une date.

Cette couche ne dépend ni de FastAPI ni de Streamlit : elle reçoit une connexion et un modèle,
et renvoie un dictionnaire. L'API et les tests s'en servent.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from . import base, config, features


class StationInconnue(LookupError):
    """La station demandée n'existe pas dans la base."""


FIABILITE = {
    "modele_j1": "bonne pour le lendemain : prévision issue des observations les plus récentes",
    "modele_retrospectif": "rétro-prévision : le modèle est appliqué à une date passée pour comparer avec la réalité",
    "climatologie": "faible : simple probabilité moyenne observée à cette période, sans prévision du temps",
}


def _derniere_date(conn, station_id: str) -> date | None:
    ligne = conn.execute("SELECT MAX(jour) FROM quotidien WHERE station_id = ?", (station_id,)).fetchone()
    return date.fromisoformat(ligne[0]) if ligne and ligne[0] else None


def _probabilite_modele(conn, artefact: dict, station: dict, jour: date) -> float | None:
    """Probabilité du modèle, ou None si les données de la veille manquent."""
    debut = (jour - timedelta(days=10)).isoformat()
    fin = (jour - timedelta(days=1)).isoformat()
    quotidien = base.lire_quotidien(conn, station["id"], debut, fin)
    if quotidien.empty or quotidien["jour"].iloc[-1] != fin or quotidien["nb_obs"].iloc[-1] < 6:
        return None
    stations = pd.DataFrame([station])
    variables = features.construire_variables(quotidien, stations)
    ligne = variables[variables["jour"] == pd.Timestamp(jour)]
    if ligne.empty:
        return None
    return float(artefact["modele"].predict_proba(ligne[artefact["variables"]])[0, 1])


def _probabilite_climatologie(conn, station_id: str, jour: date) -> float | None:
    numero = pd.Timestamp(jour).dayofyear
    ligne = conn.execute(
        "SELECT proba_pluie FROM climatologie WHERE station_id = ? AND jour_annee = ?",
        (station_id, numero),
    ).fetchone()
    return float(ligne[0]) if ligne else None


def _observation(conn, station_id: str, jour: date) -> dict | None:
    ligne = conn.execute(
        "SELECT pluie, pluie_mm FROM quotidien WHERE station_id = ? AND jour = ?",
        (station_id, jour.isoformat()),
    ).fetchone()
    if ligne is None or ligne["pluie"] is None:
        return None
    return {"pluie": bool(ligne["pluie"]), "cumul_mm": float(ligne["pluie_mm"])}


def estimer_risque(conn, artefact: dict, station_id: str, jour: date) -> dict:
    """Risque de pluie (probabilité d'au moins 1 mm) d'une station pour un jour donné."""
    ligne = conn.execute(
        "SELECT id, nom, latitude, longitude FROM stations WHERE id = ?",
        (station_id,),
    ).fetchone()
    if ligne is None:
        raise StationInconnue(station_id)
    station = dict(ligne)
    derniere = _derniere_date(conn, station_id)

    methode, probabilite = "climatologie", None
    note = ""
    if derniere is not None and jour <= derniere + timedelta(days=1):
        probabilite = _probabilite_modele(conn, artefact, station, jour)
        if probabilite is not None:
            methode = "modele_j1" if jour == derniere + timedelta(days=1) else "modele_retrospectif"
        else:
            note = "Observations de la veille incomplètes : réponse par la climatologie. "
    if probabilite is None:
        probabilite = _probabilite_climatologie(conn, station_id, jour)
        if probabilite is None:
            raise LookupError("Aucune donnée de référence pour cette station et cette date.")

    if methode == "climatologie" and not note:
        note = (
            "Date au-delà de la prévision à un jour : la réponse est la probabilité moyenne observée à cette période. "
        )
    avertissement = (
        note + "Estimation indicative, à confirmer avec les prévisions officielles avant toute décision."
    ).strip()

    return {
        "station": station["id"],
        "station_nom": station["nom"],
        "date": jour,
        "probabilite": round(probabilite, 3),
        "pourcentage": int(round(probabilite * 100)),
        "niveau": config.niveau_risque(probabilite),
        "methode": methode,
        "fiabilite": FIABILITE[methode],
        "horizon_jours": (jour - derniere).days if derniere else None,
        "derniere_observation": derniere,
        "observation": _observation(conn, station_id, jour),
        "modele_version": artefact.get("version", "inconnue"),
        "avertissement": avertissement,
    }


def historique(conn, station_id: str, jours: int) -> list[dict]:
    """Cumul de pluie des derniers jours disponibles (pour l'interface)."""
    lignes = conn.execute(
        "SELECT jour, pluie_mm FROM quotidien WHERE station_id = ? AND pluie_mm IS NOT NULL ORDER BY jour DESC LIMIT ?",
        (station_id, jours),
    ).fetchall()
    return [{"jour": date.fromisoformat(r["jour"]), "cumul_mm": float(r["pluie_mm"])} for r in reversed(lignes)]
