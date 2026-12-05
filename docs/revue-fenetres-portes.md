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
| Porte tambour : 5 pièces invalides (vitrages courbes et chapeau), à cause de points consécutifs confondus dans les contours | Points confondus retirés avant REVOLVE et avant les faces planes (`rhino/gdl_scene.py`), puis révolutions du catalogue reprises (43ffbb1, b72dcc0, identiques à `recette`). Pas encore revu dans Rhino | 0d49ac5, 7898abc, 94035a4 |
| Porte garage au-dessus tête : 30 pièces en double. La macro `sectGar_3d` est appelée 4 fois, une par section, chaque appel limité par des CUTPOLY posés sous symétrie (`MULZ -1`). Les coupes ne prenaient pas : tout le tablier sortait 4 fois | Cause traitée par la correction des coupes sous symétrie du catalogue (b72dcc0). **À confirmer dans Rhino** | 94035a4 |
| Montant du dormant ouvert et invalide sur les portes battantes : CPRISM de la macro `DoorFrame` recoupé par 3 CUTPLANE et un CUTFORM ; la coupe laisse une couture mal codée | Une pièce invalide après une coupe passe par `Brep.Repair` (sans effet sur les pièces valides). **À confirmer dans Rhino** | voir le commit ci-dessous |

## (b) Défauts trouvés et non corrigés

| Défaut | Gravité |
|---|---|
| Le trou du mur est percé une fois pour toutes. S'il faut déplacer l'objet ou changer sa taille : Ctrl+Z, puis reposer. Un message le dit désormais, mais le trou ne se recalcule pas | Moyenne : surprend, mais rien de faux n'est produit |
| Les 3 portes coulissantes « avec tierce vitrée » sans imposte (côtés 1 et 2) font 2,44 m de haut, comme les variantes avec imposte. À vérifier à l'œil : soit l'imposte apparaît alors qu'elle ne devrait pas, soit la hauteur est celle d'Archicad | À voir |
| Porte garage au-dessus tête : 2,64 m de profondeur. C'est le rail du plafond, ce qui est plausible | Faible, à confirmer à l'œil |
| Construction lente : 3 à 7 s par objet dans Rhino (première pose) | Faible |
| Porte double, Porte double asymétrique : à l'œil, un seul panneau, sans montant central entre les deux vantaux (vue de face, ouverture 0) | À voir : peut-être le rendu fermé d'Archicad, à comparer |
| Devantures et Porte double métallique : 1 à 3 doublons (une face plate de largeur nulle, des panneaux répétés) | Faible |
| Porte double à galandage : le caisson du galandage (12 faces) n'est pas fermé | Faible |

## (c) Ce que je n'ai pas pu vérifier

- **Revue à l'œil : 34 objets sur 112 regardés** (Devantures, Portes d'entrée, toutes les Portes battantes,
  Porte double métallique, Porte métallique). Captures : `travail/revue/fenetres-portes/objets/p_000.png`
  à `p_032.png`. Classement : tous **justes** (tailles, arcs, impostes, tierces du bon côté), sauf la
  réserve sur les Portes doubles en (b). Aucun n'est à retirer. La vue « derrière » de ces captures
  est en fait la même que la vue « devant » (script corrigé depuis). Les 78 suivants (portes coulissantes,
  garage, tambour, fenêtres, oriels) ne sont pas regardés : le script reprend à l'objet 34 dès que
  Rhino est libre.
- Ancien constat, avant ces captures : **la revue à l'œil des 112 objets n'était pas faite.** Les 130 objets sont posés dans Rhino 9
  (calque « Revue fenetres-portes », à x = 500 m) et leurs dimensions sont relevées. Mais les
  captures par rangée sont illisibles, parce que les étiquettes cachent les objets. Quant à la
  capture objet par objet, elle a échoué sur une erreur de mon script
  (`DisplayModeDescription`, corrigée), et elle a laissé une fenêtre d'erreur ouverte dans Rhino.
  Rien n'est donc classé « juste / défaut mineur / à retirer » à l'œil, et rien n'est retiré du
  sélecteur au-delà des 18 ouvertures vides.
- `tools/controle_rhino.py` est passé sur les 112 objets (épaisseur de mur 0,25 m). Ses résultats
  sont en (b) : aucune fenêtre n'est signalée ; seules des portes le sont, par des doublons ou par
  une pièce ouverte. Aucune n'est assez fausse pour être retirée du sélecteur sur ces seuls chiffres.
- L'option « Ouverture inversée » et le message sur le trou n'ont pas été vus dans Rhino.
  `tools/rhino_mur_test.py` pose maintenant une troisième porte, inversée, pour les vérifier.
- Les variantes (autres largeurs, nombre de vantaux, ouvrant) et la fenêtre d'options.
- Rhino 7.

## (d) Tests pour Hubert

1. **Fenêtre et porte dans un mur.** Dessiner une boîte de 4 × 0,25 × 2,7 m. Lancer `Curiosity`,
   choisir Fenêtres basiques → Fenêtre, valider les options. Cliquer la boîte, puis un point de
   sa grande face. Valider l'allège de 0,90. On doit voir la fenêtre dans l'épaisseur du mur, le
   mur percé, et dans la ligne de commande le message sur le trou.
2. **Porte inversée.** Même chose avec Portes battantes → Porte. À la question de l'allège,
   cliquer l'option « Ouverture » pour la passer à « Inversee », puis valider 0. On doit voir le
   battant s'ouvrir de l'autre côté, avec la même largeur et le même trou.
3. **Oriel.** Poser Oriels → Oriel dans un mur. On doit voir une avancée d'environ 3 m de large,
   et pas un disque de 8 m.
4. **Porte en arche.** Poser Portes battantes → Porte arche double. Elle doit faire environ
   1,9 m de large sur 2,1 m de haut, avec un arc régulier.
5. **Modification.** Sélectionner la fenêtre posée au test 1, lancer `Curiosity`, changer sa
   largeur. L'objet change, mais le trou reste à l'ancienne taille, et un message le dit.
   Ctrl+Z annule.
