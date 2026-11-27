"""Interface Streamlit du MVP Goutte d'eau : première preuve que le modèle fonctionne.

L'interface n'a aucune logique météorologique : elle interroge l'API et affiche la réponse.
Lancement :  streamlit run app/streamlit_app.py      (l'API doit tourner sur GOUTTE_DEAU_API)
"""

import os
from datetime import date, timedelta

import httpx
import pandas as pd
import streamlit as st

API = os.getenv("GOUTTE_DEAU_API", "http://127.0.0.1:8000")
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]
METHODES = {
    "modele_j1": "Prévision pour demain, calculée à partir des dernières observations.",
    "modele_retrospectif": "Date passée : le modèle est appliqué après coup, pour comparer avec la réalité.",
    "climatologie": "Date trop lointaine pour une prévision : probabilité moyenne observée à cette période.",
}


class ServiceIndisponible(Exception):
    pass


def date_en_francais(jour: date) -> str:
    return f"{JOURS[jour.weekday()]} {jour.day} {MOIS[jour.month - 1]} {jour.year}"


def appeler(chemin: str, **parametres):
    """Appelle l'API et renvoie le JSON. Toute erreur réseau devient ServiceIndisponible."""
    try:
        reponse = httpx.get(f"{API}{chemin}", params=parametres, timeout=10)
    except httpx.HTTPError as erreur:
        raise ServiceIndisponible(str(erreur)) from erreur
    if reponse.status_code >= 500:
        raise ServiceIndisponible(reponse.text)
    if reponse.status_code >= 400:
        detail = reponse.json().get("detail", "Requête refusée.")
        raise ValueError(detail if isinstance(detail, str) else "Paramètres invalides.")
    return reponse.json()


@st.cache_data(ttl=600, show_spinner=False)
def lire_stations() -> list[dict]:
    return appeler("/stations")


@st.cache_data(ttl=600, show_spinner=False)
def lire_historique(station: str, jours: int) -> list[dict]:
    return appeler("/historique", station=station, jours=jours)


st.set_page_config(page_title="Goutte d'eau : risque de pluie", layout="centered")
st.title("Risque de pluie")
st.caption("Projet Goutte d'eau, France Météo. Version de démonstration pour sept stations d'Occitanie.")

try:
    stations = lire_stations()
    sante = appeler("/sante")
except ServiceIndisponible:
    st.error("Le service de prévision est indisponible. Vérifiez que l'API est lancée, puis rechargez la page.")
    st.stop()

dernier = date.fromisoformat(sante["derniere_observation"]) if sante.get("derniere_observation") else date.today()
noms = {s["id"]: s["nom"] for s in stations}

with st.form("recherche"):
    station = st.selectbox(
        "Station météo",
        options=list(noms),
        format_func=noms.get,
        index=list(noms).index("07630") if "07630" in noms else 0,
        help="Choisissez la station la plus proche de votre exploitation.",
    )
    jour = st.date_input(
        "Jour concerné",
        value=dernier + timedelta(days=1),
        format="DD/MM/YYYY",
        help="Demain pour une prévision, une date passée pour comparer avec la réalité.",
    )
    st.form_submit_button("Afficher le risque de pluie")

try:
    risque = appeler("/risque-pluie", station=station, date=jour.isoformat())
except ValueError as erreur:
    st.error(f"Date non acceptée : {erreur}")
    st.stop()
except ServiceIndisponible:
    st.error("Le service de prévision est indisponible. Réessayez dans quelques instants.")
    st.stop()

st.header(f"{risque['station_nom']}, {date_en_francais(jour)}")
colonne_1, colonne_2 = st.columns(2)
colonne_1.metric("Probabilité de pluie", f"{risque['pourcentage']} %")
colonne_2.metric("Niveau de risque", risque["niveau"].capitalize())
st.progress(risque["probabilite"], text=f"Risque {risque['niveau']} : {risque['pourcentage']} sur 100")
st.write(f"Probabilité qu'il tombe au moins 1 mm de pluie ce jour-là : environ {risque['pourcentage']} %.")
st.info(METHODES[risque["methode"]])

if risque["observation"]:
    reel = risque["observation"]
    texte = "Il a plu" if reel["pluie"] else "Il n'a pas plu (moins de 1 mm)"
    st.write(f"Observation réelle : {texte}, {str(reel['cumul_mm']).replace('.', ',')} mm.")
st.caption(risque["avertissement"])

st.subheader("Pluie des 14 derniers jours")
historique = pd.DataFrame(lire_historique(station, 14))
if historique.empty:
    st.write("Aucune observation disponible pour cette station.")
else:
    historique["jour"] = pd.to_datetime(historique["jour"]).dt.strftime("%d/%m")
    st.bar_chart(historique, x="jour", y="cumul_mm", y_label="Pluie (mm)", x_label="Jour", height=240)
    with st.expander("Voir les valeurs sous forme de tableau"):
        st.dataframe(historique.rename(columns={"jour": "Jour", "cumul_mm": "Pluie (mm)"}), hide_index=True)

st.subheader("Toute la région ce jour-là")
region = pd.DataFrame(appeler("/risque-pluie/region", date=jour.isoformat()))
tableau = region[["station_nom", "pourcentage", "niveau"]].rename(
    columns={"station_nom": "Station", "pourcentage": "Probabilité (%)", "niveau": "Niveau"}
)
st.dataframe(tableau.sort_values("Probabilité (%)", ascending=False), hide_index=True)

st.divider()
st.caption(
    "Source : observations SYNOP de Météo-France, Licence Ouverte 2.0. "
    "Estimation indicative à confirmer avec les prévisions officielles."
)
