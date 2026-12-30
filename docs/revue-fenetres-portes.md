Note historique du 28/12/2026.

# Revue de la branche fenetres-portes (05/12/2026, repris le 06/12 et le 08/12)

Périmètre : les portes et fenêtres de la bibliothèque 27 (dossiers 1.2 Portes 27 et 1.3 Fenêtres 27).
Il y en a 130 hébergées par un mur. 112 ont une géométrie ; les 18 « Ouvertures … vides » ne font que
percer le mur et sont déjà classées « Supprimé » dans `tri_manuel.csv`. Restent hors périmètre :
le paquet anglais `Doors and Windows` (doublon Archicad 28) et les châssis de toit et lucarnes,
hébergés par un toit.

`main` (7dff08e), `origin/catalogue` (05f46c4) et `origin/recette` (5e4145e, le 08/12) sont intégrés.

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

« Vu dans Rhino » : constaté sur une capture ou par le contrôle de pièces dans Rhino 9, après la correction.

| Défaut | Correction | Commit | Vu dans Rhino |
|---|---|---|---|
| Oriel 27 à 7,85 m (disque de l'avancée et du toit non recoupé) | CUTPLANE x, y, z avec une valeur nulle (repris de main) | 3c6b7ed | Oui : 3,05 × 0,38 × 1,75 m |
| Portes en arche et cintrées de 3 à 6 m de large | Arc 3000 le plus court (repris de main) | 3c6b7ed | Oui : Porte arche double 1,87 × 2,14 m |
| Porte tambour à 4,6 m | Idem | 3c6b7ed | Oui : 2,1 × 2,1 m |
| **Portes doubles à un seul vantail** (13 objets : Porte double, asymétrique, avec imposte, tierce vitrée, 2 fixes latéraux, arches doubles, Double porte d'entrée, Porte double métallique…). Elles sont enregistrées avec un ouvrant « 1 vantail » ; Archicad le passe à 2 vantaux dans le script de paramètres de `GeneralDoorUnit`, que le moteur n'exécute pas | `gdl/interp.py`, `_vantaux_doubles` : si le script maître fixe `iOpeningMethod = 2`, l'ouvrant 1 → 5 et 3 → 6, comme Archicad | 9a04942 | Oui : deux vantaux, inégaux sur l'asymétrique |
| Porte tambour : 5 pièces invalides (vitrages courbes et chapeau) | Une révolution d'un segment (contour de 2 points) donne une surface ouverte ; points confondus retirés des contours | 0d49ac5, 57309fd | Oui : 44 pièces, 0 invalide |
| Porte garage au-dessus tête : tablier sorti 4 fois (30 doublons). `sectGar_3d` est appelé une fois par section, limité par des CUTPOLY sous `MULZ -1` | Coupes sous symétrie (correctif du catalogue b72dcc0, repris) | 94035a4 | Oui : 72 pièces, 0 doublon |
| Inversion gauche / droite : seulement par la commande Miroir | Option « Ouverture : Normale / Inversee » à la question de l'allège | fb027c4 | Non |
| Le trou du mur ne suit pas une modification, et rien ne le disait | Message dans la ligne de commande à la pose et après une modification | fb027c4 | Non |
| Pose dans le mur : `rs.GetPointOnObject` n'existe pas (erreur d'Hubert) | Correctif de la coordination (8a77f9a), relu et gardé : `GetPoint` contraint au brep du mur. Aucun autre appel `rs.` inexistant dans `rhino/` et `tools/rhino*` (58 fichiers comparés aux sources de Rhino 7 et de Rhino 9) | 8a77f9a | Non |
| Test : Rhino gardait les modules d'une autre branche | `tools/rhino_mur_test.py` relit les modules de ce dossier | b9f3071 | Oui |

## (b) Défauts trouvés et non corrigés

| Défaut | Gravité |
|---|---|
| Le trou du mur est percé une fois pour toutes : pour déplacer l'objet ou changer sa taille, Ctrl+Z puis reposer. Un message le dit | Moyenne |
| **Montant du dormant ouvert et invalide** sur toutes les portes battantes (CPRISM de `DoorFrame` recoupé par 3 CUTPLANE et un CUTFORM : couture mal codée). `Brep.Repair` puis la reconstruction par faces rejointes (37744d2, 57309fd) n'y suffisent pas : toujours invalide le 06/12 | Faible à moyenne : la pièce s'affiche juste, mais un booléen ou un export peut la refuser. Piste : construire ce CPRISM coupé directement en extrusion du contour déjà coupé |
| Fenêtre historique triple cintrée : un vitrage rectangulaire dépasse au-dessus de l'arc | Défaut mineur, visible |
| Fenêtre ronde : un disque plein, sans cadre visible | Défaut mineur |
| Portes coulissantes extérieures (simple et double) : vantaux seuls, sans rail | Défaut mineur |
| Porte double : les deux chants des vantaux au milieu sont deux faces confondues (1 doublon) | Faible, invisible |
| Devantures et Porte double métallique : 1 à 3 doublons (face plate de largeur nulle) | Faible, invisible |
| Porte double à galandage : le caisson n'est pas fermé | Faible |
| Construction : 3 à 10 s par objet dans Rhino 9 à la première pose (jusqu'à 60 s quand Rhino est chargé) | Faible |

## Classement à l'œil des 112 (captures du 06/12, `travail/revue/fenetres-portes/objets/p_000.png` à `p_106.png`)

- **Justes : 108.** Devantures, portes d'entrée, portes battantes (simples, doubles depuis 9a04942,
  arches, cintrées, impostes, tierces et fixes du bon côté), coulissantes, galandages, portes de
  terrasse, portes de garage, porte rapide et à enroulement, pivotante, tambour, pliantes, toutes
  les fenêtres rectangulaires, à guillotine, coulissantes et historiques, fenêtres de forme
  (anse de panier, cintrée, courbe, demi-lune, déformée, losange, ovale, pentagonale, plusieurs
  côtés, quart de lune, trapèzes, triangulaire), mur de briques de verre, les trois Oriels.
- **Défaut mineur : 4.** Fenêtre historique triple cintrée, Fenêtre ronde, Porte coulissante
  extérieure, Porte coulissante double extérieure. Gardées dans le sélecteur : elles restent utilisables.
- **Défaut de pièce non visible : toutes les portes battantes** (montant invalide, voir (b)).
- **À retirer du sélecteur : aucune.** Le tri d'Hubert du 07/12 a écarté les 3 Oriels. **Il reste
  109 portes et fenêtres dans le sélecteur, toutes regardées une fois.** Plus rien n'est à revoir,
  sauf les corrections non vues de (a).

## (c) Ce que je n'ai pas pu vérifier

- Dans Rhino : l'option « Ouverture inversée », les messages sur le trou, la pose avec le
  correctif 8a77f9a. Rhino est fermé le 08/12 ; `tools/rhino_mur_test.py` pose une fenêtre, une
  porte et une porte inversée pour les voir.
- Les variantes (autres largeurs, nombre de vantaux, ouvrant ouvert) et la fenêtre d'options.
- Rhino 7 : le code passe le contrôle Python 2.7 (`tools/verif_py27.py`) et `py_compile`, mais n'a pas été lancé dans Rhino 7.
- Le classement s'appuie sur deux vues par objet, valeurs par défaut, mur de 25 cm.

## Refonte façon FRA-SUI (étude du 28/12 : [etude-fra-sui.md](etude-fra-sui.md))

La bibliothèque FRA-SUI d'Archicad réunit les portes et fenêtres en quelques objets paramétrables
(type d'ouvrant, nombre de vantaux, impostes, allèges, tablettes, volets). Pour Curiosity, cela
voudrait dire :
- remplacer les 109 entrées du sélecteur par une dizaine de familles (porte battante, coulissante,
  fenêtre, fenêtre de forme, garage…), dont les variantes actuelles deviennent des préréglages ;
- exposer dans la fenêtre d'options les réglages qui changent la forme (vantaux, imposte, tierce,
  cintrage) avec des bornes, et cacher le reste ;
- simplifier la pose : un clic sur la face du mur suffit, l'allège et le sens d'ouverture se
  règlent après coup, et le trou se recalcule quand l'objet change (même mécanisme que la
  régénération des générateurs) ;
- vérifier que le moteur exécute alors les scripts de paramètres (VALUES, PARAMETERS) : la
  correction des vantaux doubles (9a04942) n'en est qu'un cas particulier.

## (d) Tests pour Hubert

1. **Fenêtre et porte dans un mur.** Dessiner une boîte de 4 × 0,25 × 2,7 m. Lancer `Curiosity`,
   choisir Fenêtres basiques → Fenêtre, valider les options. Cliquer la boîte, puis un point de
   sa grande face. Valider l'allège de 0,90. On doit voir la fenêtre dans l'épaisseur du mur, le
   mur percé, et dans la ligne de commande le message sur le trou.
2. **Porte inversée.** Même chose avec Portes battantes → Porte. À la question de l'allège,
   cliquer l'option « Ouverture » pour la passer à « Inversee », puis valider 0. On doit voir le
   battant s'ouvrir de l'autre côté, avec la même largeur et le même trou.
3. **Porte double.** Poser Portes battantes → Porte double dans un mur. On doit voir deux
   vantaux séparés par un montant au milieu, et non un seul panneau large.
4. **Porte en arche.** Poser Portes battantes → Porte arche double. Elle doit faire environ
   1,9 m de large sur 2,1 m de haut, avec un arc régulier.
5. **Modification.** Sélectionner la fenêtre posée au test 1, lancer `Curiosity`, changer sa
   largeur. L'objet change, mais le trou reste à l'ancienne taille, et un message le dit.
   Ctrl+Z annule.
