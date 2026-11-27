"""Climatologie : probabilité de pluie « normale » d'un jour de l'année, station par station.

Elle sert de repère pour juger le modèle (un modèle qui ne fait pas mieux que la climatologie
n'apporte rien) et de réponse de repli pour les dates trop lointaines pour être prévues.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def jour_de_annee(dates) -> np.ndarray:
    """Numéro du jour dans l'année, de 1 à 366."""
    return pd.to_datetime(pd.Series(dates)).dt.dayofyear.to_numpy()


def calculer_climatologie(quotidien: pd.DataFrame, fenetre: int | None = None) -> pd.DataFrame:
    """Fréquence de jours de pluie autour de chaque jour de l'année (± fenêtre jours).

    Le lissage circulaire sur la fenêtre évite qu'un seul jour exceptionnel ne fasse
    un pic de probabilité, et fait de 31 jours x nombre d'années l'échantillon de chaque valeur.
    """
    fenetre = config.FENETRE_CLIMATO_JOURS if fenetre is None else fenetre
    q = quotidien.dropna(subset=["pluie"]).copy()
    colonnes = ["station_id", "jour_annee", "proba_pluie", "nb_jours"]
    if q.empty:
        return pd.DataFrame(columns=colonnes)
    q["jour_annee"] = jour_de_annee(q["jour"])
    q["pluie"] = q["pluie"].astype(float)

    lignes = []
    for station_id, d in q.groupby("station_id"):
        pluies = np.zeros(366)
        total = np.zeros(366)
        np.add.at(pluies, d["jour_annee"].to_numpy() - 1, d["pluie"].to_numpy())
        np.add.at(total, d["jour_annee"].to_numpy() - 1, 1.0)
        lisse_pluie = sum(np.roll(pluies, k) for k in range(-fenetre, fenetre + 1))
        lisse_total = sum(np.roll(total, k) for k in range(-fenetre, fenetre + 1))
        with np.errstate(divide="ignore", invalid="ignore"):
            proba = np.where(lisse_total > 0, lisse_pluie / lisse_total, np.nan)
        for jour in range(366):
            if lisse_total[jour] > 0:
                lignes.append((station_id, jour + 1, float(proba[jour]), int(lisse_total[jour])))
    return pd.DataFrame(lignes, columns=colonnes)


def probabilite(clim: pd.DataFrame, station_id: str, jour) -> float | None:
    """Probabilité climatologique de pluie pour une station et une date (None si inconnue)."""
    numero = int(pd.Timestamp(jour).dayofyear)
    ligne = clim[(clim["station_id"] == station_id) & (clim["jour_annee"] == numero)]
    if ligne.empty:
        return None
    return float(ligne["proba_pluie"].iloc[0])


def ajouter_climatologie(df: pd.DataFrame, clim: pd.DataFrame) -> pd.Series:
    """Probabilité climatologique de chaque ligne d'un tableau (colonnes station_id et jour)."""
    cle = pd.DataFrame(
        {
            "station_id": df["station_id"].to_numpy(),
            "jour_annee": jour_de_annee(df["jour"]),
        }
    )
    fusion = cle.merge(clim[["station_id", "jour_annee", "proba_pluie"]], on=["station_id", "jour_annee"], how="left")
    return pd.Series(fusion["proba_pluie"].to_numpy(), index=df.index)
