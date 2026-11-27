"""Base de données SQLite : schéma, écriture et lecture des données nettoyées.

SQLite est choisie pour le MVP : aucun serveur à installer ni à alimenter, un seul fichier
facile à sauvegarder, suffisant pour quelques centaines de milliers de lignes.
"""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path

import pandas as pd

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS stations (
    id         TEXT PRIMARY KEY,
    nom        TEXT NOT NULL,
    latitude   REAL NOT NULL,
    longitude  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS observations (
    station_id  TEXT NOT NULL REFERENCES stations(id),
    instant     TEXT NOT NULL,          -- date et heure UTC, format AAAA-MM-JJ HH:MM:SS
    pmer_hpa    REAL,                   -- pression au niveau de la mer
    tend_hpa    REAL,                   -- variation de pression sur 3 h
    t_c         REAL,                   -- température de l'air
    td_c        REAL,                   -- température du point de rosée
    u_pct       REAL,                   -- humidité relative
    ff_ms       REAL,                   -- vitesse du vent
    rr3_mm      REAL,                   -- précipitations des 3 dernières heures
    PRIMARY KEY (station_id, instant)
);

CREATE TABLE IF NOT EXISTS quotidien (
    station_id           TEXT NOT NULL REFERENCES stations(id),
    jour                 TEXT NOT NULL,   -- AAAA-MM-JJ (UTC)
    nb_obs               INTEGER NOT NULL,
    nb_rr3               INTEGER NOT NULL,
    t_moy_c              REAL,
    t_max_c              REAL,
    t_min_c              REAL,
    ecart_td_moy_c       REAL,
    ecart_td_derniere_c  REAL,
    pmer_moy_hpa         REAL,
    pmer_derniere_hpa    REAL,
    pmer_var_hpa         REAL,
    tend_derniere_hpa    REAL,
    u_moy_pct            REAL,
    u_derniere_pct       REAL,
    ff_moy_ms            REAL,
    pluie_mm             REAL,            -- NULL si la journée est incomplète
    pluie                INTEGER,         -- 1 si pluie_mm >= seuil, 0 sinon, NULL si incomplète
    PRIMARY KEY (station_id, jour)
);

CREATE TABLE IF NOT EXISTS climatologie (
    station_id   TEXT NOT NULL REFERENCES stations(id),
    jour_annee   INTEGER NOT NULL,        -- 1 à 366
    proba_pluie  REAL NOT NULL,
    nb_jours     INTEGER NOT NULL,
    PRIMARY KEY (station_id, jour_annee)
);

CREATE TABLE IF NOT EXISTS collectes (
    annee          INTEGER PRIMARY KEY,
    date_collecte  TEXT NOT NULL,
    nb_lignes      INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_quotidien_jour ON quotidien(jour);
CREATE INDEX IF NOT EXISTS idx_observations_instant ON observations(instant);
"""

COLONNES_QUOTIDIEN = (
    "station_id",
    "jour",
    "nb_obs",
    "nb_rr3",
    "t_moy_c",
    "t_max_c",
    "t_min_c",
    "ecart_td_moy_c",
    "ecart_td_derniere_c",
    "pmer_moy_hpa",
    "pmer_derniere_hpa",
    "pmer_var_hpa",
    "tend_derniere_hpa",
    "u_moy_pct",
    "u_derniere_pct",
    "ff_moy_ms",
    "pluie_mm",
    "pluie",
)
COLONNES_OBSERVATIONS = (
    "station_id",
    "instant",
    "pmer_hpa",
    "tend_hpa",
    "t_c",
    "td_c",
    "u_pct",
    "ff_ms",
    "rr3_mm",
)


def connecter(chemin: str | Path | None = None, lecture_seule: bool = False) -> sqlite3.Connection:
    """Ouvre la base. En lecture seule (cas de l'API), aucune écriture n'est possible."""
    chemin = Path(chemin or config.CHEMIN_BASE)
    if lecture_seule:
        conn = sqlite3.connect(chemin.resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=False)
    else:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(chemin, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def creer_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def _natif(valeur):
    """Convertit une valeur pandas ou numpy en valeur Python acceptée par SQLite."""
    if valeur is None or valeur is pd.NA:
        return None
    if isinstance(valeur, float) and math.isnan(valeur):
        return None
    if isinstance(valeur, pd.Timestamp):
        return valeur.strftime("%Y-%m-%d %H:%M:%S")
    if hasattr(valeur, "item"):  # types numpy
        valeur = valeur.item()
        if isinstance(valeur, float) and math.isnan(valeur):
            return None
    return valeur


def _lignes(df: pd.DataFrame, colonnes: tuple[str, ...]) -> list[tuple]:
    return [tuple(_natif(v) for v in ligne) for ligne in df[list(colonnes)].itertuples(index=False, name=None)]


def _ecrire(conn: sqlite3.Connection, table: str, df: pd.DataFrame, colonnes: tuple[str, ...]) -> int:
    marques = ", ".join("?" for _ in colonnes)
    requete = f"INSERT OR REPLACE INTO {table} ({', '.join(colonnes)}) VALUES ({marques})"
    lignes = _lignes(df, colonnes)
    conn.executemany(requete, lignes)
    conn.commit()
    return len(lignes)


def ecrire_stations(conn: sqlite3.Connection, stations: pd.DataFrame) -> int:
    return _ecrire(conn, "stations", stations, ("id", "nom", "latitude", "longitude"))


def ecrire_observations(conn: sqlite3.Connection, obs: pd.DataFrame) -> int:
    return _ecrire(conn, "observations", obs, COLONNES_OBSERVATIONS)


def ecrire_quotidien(conn: sqlite3.Connection, quotidien: pd.DataFrame) -> int:
    return _ecrire(conn, "quotidien", quotidien, COLONNES_QUOTIDIEN)


def ecrire_climatologie(conn: sqlite3.Connection, clim: pd.DataFrame) -> int:
    conn.execute("DELETE FROM climatologie")
    return _ecrire(conn, "climatologie", clim, ("station_id", "jour_annee", "proba_pluie", "nb_jours"))


def enregistrer_collecte(conn: sqlite3.Connection, annee: int, date_collecte: str, nb_lignes: int) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO collectes (annee, date_collecte, nb_lignes) VALUES (?, ?, ?)",
        (annee, date_collecte, nb_lignes),
    )
    conn.commit()


def lire_stations(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("SELECT id, nom, latitude, longitude FROM stations ORDER BY nom", conn)


def lire_observations(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("SELECT * FROM observations ORDER BY station_id, instant", conn)


def lire_quotidien(
    conn: sqlite3.Connection,
    station_id: str | None = None,
    debut: str | None = None,
    fin: str | None = None,
) -> pd.DataFrame:
    """Lit la table quotidienne, avec filtres facultatifs. Les paramètres sont toujours liés
    (jamais concaténés dans la requête) pour éviter toute injection SQL."""
    conditions, parametres = [], []
    if station_id:
        conditions.append("station_id = ?")
        parametres.append(station_id)
    if debut:
        conditions.append("jour >= ?")
        parametres.append(debut)
    if fin:
        conditions.append("jour <= ?")
        parametres.append(fin)
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    return pd.read_sql_query(f"SELECT * FROM quotidien{where} ORDER BY station_id, jour", conn, params=parametres)


def lire_climatologie(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("SELECT station_id, jour_annee, proba_pluie, nb_jours FROM climatologie", conn)


def resume_base(conn: sqlite3.Connection) -> dict:
    """Quelques chiffres pour contrôler le contenu de la base."""

    def un(requete: str):
        return conn.execute(requete).fetchone()[0]

    return {
        "stations": un("SELECT COUNT(*) FROM stations"),
        "observations": un("SELECT COUNT(*) FROM observations"),
        "jours": un("SELECT COUNT(*) FROM quotidien"),
        "premier_jour": un("SELECT MIN(jour) FROM quotidien"),
        "dernier_jour": un("SELECT MAX(jour) FROM quotidien"),
    }
