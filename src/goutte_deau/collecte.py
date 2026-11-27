"""Collecte : téléchargement des observations SYNOP, nettoyage et enregistrement en base.

La source est le jeu « Archive Synop OMM » de Météo-France (data.gouv.fr, Licence Ouverte 2.0).
Les fichiers annuels sont téléchargés une seule fois, puis conservés dans data/brut. Seul le
fichier de l'année en cours est retéléchargé, au plus une fois par jour.
"""

from __future__ import annotations

import logging
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import requests

from . import base, config, features

log = logging.getLogger(__name__)

# Plages physiquement possibles : une valeur en dehors est considérée comme une erreur de mesure.
PLAGES_VALIDES = {
    "pmer_hpa": (940.0, 1070.0),
    "tend_hpa": (-30.0, 30.0),
    "t_c": (-40.0, 50.0),
    "td_c": (-45.0, 40.0),
    "u_pct": (0.0, 100.0),
    "ff_ms": (0.0, 80.0),
    "rr3_mm": (0.0, 200.0),
}


def url_annee(annee: int) -> str:
    return config.URL_SYNOP.format(annee=annee)


def telecharger(annee: int, dossier: Path | None = None, forcer: bool = False, tentatives: int = 3) -> Path:
    """Télécharge le fichier annuel (avec reprise en cas d'échec) et renvoie son chemin."""
    dossier = Path(dossier or config.DOSSIER_BRUT)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"synop_{annee}.csv.gz"
    if chemin.exists() and not forcer:
        age_heures = (time.time() - chemin.stat().st_mtime) / 3600
        if annee < date.today().year or age_heures < 24:
            return chemin

    derniere_erreur: Exception | None = None
    for essai in range(1, tentatives + 1):
        try:
            reponse = requests.get(url_annee(annee), stream=True, timeout=60)
            reponse.raise_for_status()
            temporaire = chemin.with_suffix(".tmp")
            with open(temporaire, "wb") as f:
                for morceau in reponse.iter_content(chunk_size=1 << 20):
                    f.write(morceau)
            temporaire.replace(chemin)
            return chemin
        except requests.RequestException as erreur:
            derniere_erreur = erreur
            log.warning("Téléchargement %s : échec %s/%s (%s)", annee, essai, tentatives, erreur)
            time.sleep(2 * essai)
    raise ConnectionError(f"Impossible de télécharger {url_annee(annee)}") from derniere_erreur


def lire_annee(chemin: Path, stations: tuple[str, ...] | list[str]) -> pd.DataFrame:
    """Lit un fichier annuel en ne gardant que les colonnes utiles et les stations de la région."""
    brut = pd.read_csv(
        chemin,
        sep=";",
        usecols=list(config.COLONNES_SOURCE),
        dtype=str,
        na_values=["mq", ""],
        compression="gzip",
    )
    return brut[brut["geo_id_wmo"].isin(list(stations))].copy()


def nettoyer(brut: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Convertit les unités, retire les valeurs impossibles et les doublons.

    Renvoie (stations, observations, rapport). Le rapport compte ce qui a été corrigé.
    """
    rapport = {"lignes_brutes": int(len(brut))}
    df = brut.copy()
    for colonne in ("lat", "lon", "pmer", "tend", "t", "td", "u", "ff", "rr3"):
        df[colonne] = pd.to_numeric(df[colonne], errors="coerce")

    instant = pd.to_datetime(df["validity_time"], errors="coerce", utc=True).dt.tz_convert(None)
    obs = pd.DataFrame(
        {
            "station_id": df["geo_id_wmo"],
            "instant": instant,
            "pmer_hpa": df["pmer"] / 100.0,  # Pa -> hPa
            "tend_hpa": df["tend"] / 100.0,  # Pa -> hPa
            "t_c": df["t"] - 273.15,  # K -> °C
            "td_c": df["td"] - 273.15,  # K -> °C
            "u_pct": df["u"],
            "ff_ms": df["ff"],
            # -0,1 mm signifie « trace de précipitation » : on la compte pour zéro.
            "rr3_mm": df["rr3"].where(~(df["rr3"] < 0), 0.0),
        }
    )

    avant = int(len(obs))
    obs = obs.dropna(subset=["instant"])
    rapport["dates_invalides"] = avant - int(len(obs))

    hors_plage = 0
    for colonne, (bas, haut) in PLAGES_VALIDES.items():
        invalide = obs[colonne].notna() & ~obs[colonne].between(bas, haut)
        hors_plage += int(invalide.sum())
        obs.loc[invalide, colonne] = float("nan")
    rapport["valeurs_hors_plage"] = hors_plage

    avant = int(len(obs))
    obs = obs.drop_duplicates(subset=["station_id", "instant"], keep="last")
    rapport["doublons"] = avant - int(len(obs))

    mesures = list(PLAGES_VALIDES)
    avant = int(len(obs))
    obs = obs.dropna(subset=mesures, how="all")
    rapport["lignes_vides"] = avant - int(len(obs))
    obs = obs.sort_values(["station_id", "instant"]).reset_index(drop=True)
    rapport["lignes_gardees"] = int(len(obs))

    stations = (
        df.dropna(subset=["lat", "lon"])
        .groupby("geo_id_wmo", as_index=False)
        .agg(nom=("name", "first"), latitude=("lat", "first"), longitude=("lon", "first"))
        .rename(columns={"geo_id_wmo": "id"})
    )
    stations["nom"] = stations["nom"].str.title()
    return stations, obs, rapport


def collecter(
    conn, annees: list[int] | None = None, stations: tuple[str, ...] | None = None, forcer: bool = False
) -> dict:
    """Télécharge, nettoie et enregistre les observations, puis recalcule les tables dérivées."""
    annees = annees or list(range(config.PREMIERE_ANNEE, date.today().year + 1))
    stations = stations or config.STATIONS_REGION
    base.creer_schema(conn)
    bilan = {"annees": {}, "lignes_gardees": 0}

    for annee in annees:
        try:
            chemin = telecharger(annee, forcer=forcer)
        except ConnectionError as erreur:
            log.error("Année %s ignorée : %s", annee, erreur)
            bilan["annees"][annee] = {"erreur": str(erreur)}
            continue
        brut = lire_annee(chemin, stations)
        st, obs, rapport = nettoyer(brut)
        base.ecrire_stations(conn, st)
        base.ecrire_observations(conn, obs)
        base.enregistrer_collecte(conn, annee, datetime.now().isoformat(timespec="seconds"), len(obs))
        bilan["annees"][annee] = rapport
        bilan["lignes_gardees"] += rapport["lignes_gardees"]
        log.info("Année %s : %s lignes gardées sur %s", annee, rapport["lignes_gardees"], rapport["lignes_brutes"])

    features.recalculer_tables_derivees(conn)
    bilan["base"] = base.resume_base(conn)
    return bilan
