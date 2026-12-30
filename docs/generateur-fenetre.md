# Fenêtre d'après une courbe

Demande d'origine (30/12/2026) : désigner une courbe fermée sur un mur, et qu'elle dessine une fenêtre, quelle qu'elle soit, comme celles des tours
Nuages ; l'outil repère ce qui peut s'ouvrir, et met des panneaux fixes ailleurs. Mur droit et mur courbe.

**État : étape A. Vérifié dans Rhino 9 (Mac) par script : pose, percement, suivi de la courbe. Pas encore manipulé à la main. Le bouton « Retourner »
n'est vérifié que hors de Rhino.**

## Emploi

1. Tracer une courbe fermée sur la face d'un mur en volume fermé (à moins de 60 cm du mur, elle y est projetée), la sélectionner, lancer `CuriosityFenetre`.
2. Sans courbe, Entrée : une forme prête (rectangle, cintre, anse, rond, carré arrondi, goutte, feuille), puis un clic sur le mur.
3. Rouvrir la fenêtre pour changer les ouvrants, les dimensions, la pose dans un mur courbe, les matières.

Si la courbe est modifiée, `CuriosityRegenerer` refait la fenêtre et reperce le mur. Par script : `curiosity.poser("fenetre", courbe)`.

## Ce que l'outil propose

Dans l'ordre, pour chaque compartiment :

| Ouverture | Ce qu'il faut |
|---|---|
| Battant | un côté droit vertical assez long pour deux paumelles, au bord de la forme |
| Pivotant, basculant | un axe près du centre de gravité, pas de creux devant lui, deux parts équilibrées |
| Soufflet | un côté droit horizontal en bas |
| Rectangle inscrit | sinon, le plus grand rectangle utile, avec des fixes autour ; à chaque coin, un seul bout de barre le tient, du côté où le bord est le plus près |
| Fixe | sinon, avec la raison |

Le découpage se change d'un clic, en images : au mieux, fixe (un seul vitrage, sans découpage), un seul ouvrant, grille, rectangle, ou rectangle entre deux
montants qui vont d'un bord à l'autre. La poignée est posée là où le cadre de l'ouvrant est assez large pour elle : jamais dans une pointe.

Partout, le débattement est calculé : un ouvrant qui toucherait son dormant est refusé, avec la valeur de l'accroc. Jusqu'à 3 mm au bout d'une pointe,
un pivotant est admis et l'outil signale le chant à délarder. Au-delà de 1 m de large, il préfère deux vantaux. Un battant qui bute contre
l'embrasure avant 80 degrés est signalé.

Les tailles minimales et maximales, en tête de `rhino/fenetre_plan.py`, sont des ordres de grandeur choisis pour l'outil, pas des données de fabricant ni de norme.

## Intérieur et extérieur

La face du mur qui porte la courbe est prise pour la façade. Si la courbe a été tracée côté pièce, le bouton « Retourner » de l'onglet « Ouvrants » (réglage
`retourne`) fait faire demi-tour à la menuiserie, sur place : le trou, la position et le retrait ne changent pas ; poignée, paumelles et sens d'ouverture passent de
l'autre côté, et les ouvertures choisies restent sur les mêmes compartiments. Au-dessus, une coupe en plan montre l'intérieur, l'extérieur et la face dessinée. Le
retrait se compte toujours depuis cette face.

## Mur courbe

- **Châssis plan** (par défaut) : seul à pouvoir s'ouvrir. L'écart avec le mur est signalé quand il dépasse l'épaisseur du mur.
- **Châssis qui suit le mur** : cintré, toujours fixe.
- **Percement** parallèle à l'axe (par défaut) ou perpendiculaire au mur en chaque point.

## Comment c'est fait

- `fenetre_contour.py` : un contour est une suite de côtés, droits ou courbes, avec leurs tangentes. Le décalage se fait point par point, coupe les
  noeuds et garde les îlots ; les courbes sont rendues à Rhino en splines, à 0,02 mm près. Une pointe reste une pointe.
- `fenetre_plan.py` : découpage, ouvertures possibles, pièces. `fenetre_mur.py` : trace du mur, baie, avertissements.
- `gdl_fenetre_courbe.py` : une extrusion par pièce, enroulée le long du mur si le châssis le suit ; pose, lien avec la courbe et le mur.

## Reste à faire

Étape B : bois et fil le long de la courbe, matière des parois de la baie, angle d'embrasure, encadrement, imposte et allège vitrées.
