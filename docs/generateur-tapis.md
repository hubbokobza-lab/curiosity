# Générateur de tapis

Rapport du 31/12/2026, branche `claude/tapis-09c71b`.

Deux outils : **Tapis** (`CuriosityTapis`, catégorie « Tapis ») et **Tapis superposés** (même bouton, à la suite). Un tapis posé garde ses réglages, se rouvre par `Curiosity`, suit la courbe fermée d'où il part et se réempile par `CuriosityRegenerer`.

## Emploi

1. Sélectionner une courbe fermée à plat (rectangle, cercle, ellipse, contour libre), ou rien.
2. Bouton « Tapis », choisir un modèle ou « Mon image ».
3. Régler, OK. Sans courbe : cliquer un point du sol, puis le sens de la longueur. Un tapis posé sur un autre se met dessus.

**Le dessin et les poils se regardent en mode Rendu** ; en mode Ombré, le tapis est uni.

## Réglages

| Onglet | Ce qu'il règle |
|---|---|
| Dimensions | rectangle, ovale (rond si les côtés sont égaux) ou courbe ; formats courants ou libre |
| Dessin | image : remplir, étirer ou répéter, orientation, agrandissement, décalage ; nombre de laines (2 à 40), finesse du nouage ; modèle : harmonie et chaque laine une à une ; nuances de bain, couleurs passées, tirage |
| Poil | ras, tissé à plat, bouclé, poils (vrais brins) ; hauteur, densité, inclinaison, sens, désordre, grosseur ; « Seulement le ras » pour un fichier léger |
| Bord | ourlet, galon ou franc ; bords irréguliers, ondulation ; franges aux deux bouts, tout autour ou aucune, nouées ou libres |
| Superposition | rang dans la pile |

Mêmes réglages et même tirage : même tapis, au brin près.

## Modèles

Seize dessins et un uni, écrits en code dans `tapis_motifs.py` à partir de vocabulaires traditionnels, sans copie d'un tapis existant : berbère à losanges, à lignes brisées, aux signes de couleur ; damier ; persan à médaillon, à semis de botehs, à médaillon anguleux ; caucasien à trois octogones ; turkmène à guls ; kilim à losanges, à bandes ; rayures ; art déco à éventails, composition ; années 70 à carreaux arrondis, à grande vague.

La vignette « Mon image » montre *Water Lilies (Agapanthus)*, Claude Monet, Cleveland Museum of Art, CC0 1.0 (`data/images/sources.csv`).

## Tapis superposés

De 2 à 6 tapis en un seul objet, ou séparés : empilés, décalés, en éventail, en patchwork dans une emprise, au hasard. Chaque tapis se choisit, se pousse, se tourne et change de rang. Au départ : berbères, persans, kilims.

Un tapis posé sur un autre monte de son épaisseur ; son bord redescend en pente douce, sur six fois la hauteur franchie. Les poils écrasés par un tapis se couchent ; ceux qui sont cachés dessous ne sont pas construits. Jeu gardé entre deux tapis : 1,5 mm.

## Comment c'est fait

- Rhino n'a pas de particules : un poil est une mèche de maillage à trois pans (quatre faces). Tous ses sommets ont pour coordonnées d'image le pied du brin, donc sa couleur vient du dessin sans calcul brin par brin.
- `tapis_laine.py` (images, laines, nouage), `tapis_motifs.py` (modèles), `tapis_plan.py` (formes, brins, franges, pile), `tapis_ensemble.py` (dispositions), `tapis_habillage.py` (schémas) : Python pur. `gdl_tapis.py` et `gdl_tapis_ensemble.py` : pose.

## Mesures (Rhino 9, Mac, 31/12/2026)

| Tapis | Faces | Temps |
|---|---|---|
| Berbère à losanges, 2 × 3 m, poils et franges | 296 986 | 0,37 s |
| Image, 2 × 3 m, poils et franges | 302 374 | 0,33 s |
| Persan à médaillon, 2 × 3 m, ras et franges | 18 538 | 0,02 s |
| Ras sans frange | 18 à 38 | moins de 0,01 s |
| Berbères superposés (3) | 340 046 | 1,8 s |
| Persans superposés (3) | 76 096 | 0,3 à 1,5 s |
| Kilims en patchwork | 195 840 | 3,8 à 5 s |

Temps relevés, pour les tapis seuls, avec le dessin déjà calculé ; la première fois, il s'y ajoute de une à quelques secondes selon le modèle.

Plafond : 400 000 faces de brins par tapis, 600 000 par ensemble ; au-delà, la densité baisse et c'est dit. La fenêtre annonce faces et temps avant le calcul ; au-delà de 300 000 faces (560 000 pour un ensemble), elle propose de poser ras.

## État

**Vu dans Rhino 9 (Mac), posé par script** : les seize modèles, l'uni, une image en poils et en ras, un tapis ovale, un contour en L, une ellipse suivie après changement de courbe, quatre assemblages ; pile de trois tapis posés un à un (dessus à 5,0, 19,9 et 33,0 mm), réempilée quand celui du dessous part et revient. Les vraies fenêtres se sont ouvertes avec leur aperçu ; elles ont été parcourues et fermées par script.

**Vérifié hors de Rhino** : `tools/test_tapis.py` (formes, plafonds, tirages, dix piles sans traversée) ; `tools/test_tapis_pose.py`, avec le vrai RhinoCommon et IronPython (maillages acceptés, un seul Ctrl+Z et un seul Ctrl+Y par geste, courbe suivie, modification par script).

**Pas vérifié**
- Aucun geste à la souris : choix du fichier image, point au sol, sens, changement d'un réglage dans la fenêtre, bouton et macros de la palette (le plugin compile, il n'a pas été installé).
- Rhino 7, Rhino 8 et Windows.
- Les modèles ont été comparés à des références de mémoire, pas à des photos posées à côté.
- Enregistrement puis réouverture du fichier, et rendu dans un autre moteur que le mode Rendu.

**Défauts connus**
- De loin, les tapis à poils clairs montrent un pointillé sombre (ombres entre les brins).
- En patchwork, le même modèle revient dans la grille, jamais côte à côte.
- Déplacer un tapis d'une pile ne refait pas la pile tout seul : lancer `CuriosityRegenerer`.

## Essais pour l'éditeur

1. **Image** : `CuriosityTapis`, Entrée, « Mon image », onglet Dessin, choisir une photo ; onglet Poil, « Poils » ; onglet Bord, franges aux deux bouts ; OK ; cliquer le sol, puis le sens. Passer en mode Rendu. Attendu : l'image se lit dans les poils.
2. **Courbe** : tracer un cercle de 2 m, le sélectionner, `CuriosityTapis`, « Persan à médaillon », OK. Étirer le cercle, `CuriosityRegenerer` : le tapis devient ovale.
3. **Pile** : poser trois tapis qui se recouvrent, regarder de profil, déplacer celui du dessous, `CuriosityRegenerer` : les autres se remettent à niveau.
4. **Assemblage** : « Berbères superposés », changer la disposition et le tirage, OK ; resélectionner, `Curiosity`, cocher « Tapis séparés ».
5. **Annuler** : après chaque pose, un seul Ctrl+Z doit tout retirer.
