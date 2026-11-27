"""Ligne de commande :  python -m goutte_deau <commande>

Commandes : collecter, entrainer, initialiser, api, qualite, resume.
"""

from __future__ import annotations

import argparse
import json
import logging

from . import base, collecte, config, modele, qualite


def _collecter(args) -> None:
    conn = base.connecter()
    bilan = collecte.collecter(conn, annees=args.annees, forcer=args.forcer)
    print(json.dumps(bilan, ensure_ascii=False, indent=2, default=str))


def _entrainer(_args) -> None:
    conn = base.connecter()
    rapport = modele.entrainer(conn)
    test = rapport["test"]["modele"]
    print(f"Modèle retenu : {rapport['modele_retenu']}")
    print(
        f"Test {rapport['periodes']['test']} : AUC {test['auc']:.3f} | Brier {test['brier']:.3f} | "
        f"gain sur la climatologie {test['bss'] * 100:.1f} %"
    )
    print(
        f"Modèle enregistré : {config.CHEMIN_MODELE} ({rapport['taille_modele_ko']} Ko, "
        f"entraînement {rapport['duree_totale_s']} s)"
    )


def _initialiser(args) -> None:
    """Prépare tout ce qu'il faut pour lancer l'API : collecte puis entraînement si nécessaire."""
    if not config.CHEMIN_BASE.exists() or args.forcer:
        _collecter(argparse.Namespace(annees=None, forcer=False))
    if not config.CHEMIN_MODELE.exists() or args.forcer:
        _entrainer(args)
    print("Prêt. Lancer l'API avec :  python -m goutte_deau api")


def _api(args) -> None:
    import uvicorn

    uvicorn.run("goutte_deau.api:app", host=args.hote, port=args.port, reload=False)


def _qualite(_args) -> None:
    sortie = config.RACINE / "docs" / "rapport_qualite.json"
    rapport = qualite.bilan(sortie=sortie)
    print(qualite.afficher(rapport))
    print()
    print(f"Rapport enregistré : {sortie}")


def _resume(_args) -> None:
    conn = base.connecter(lecture_seule=True)
    print(json.dumps(base.resume_base(conn), ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> None:
    parseur = argparse.ArgumentParser(prog="goutte_deau", description="MVP Goutte d'eau")
    sous = parseur.add_subparsers(dest="commande", required=True)

    c = sous.add_parser("collecter", help="Télécharge, nettoie et enregistre les observations")
    c.add_argument("--annees", type=int, nargs="+", help="Années à collecter (défaut : toutes depuis 2021)")
    c.add_argument("--forcer", action="store_true", help="Retélécharge même si le fichier existe")
    c.set_defaults(fonction=_collecter)

    sous.add_parser("entrainer", help="Sélectionne, évalue, entraîne et sauvegarde le modèle").set_defaults(
        fonction=_entrainer
    )

    i = sous.add_parser("initialiser", help="Collecte puis entraîne si la base ou le modèle manquent")
    i.add_argument("--forcer", action="store_true")
    i.set_defaults(fonction=_initialiser)

    a = sous.add_parser("api", help="Lance l'API")
    a.add_argument("--hote", default="127.0.0.1")
    a.add_argument("--port", type=int, default=8000)
    a.set_defaults(fonction=_api)

    sous.add_parser("qualite", help="Mesure les indicateurs qualité et les compare aux objectifs").set_defaults(
        fonction=_qualite
    )

    sous.add_parser("resume", help="Affiche le contenu de la base").set_defaults(fonction=_resume)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = parseur.parse_args(argv)
    args.fonction(args)


if __name__ == "__main__":
    main()
