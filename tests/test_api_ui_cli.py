"""Tests de l'API, de l'interface Streamlit, de la ligne de commande et des indicateurs qualité."""

from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
import streamlit as st
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from goutte_deau import cli, config, qualite
from goutte_deau.api import create_app

APP_UI = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
CLES_REPONSE = {
    "station",
    "station_nom",
    "date",
    "probabilite",
    "pourcentage",
    "niveau",
    "methode",
    "fiabilite",
    "horizon_jours",
    "derniere_observation",
    "observation",
    "modele_version",
    "avertissement",
}


# --------------------------------------------------------------------------- API
def test_sante(client):
    r = client.get("/sante").json()
    assert r["statut"] == "ok" and r["modele_disponible"] and r["derniere_observation"] == "2024-12-31"


def test_liste_des_stations(client):
    r = client.get("/stations")
    assert r.status_code == 200 and {s["id"] for s in r.json()} == {"11111", "22222"}


def test_risque_de_pluie_du_lendemain(client):
    r = client.get("/risque-pluie", params={"date": "2025-01-01", "station": "11111"})
    assert r.status_code == 200
    corps = r.json()
    assert set(corps) == CLES_REPONSE and corps["methode"] == "modele_j1" and 0 <= corps["probabilite"] <= 1


def test_risque_de_pluie_d_une_date_passee_donne_la_realite(client):
    corps = client.get("/risque-pluie", params={"date": "2024-03-10", "station": "22222"}).json()
    assert corps["methode"] == "modele_retrospectif" and set(corps["observation"]) == {"pluie", "cumul_mm"}


def test_la_station_par_defaut_est_utilisee_si_elle_existe_sinon_404(client):
    # la station par défaut (07630) n'existe pas dans la base de test
    assert client.get("/risque-pluie", params={"date": "2025-01-01"}).status_code == 404


@pytest.mark.parametrize(
    "parametres, code",
    [
        ({"date": "demain", "station": "11111"}, 422),
        ({"date": "2025-01-01", "station": "abc"}, 422),
        ({"date": "2019-05-01", "station": "11111"}, 422),
        ({"date": "2099-01-01", "station": "11111"}, 422),
        ({"date": "2025-01-01", "station": "99999"}, 404),
        ({"station": "11111"}, 422),
    ],
)
def test_les_requetes_invalides_sont_refusees_clairement(client, parametres, code):
    assert client.get("/risque-pluie", params=parametres).status_code == code


def test_risque_de_toute_la_region(client):
    r = client.get("/risque-pluie/region", params={"date": "2025-01-01"}).json()
    assert len(r) == 2 and all(set(x) == CLES_REPONSE for x in r)


def test_historique(client):
    r = client.get("/historique", params={"station": "11111", "jours": 3}).json()
    assert len(r) == 3 and client.get("/historique", params={"station": "11111", "jours": 500}).status_code == 422


def test_la_documentation_interactive_est_publiee(client):
    assert client.get("/docs").status_code == 200 and "/risque-pluie" in client.get("/openapi.json").json()["paths"]


def test_l_api_ne_permet_aucune_ecriture(client):
    assert client.post("/stations").status_code == 405 and client.delete("/risque-pluie").status_code == 405


def test_503_si_le_modele_est_absent(environnement, tmp_path):
    with TestClient(create_app(environnement["base"], tmp_path / "absent.joblib")) as c:
        assert c.get("/risque-pluie", params={"date": "2025-01-01", "station": "11111"}).status_code == 503
        assert c.get("/sante").json()["statut"] == "degrade"


def test_503_si_la_base_est_absente(environnement, tmp_path):
    with TestClient(create_app(tmp_path / "absente.db", environnement["modele"])) as c:
        assert c.get("/stations").status_code == 503
        assert c.get("/sante").json()["base_disponible"] is False


# --------------------------------------------------------------------------- interface
@pytest.fixture()
def api_branchee(client, monkeypatch):
    """Redirige les appels HTTP de l'interface vers l'API de test, sans réseau."""
    st.cache_data.clear()

    def faux_get(url, params=None, timeout=None):
        return client.get(url.replace("http://127.0.0.1:8000", ""), params=params)

    monkeypatch.setattr(httpx, "get", faux_get)


def test_la_page_affiche_le_risque_de_pluie(api_branchee):
    at = AppTest.from_file(str(APP_UI), default_timeout=60).run()
    assert not at.exception
    valeurs = {m.label: m.value for m in at.metric}
    assert valeurs["Probabilité de pluie"].endswith("%") and valeurs["Niveau de risque"] in {
        "Faible",
        "Modéré",
        "Élevé",
    }
    assert at.title[0].value == "Risque de pluie"


def test_la_page_propose_un_tableau_alternatif_au_graphique(api_branchee):
    at = AppTest.from_file(str(APP_UI), default_timeout=60).run()
    assert any("tableau" in e.label for e in at.expander)


def test_la_page_explique_une_date_refusee(api_branchee):
    at = AppTest.from_file(str(APP_UI), default_timeout=60).run()
    at.date_input[0].set_value(date(2030, 1, 1))
    at.button[0].click().run()  # la date d'un formulaire n'est prise en compte qu'à la validation
    assert any("Date non acceptée" in e.value for e in at.error)


def test_la_page_signale_un_service_indisponible(monkeypatch):
    st.cache_data.clear()

    def panne(*args, **kwargs):
        raise httpx.ConnectError("hors ligne")

    monkeypatch.setattr(httpx, "get", panne)
    at = AppTest.from_file(str(APP_UI), default_timeout=60).run()
    assert not at.exception and any("indisponible" in e.value for e in at.error)


# --------------------------------------------------------------------------- ligne de commande et qualité
@pytest.fixture()
def chemins_de_test(environnement, monkeypatch):
    monkeypatch.setattr(config, "CHEMIN_BASE", environnement["base"])
    monkeypatch.setattr(config, "CHEMIN_MODELE", environnement["modele"])
    monkeypatch.setattr(config, "CHEMIN_RAPPORT_MODELE", environnement["modele"].with_name("rapport_modele.json"))
    monkeypatch.setattr(config, "DOSSIER_BRUT", environnement["dossier"] / "brut")
    monkeypatch.setattr(config, "RACINE", environnement["dossier"])


def test_commande_resume(chemins_de_test, capsys):
    cli.main(["resume"])
    assert '"stations": 2' in capsys.readouterr().out


def test_commande_initialiser_ne_refait_rien_si_tout_existe(chemins_de_test, capsys):
    cli.main(["initialiser"])
    assert "Prêt" in capsys.readouterr().out


def test_commande_qualite_ecrit_un_rapport(chemins_de_test, capsys, environnement):
    cli.main(["qualite"])
    sortie = capsys.readouterr().out
    assert "Indicateur" in sortie and (environnement["dossier"] / "docs" / "rapport_qualite.json").exists()


def test_indicateurs_de_donnees(conn):
    d = qualite.indicateurs_donnees(conn)
    assert d["completude_precipitations_pct"] == 100 and d["jours_exploitables_pct"] > 95 and d["fraicheur_jours"] > 0


def test_mesure_de_latence(environnement):
    m = qualite.mesurer_latence_api(create_app(environnement["base"], environnement["modele"]), nb_requetes=20)
    assert m["requetes"] == 20 and m["latence_api_p95_ms"] > 0 and m["erreurs_serveur"] == 0


def test_comparaison_aux_objectifs():
    assert qualite._comparer(0.8, ">=", 0.75) and not qualite._comparer(0.7, ">=", 0.75)
    assert qualite._comparer(5, "<=", 5) and qualite._comparer(6, ">", 5)


def test_la_date_de_demain_est_acceptee_par_la_validation(client):
    demain = (date.today() + timedelta(days=1)).isoformat()
    assert client.get("/risque-pluie", params={"date": demain, "station": "11111"}).status_code == 200
