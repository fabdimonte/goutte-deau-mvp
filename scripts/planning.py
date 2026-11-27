"""Planning du projet complet et budget prévisionnel, calculés à partir de la même liste de tâches.

Le budget découle du planning : charge (jours-personnes) x coût journalier de chaque rôle, plus
quelques frais hors personnel. Tous les montants sont des hypothèses de travail, à faire valider
par la direction financière (voir docs/PLANIFICATION.md).

Utilisation :  python scripts/planning.py      (écrit docs/planning_taches.csv et docs/budget_previsionnel.csv)
"""

import csv
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"

# Rôle : (intitulé, coût journalier chargé en euros). Hypothèses internes.
ROLES = {
    "CP": ("Chef de projet / Product Owner", 600),
    "DS": ("Data scientist", 550),
    "DE": ("Data engineer", 520),
    "DEV": ("Développeur back-end", 500),
    "UX": ("Designer UX/UI et développeur front-end", 480),
    "OPS": ("DevOps", 540),
    "ACC": ("Expert accessibilité et éco-conception (temps partiel)", 500),
}

# Sprints de 2 semaines. Le MVP couvre les semaines 1 à 10 (5 sprints), le projet complet 26 semaines.
SEMAINES_MVP = 10
SEMAINES_PROJET = 26

# id, nom, phase, semaine de début, durée (semaines), charges {rôle: jours-personnes}
TACHES = [
    ("T01", "Lancement, charte de projet, choix de la méthode", "Cadrage", 1, 1, {"CP": 3, "DS": 1, "DE": 1, "DEV": 1}),
    ("T02", "Outils collaboratifs : dépôt, tableau, intégration continue", "Cadrage", 1, 2, {"OPS": 3, "CP": 2, "DEV": 1}),
    ("T03", "Architecture : diagrammes d'architecture et de composants", "Architecture", 2, 2, {"DEV": 3, "OPS": 2, "CP": 1}),
    ("T04", "Identification et analyse des données météo pertinentes", "Données", 2, 2, {"DS": 4, "DE": 3}),
    ("T05", "Collecte et nettoyage des observations", "Données", 3, 2, {"DE": 6, "DEV": 2}),
    ("T06", "Base de données, tables quotidiennes et climatologie", "Données", 4, 2, {"DE": 5, "DEV": 2}),
    ("T07", "Variables, repères de comparaison (climatologie, persistance)", "Modèle", 5, 2, {"DS": 6}),
    ("T08", "Entraînement, sélection et évaluation du modèle", "Modèle", 6, 3, {"DS": 8}),
    ("T09", "Contrôle de la calibration et du suivi du modèle", "Modèle", 8, 1, {"DS": 3, "CP": 1}),
    ("T10", "API FastAPI : prévision, stations, historique", "API", 7, 2, {"DEV": 7, "OPS": 1}),
    ("T11", "Tests automatiques et intégration continue", "API", 7, 3, {"DEV": 5, "OPS": 2}),
    ("T12", "Interface Streamlit de démonstration", "Interface", 8, 2, {"UX": 6, "DEV": 2}),
    ("T13", "Règles d'accessibilité et premier contrôle", "Interface", 9, 2, {"ACC": 3, "UX": 2}),
    ("T14", "Documentation du dépôt et document explicatif", "Recette", 9, 2, {"DS": 2, "DEV": 2, "CP": 3}),
    ("T15", "Étude d'éco-responsabilité et d'hébergement", "Recette", 9, 2, {"OPS": 3, "ACC": 2}),
    ("T16", "Recette du MVP et revue avec France Météo", "Recette", 10, 1, {"CP": 2, "DS": 1, "DEV": 1, "UX": 1}),
    ("T17", "Extension à toutes les régions, collecte planifiée", "Industrialisation", 11, 4, {"DE": 12, "OPS": 4}),
    ("T18", "Intégration des capteurs IoT (flux temps réel)", "Industrialisation", 12, 8, {"DE": 20, "DEV": 10, "OPS": 5}),
    ("T19", "Modèle amélioré : prévisions de J+1 à J+7, réentraînement planifié", "Industrialisation", 13, 6, {"DS": 25}),
    ("T20", "Interface complète et accessible (RGAA)", "Interface complète", 15, 8, {"UX": 25, "DEV": 10, "ACC": 8}),
    ("T21", "Sécurité, hébergement responsable, mise en production", "Mise en service", 20, 5, {"OPS": 12, "DEV": 5, "CP": 2}),
    ("T22", "Pilote avec des agriculteurs et recueil des retours", "Mise en service", 23, 3, {"CP": 5, "UX": 3, "DS": 3}),
    ("T23", "Bilan, formation des utilisateurs, mise en service", "Mise en service", 26, 1, {"CP": 3, "DS": 1, "DEV": 1, "UX": 1}),
]

# Frais hors personnel : (libellé, montant en euros, tâches concernées, périmètre). Hypothèses.
FRAIS = [
    ("Hébergement de la machine virtuelle du MVP (3 mois)", 30, "MVP"),
    ("Forfait d'équipe sur la plateforme de dépôt (abonnement payant, 6 mois)", 170, "Projet"),
    ("Capteurs IoT pour le pilote (10 capteurs)", 1500, "Projet"),
    ("Audit d'accessibilité externe (RGAA)", 3000, "Projet"),
    ("Formation de l'équipe à l'éco-conception et à l'accessibilité", 2000, "Projet"),
    ("Hébergement de production (12 mois)", 300, "Projet"),
]
TAUX_IMPREVUS = {"MVP": 0.10, "Projet": 0.15}


def charge_jours(tache) -> int:
    return sum(tache[5].values())


def cout_personnel(tache) -> int:
    return sum(jours * ROLES[role][1] for role, jours in tache[5].items())


def budget(perimetre: str) -> dict:
    """Budget du MVP (tâches T01 à T16) ou du projet complet (T01 à T23)."""
    taches = [t for t in TACHES if perimetre == "Projet" or t[3] + t[4] - 1 <= SEMAINES_MVP]
    personnel = sum(cout_personnel(t) for t in taches)
    frais = sum(montant for _, montant, p in FRAIS if p == "MVP" or perimetre == "Projet")
    # Le MVP n'inclut pas les frais réservés au projet complet ; le projet complet inclut tout.
    if perimetre == "MVP":
        frais = sum(montant for _, montant, p in FRAIS if p == "MVP")
    sous_total = personnel + frais
    imprevus = round(sous_total * TAUX_IMPREVUS[perimetre])
    par_role = {r: sum(t[5].get(r, 0) for t in taches) for r in ROLES}
    return {
        "perimetre": perimetre,
        "taches": len(taches),
        "jours": sum(charge_jours(t) for t in taches),
        "personnel": personnel,
        "frais": frais,
        "imprevus": imprevus,
        "total": sous_total + imprevus,
        "par_role": par_role,
    }


def par_phase() -> dict:
    sortie = {}
    for t in TACHES:
        phase = sortie.setdefault(t[2], {"jours": 0, "cout": 0, "debut": t[3], "fin": t[3] + t[4] - 1})
        phase["jours"] += charge_jours(t)
        phase["cout"] += cout_personnel(t)
        phase["debut"] = min(phase["debut"], t[3])
        phase["fin"] = max(phase["fin"], t[3] + t[4] - 1)
    return sortie


def ecrire_csv() -> None:
    DOCS.mkdir(exist_ok=True)
    with open(DOCS / "planning_taches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "tache", "phase", "semaine_debut", "semaine_fin", "jours_personnes", "cout_personnel_eur"])
        for t in TACHES:
            w.writerow([t[0], t[1], t[2], t[3], t[3] + t[4] - 1, charge_jours(t), cout_personnel(t)])
    with open(DOCS / "budget_previsionnel.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["perimetre", "jours_personnes", "personnel_eur", "frais_eur", "imprevus_eur", "total_eur"])
        for p in ("MVP", "Projet"):
            b = budget(p)
            w.writerow([p, b["jours"], b["personnel"], b["frais"], b["imprevus"], b["total"]])


if __name__ == "__main__":
    ecrire_csv()
    for p in ("MVP", "Projet"):
        b = budget(p)
        print(p, {k: v for k, v in b.items() if k != "par_role"}, b["par_role"])
    for nom, v in par_phase().items():
        print(f"{nom:20s} S{v['debut']}-S{v['fin']}  {v['jours']:3d} j  {v['cout']:7d} EUR")
