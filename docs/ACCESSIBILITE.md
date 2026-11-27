# Accessibilité de l'interface

Le MVP n'est pas l'interface finale. Ce document fixe les règles à respecter pour l'interface
complète (tâche T20 du planning) et indique ce que le MVP fait déjà.

## Référentiel

En France, le référentiel de contrôle est le RGAA (version 4.1), qui reprend les critères
internationaux WCAG 2.1 niveau AA. Dire si l'obligation légale s'applique au client dépend de son
statut (service public ou non) : à faire confirmer par le client. Même sans obligation, viser le
niveau AA est un bon objectif : il aide aussi les utilisateurs en plein soleil, sur un petit
écran ou avec des gants, ce qui est fréquent pour des agriculteurs.

## Règles à respecter dans l'interface complète

| Domaine | Règle | Critère WCAG |
|---|---|---|
| Alternatives | tout graphique a une alternative textuelle ou un tableau équivalent | 1.1.1 |
| Couleurs | l'information ne passe jamais par la couleur seule (le niveau de risque est écrit en toutes lettres) | 1.4.1 |
| Contrastes | texte courant : 4,5 pour 1 au moins ; grand texte et éléments d'interface : 3 pour 1 | 1.4.3, 1.4.11 |
| Taille | texte agrandissable à 200 % sans perte d'information ; page utilisable à 320 px de large sans défilement horizontal | 1.4.4, 1.4.10 |
| Clavier | toute action possible sans souris, ordre de tabulation logique, focus visible | 2.1.1, 2.4.3, 2.4.7 |
| Formulaires | chaque champ a un libellé visible relié au champ ; erreurs décrites en texte avec la façon de corriger | 1.3.1, 3.3.1, 3.3.2 |
| Structure | langue de la page déclarée, titre de page unique, titres hiérarchisés, repères (en-tête, contenu, pied) | 3.1.1, 2.4.2, 1.3.1 |
| Messages dynamiques | un résultat qui apparaît après un clic est annoncé aux lecteurs d'écran | 4.1.3 |
| Mouvement | pas d'animation automatique ni de contenu clignotant ; durée de session non limitée | 2.2.2, 2.3.1 |
| Cartes | si une carte est utilisée, la même information existe en liste ou en tableau | 1.1.1 |
| Compréhension | langage simple, probabilités accompagnées d'un niveau en mots, unités écrites | 3.1.5 |
| Sobriété | pages légères : bénéfique aussi aux connexions faibles des zones rurales | (bonne pratique) |

## Ce que fait déjà le MVP

- Le niveau de risque est écrit (« faible », « modéré », « élevé ») en plus du pourcentage et de la jauge.
- Le graphique de pluie a un tableau équivalent dans un bloc dépliable.
- Les champs du formulaire ont des libellés textuels.
- La fiabilité de la réponse et l'avertissement sont affichés en texte.

## Ce que le MVP ne garantit pas

L'interface est faite avec Streamlit, qui laisse peu de contrôle sur le code HTML produit :
contrastes, ordre du focus, annonce des messages aux lecteurs d'écran. **Aucun test
d'accessibilité n'a été réalisé sur le MVP.** Pour l'interface complète, deux options :
conserver Streamlit en vérifiant chaque critère, ou passer à une interface web classique où le
code HTML est maîtrisé. La décision doit se prendre au début de la tâche T20, après un test sur
un prototype.

## Méthode de contrôle prévue

1. Outils automatiques (par exemple axe ou Lighthouse) à chaque pull request. Ils ne détectent
   qu'une partie des problèmes, ils ne suffisent pas.
2. Contrôle manuel d'une grille de critères à chaque sprint de l'interface complète.
3. Tests avec un lecteur d'écran (NVDA sous Windows, VoiceOver sous macOS et iOS) et au clavier seul.
4. Test avec de vrais utilisateurs lors du pilote (tâche T22).
5. Audit externe avant la mise en service (3 000 € prévus au budget) et rédaction de la
   déclaration d'accessibilité si elle est exigée.
