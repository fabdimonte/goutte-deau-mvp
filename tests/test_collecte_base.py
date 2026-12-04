"""Tests de la collecte (nettoyage, téléchargement, enregistrement) et de la base SQLite."""

import sqlite3

import numpy as np
import pandas as pd
import pytest
import requests

from goutte_deau import base, collecte, config


def brut_exemple() -> pd.DataFrame:
    """Quatre lignes brutes, avec un doublon, une trace de pluie et une pression impossible."""
    return pd.DataFrame(
        {
            "geo_id_wmo": ["11111", "11111", "11111", "22222"],
            "name": ["NORDVILLE"] * 3 + ["SUDVILLE"],
            "lat": ["44.0"] * 3 + ["43.0"],
            "lon": ["1.0"] * 3 + ["2.0"],
            "validity_time": [
                "2024-01-01T00:00:00Z",
                "2024-01-01T03:00:00Z",
                "2024-01-01T03:00:00Z",
                "2024-01-01T00:00:00Z",
            ],
            "pmer": ["101300", "101200", "101200", "90000"],
            "tend": ["50", "-30", "-30", "10"],
            "t": ["288.15", "287.15", "287.15", "280.00"],
            "td": ["283.15", "282.15", "282.15", "275.00"],
            "u": ["80", "85", "85", "70"],
            "ff": ["3", "4", "4", "2"],
            "rr3": ["-0.1", "2.5", "2.5", "0.0"],
        }
    )


def ecrire_fichier_synop(chemin, brut: pd.DataFrame) -> None:
    brut.to_csv(chemin, sep=";", index=False, compression="gzip")


# --------------------------------------------------------------------------- nettoyage
def test_nettoyer_convertit_les_unites():
    stations, obs, _ = collecte.nettoyer(brut_exemple())
    premiere = obs[(obs["station_id"] == "11111")].iloc[0]
    assert premiere["t_c"] == pytest.approx(15.0)  # kelvin -> degrés
    assert premiere["pmer_hpa"] == pytest.approx(1013.0)  # pascal -> hectopascal
    assert premiere["tend_hpa"] == pytest.approx(0.5)
    assert premiere["rr3_mm"] == 0.0  # -0,1 = trace, comptée pour zéro
    assert set(stations["nom"]) == {"Nordville", "Sudville"}


def test_nettoyer_retire_doublons_et_valeurs_impossibles():
    _, obs, rapport = collecte.nettoyer(brut_exemple())
    assert rapport["doublons"] == 1
    assert rapport["valeurs_hors_plage"] == 1  # la pression de 900 hPa
    assert len(obs) == 3
    sud = obs[obs["station_id"] == "22222"].iloc[0]
    assert np.isnan(sud["pmer_hpa"]) and sud["t_c"] == pytest.approx(6.85)


def test_nettoyer_ignore_les_dates_illisibles():
    brut = brut_exemple()
    brut.loc[0, "validity_time"] = "pas une date"
    _, obs, rapport = collecte.nettoyer(brut)
    assert rapport["dates_invalides"] == 1 and len(obs) == 2


# --------------------------------------------------------------------------- téléchargement
def test_url_annee():
    assert collecte.url_annee(2024).endswith("/synop_2024.csv.gz")


def test_telecharger_reutilise_le_fichier_des_annees_passees(tmp_path, monkeypatch):
    (tmp_path / "synop_2021.csv.gz").write_bytes(b"deja la")

    def interdit(*args, **kwargs):
        raise AssertionError("Le réseau ne doit pas être sollicité")

    monkeypatch.setattr(requests, "get", interdit)
    assert collecte.telecharger(2021, dossier=tmp_path).read_bytes() == b"deja la"


def test_telecharger_ecrit_le_fichier(tmp_path, monkeypatch):
    class Reponse:
        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            yield b"abc"
            yield b"def"

    monkeypatch.setattr(requests, "get", lambda *a, **k: Reponse())
    chemin = collecte.telecharger(2020, dossier=tmp_path, forcer=True)
    assert chemin.read_bytes() == b"abcdef" and not list(tmp_path.glob("*.tmp"))


def test_telecharger_echoue_apres_plusieurs_tentatives(tmp_path, monkeypatch):
    appels = []

    def echec(*args, **kwargs):
        appels.append(1)
        raise requests.ConnectionError("hors ligne")

    monkeypatch.setattr(requests, "get", echec)
    monkeypatch.setattr(collecte.time, "sleep", lambda s: None)
    with pytest.raises(ConnectionError):
        collecte.telecharger(2020, dossier=tmp_path, tentatives=3)
    assert len(appels) == 3


def test_lire_annee_ne_garde_que_les_stations_demandees(tmp_path):
    fichier = tmp_path / "synop.csv.gz"
    ecrire_fichier_synop(fichier, brut_exemple())
    lu = collecte.lire_annee(fichier, ["22222"])
    assert set(lu["geo_id_wmo"]) == {"22222"}


# --------------------------------------------------------------------------- enregistrement
def test_collecter_de_bout_en_bout(tmp_path, monkeypatch):
    fichier = tmp_path / "synop.csv.gz"
    ecrire_fichier_synop(fichier, brut_exemple())
    monkeypatch.setattr(collecte, "telecharger", lambda annee, forcer=False: fichier)
    conn = base.connecter(tmp_path / "essai.db")
    bilan = collecte.collecter(conn, annees=[2024], stations=("11111", "22222"))
    assert bilan["lignes_gardees"] == 3
    assert bilan["base"]["stations"] == 2 and bilan["base"]["observations"] == 3
    # relancer ne duplique rien
    collecte.collecter(conn, annees=[2024], stations=("11111", "22222"))
    assert base.resume_base(conn)["observations"] == 3
    conn.close()


def test_collecter_continue_si_une_annee_est_indisponible(tmp_path, monkeypatch):
    def indisponible(annee, forcer=False):
        raise ConnectionError("hors ligne")

    monkeypatch.setattr(collecte, "telecharger", indisponible)
    conn = base.connecter(tmp_path / "essai.db")
    bilan = collecte.collecter(conn, annees=[2023])
    assert "erreur" in bilan["annees"][2023] and bilan["lignes_gardees"] == 0
    conn.close()


# --------------------------------------------------------------------------- base
def test_les_ecritures_sont_idempotentes(tmp_path):
    conn = base.connecter(tmp_path / "a.db")
    base.creer_schema(conn)
    stations, obs, _ = collecte.nettoyer(brut_exemple())
    for _ in range(2):
        base.ecrire_stations(conn, stations)
        base.ecrire_observations(conn, obs)
    assert base.resume_base(conn)["observations"] == len(obs)
    conn.close()


def test_la_connexion_en_lecture_seule_refuse_toute_ecriture(environnement):
    conn = base.connecter(environnement["base"], lecture_seule=True)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM stations")
    conn.close()


def test_conversion_des_valeurs_pour_sqlite():
    assert base._natif(np.float64("nan")) is None
    assert base._natif(pd.NA) is None
    assert base._natif(np.int64(3)) == 3
    assert base._natif(pd.Timestamp("2024-01-02 03:00")) == "2024-01-02 03:00:00"


def test_lecture_quotidienne_avec_filtres(conn):
    q = base.lire_quotidien(conn, "11111", "2022-01-01", "2022-01-31")
    assert len(q) == 31 and q["jour"].min() == "2022-01-01" and set(q["station_id"]) == {"11111"}


def test_une_tentative_d_injection_sql_est_sans_effet(conn):
    vide = base.lire_quotidien(conn, "x'; DROP TABLE quotidien; --")
    assert vide.empty
    assert conn.execute("SELECT COUNT(*) FROM quotidien").fetchone()[0] > 0


def test_resume_de_la_base(conn):
    r = base.resume_base(conn)
    assert r["stations"] == 2 and r["premier_jour"] == "2021-01-01" and r["dernier_jour"] == "2024-12-31"


def test_niveaux_de_risque():
    assert config.niveau_risque(0.10) == "faible"
    assert config.niveau_risque(0.25) == "modéré"
    assert config.niveau_risque(0.59) == "modéré"
    assert config.niveau_risque(0.60) == "élevé"
    assert config.niveau_risque(1.0) == "élevé"
