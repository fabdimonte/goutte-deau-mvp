"""Modèle : comparaison de modèles légers, évaluation honnête, entraînement final et sauvegarde.

Démarche en trois temps, toujours dans l'ordre chronologique (jamais de mélange aléatoire des
dates, qui rendrait le résultat trop optimiste) :

1. Sélection : apprentissage sur les années < validation, mesure sur l'année de validation.
2. Évaluation : le modèle retenu est réentraîné sur les années < test et mesuré sur l'année de
   test, qu'il n'a jamais vue. C'est ce résultat qui est annoncé.
3. Production : réentraînement sur toutes les années complètes, puis suivi sur les données
   plus récentes encore (année en cours).

Aucun apprentissage profond : trois modèles classiques qui s'entraînent en quelques secondes
sur un ordinateur ordinaire, ce qui limite la consommation d'énergie.
"""

from __future__ import annotations

import json
import platform
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from . import __version__, base, climatologie, config, features

ALEA = 42
SEUIL_DECISION = 0.5


# --------------------------------------------------------------------------- données
def preparer_jeu(conn) -> pd.DataFrame:
    """Jeu d'apprentissage : une ligne par station et par jour, avec la cible « pluie »."""
    quotidien = base.lire_quotidien(conn)
    stations = base.lire_stations(conn)
    jeu = features.construire_variables(quotidien, stations)
    jeu = jeu.dropna(subset=["pluie"])
    # Sans données exploitables la veille, l'API répond par la climatologie : on ne les apprend pas.
    jeu = jeu[jeu["nb_obs_j1"].fillna(0) >= 6].copy()
    jeu["pluie"] = jeu["pluie"].astype(int)
    jeu["annee"] = jeu["jour"].dt.year
    return jeu.reset_index(drop=True)


def definir_periodes(jeu: pd.DataFrame) -> dict:
    """Années de validation et de test : les deux dernières années complètes.

    Une année est complète si ses données couvrent tout le calendrier (début janvier à fin
    décembre) : l'année en cours, encore inachevée, sert au suivi du modèle et non à son test.
    """
    bornes = jeu.groupby("annee")["jour"].agg(["min", "max"])
    completes = [
        int(a)
        for a, ligne in bornes.iterrows()
        if ligne["min"] <= pd.Timestamp(year=a, month=1, day=7)
        and ligne["max"] >= pd.Timestamp(year=a, month=12, day=24)
    ]
    if len(completes) < 3:
        raise ValueError("Il faut au moins trois années complètes pour sélectionner et évaluer un modèle.")
    return {"completes": completes, "validation": completes[-2], "test": completes[-1]}


# --------------------------------------------------------------------------- modèles
def candidats() -> dict[str, Pipeline]:
    """Trois modèles classiques, du plus simple au plus puissant."""
    return {
        "Régression logistique": Pipeline(
            [
                ("imputation", SimpleImputer(strategy="median")),
                ("echelle", StandardScaler()),
                ("modele", LogisticRegression(C=0.5, max_iter=1000)),
            ]
        ),
        "Forêt aléatoire": Pipeline(
            [
                ("imputation", SimpleImputer(strategy="median")),
                (
                    "modele",
                    RandomForestClassifier(
                        n_estimators=150, max_depth=8, min_samples_leaf=15, random_state=ALEA, n_jobs=1
                    ),
                ),
            ]
        ),
        "Gradient boosting": Pipeline(
            [
                (
                    "modele",
                    HistGradientBoostingClassifier(
                        max_iter=150,
                        learning_rate=0.05,
                        max_depth=3,
                        min_samples_leaf=40,
                        l2_regularization=1.0,
                        random_state=ALEA,
                    ),
                ),
            ]
        ),
    }


# --------------------------------------------------------------------------- mesures
def calibration(y, p, nb_classes: int = 10) -> list[dict]:
    """Compare la probabilité annoncée à la fréquence réellement observée, par tranche."""
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    bornes = np.linspace(0, 1, nb_classes + 1)
    classes = np.clip(np.digitize(p, bornes[1:-1]), 0, nb_classes - 1)
    tranches = []
    for k in range(nb_classes):
        masque = classes == k
        if masque.any():
            tranches.append(
                {
                    "de": round(float(bornes[k]), 2),
                    "a": round(float(bornes[k + 1]), 2),
                    "proba_moyenne": float(p[masque].mean()),
                    "frequence": float(y[masque].mean()),
                    "n": int(masque.sum()),
                }
            )
    return tranches


def erreur_de_calibration(tranches: list[dict]) -> float:
    total = sum(t["n"] for t in tranches)
    return float(sum(abs(t["proba_moyenne"] - t["frequence"]) * t["n"] for t in tranches) / total)


def metriques(y, p, p_ref=None) -> dict:
    """Indicateurs d'un modèle probabiliste. p_ref : probabilités de la climatologie."""
    y = np.asarray(y, dtype=int)
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    classe = (p >= SEUIL_DECISION).astype(int)
    tranches = calibration(y, p)
    sortie = {
        "n": int(len(y)),
        "taux_pluie": float(y.mean()),
        "auc": float(roc_auc_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, p)),
        "exactitude": float(accuracy_score(y, classe)),
        "precision": float(precision_score(y, classe, zero_division=0)),
        "rappel": float(recall_score(y, classe, zero_division=0)),
        "f1": float(f1_score(y, classe, zero_division=0)),
        "ece": erreur_de_calibration(tranches),
    }
    if p_ref is not None:
        ref = np.asarray(p_ref, dtype=float)
        ref = np.where(np.isnan(ref), y.mean(), ref)
        brier_ref = float(brier_score_loss(y, ref))
        sortie["brier_climatologie"] = brier_ref
        sortie["bss"] = float(1 - sortie["brier"] / brier_ref)  # gain par rapport à la climatologie
    return sortie


def probabilites_persistance(train: pd.DataFrame, cible: pd.DataFrame) -> np.ndarray:
    """Repère simple : probabilité de pluie sachant s'il a plu la veille."""
    seuil = config.SEUIL_PLUIE_MM

    def etat(df):
        return (df["pluie_mm_j1"] >= seuil).astype(float).where(df["pluie_mm_j1"].notna())

    table = train.assign(e=etat(train)).groupby("e")["pluie"].mean()
    defaut = float(train["pluie"].mean())
    return etat(cible).map(table).fillna(defaut).to_numpy()


def _evaluer(modele, train: pd.DataFrame, cible: pd.DataFrame) -> tuple[dict, np.ndarray, dict]:
    """Entraîne sur train, mesure sur cible, et compare à deux repères (climatologie, persistance)."""
    clim = climatologie.calculer_climatologie(train[["station_id", "jour", "pluie"]])
    p_clim = climatologie.ajouter_climatologie(cible, clim).to_numpy()
    p = clone(modele).fit(train[features.VARIABLES], train["pluie"]).predict_proba(cible[features.VARIABLES])[:, 1]
    repere = {
        "climatologie": metriques(cible["pluie"], np.where(np.isnan(p_clim), train["pluie"].mean(), p_clim), p_clim),
        "persistance": metriques(cible["pluie"], probabilites_persistance(train, cible), p_clim),
    }
    return metriques(cible["pluie"], p, p_clim), p, repere


# --------------------------------------------------------------------------- orchestration
def entrainer(conn, chemin_modele: Path | None = None, chemin_rapport: Path | None = None) -> dict:
    """Sélectionne, évalue, entraîne le modèle final et sauvegarde le modèle et son rapport."""
    chemin_modele = Path(chemin_modele or config.CHEMIN_MODELE)
    chemin_rapport = Path(chemin_rapport or chemin_modele.with_name("rapport_modele.json"))
    debut = time.perf_counter()

    jeu = preparer_jeu(conn)
    periodes = definir_periodes(jeu)
    annee_val, annee_test = periodes["validation"], periodes["test"]

    # 1. Sélection sur l'année de validation
    train_sel, val = jeu[jeu["annee"] < annee_val], jeu[jeu["annee"] == annee_val]
    selection = {}
    for nom, modele in candidats().items():
        t0 = time.perf_counter()
        resultat, _, _ = _evaluer(modele, train_sel, val)
        resultat["duree_s"] = round(time.perf_counter() - t0, 2)
        selection[nom] = resultat
    choix = min(selection, key=lambda nom: selection[nom]["brier"])

    # 2. Évaluation sur l'année de test, jamais utilisée pour choisir
    train_eval, test = jeu[jeu["annee"] < annee_test], jeu[jeu["annee"] == annee_test]
    resultats_test = {}
    reperes = {}
    probas_choix = None
    for nom, modele in candidats().items():
        resultat, p, reperes = _evaluer(modele, train_eval, test)
        resultats_test[nom] = resultat
        if nom == choix:
            probas_choix = p
    modele_eval = clone(candidats()[choix]).fit(train_eval[features.VARIABLES], train_eval["pluie"])
    importances = permutation_importance(
        modele_eval,
        test[features.VARIABLES],
        test["pluie"],
        scoring="neg_brier_score",
        n_repeats=5,
        random_state=ALEA,
        n_jobs=1,
    )
    importance = sorted(
        (
            {"variable": v, "importance": float(m)}
            for v, m in zip(features.VARIABLES, importances.importances_mean, strict=True)
        ),
        key=lambda d: d["importance"],
        reverse=True,
    )

    # 3. Modèle de production : toutes les années complètes, puis suivi sur les années plus récentes
    t_final = time.perf_counter()
    train_prod = jeu[jeu["annee"] <= annee_test]
    modele_final = clone(candidats()[choix]).fit(train_prod[features.VARIABLES], train_prod["pluie"])
    duree_final = time.perf_counter() - t_final

    suivi = None
    recent = jeu[jeu["annee"] > annee_test]
    if len(recent) >= 100 and recent["pluie"].nunique() == 2:
        clim_prod = climatologie.calculer_climatologie(train_prod[["station_id", "jour", "pluie"]])
        p_recent = modele_final.predict_proba(recent[features.VARIABLES])[:, 1]
        p_clim = climatologie.ajouter_climatologie(recent, clim_prod).to_numpy()
        suivi = {
            "annees": sorted(int(a) for a in recent["annee"].unique()),
            "du": recent["jour"].min().strftime("%Y-%m-%d"),
            "au": recent["jour"].max().strftime("%Y-%m-%d"),
            **metriques(recent["pluie"], p_recent, p_clim),
        }

    duree_totale = time.perf_counter() - debut
    rapport = {
        "version": __version__,
        "date_entrainement": datetime.now().isoformat(timespec="seconds"),
        "modele_retenu": choix,
        "periodes": periodes,
        "nb_variables": len(features.VARIABLES),
        "nb_lignes_apprentissage": int(len(train_prod)),
        "selection": selection,
        "test": {"modele": resultats_test[choix], "tous_les_modeles": resultats_test, "reperes": reperes},
        "suivi_donnees_recentes": suivi,
        "importance_variables": importance,
        "calibration_test": calibration(test["pluie"], probas_choix),
        "duree_entrainement_final_s": round(duree_final, 2),
        "duree_totale_s": round(duree_totale, 2),
    }

    artefact = {
        "modele": modele_final,
        "nom_modele": choix,
        "variables": list(features.VARIABLES),
        "version": __version__,
        "date_entrainement": rapport["date_entrainement"],
        "periode_apprentissage": [
            train_prod["jour"].min().strftime("%Y-%m-%d"),
            train_prod["jour"].max().strftime("%Y-%m-%d"),
        ],
        "seuil_pluie_mm": config.SEUIL_PLUIE_MM,
        "metriques_test": resultats_test[choix],
        "versions": {"scikit-learn": sklearn.__version__, "python": platform.python_version()},
    }
    chemin_modele.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artefact, chemin_modele, compress=3)
    rapport["taille_modele_ko"] = round(chemin_modele.stat().st_size / 1024, 1)
    chemin_rapport.write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    return rapport


def charger(chemin: Path | None = None) -> dict:
    """Recharge le modèle sauvegardé (ainsi que ses métadonnées)."""
    return joblib.load(Path(chemin or config.CHEMIN_MODELE))
