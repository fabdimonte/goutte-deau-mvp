# Éco-responsabilité et hébergement

Ce document répond à deux questions : quelles bonnes pratiques de sobriété appliquer, et quel
hébergement choisir pour la mise en service. Chaque chiffre vient soit d'une mesure du MVP, soit
d'une page publique d'un hébergeur consultée le 27/11/2026. Ce qui n'a pas pu être vérifié est
écrit comme tel.

## 1. Bonnes pratiques appliquées dans le MVP

| Domaine | Pratique | Mise en œuvre dans le dépôt |
|---|---|---|
| Besoin | ne construire que ce qui sert | une seule question (pluie demain), une région, 7 stations |
| Données | ne garder que le nécessaire | 12 colonnes sur une soixantaine, 7 stations sur plusieurs centaines |
| Données | ne pas retélécharger | fichiers annuels conservés, seule l'année en cours est rafraîchie, au plus une fois par jour |
| Modèle | le plus simple qui suffit | 3 modèles classiques comparés, pas d'apprentissage profond, 17 variables |
| Modèle | ne pas réentraîner pour rien | modèle sauvegardé (54 Ko), API qui le charge une fois au démarrage |
| Code | calcul léger à chaque requête | 4 ms de temps médian par requête (mesuré sans réseau) |
| Interface | pages légères | un formulaire, un graphique, un tableau, pas de vidéo ni d'image lourde |
| Documentation | mesurer pour décider | `python -m goutte_deau qualite` mesure durée, taille et énergie estimée |

### Mesures de sobriété du MVP

| Indicateur | Valeur |
|---|---|
| Durée de sélection, évaluation et entraînement des 3 modèles | 2,7 s |
| Taille du modèle sauvegardé | 53,5 Ko |
| Taille de la base SQLite | 19,7 Mo |
| Données brutes téléchargées (6 fichiers) | 73,7 Mo |
| Énergie estimée de l'entraînement | 0,034 Wh |
| Émissions estimées de l'entraînement | 1,7 mg de CO2e |

Les deux dernières lignes sont des **estimations** : l'énergie suppose un ordinateur portable de
45 W sous charge (hypothèse, pas une mesure), et le CO2e applique une intensité de 0,05 kg par kWh,
ordre de grandeur de l'électricité française. Elles servent à comparer des choix entre eux, pas à
déclarer une empreinte. Ce qu'elles montrent : l'entraînement est négligeable. Ce qui pèsera
vraiment, c'est le serveur allumé en permanence, les capteurs IoT, et le réentraînement répété si
le modèle devient plus lourd.

### Bonnes pratiques à garder pour la suite

- Mesurer avant de grossir : toute montée en complexité du modèle doit afficher son gain et son
  coût (durée, énergie estimée) dans la pull request.
- Réentraîner selon un besoin mesuré (le gain sur les données récentes baisse), pas à date fixe.
- Mettre en cache les réponses de l'API : une prévision de demain est la même pour tous les
  utilisateurs de la station pendant la journée.
- Compresser les échanges et limiter la taille des pages de l'interface complète.
- Éteindre ou réduire les environnements de test hors des heures de travail.
- Prévoir une fin de vie : durée de conservation des données brutes et des anciens modèles.
- Écoconception de l'interface : une page par tâche, pas de contenu chargé inutilement, polices
  du système, images optimisées (voir aussi docs/ACCESSIBILITE.md, les deux démarches se rejoignent).

## 2. Étude d'hébergement responsable

### Ce qu'un hébergement responsable doit apporter

| Critère | Pourquoi |
|---|---|
| Efficacité énergétique publiée par datacenter (PUE) | plus le PUE est proche de 1, moins l'énergie sert au refroidissement et aux pertes |
| Consommation d'eau publiée (WUE) | le refroidissement par eau a un coût local |
| Part d'énergie renouvelable et intensité carbone de l'électricité | le principal levier sur les émissions de l'usage |
| Fabrication et fin de vie du matériel | la fabrication des serveurs pèse lourd dans l'empreinte totale |
| Localisation | proximité des utilisateurs (France), mix électrique du pays, droit applicable |
| Transparence et preuves | indicateurs audités, normes (ISO 50001), rapports récents |
| Taille adaptée | une petite machine virtuelle suffit au MVP, pas de surdimensionnement |

Localisation et données : les données du MVP sont des mesures météo publiques, sans donnée
personnelle. La contrainte de souveraineté est donc faible ici. Elle changera si l'interface
complète collecte des données sur les agriculteurs (parcelles, contacts).

### Ce qui a pu être vérifié

Informations tirées des pages publiques des hébergeurs ; ce sont des déclarations de l'hébergeur,
pas des audits indépendants.

| Hébergeur | Éléments vérifiés | Éléments non vérifiés |
|---|---|---|
| OVHcloud (France) | serveurs conçus par l'entreprise ; refroidissement à eau propriétaire depuis 2003, datacenters sans climatisation ; reconditionnement de 100 % des serveurs démontés ; 27 datacenters installés dans des bâtiments réhabilités ; certification ISO 50001 ; PUE, WUE, CUE et part d'énergie renouvelable publiés par datacenter ; objectif de réduire de 73,4 % les émissions des scopes 1 et 2 d'ici l'exercice 2030 | valeurs chiffrées par datacenter (affichées dynamiquement, non lues) ; datacenter précis à retenir |
| AWS (Amazon, région Europe) | PUE moyen Europe de 1,11 en 2025 et mondial de 1,14 ; WUE moyen Europe de 0,05 L/kWh en 2025 ; Amazon indique avoir couvert 100 % de son électricité par des achats d'énergie renouvelable en 2025 | « couvert par des achats » n'est pas « alimenté en direct par du renouvelable » ; chiffres par région française non relevés |
| Hetzner (Allemagne, Finlande) | sites de Nuremberg, Falkenstein et Helsinki, offre de serveurs reconditionnés (enchères) | page sur l'engagement environnemental non lue : aucun chiffre énergie ou carbone vérifié |
| Infomaniak (Suisse) | rien | page de présentation introuvable lors de la consultation : à vérifier |
| Scaleway (France) | rien | page inaccessible lors de la consultation : à vérifier |

Ces deux dernières lignes sont vides par honnêteté : il serait possible de remplir le tableau de
mémoire avec des chiffres plausibles, mais un chiffre non vérifié dans un document de décision est
pire qu'une case vide.

### Recommandation

Pour le MVP (une petite machine virtuelle, une API et une interface), un hébergeur **européen,
idéalement français, qui publie ses indicateurs par datacenter**. Sur ce que j'ai pu vérifier,
OVHcloud répond à ce critère, avec des mesures de PUE et de WUE par site et une démarche de
réemploi du matériel. AWS en région européenne publie aussi des indicateurs d'efficacité très
bons, mais l'offre est surdimensionnée pour ce besoin et la dépendance à un acteur non européen
est plus forte.

Avant de signer :
1. relever les indicateurs du datacenter précis proposé (PUE, WUE, part renouvelable), pas la moyenne du groupe ;
2. vérifier la date et l'audit des chiffres ;
3. demander les chiffres d'Infomaniak, Scaleway et Hetzner et compléter le tableau ;
4. choisir la plus petite taille de machine qui tient la charge, avec arrêt programmé des environnements de test.

Cette étude reste à valider : elle s'appuie sur des pages consultées une seule fois et sur des
déclarations non auditées.

## Sources

- OVHcloud, page « Managing our environmental impacts » (corporate.ovhcloud.com), consultée le 27/11/2026.
- Amazon Sustainability, page sur les produits et centres de données, PUE et WUE par région (sustainability.aboutamazon.com), consultée le 27/11/2026.
- Hetzner, page « À propos » (hetzner.com), consultée le 27/11/2026.
