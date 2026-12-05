# Revue de la branche fenetres-portes (05/12/2026, soir)

Périmètre : les portes et fenêtres de la bibliothèque 27 (dossiers 1.2 Portes 27 et 1.3 Fenêtres 27).
Il y en a 130 hébergées par un mur. 112 ont une géométrie ; les 18 « Ouvertures … vides » ne font que
percer le mur et sont déjà classées « Supprimé » dans `tri_manuel.csv`. Restent hors périmètre :
le paquet anglais `Doors and Windows` (doublon Archicad 28) et les châssis de toit et lucarnes,
hébergés par un toit.

`main` (7dff08e) et `origin/catalogue` (05f46c4) sont intégrés.

## Globales de script : quelle valeur est juste ?

**GLOB_SCRIPT_TYPE = 3, GLOB_CONTEXT = 3, GLOB_VIEW_TYPE = 3, GLOB_SCALE = 100**, comme dans la fenêtre
3D d'Archicad. Ces valeurs ne marchent qu'avec la réponse de `LIBRARYGLOBAL` aux réglages de vue
des portes et fenêtres :

- En contexte 3D, la macro générale des portes et fenêtres lit son niveau de détail par
  `LIBRARYGLOBAL("LG_DWSymbSettings", "iWindowMVODetlevel3D")` (et `iDoorMVODetlevel3D`).
- Sans réponse, la valeur reste 0, le niveau de détail est « aucun », et l'objet coupe sa 3D.
  Ce sont les « → 0 forme » observés sur `main` quand on y met les globales à 3.
- La branche répond 2 (3D détaillée) : table `LIBRARYGLOBALS` dans `gdl/interp.py`.

Mesure sur les 143 portes et fenêtres françaises :

| Réglage | Objets avec une 3D |
|---|---|
| Globales à 3 + `LIBRARYGLOBALS` (la branche) | 125 (les 18 manquants sont les ouvertures vides) |
| Même chose avec GLOB_VIEW_TYPE = 3 | 125, résultats identiques objet par objet |
| Globales à 3 sans `LIBRARYGLOBALS` | 13 |

Porte de terrasse 01, Porte tambour, les Fenêtres historiques, les Oriels et le Mur briques de verre
sortent à l'identique en 0/0 et en 3/3 (avec `LIBRARYGLOBALS`). Bow Window (3 → 41 formes) et
Square Bay Window (5 → 21) appartiennent au paquet anglais, hors périmètre : en 3/3 ils sont plus
complets.

**À reprendre dans main : `GLOB_3D` et `LIBRARYGLOBALS` ensemble** (commits a724c02 et fb027c4).
Passer les globales à 3 sans `LIBRARYGLOBALS` casse les portes et fenêtres.

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Commit |
|---|---|---|
| Oriel 27 à 7,85 m (disque de l'avancée et du toit non recoupé) | CUTPLANE x, y, z avec une valeur nulle (repris de main). Dans Rhino : 3,05 × 0,38 × 1,75 m | 3c6b7ed (fusion de main) |
| Portes en arche et cintrées à 3 à 6 m (Porte arche double 4,3 m) | Arc 3000 le plus court, repris de main. Dans Rhino : 1,87 × 2,14 m | 3c6b7ed |
| Porte tambour à 4,6 m | Idem : 2,1 × 2,1 m dans Rhino | 3c6b7ed |
| Inversion gauche / droite : seulement par la commande Miroir | Option « Ouverture : Normale / Inversee » à la question de l'allège | fb027c4 |
| Le trou du mur ne suit pas une modification : rien ne le disait | Message dans la ligne de commande à la pose et après une modification de l'objet | fb027c4 |
| Test : Rhino gardait les modules d'une autre branche (`KeyError: 'path'`) | `tools/rhino_mur_test.py` relit les modules de ce dossier | b9f3071 |

## (b) Défauts trouvés et non corrigés

À compléter après la planche visuelle.

## (c) Ce que je n'ai pas pu vérifier

À compléter.

## (d) Tests pour Hubert

À compléter.
