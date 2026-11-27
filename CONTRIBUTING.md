# Contribuer

## Mise en place

Voir le README pour l'installation. Vérifier que tout passe avant de commencer :

```powershell
pytest --cov
ruff check .
```

## Façon de travailler

1. Créer un ticket (modèles fournis) avec des critères d'acceptation.
2. Créer une branche à partir de `main` : `feature/court-nom` ou `fix/court-nom`.
3. Écrire le test avant ou avec le code. Un test par comportement ajouté ou corrigé.
4. Garder les commits petits, avec un message qui dit ce qui change et pourquoi.
5. Ouvrir une pull request avec le modèle fourni. L'intégration continue doit passer (ruff, tests,
   couverture d'au moins 90 %). Une autre personne relit avant la fusion.

## Règles du code

- Pas d'accès à Internet dans les tests : les tests utilisent des données synthétiques
  (`tests/conftest.py`). Un test qui télécharge de vraies données porte le marqueur `reseau`.
- Requêtes SQL toujours paramétrées (jamais de texte de l'utilisateur dans la requête).
- Une variable du modèle ne doit utiliser que des mesures de la veille et des jours précédents.
  Toute nouvelle variable est justifiée dans la pull request.
- Si le modèle change, comparer le nouveau et l'ancien sur l'année de test et dire si le gain
  justifie le coût (durée d'entraînement, taille).
- Interface : respecter docs/ACCESSIBILITE.md.
