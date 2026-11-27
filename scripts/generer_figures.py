"""Génère les figures de la documentation : architecture, composants, base de données,
diagramme de Gantt et résultats du modèle.

Utilisation :  python scripts/generer_figures.py
Les images sont écrites dans docs/figures. Le planning vient de scripts/planning.py et les
résultats du modèle de modeles/rapport_modele.json : aucune valeur n'est saisie à la main.
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
FIGURES = RACINE / "docs" / "figures"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import planning  # noqa: E402

COULEURS = {
    "source": "#E8EEF4",
    "traitement": "#DCEBDD",
    "stockage": "#FBEFD2",
    "service": "#DDE3F3",
    "interface": "#F3DEE3",
    "qualite": "#EDEDED",
}
BORD = "#44505C"
TEXTE = "#1E252B"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "savefig.dpi": 170})


def boite(ax, x, y, w, h, titre, lignes=(), couleur="#EEEEEE", taille=10):
    ax.add_patch(
        FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=couleur, ec=BORD, lw=1.2)
    )
    haut = y + h - 0.22
    ax.text(x + w / 2, haut, titre, ha="center", va="top", fontsize=taille, fontweight="bold", color=TEXTE)
    for i, ligne in enumerate(lignes):
        ax.text(x + w / 2, haut - 0.3 - 0.24 * i, ligne, ha="center", va="top", fontsize=taille - 1.5, color=TEXTE)


def fleche(ax, p1, p2, texte="", decalage=(0, 0.12), style="-|>", tirets=False, courbe=0.0):
    ax.add_patch(
        FancyArrowPatch(
            p1, p2, arrowstyle=style, mutation_scale=14, lw=1.4, color=BORD,
            linestyle="--" if tirets else "-", connectionstyle=f"arc3,rad={courbe}",
        )
    )
    if texte:
        ax.text((p1[0] + p2[0]) / 2 + decalage[0], (p1[1] + p2[1]) / 2 + decalage[1], texte,
                ha="center", va="bottom", fontsize=8.5, color=TEXTE)


def nouvelle_figure(largeur, hauteur):
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    ax.set_xlim(0, largeur)
    ax.set_ylim(0, hauteur)
    ax.axis("off")
    return fig, ax


def architecture():
    fig, ax = nouvelle_figure(13, 6.6)
    ax.text(6.5, 6.35, "Architecture du MVP Goutte d'eau", ha="center", fontsize=14, fontweight="bold", color=TEXTE)

    boite(ax, 0.2, 3.9, 2.1, 1.5, "Source de données", ["Météo-France", "Archive SYNOP OMM", "data.gouv.fr", "Licence Ouverte 2.0"],
          COULEURS["source"], 10)
    boite(ax, 3.3, 3.9, 2.3, 1.5, "Collecte et nettoyage", ["collecte.py", "unités, valeurs", "impossibles, doublons"],
          COULEURS["traitement"], 10)
    boite(ax, 6.3, 3.9, 2.4, 1.5, "Base SQLite", ["stations, observations,", "quotidien, climatologie,", "collectes"],
          COULEURS["stockage"], 10)
    boite(ax, 9.4, 3.9, 3.3, 1.5, "Variables et entraînement", ["features.py, modele.py", "17 variables de la veille", "comparaison de 3 modèles"],
          COULEURS["traitement"], 10)

    boite(ax, 9.4, 1.9, 3.3, 1.4, "Modèle sauvegardé", ["modele_pluie.joblib (53 Ko)", "+ rapport_modele.json"],
          COULEURS["stockage"], 10)
    boite(ax, 6.3, 1.9, 2.4, 1.4, "API FastAPI", ["service.py, api.py", "lecture seule de la base"],
          COULEURS["service"], 10)
    boite(ax, 3.2, 1.9, 2.4, 1.4, "Interface Streamlit", ["app/streamlit_app.py", "formulaire, jauge, graphique"],
          COULEURS["interface"], 10)
    boite(ax, 0.2, 1.9, 2.1, 1.4, "Utilisateur", ["agriculteur,", "navigateur web"], COULEURS["source"], 10)

    boite(ax, 0.3, 0.2, 5.3, 1.1, "Qualité et livraison", ["pytest + ruff, qualite.py (indicateurs)", "intégration continue GitHub Actions"],
          COULEURS["qualite"], 10)
    boite(ax, 6.3, 0.2, 6.4, 1.1, "Principe de repli", ["Si les données de la veille manquent ou si la date est lointaine,",
                                                       "l'API répond avec la climatologie et le dit dans la réponse."],
          COULEURS["qualite"], 10)

    fleche(ax, (2.3, 4.65), (3.3, 4.65), "télécharge", (0, 0.1))
    fleche(ax, (5.6, 4.65), (6.3, 4.65), "écriture", (0, 0.1))
    fleche(ax, (8.7, 4.65), (9.4, 4.65), "lecture", (0, 0.1))
    fleche(ax, (11.05, 3.9), (11.05, 3.3), "sauvegarde", (0.75, -0.05))
    fleche(ax, (9.4, 2.6), (8.7, 2.6), "chargement", (0, 0.1))
    fleche(ax, (7.5, 3.9), (7.5, 3.3), "lecture seule", (0.85, -0.05))
    fleche(ax, (6.3, 2.75), (5.6, 2.75), "JSON", (0, 0.1))
    fleche(ax, (5.6, 2.35), (6.3, 2.35), "requête", (0, -0.3))
    fleche(ax, (3.3, 2.75), (2.3, 2.75), "page web", (0, 0.1))
    fleche(ax, (2.3, 2.35), (3.3, 2.35), "saisie", (0, -0.3))
    fig.savefig(FIGURES / "architecture.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def composants():
    fig, ax = nouvelle_figure(13, 7.2)
    ax.text(6.5, 6.95, "Diagramme de composants : modules Python et dépendances", ha="center", fontsize=14,
            fontweight="bold", color=TEXTE)
    # niveau 4 : points d'entrée
    boite(ax, 0.4, 5.2, 2.6, 1.1, "app/streamlit_app.py", ["interface (HTTP vers l'API)"], COULEURS["interface"], 9.5)
    boite(ax, 3.6, 5.2, 2.6, 1.1, "api.py", ["FastAPI, schémas Pydantic"], COULEURS["service"], 9.5)
    boite(ax, 6.8, 5.2, 2.6, 1.1, "cli.py", ["commandes : collecter,", "entrainer, api, qualite"], COULEURS["service"], 9.5)
    boite(ax, 10.0, 5.2, 2.6, 1.1, "qualite.py", ["indicateurs et objectifs"], COULEURS["qualite"], 9.5)
    # niveau 3
    boite(ax, 3.6, 3.5, 2.6, 1.1, "service.py", ["estimer_risque, historique"], COULEURS["service"], 9.5)
    boite(ax, 6.8, 3.5, 2.6, 1.1, "modele.py", ["sélection, évaluation,", "sauvegarde du modèle"], COULEURS["traitement"], 9.5)
    boite(ax, 10.0, 3.5, 2.6, 1.1, "collecte.py", ["téléchargement, nettoyage"], COULEURS["traitement"], 9.5)
    # niveau 2
    boite(ax, 5.2, 1.8, 2.6, 1.1, "features.py", ["agrégation et variables"], COULEURS["traitement"], 9.5)
    boite(ax, 8.4, 1.8, 2.6, 1.1, "climatologie.py", ["probabilité moyenne", "par jour de l'année"], COULEURS["traitement"], 9.5)
    # niveau 1
    boite(ax, 2.0, 0.1, 2.6, 1.1, "base.py", ["schéma SQLite, lecture,", "écriture"], COULEURS["stockage"], 9.5)
    boite(ax, 6.2, 0.1, 2.6, 1.1, "config.py", ["chemins, seuils, niveaux"], COULEURS["stockage"], 9.5)

    def f(a, b, *args, **k):
        fleche(ax, a, b, *args, **k)

    f((0.4 + 2.6, 5.75), (3.6, 5.75), "HTTP", (0, 0.05), tirets=True)
    f((4.9, 5.2), (4.9, 4.6))  # api -> service
    f((5.6, 5.2), (6.9, 4.6))  # api -> modele
    f((8.1, 5.2), (8.1, 4.6))  # cli -> modele
    f((9.4, 5.45), (10.0, 5.45))  # cli -> qualite
    f((9.2, 5.2), (10.3, 4.6))  # cli -> collecte
    f((5.2, 3.5), (6.0, 2.9))  # service -> features
    f((10.4, 3.5), (7.2, 2.9))  # collecte -> features
    f((7.4, 3.5), (6.9, 2.9))  # modele -> features
    f((8.7, 3.5), (9.3, 2.9))  # modele -> climatologie
    f((5.2, 2.1), (4.0, 1.2))  # features -> base
    f((3.8, 3.5), (3.3, 1.2), courbe=0.18)  # service -> base
    f((6.9, 1.8), (7.0, 1.2))  # features -> config
    f((9.7, 1.8), (8.5, 1.2))  # climatologie -> config
    f((11.3, 6.3), (5.2, 6.3), tirets=True, courbe=0.12)  # qualite -> api (import tardif)
    ax.text(9.6, 1.55, "Lecture : une flèche va d'un module vers le module\ndont il dépend. Tous les modules utilisent config.py.\ncollecte, modele, service, features et qualite lisent\nou écrivent aussi via base.py.\nTirets : lien à l'exécution (HTTP, ou import tardif).",
            fontsize=8.3, va="top", color=TEXTE)
    fig.savefig(FIGURES / "composants.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def base_de_donnees():
    fig, ax = nouvelle_figure(13, 6.8)
    ax.text(6.5, 6.55, "Schéma de la base SQLite", ha="center", fontsize=14, fontweight="bold", color=TEXTE)
    tables = {
        "stations": (0.4, 3.9, 2.8, ["id (clé)", "nom", "latitude", "longitude"]),
        "observations": (4.6, 3.3, 3.2, ["station_id + instant (clé)", "pmer_hpa, tend_hpa", "t_c, td_c, u_pct", "ff_ms, rr3_mm"]),
        "quotidien": (9.6, 3.0, 3.2, ["station_id + jour (clé)", "nb_obs, nb_rr3", "t_moy / t_max / t_min", "écart au point de rosée",
                                     "pression, humidité, vent", "pluie_mm, pluie (0 ou 1)"]),
        "climatologie": (4.6, 0.4, 3.2, ["station_id + jour_annee (clé)", "proba_pluie", "nb_jours"]),
        "collectes": (0.4, 0.9, 2.8, ["annee (clé)", "date_collecte", "nb_lignes"]),
    }
    for nom, (x, y, w, champs) in tables.items():
        h = 0.65 + 0.32 * len(champs)
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06", fc="#FFFFFF", ec=BORD, lw=1.3))
        ax.add_patch(FancyBboxPatch((x, y + h - 0.5), w, 0.5, boxstyle="round,pad=0.02,rounding_size=0.06",
                                    fc=COULEURS["stockage"], ec=BORD, lw=1.3))
        ax.text(x + w / 2, y + h - 0.25, nom, ha="center", va="center", fontweight="bold", fontsize=10.5, color=TEXTE)
        for i, champ in enumerate(champs):
            ax.text(x + 0.15, y + h - 0.75 - 0.32 * i, champ, va="center", fontsize=9, color=TEXTE)
    fleche(ax, (4.6, 4.5), (3.2, 4.8), "station_id", (0, 0.05), style="-|>")
    fleche(ax, (9.6, 4.6), (7.8, 4.6), "calculée depuis", (0, 0.1), style="-|>", tirets=True)
    fleche(ax, (9.6, 5.45), (3.2, 5.45), "station_id", (0, 0.05), style="-|>")
    fleche(ax, (10.2, 3.0), (7.8, 1.6), "calculée depuis", (0.8, 0.3), style="-|>", tirets=True)
    fleche(ax, (4.6, 1.5), (2.2, 3.9), "station_id", (-0.5, 0.2), style="-|>", courbe=-0.1)
    ax.text(9.6, 1.8, "Les flèches pleines sont des clés étrangères.\nLes flèches en tirets indiquent d'où viennent\nles données calculées.",
            fontsize=8.5, va="top", color=TEXTE)
    fig.savefig(FIGURES / "base_de_donnees.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def gantt():
    taches = planning.TACHES
    phases = list(dict.fromkeys(t[2] for t in taches))
    palette = ["#4C78A8", "#59A14F", "#B6992D", "#9C755F", "#E15759", "#76B7B2", "#B07AA1", "#F28E2B", "#8CD17D", "#6B6B6B"]
    couleur = {p: palette[i % len(palette)] for i, p in enumerate(phases)}
    fig, ax = plt.subplots(figsize=(13, 8.2))
    for i, t in enumerate(taches):
        ax.barh(i, t[4], left=t[3] - 1, color=couleur[t[2]], edgecolor="white", height=0.7)
    ax.set_yticks(range(len(taches)))
    ax.set_yticklabels([f"{t[0]}  {t[1]}" for t in taches], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(0, planning.SEMAINES_PROJET)
    ax.set_xticks(range(0, planning.SEMAINES_PROJET + 1, 2))
    ax.set_xlabel("Semaines depuis le lancement")
    ax.axvline(planning.SEMAINES_MVP, color="#B22222", lw=1.6, ls="--")
    ax.text(planning.SEMAINES_MVP + 0.2, -0.9, "Fin du MVP (semaine 10)", color="#B22222", fontsize=9, va="bottom")
    for s in range(0, planning.SEMAINES_PROJET, 2):
        ax.axvspan(s, s + 2, color="#F4F4F4" if (s // 2) % 2 == 0 else "white", zorder=0)
    ax.set_title("Planning du projet : sprints de 2 semaines, MVP puis industrialisation", fontsize=13, fontweight="bold", loc="left")
    handles = [plt.Rectangle((0, 0), 1, 1, color=couleur[p]) for p in phases]
    ax.legend(handles, phases, ncol=5, loc="upper center", bbox_to_anchor=(0.4, -0.08), frameon=False, fontsize=8.5)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.savefig(FIGURES / "gantt.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def budget_roles():
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    b = planning.budget("Projet")
    roles = list(planning.ROLES)
    jours = [b["par_role"][r] for r in roles]
    cout = [b["par_role"][r] * planning.ROLES[r][1] / 1000 for r in roles]
    barres = ax.bar(roles, cout, color="#4C78A8")
    for rect, j in zip(barres, jours, strict=True):
        ax.text(rect.get_x() + rect.get_width() / 2, rect.get_height() + 1, f"{j} j", ha="center", fontsize=9)
    ax.set_ylabel("Coût du personnel (k€)")
    ax.set_title("Coût du personnel par rôle, projet complet", fontsize=12, fontweight="bold", loc="left")
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.savefig(FIGURES / "budget_par_role.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def resultats_modele():
    rapport = json.loads((RACINE / "modeles" / "rapport_modele.json").read_text(encoding="utf-8"))

    # 1. comparaison sur l'année de test
    test = rapport["test"]
    lignes = {"Climatologie": test["reperes"]["climatologie"], "Persistance": test["reperes"]["persistance"]}
    lignes.update(test["tous_les_modeles"])
    noms = list(lignes)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    couleurs = ["#BBBBBB", "#BBBBBB"] + ["#4C78A8"] * (len(noms) - 2)
    for ax, cle, titre in ((axes[0], "auc", "AUC (plus haut = mieux)"), (axes[1], "brier", "Erreur de Brier (plus bas = mieux)")):
        valeurs = [lignes[n][cle] for n in noms]
        ax.barh(noms, valeurs, color=couleurs)
        for i, v in enumerate(valeurs):
            ax.text(v + 0.005, i, f"{v:.3f}", va="center", fontsize=9)
        ax.invert_yaxis()
        ax.set_title(titre, fontsize=11, fontweight="bold", loc="left")
        ax.set_xlim(0, max(valeurs) * 1.15)
        for cote in ("top", "right"):
            ax.spines[cote].set_visible(False)
    axes[1].set_yticklabels([])
    fig.suptitle(f"Comparaison sur l'année de test {rapport['periodes']['test']}", fontsize=12, fontweight="bold", x=0.02, ha="left")
    fig.savefig(FIGURES / "comparaison_modeles.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # 2. calibration
    cal = [c for c in rapport["calibration_test"] if c["n"] > 0]
    fig, ax = plt.subplots(figsize=(5.6, 5.2))
    ax.plot([0, 1], [0, 1], color="#999999", ls="--", label="calibration parfaite")
    ax.plot([c["proba_moyenne"] for c in cal], [c["frequence"] for c in cal], "o-", color="#4C78A8", label="modèle")
    for c in cal:
        ax.annotate(f"n={c['n']}", (c["proba_moyenne"], c["frequence"]), textcoords="offset points", xytext=(6, -12), fontsize=7.5)
    ax.set_xlabel("Probabilité annoncée (moyenne par tranche)")
    ax.set_ylabel("Fréquence de pluie observée")
    ax.set_title("Calibration sur l'année de test", fontsize=12, fontweight="bold", loc="left")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, loc="upper left")
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.savefig(FIGURES / "calibration.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # 3. importance des variables
    imp = sorted(rapport["importance_variables"], key=lambda d: d["importance"], reverse=True)[:10]
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    ax.barh([d["variable"] for d in imp], [d["importance"] for d in imp], color="#4C78A8")
    ax.invert_yaxis()
    ax.set_xlabel("Hausse de l'erreur de Brier quand la variable est mélangée")
    ax.set_title("Dix variables les plus utiles au modèle", fontsize=12, fontweight="bold", loc="left")
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    fig.savefig(FIGURES / "importance_variables.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    architecture()
    composants()
    base_de_donnees()
    gantt()
    budget_roles()
    resultats_modele()
    print("Figures écrites dans", FIGURES)
