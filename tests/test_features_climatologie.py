"""Tests des variables du modèle (dont l'absence de fuite d'information) et de la climatologie."""

import numpy as np
import pandas as pd
import pytest

from goutte_deau import base, climatologie, config, features


def obs_une_journee(jour: str, rr3: list, station="11111") -> pd.DataFrame:
    n = len(rr3)
    return pd.DataFrame(
        {
            "station_id": station,
            "instant": [pd.Timestamp(jour) + pd.Timedelta(hours=3 * i) for i in range(n)],
            "pmer_hpa": 1010.0,
            "tend_hpa": 0.0,
            "t_c": 10.0,
            "td_c": 8.0,
            "u_pct": 80.0,
            "ff_ms": 3.0,
            "rr3_mm": rr3,
        }
    )


# --------------------------------------------------------------------------- agrégation quotidienne
def test_la_pluie_du_jour_est_la_somme_des_cumuls_de_3_heures():
    q = features.agreger_quotidien(obs_une_journee("2024-03-01", [0.0, 0.5, 0.5, 0.5, 0.5, 0.0, 0.0, 0.0]))
    ligne = q.iloc[0]
    assert ligne["pluie_mm"] == pytest.approx(2.0) and ligne["pluie"] == 1 and ligne["nb_obs"] == 8


def test_moins_d_un_millimetre_n_est_pas_un_jour_de_pluie():
    q = features.agreger_quotidien(obs_une_journee("2024-03-01", [0.1] * 8))
    assert q.iloc[0]["pluie_mm"] == pytest.approx(0.8) and q.iloc[0]["pluie"] == 0


def test_une_journee_incomplete_n_a_pas_de_pluie_calculee():
    q = features.agreger_quotidien(obs_une_journee("2024-03-01", [1.0] * 5))
    assert pd.isna(q.iloc[0]["pluie_mm"]) and pd.isna(q.iloc[0]["pluie"])


def test_agregation_d_une_table_vide():
    assert features.agreger_quotidien(pd.DataFrame()).empty


# --------------------------------------------------------------------------- variables du modèle
def stations_df(conn):
    return base.lire_stations(conn)


def test_les_variables_d_un_jour_viennent_de_la_veille(conn):
    q = base.lire_quotidien(conn, "11111")
    v = features.construire_variables(q, stations_df(conn))
    v = v.set_index("jour")
    jour = pd.Timestamp("2023-06-15")
    veille = q[q["jour"] == "2023-06-14"].iloc[0]
    assert v.loc[jour, "pluie_mm_j1"] == pytest.approx(veille["pluie_mm"])
    assert v.loc[jour, "pmer_derniere_hpa_j1"] == pytest.approx(veille["pmer_derniere_hpa"])


def test_aucune_fuite_d_information_du_jour_cible(conn):
    """Modifier les mesures du jour D ne doit pas changer les variables de D."""
    stations = stations_df(conn)
    q = base.lire_quotidien(conn, "11111")
    modifie = q.copy()
    masque = modifie["jour"] == "2023-06-15"
    modifie.loc[masque, ["pluie_mm", "pluie", "pmer_derniere_hpa", "u_moy_pct", "t_moy_c"]] = [
        80.0,
        1,
        950.0,
        99.0,
        35.0,
    ]
    avant = features.construire_variables(q, stations).set_index("jour")
    apres = features.construire_variables(modifie, stations).set_index("jour")
    jour, lendemain = pd.Timestamp("2023-06-15"), pd.Timestamp("2023-06-16")
    pd.testing.assert_series_equal(avant.loc[jour, features.VARIABLES], apres.loc[jour, features.VARIABLES])
    assert not avant.loc[lendemain, features.VARIABLES].equals(apres.loc[lendemain, features.VARIABLES])


def test_le_lendemain_du_dernier_jour_est_prevu_sans_cible(conn):
    q = base.lire_quotidien(conn, "11111")
    v = features.construire_variables(q, stations_df(conn))
    derniere = v.sort_values("jour").iloc[-1]
    assert derniere["jour"] == pd.Timestamp("2025-01-01") and pd.isna(derniere["pluie"])


def test_variables_sans_donnees():
    vide = features.construire_variables(
        pd.DataFrame(columns=["station_id", "jour"]), pd.DataFrame(columns=["id", "latitude", "longitude"])
    )
    assert vide.empty and "pluie" in vide.columns


# --------------------------------------------------------------------------- climatologie
def quotidien_hiver_pluvieux() -> pd.DataFrame:
    jours = pd.date_range("2021-01-01", "2023-12-31")
    pluie = jours.month.isin([12, 1, 2]).astype(int)
    return pd.DataFrame({"station_id": "11111", "jour": jours, "pluie": pluie})


def test_la_climatologie_retrouve_la_saison_des_pluies():
    clim = climatologie.calculer_climatologie(quotidien_hiver_pluvieux())
    assert climatologie.probabilite(clim, "11111", "2025-01-15") > 0.9
    assert climatologie.probabilite(clim, "11111", "2025-07-15") < 0.1


def test_les_probabilites_climatologiques_sont_entre_0_et_1(conn):
    clim = base.lire_climatologie(conn)
    assert clim["proba_pluie"].between(0, 1).all() and clim["station_id"].nunique() == 2


def test_probabilite_d_une_station_inconnue():
    clim = climatologie.calculer_climatologie(quotidien_hiver_pluvieux())
    assert climatologie.probabilite(clim, "99999", "2025-01-15") is None


def test_ajout_de_la_climatologie_a_un_tableau():
    q = quotidien_hiver_pluvieux()
    clim = climatologie.calculer_climatologie(q)
    p = climatologie.ajouter_climatologie(q.head(5), clim)
    assert len(p) == 5 and (p > 0.9).all()


def test_climatologie_sans_donnees():
    assert climatologie.calculer_climatologie(pd.DataFrame(columns=["station_id", "jour", "pluie"])).empty


def test_la_fenetre_de_lissage_est_configurable():
    clim = climatologie.calculer_climatologie(quotidien_hiver_pluvieux(), fenetre=1)
    # avec une fenêtre étroite, le 15 mars (loin de l'hiver) vaut 0
    assert climatologie.probabilite(clim, "11111", "2025-03-15") == 0
    assert config.FENETRE_CLIMATO_JOURS == 15
    assert np.isfinite(clim["proba_pluie"]).all()
