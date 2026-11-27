"""Tests du modèle (métriques, sélection, sauvegarde) et du service de prévision."""

import shutil
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from goutte_deau import base, features, modele, service
from tests.conftest import fabriquer_observations, remplir_base


# --------------------------------------------------------------------------- métriques
def test_metriques_d_une_prevision_parfaite():
    y = np.array([0, 1, 0, 1, 1, 0])
    m = modele.metriques(y, y.astype(float), p_ref=np.full(6, 0.5))
    assert m["auc"] == 1.0 and m["brier"] < 1e-6 and m["bss"] > 0.99 and m["exactitude"] == 1.0


def test_metriques_sans_reference_climatologique():
    m = modele.metriques([0, 1, 0, 1], [0.2, 0.8, 0.4, 0.6])
    assert "bss" not in m and 0 <= m["brier"] <= 1


def test_la_reference_manquante_est_remplacee_par_le_taux_de_pluie():
    m = modele.metriques([0, 1, 0, 1], [0.2, 0.8, 0.4, 0.6], p_ref=[np.nan] * 4)
    assert m["brier_climatologie"] == pytest.approx(0.25)


def test_calibration_d_un_modele_bien_calibre():
    hasard = np.random.default_rng(1)
    p = hasard.random(20000)
    y = (hasard.random(20000) < p).astype(int)
    assert modele.erreur_de_calibration(modele.calibration(y, p)) < 0.02


def test_persistance_utilise_la_pluie_de_la_veille():
    train = pd.DataFrame({"pluie_mm_j1": [0.0, 5.0, 0.0, 5.0], "pluie": [0, 1, 0, 1]})
    cible = pd.DataFrame({"pluie_mm_j1": [5.0, 0.0, np.nan]})
    p = modele.probabilites_persistance(train, cible)
    assert list(p[:2]) == [1.0, 0.0] and p[2] == pytest.approx(0.5)


# --------------------------------------------------------------------------- préparation et périodes
def test_le_jeu_exclut_les_jours_sans_veille_ni_cible(conn):
    jeu = modele.preparer_jeu(conn)
    assert jeu["pluie"].isin([0, 1]).all() and (jeu["nb_obs_j1"] >= 6).all() and not jeu["pluie"].isna().any()


def test_les_periodes_sont_les_deux_dernieres_annees_completes(conn):
    p = modele.definir_periodes(modele.preparer_jeu(conn))
    assert (p["validation"], p["test"]) == (2023, 2024)


def test_au_moins_trois_annees_completes_sont_exigees(conn):
    jeu = modele.preparer_jeu(conn)
    with pytest.raises(ValueError):
        modele.definir_periodes(jeu[jeu["annee"] >= 2023])


# --------------------------------------------------------------------------- entraînement
def test_le_rapport_contient_la_selection_le_test_et_les_reperes(environnement):
    r = environnement["rapport"]
    assert r["modele_retenu"] in modele.candidats()
    assert set(r["selection"]) == set(modele.candidats())
    assert {"climatologie", "persistance"} <= set(r["test"]["reperes"])
    assert r["importance_variables"][0]["importance"] >= r["importance_variables"][-1]["importance"]


def test_le_modele_apprend_un_signal_utile(environnement):
    test = environnement["rapport"]["test"]["modele"]
    assert test["auc"] > 0.65 and test["bss"] > 0.05


def test_le_modele_choisi_a_la_meilleure_erreur_de_brier_en_validation(environnement):
    s = environnement["rapport"]["selection"]
    assert environnement["rapport"]["modele_retenu"] == min(s, key=lambda n: s[n]["brier"])


def test_le_modele_sauvegarde_se_recharge_et_predit(artefact, conn):
    assert artefact["variables"] == features.VARIABLES
    jeu = modele.preparer_jeu(conn).tail(50)
    p = artefact["modele"].predict_proba(jeu[artefact["variables"]])[:, 1]
    assert ((p >= 0) & (p <= 1)).all()
    assert {"scikit-learn", "python"} <= set(artefact["versions"])


def test_le_suivi_sur_l_annee_en_cours(tmp_path):
    """Avec une année incomplète à la fin, elle sert au suivi et non au test."""
    conn = base.connecter(tmp_path / "suivi.db")
    remplir_base(conn, fabriquer_observations("2021-01-01", "2025-09-30", graine=3))
    rapport = modele.entrainer(conn, chemin_modele=tmp_path / "m" / "modele.joblib")
    conn.close()
    assert rapport["periodes"]["test"] == 2024
    assert rapport["suivi_donnees_recentes"]["annees"] == [2025]
    assert rapport["suivi_donnees_recentes"]["au"] == "2025-09-30"


# --------------------------------------------------------------------------- service
def derniere_date(conn) -> date:
    return date.fromisoformat(conn.execute("SELECT MAX(jour) FROM quotidien").fetchone()[0])


def test_prevision_du_lendemain(conn, artefact):
    jour = derniere_date(conn) + timedelta(days=1)
    r = service.estimer_risque(conn, artefact, "11111", jour)
    assert r["methode"] == "modele_j1" and r["horizon_jours"] == 1 and r["observation"] is None
    assert 0 <= r["probabilite"] <= 1 and r["niveau"] in {"faible", "modéré", "élevé"}


def test_retroprevision_d_une_date_passee(conn, artefact):
    r = service.estimer_risque(conn, artefact, "11111", date(2024, 6, 10))
    assert r["methode"] == "modele_retrospectif" and r["observation"] is not None and r["horizon_jours"] < 0


def test_au_dela_du_lendemain_la_reponse_est_climatologique(conn, artefact):
    r = service.estimer_risque(conn, artefact, "22222", derniere_date(conn) + timedelta(days=30))
    assert r["methode"] == "climatologie" and "moyenne" in r["avertissement"] and r["fiabilite"].startswith("faible")


def test_station_inconnue(conn, artefact):
    with pytest.raises(service.StationInconnue):
        service.estimer_risque(conn, artefact, "00000", date(2024, 6, 10))


def test_repli_sur_la_climatologie_si_la_veille_manque(environnement, artefact, tmp_path):
    copie = tmp_path / "copie.db"
    shutil.copy(environnement["base"], copie)
    conn = base.connecter(copie)
    conn.execute("DELETE FROM quotidien WHERE jour = '2024-06-09' AND station_id = '11111'")
    conn.commit()
    r = service.estimer_risque(conn, artefact, "11111", date(2024, 6, 10))
    conn.close()
    assert r["methode"] == "climatologie" and "incomplètes" in r["avertissement"]


def test_historique_des_derniers_jours(conn):
    h = service.historique(conn, "11111", 7)
    assert len(h) == 7 and [j["jour"] for j in h] == sorted(j["jour"] for j in h)
    assert h[-1]["jour"] == derniere_date(conn)
