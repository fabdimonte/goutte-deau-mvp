"""Variables : agrégation quotidienne des observations et construction des variables du modèle.

Principe anti-fuite : la prévision pour le jour D est émise à la fin du jour D-1 (dernier relevé
à 21 h UTC). Les variables de D n'utilisent donc que des mesures des jours D-1 et antérieurs.
La « journée » est celle des relevés de 00 h à 21 h UTC : les précipitations d'un jour sont la
somme des 8 cumuls de 3 heures de ces relevés, c'est-à-dire la pluie tombée de 21 h la veille
à 21 h le jour même.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from . import base, climatologie, config

# Les 17 variables du modèle. Chacune a un sens météorologique direct.
VARIABLES = [
    "pmer_derniere_hpa_j1",  # pression de la veille au soir : basse pression = perturbation
    "pmer_var_hpa_j1",  # variation de pression sur la veille : une chute annonce un front
    "tend_derniere_hpa_j1",  # tendance de pression des 3 dernières heures
    "u_moy_pct_j1",  # humidité moyenne de la veille
    "u_derniere_pct_j1",  # humidité au dernier relevé
    "ecart_td_derniere_c_j1",  # écart température - point de rosée : proche de 0 = air saturé
    "t_moy_c_j1",  # température moyenne
    "amplitude_t_c_j1",  # écart entre maximum et minimum de température
    "ff_moy_ms_j1",  # vent moyen
    "pluie_mm_j1",  # pluie de la veille
    "pluie_j2",  # pluie l'avant-veille (0 ou 1)
    "nb_pluie_7j",  # nombre de jours de pluie sur les 7 derniers jours
    "cumul_mm_7j",  # cumul de pluie sur les 7 derniers jours
    "saison_sin",  # position dans l'année (sinus)
    "saison_cos",  # position dans l'année (cosinus)
    "latitude",  # localisation de la station
    "longitude",
]


def agreger_quotidien(obs: pd.DataFrame) -> pd.DataFrame:
    """Passe des relevés de 3 heures à une ligne par station et par jour."""
    if obs.empty:
        return pd.DataFrame(columns=list(base.COLONNES_QUOTIDIEN))
    obs = obs.copy()
    obs["instant"] = pd.to_datetime(obs["instant"])
    obs["jour"] = obs["instant"].dt.normalize()
    obs["ecart_td_c"] = obs["t_c"] - obs["td_c"]
    obs = obs.sort_values(["station_id", "instant"])

    q = (
        obs.groupby(["station_id", "jour"])
        .agg(
            nb_obs=("instant", "size"),
            nb_rr3=("rr3_mm", "count"),
            t_moy_c=("t_c", "mean"),
            t_max_c=("t_c", "max"),
            t_min_c=("t_c", "min"),
            ecart_td_moy_c=("ecart_td_c", "mean"),
            ecart_td_derniere_c=("ecart_td_c", "last"),
            pmer_moy_hpa=("pmer_hpa", "mean"),
            pmer_premiere=("pmer_hpa", "first"),
            pmer_derniere_hpa=("pmer_hpa", "last"),
            tend_derniere_hpa=("tend_hpa", "last"),
            u_moy_pct=("u_pct", "mean"),
            u_derniere_pct=("u_pct", "last"),
            ff_moy_ms=("ff_ms", "mean"),
            pluie_mm=("rr3_mm", "sum"),
        )
        .reset_index()
    )

    q["pmer_var_hpa"] = q["pmer_derniere_hpa"] - q["pmer_premiere"]
    complet = q["nb_rr3"] >= config.NB_OBS_MIN
    q["pluie_mm"] = q["pluie_mm"].where(complet).round(1)
    q["pluie"] = np.where(complet, (q["pluie_mm"] >= config.SEUIL_PLUIE_MM).astype(float), np.nan)
    q["pluie"] = q["pluie"].astype("Int64")
    q["jour"] = q["jour"].dt.strftime("%Y-%m-%d")
    return q[list(base.COLONNES_QUOTIDIEN)]


def construire_variables(quotidien: pd.DataFrame, stations: pd.DataFrame) -> pd.DataFrame:
    """Construit une ligne de variables par station et par jour cible.

    Le dernier jour de chaque station est prolongé d'une journée pour permettre la prévision
    du lendemain (la cible est alors inconnue). Fonction commune à l'entraînement et à l'API,
    pour que les deux utilisent exactement les mêmes calculs.
    """
    q = quotidien.copy()
    q["jour"] = pd.to_datetime(q["jour"])
    blocs = []
    for station_id, d in q.groupby("station_id"):
        d = d.set_index("jour").sort_index()
        index = pd.date_range(d.index.min(), d.index.max() + pd.Timedelta(days=1), freq="D")
        d = d.reindex(index)
        pluie = d["pluie"].astype("float64")
        f = pd.DataFrame(index=index)
        f["station_id"] = station_id
        f["pmer_derniere_hpa_j1"] = d["pmer_derniere_hpa"].shift(1)
        f["pmer_var_hpa_j1"] = d["pmer_var_hpa"].shift(1)
        f["tend_derniere_hpa_j1"] = d["tend_derniere_hpa"].shift(1)
        f["u_moy_pct_j1"] = d["u_moy_pct"].shift(1)
        f["u_derniere_pct_j1"] = d["u_derniere_pct"].shift(1)
        f["ecart_td_derniere_c_j1"] = d["ecart_td_derniere_c"].shift(1)
        f["t_moy_c_j1"] = d["t_moy_c"].shift(1)
        f["amplitude_t_c_j1"] = (d["t_max_c"] - d["t_min_c"]).shift(1)
        f["ff_moy_ms_j1"] = d["ff_moy_ms"].shift(1)
        f["pluie_mm_j1"] = d["pluie_mm"].shift(1)
        f["pluie_j2"] = pluie.shift(2)
        f["nb_pluie_7j"] = pluie.shift(1).rolling(7, min_periods=5).sum()
        f["cumul_mm_7j"] = d["pluie_mm"].shift(1).rolling(7, min_periods=5).sum()
        angle = 2 * math.pi * index.dayofyear / 365.25
        f["saison_sin"] = np.sin(angle)
        f["saison_cos"] = np.cos(angle)
        f["pluie"] = pluie
        f["pluie_mm"] = d["pluie_mm"]
        f["nb_obs_j1"] = d["nb_obs"].shift(1)
        blocs.append(f.rename_axis("jour").reset_index())

    if not blocs:
        return pd.DataFrame(columns=["station_id", "jour", *VARIABLES, "pluie", "pluie_mm"])
    sortie = pd.concat(blocs, ignore_index=True)
    coords = stations.rename(columns={"id": "station_id"})[["station_id", "latitude", "longitude"]]
    return sortie.merge(coords, on="station_id", how="left")


def recalculer_tables_derivees(conn) -> dict:
    """Recalcule les tables quotidien et climatologie à partir des observations enregistrées."""
    obs = base.lire_observations(conn)
    quotidien = agreger_quotidien(obs)
    nb_jours = base.ecrire_quotidien(conn, quotidien)
    clim = climatologie.calculer_climatologie(quotidien)
    nb_clim = base.ecrire_climatologie(conn, clim)
    return {"jours": nb_jours, "climatologie": nb_clim}
