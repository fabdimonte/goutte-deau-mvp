"""API FastAPI : restitue une estimation du risque de pluie en fonction d'une date.

Lancement :  uvicorn goutte_deau.api:app --reload      puis  http://127.0.0.1:8000/docs

Note : pas de « from __future__ import annotations » ici, car FastAPI doit résoudre les types
annotés définis dans la fabrique create_app.
"""

from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

from . import __version__, base, config, modele, service

Methode = Literal["modele_j1", "modele_retrospectif", "climatologie"]


# --------------------------------------------------------------------------- schémas de réponse
class Station(BaseModel):
    id: str = Field(examples=["07630"])
    nom: str = Field(examples=["Toulouse-Blagnac"])
    latitude: float
    longitude: float


class Observation(BaseModel):
    pluie: bool = Field(description="Au moins 1 mm de précipitations ce jour-là")
    cumul_mm: float


class RisquePluie(BaseModel):
    station: str
    station_nom: str
    date: date
    probabilite: float = Field(ge=0, le=1, description="Probabilité d'au moins 1 mm de pluie dans la journée")
    pourcentage: int = Field(ge=0, le=100)
    niveau: Literal["faible", "modéré", "élevé"]
    methode: Methode
    fiabilite: str
    horizon_jours: int | None = Field(description="Jours écoulés depuis la dernière observation de la station")
    derniere_observation: date | None
    observation: Observation | None = Field(description="Pluie réellement observée, si la date est passée")
    modele_version: str
    avertissement: str


class Jour(BaseModel):
    jour: date
    cumul_mm: float


class Sante(BaseModel):
    statut: Literal["ok", "degrade"]
    version: str
    base_disponible: bool
    modele_disponible: bool
    modele: str | None = None
    derniere_observation: date | None = None


# --------------------------------------------------------------------------- application
def create_app(chemin_base: Path | None = None, chemin_modele: Path | None = None) -> FastAPI:
    """Fabrique de l'application. Les chemins sont paramétrables pour les tests."""
    chemin_base = Path(chemin_base or config.CHEMIN_BASE)
    chemin_modele = Path(chemin_modele or config.CHEMIN_MODELE)

    @asynccontextmanager
    async def cycle_de_vie(app: FastAPI):
        # Le modèle est chargé une seule fois au démarrage, pas à chaque requête.
        app.state.artefact = modele.charger(chemin_modele) if chemin_modele.exists() else None
        yield

    app = FastAPI(
        title="Goutte d'eau : risque de pluie",
        description=(
            "MVP du projet Goutte d'eau (France Météo). Estime la probabilité qu'il pleuve "
            f"(au moins {config.SEUIL_PLUIE_MM:g} mm) un jour donné, pour sept stations d'{config.REGION}."
        ),
        version=__version__,
        lifespan=cycle_de_vie,
    )
    app.state.chemin_base = chemin_base
    app.state.artefact = None

    def obtenir_conn(request: Request):
        """Une connexion en lecture seule par requête : l'API ne peut rien modifier."""
        if not request.app.state.chemin_base.exists():
            raise HTTPException(503, "Base de données absente : lancer la collecte (python -m goutte_deau collecter).")
        conn = base.connecter(request.app.state.chemin_base, lecture_seule=True)
        try:
            yield conn
        finally:
            conn.close()

    def obtenir_artefact(request: Request) -> dict:
        if request.app.state.artefact is None:
            raise HTTPException(503, "Modèle absent : lancer l'entraînement (python -m goutte_deau entrainer).")
        return request.app.state.artefact

    Conn = Annotated[object, Depends(obtenir_conn)]
    Artefact = Annotated[dict, Depends(obtenir_artefact)]
    CodeStation = Annotated[
        str, Query(pattern=r"^\d{5}$", description="Identifiant OMM de la station", examples=["07630"])
    ]

    def verifier_date(jour: date) -> None:
        premier = date(config.PREMIERE_ANNEE, 1, 2)
        dernier = date.today() + timedelta(days=config.HORIZON_MAX_JOURS)
        if not premier <= jour <= dernier:
            raise HTTPException(422, f"La date doit être comprise entre {premier} et {dernier}.")

    @app.get("/sante", response_model=Sante, tags=["Suivi"], summary="État du service")
    def sante(request: Request) -> Sante:
        base_ok = request.app.state.chemin_base.exists()
        artefact = request.app.state.artefact
        derniere = None
        if base_ok:
            conn = base.connecter(request.app.state.chemin_base, lecture_seule=True)
            try:
                ligne = conn.execute("SELECT MAX(jour) FROM quotidien").fetchone()
                derniere = date.fromisoformat(ligne[0]) if ligne and ligne[0] else None
            finally:
                conn.close()
        return Sante(
            statut="ok" if base_ok and artefact is not None else "degrade",
            version=__version__,
            base_disponible=base_ok,
            modele_disponible=artefact is not None,
            modele=artefact["nom_modele"] if artefact else None,
            derniere_observation=derniere,
        )

    @app.get("/stations", response_model=list[Station], tags=["Données"], summary="Stations couvertes")
    def stations(conn: Conn) -> list[Station]:
        return [
            Station(**dict(r)) for r in conn.execute("SELECT id, nom, latitude, longitude FROM stations ORDER BY nom")
        ]

    @app.get(
        "/risque-pluie",
        response_model=RisquePluie,
        tags=["Prévision"],
        summary="Risque de pluie d'une station pour une date",
    )
    def risque_pluie(
        conn: Conn,
        artefact: Artefact,
        date_prevision: Annotated[
            date, Query(alias="date", description="Jour visé, au format AAAA-MM-JJ", examples=["2026-11-28"])
        ],
        station: CodeStation = config.STATION_PAR_DEFAUT,
    ) -> dict:
        verifier_date(date_prevision)
        try:
            return service.estimer_risque(conn, artefact, station, date_prevision)
        except service.StationInconnue:
            raise HTTPException(404, f"Station inconnue : {station}.") from None
        except LookupError as erreur:
            raise HTTPException(404, str(erreur)) from None

    @app.get(
        "/risque-pluie/region",
        response_model=list[RisquePluie],
        tags=["Prévision"],
        summary="Risque de pluie de toutes les stations pour une date",
    )
    def risque_region(
        conn: Conn,
        artefact: Artefact,
        date_prevision: Annotated[
            date, Query(alias="date", description="Jour visé, au format AAAA-MM-JJ", examples=["2026-11-28"])
        ],
    ) -> list[dict]:
        verifier_date(date_prevision)
        identifiants = [r["id"] for r in conn.execute("SELECT id FROM stations ORDER BY nom")]
        return [service.estimer_risque(conn, artefact, i, date_prevision) for i in identifiants]

    @app.get("/historique", response_model=list[Jour], tags=["Données"], summary="Pluie des derniers jours observés")
    def historique(
        conn: Conn,
        station: CodeStation = config.STATION_PAR_DEFAUT,
        jours: Annotated[int, Query(ge=1, le=90)] = 14,
    ) -> list[dict]:
        return service.historique(conn, station, jours)

    return app


app = create_app()
