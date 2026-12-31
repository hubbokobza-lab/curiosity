# Générateur de tapis

Rapport du 31/12/2026, branche `claude/tapis-09c71b`.

Deux outils : **Tapis** (`CuriosityTapis`, catégorie « Tapis ») et **Tapis superposés** (même bouton, à la suite). Un tapis posé garde ses réglages, se rouvre par `Curiosity`, suit la courbe ou la surface d'où il part et se réempile par `CuriosityRegenerer`.

## Emploi

1. Sélectionner une courbe fermée à plat, une surface, ou rien. Une face d'un volume se désigne après le lancement.
2. Bouton « Tapis », choisir un motif réglable (uni, damier, rayures…), un modèle ou « Mon image ».
3. Régler, OK. Sans courbe : cliquer un point du sol, puis le sens de la longueur. Un tapis posé sur un autre se met dessus.

En mode Rendu, tout se voit. En mode Ombré, le dessin d'un tapis à poils se voit aussi, chaque laine ayant sa couleur ; un tapis ras y est uni.

## Une surface devient un tapis

Son contour est gardé tel quel, trous et découpes compris ; le bord et l'ourlet font le tour des trous. Un rectangle ou une ellipse sans trou reste réglable comme tel. Une surface qui ondule est suivie si sa pente ne passe pas 20 degrés et si ses plis ont plus de 60 cm de rayon ; sinon l'outil refuse et dit pourquoi. Un tapis sur une surface qui ondule reste seul : il n'entre pas dans une pile. Une surface modifiée, puis `CuriosityRegenerer` : le tapis est refait.

## Motifs réglables

Uni, damier, rayures, losanges, chevrons, cercles, filets : en tête du choix, deux à quatre laines, onglet « Motif ». Largeurs et hauteurs des carreaux, rythme, décalages et alternance sont les réglages du mur-rideau, avec les mêmes noms, les mêmes choix et le même calcul (`mur_rideau_trame.py`) ; seul le plancher des tailles descend à 5 cm. S'y ajoutent la marge au bord, un quart de tour, la taille de la figure, la pente des chevrons, le nombre de filets. Les réglages sans effet sur le motif choisi sont masqués. Le motif est noué à 4 mm au plus sur 4 × 6 m, 8 mm sur 8 × 10 m.

## Réglages

| Onglet | Ce qu'il règle |
|---|---|
| Dimensions | rectangle, ovale (rond si les côtés sont égaux) ou d'après le dessin ; formats courants ou libre |
| Motif | voir ci-dessus |
| Dessin | image : remplir, étirer ou répéter, orientation, agrandissement, décalage ; nombre de laines (2 à 40), finesse du nouage ; modèle : harmonie et chaque laine une à une ; nuances de bain, couleurs passées, tirage |
| Poil | ras, tissé à plat, bouclé, poils (vrais brins) ; hauteur, densité, inclinaison, sens, désordre, grosseur ; « Seulement le ras » pour un fichier léger |
| Bord | ourlet, galon ou franc ; bords irréguliers, ondulation ; franges aux deux bouts, tout autour ou aucune, nouées ou libres |
| Superposition | rang dans la pile |

Mêmes réglages et même tirage : même tapis, au brin près.

## Modèles

Seize dessins, en plus des motifs réglables, écrits en code dans `tapis_motifs.py` à partir de vocabulaires traditionnels, sans copie d'un tapis existant : berbère à losanges, à lignes brisées, aux signes de couleur, à damier ; persan à médaillon, à semis de botehs, à médaillon anguleux ; caucasien à trois octogones ; turkmène à guls ; kilim à losanges, à bandes, à rayures ; art déco à éventails, composition ; années 70 à carreaux arrondis, à grande vague.

La vignette « Mon image » montre *Water Lilies (Agapanthus)*, Claude Monet, Cleveland Museum of Art, CC0 1.0 (`data/images/sources.csv`).

## Tapis superposés

De 2 à 6 tapis en un seul objet, ou séparés : empilés, décalés, en éventail, en patchwork dans une emprise, au hasard. Chaque tapis se choisit, se pousse, se tourne et change de rang. Au départ : berbères, persans, kilims.

Un tapis posé sur un autre monte de son épaisseur ; son bord redescend en pente douce, sur six fois la hauteur franchie. Les poils écrasés par un tapis se couchent ; ceux qui sont cachés dessous ne sont pas construits. Jeu gardé entre deux tapis : 1,5 mm.

## Comment c'est fait

- Rhino n'a pas de particules : un poil est une mèche de maillage à trois pans, pliée à mi-hauteur et effilée (six faces). Les mèches se couchent par zones. Leurs normales sont presque celles du tapis, comme on le fait pour l'herbe : de loin, les couleurs restent celles de la version rase. Elles ne portent pas d'ombre.
- Les brins sont rangés en une pièce par laine, à sa couleur d'objet : c'est ce qui montre le dessin en Ombré.
- `tapis_laine.py` (images, laines, nouage), `tapis_motifs.py` (modèles), `tapis_trame.py` (motifs réglables), `tapis_plan.py` (formes, brins, franges, pile), `tapis_ensemble.py` (dispositions), `tapis_habillage.py` (schémas) : Python pur. `gdl_tapis.py` et `gdl_tapis_ensemble.py` : pose.

## Mesures (Rhino 9, Mac, 31/12/2026)

| Tapis | Faces | Temps |
|---|---|---|
| Berbère aux signes, 2 × 3 m, poils et franges | 604 510 | 1,1 s |
| Image, damier ou uni, 2 × 3 m, à poils | 591 398 | 0,9 à 1,2 s |
| Berbère aux signes, le même, ras et franges | 13 150 | 0,1 s |
| Image, damier ou uni, ras | 38 | 0,1 à 0,4 s |
| Berbères superposés (3) | 446 690 | 2,0 s |
| Persans superposés (3) | 76 096 | 0,4 s |
| Kilims en patchwork | 195 840 | 3,9 s |

Temps de la première pose, dessin compris. Un tapis à poils de 600 000 faces pèse de 18 à 27 Mo dans le fichier.

Plafond : 600 000 faces de brins par tapis, 700 000 par ensemble ; au-delà, la densité baisse et c'est dit. La fenêtre annonce faces, temps et, au-delà de 450 000 faces, le poids. « Seulement le ras » allège sans perdre les réglages.

## État

**Vu dans Rhino 9 (Mac), posé par script** : les seize modèles, les sept motifs réglables et sept de leurs déformations, trois surfaces (trouée, qui ondule, dessus d'une dalle) et le refus d'une quatrième, les poils à 1, 4 et 10 m en Rendu et en Ombré ; lors de la première étape : une image en poils et en ras, un tapis ovale, un contour en L, une ellipse suivie après changement de courbe, quatre assemblages ; pile de trois tapis posés un à un (dessus à 5,0, 19,9 et 33,0 mm), réempilée quand celui du dessous part et revient. Les vraies fenêtres se sont ouvertes avec leur aperçu ; elles ont été parcourues et fermées par script. L'onglet « Motif », ajouté depuis, a été ouvert et réglé hors de Rhino seulement (`tools/test_fenetres.py`).

**Vérifié hors de Rhino** : `tools/test_tapis.py` (formes, plafonds, tirages, dix piles sans traversée, quarante surfaces à trous, 160 trames) ; `tools/test_tapis_pose.py`, avec le vrai RhinoCommon et IronPython (maillages acceptés, un seul Ctrl+Z et un seul Ctrl+Y par geste, courbe et surfaces suivies, modification par script).

**Pas vérifié**
- Aucun geste à la souris : choix du fichier image, point au sol, sens, changement d'un réglage dans la fenêtre, bouton et macros de la palette (le plugin compile, il n'a pas été installé).
- Rhino 8 et Windows.
- Les modèles ont été comparés à des références de mémoire, pas à des photos posées à côté.
- Enregistrement puis réouverture du fichier, et rendu dans un autre moteur que le mode Rendu.

**Défauts connus**
- Un tapis clair à poils garde un léger moucheté sombre à 4 m, plus marqué au-delà de 15 m ou en vue rasante.
- En Ombré, un tapis ras est uni.
- En patchwork, le même modèle revient dans la grille, jamais côte à côte.
- Déplacer un tapis d'une pile ne refait pas la pile tout seul : lancer `CuriosityRegenerer`.

## Essais pour l'éditeur

1. **Image** : `CuriosityTapis`, Entrée, « Mon image », onglet Dessin, choisir une photo ; onglet Poil, « Poils » ; onglet Bord, franges aux deux bouts ; OK ; cliquer le sol, puis le sens. Passer en mode Rendu. Attendu : l'image se lit dans les poils.
2. **Courbe** : tracer un cercle de 2 m, le sélectionner, `CuriosityTapis`, « Persan à médaillon », OK. Étirer le cercle, `CuriosityRegenerer` : le tapis devient ovale.
3. **Pile** : poser trois tapis qui se recouvrent, regarder de profil, déplacer celui du dessous, `CuriosityRegenerer` : les autres se remettent à niveau.
4. **Assemblage** : « Berbères superposés », changer la disposition et le tirage, OK ; resélectionner, `Curiosity`, cocher « Tapis séparés ».
5. **Damier** : tracer une surface plane avec un trou, la sélectionner, `CuriosityTapis`, « Damier » ; onglet Motif, rythme « Progressif » en largeur, un rang sur deux décalé de la moitié ; OK. Étirer la surface, `CuriosityRegenerer`.
6. **Annuler** : après chaque pose, un seul Ctrl+Z doit tout retirer.
