Note historique du 05/12/2026.

# Revue qualité : dispositions de mobilier et fenêtres communes (05/12)

Branche `dispositions`. `origin/main` y est intégré (fusion `592b0ee`). Le seul conflit était dans `gdl/library.py` : le cache de l'index venant de main et les objets « maître seul » des garde-corps venant de la branche. Les deux sont gardés : `has_3d` reconnaît aussi ces objets, et le cache se refait tout seul puisque sa signature change avec `library.py`.

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Commit |
|---|---|---|
| **Chaises qui se chevauchent autour d'une table.** Avec la table par défaut, des chaises se touchaient ou s'imbriquaient dès 12 chaises de salon autour d'une table ronde de 1,20 m, dès 8 chaises de bureau 6, et dès 4 chaises par côté sur une table rectangulaire de 1,80 m. | La fenêtre agrandit la table quand on ajoute des chaises ou qu'on en prend de plus larges. Une place = largeur de la chaise réelle + 10 cm, en tenant compte de l'alternance A/B. Quand on réduit la table, le nombre de chaises baisse. Une table venue d'un bloc Rhino garde sa taille : seul le nombre de chaises baisse. La ligne de commande dit ce qui a été changé. Contrôle par le calcul hors Rhino (7 chaises, 2 à 12 places) puis dans Rhino 9 le 05/12 à 22h51 (par Almond) sur 22 dispositions réellement posées : tables ronde et rectangulaire, chaise de salon 01 et chaise de bureau 6. On mesure en plan les chaises dans le bloc posé : aucun chevauchement, aucune chaise sur le plateau. Exemple : 12 chaises de salon donnent une table de 1,80 m ; 12 chaises de bureau 6, une table de 2,52 m. Captures : `travail/revue/dispositions/` (tables_dessus, tables_perspective, tables_rasant, ronde8_bureau, rect1_salon). | `9401356` |
| **Table rectangulaire asymétrique par défaut** : chaise au bout gauche, mais pas au bout droit, soit 5 places. | Chaise aux deux bouts par défaut : 6 places, symétriques. Les dispositions déjà posées gardent leurs réglages. | `9401356` |
| **« Choisir un bloc… » peu commode** (fenêtre commune). Les éléments proposés étaient dans un sous-menu, donc deux clics pour le choix le plus courant. Rien n'indiquait l'élément en place. Les libellés parlaient de « Composant proposé » et « Objet Curiosity… ». | Les éléments proposés sont au premier niveau du menu et l'élément en place est coché (✓). Les libellés deviennent : « Autre objet de la bibliothèque… », « Bloc de ce fichier Rhino », « Géométrie à désigner dans le modèle (après OK)… ». La liste de secours affiche les mêmes libellés. L'interface de programmation ne change pas. | `110b08c` |
| **Graphe de loi muet** : il ne disait pas ce qui varie. | Le graphe affiche en tête le nom de ce qui varie, par exemple « Rotation (°) ». | `110b08c` |
| **Variation invisible au premier essai.** Le début et la fin valaient 0 et 1 : choisir « Rotation » donnait 1° d'écart, et on croyait que rien ne marchait. | Quand on choisit ce qui varie, la fenêtre propose une plage visible : rotation 0 → 30°, échelles 1 → 1,2, décalage 0 → 0,1 m. Les valeurs déjà réglées à la main restent. Libellés : « Linéaire (du début à la fin) » au lieu de « Linéaire de a à b », « Décalage vertical (m) ». | `44b9ce6` |

Repris des autres branches : catalogue (fusion `5214585` : correctif TUBE du moteur, fenêtre d'options allégée, `tools/controle_rhino.py`), garde-corps `d936286` (champs de Variation grisés, `1fb0bb7` ici), cuisine `0d93012` (« Remplissage automatique » retiré du menu « Choisir un bloc… », commit `f654352` ici) et garde-corps `918f5fd` (`le_long`, commit `9013335` ici ; aucune disposition n'appelle `le_long`).

Fichiers communs modifiés, à faire reprendre par les autres branches :

- `rhino/gdl_fenetre.py` (`110b08c`) : libellés et ordre du menu, nom sur le graphe ;
- `rhino/gdl_repartition.py` (`44b9ce6`) : deux libellés seulement.

## (b) Défauts trouvés et non corrigés

| Défaut | Gravité |
|---|---|
| **Onglet Variation encore actif sans variation.** Corrigé dans le code commun par garde-corps (`d936286`, repris ici en `1fb0bb7`) : les champs sont grisés tant que « Aucune variation » est choisi. Pas encore vu à l'écran. | réglé, à voir |
| **Rangs de sièges sans contrôle d'espacement.** Une « largeur d'une place » plus petite que le siège (par exemple 0,40 m pour une chaise pliante de 0,46 m) fait chevaucher les sièges sans message. Même chose pour l'écart entre rangs. | moyenne |
| **Liste « Paramètre qui varie » sans regroupement.** Les transformations et les paramètres de l'objet GDL y sont mélangés (« Largeur (A) »…), sans séparateur. | faible |
| **Menu sans séparateur** entre les éléments proposés et les autres sources. Il n'y en a qu'un, avant « Aucun ». | faible |
| **`bbox_of` hors Rhino compte les points de direction des TUBE** (`gdl/scene.py`) : la chaise bistrot y mesure 1,85 m de haut au lieu de 0,84 m. Sans effet dans Rhino, qui ignore ces points (`gdl_scene._sweep`). Ce code n'appartient pas à cette branche. | faible (outils de mesure seulement) |

## (c) Ce que je n'ai PAS pu vérifier

- **Vu dans Rhino (22h51, une seule séance de 10 minutes)** : les poses de tables et les captures (voir (a)). Les chaises sont tournées vers la table, l'assise au bord du plateau, sans pièce flottante ni enterrée visible. Je n'ai rien vu dans la fenêtre d'options : Almond exécute des scripts, mais n'affiche pas la fenêtre.
- **Pas vu à l'écran** : le nouveau menu « Choisir un bloc… » (coche, premier niveau), le retrait de « Remplissage automatique », le graphe titré, les champs de Variation grisés et l'agrandissement de la table pendant la saisie. Ce sont les essais 1 à 4 ci-dessous.
- **Pas vérifié** : l'annulation (Ctrl+Z) après modification des options.
- **Autres dispositions** (rangs de sièges, salon, lit, bureaux) : relues dans le code et par le calcul (pas de collision avec les valeurs par défaut, ni pour le salon, ni pour l'îlot en moulinet), mais pas posées ni regardées.
- **Orientation des chaises** : vue dans Rhino le 05/12 pour les tables ronde et rectangulaire ; pas pour les rangs de sièges, le salon, le lit ni les bureaux.
- **Rangs de sièges** : l'effet de « Écart entre rangs » sur le passage réel derrière chaque siège n'a pas été vérifié.

## (d) Tests pour Hubert

1. **Table ronde de 12 places.**
   - Gestes : commande Curiosity → Dispositions mobilier → Table haute ronde. Onglet Disposition : « Nombre de chaises » à 12.
   - On doit voir : le diamètre passe tout seul de 1,20 m à 1,80 m, la ligne de commande dit « table agrandie à 1,80 m de diamètre pour 12 chaises », et dans l'aperçu les 12 chaises sont tournées vers la table, sans se toucher.
   - Ensuite : remettre le diamètre à 1,20 m. On doit voir le nombre de chaises redescendre à 8.
2. **Table rectangulaire par défaut, puis 5 chaises par côté.**
   - Gestes : poser une Table haute rectangulaire sans rien changer. Puis rouvrir ses options (objet sélectionné, commande Curiosity) et régler « Chaises par grand côté » à 5.
   - On doit voir : d'abord 6 chaises (2 + 2 + une à chaque bout) ; puis la table allongée à 2,49 m, avec 12 chaises sans chevauchement.
3. **Remplacer les chaises.**
   - Gestes : onglet Éléments → Chaises → « Choisir un bloc… ».
   - On doit voir : les chaises proposées directement dans le menu, la chaise en place cochée. Choisir « Chaise de bureau 6 » (plus large) : la table s'agrandit si besoin et l'aperçu se met à jour.
4. **Variation.**
   - Gestes : onglet Variation → « Élément qui varie » : Chaises → « Paramètre qui varie » : Rotation (°).
   - On doit voir : début 0 et fin 30 remplis tout seuls, le graphe titré « Rotation (°) », et dans l'aperçu les chaises qui pivotent de plus en plus autour de la table.
5. **Annulation.**
   - Gestes : après l'essai 2, faire Ctrl+Z (Cmd+Z).
   - On doit voir : la disposition revenir à 6 places en un seul pas d'annulation.
