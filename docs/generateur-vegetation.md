# Générateur de végétation

Rapport du 06/12/2026, complété les 08 et 29/12, mis à jour le 30/12/2026 (plugin 0.5.2). Arbres, arbustes
et touffes, posés sur la géométrie existante, en blocs de maillages légers.

## État au 30/12/2026 (plugin 0.5.2)

- **Catalogue** : catégorie « Végétation », 21 essences, chacune avec sa vignette, et la disposition « Végétation dans une emprise », la première du catalogue. Commande directe `CuriosityVegetation` et bouton de la palette : ils ouvrent le catalogue réduit au végétal, essences et « Semis de plantes » ensemble (voir « Rangement dans la palette »).
- **Maillages** : les maillages des plantes restent en triangles (feuillage en bouquets), comme le dit le journal de la 0.5.2 ; les quadrilatères concernent les autres outils.
- **Fenêtre** : essences en images ; pas de schéma coté (une échelle et des choix). L'onglet Modulation est retiré de l'interface : la section « Modulateurs » décrit un code toujours présent mais caché.
- « Changer de type… » : une plantation se change en une autre essence sur son support.
- Lien automatique quand la courbe change : toujours absent ; `gdl_lien.py` ne sert qu'à l'escalier et au garde-corps. Vignettes du sélecteur : faites.
- Dernier passage dans Rhino consigné ici : 29/12/2026 (Rhino 9.2, Mac, par script). Rhino 7 et 8, Windows : pas essayés.

## Ce que c'est

Six familles au sélecteur, catégorie **Végétation** : **Arbres**, **Arbustes**, **Buissons**, **Vivaces**, **Graminées**, **Herbe**, avec une
variante par essence.

| Fichier | Rôle |
|---|---|
| `rhino/gdl_vegetation_formes.py` | Les formes, en Python pur (aucun appel à Rhino) : arbres et arbustes par la méthode de Weber et Penn, touffes par couches d'éléments, essences par défaut, plafonds de faces. |
| `rhino/gdl_vegetation_pose.py` | Où planter. Le semis dans un contour est celui de l'outil commun (`gdl_emprise.semis`) ; le fichier n'ajoute que l'alignement le long d'une courbe ouverte et la pose sur un relief. |
| `rhino/gdl_vegetation.py` | Côté Rhino : blocs des variantes, fenêtre de réglages, lecture des points, courbes et surfaces, plantation, modification, démonstration de semis. |
| `rhino/gdl.py` | Branchement dans la commande Curiosity (voir « Fichier commun modifié »). |
| `tools/test_vegetation.py` | Contrôle hors Rhino (plafonds, temps, semis) et rendu PNG des essences. |
| `tools/rhino_revue_vegetation.py` | Revue dans Rhino : planches, plantations, captures, mesures, puis nettoyage. |

### Arbres et arbustes : Weber et Penn

Implémentation écrite d'après l'article « Creation and Rendering of Realistic Trees » (Jason Weber
et Joseph Penn, SIGGRAPH 1995), une méthode reprise par plusieurs logiciels libres de modélisation. Aucune ligne de
leur code n'a été reprise.

Par essence : forme de la couronne (les huit formes de l'article : conique, sphérique,
hémisphérique, cylindrique, cylindrique effilée, flamme, conique inversée, flamme douce), part de
tronc nu, nombre de troncs (cépée), puis par niveau de branches : nombre, longueur relative au
parent, angle de départ et sa variation selon la hauteur dans la couronne, rotation autour du parent
(en spirale, ou à plat d'un côté puis de l'autre), courbure par segment et courbure de retour,
divisions de la tige, effilement, attraction verticale (positive : la branche se redresse ;
négative : elle retombe, comme les rameaux du bouleau). Le rayon d'une branche se déduit de celui
de son parent par le rapport des longueurs. Les feuilles sont au dernier niveau.

Deux écarts assumés avec l'article, pour le poids :
- une « feuille » est un bouquet (un quadrilatère en losange, deux croisés pour les aiguilles) ;
- pas d'enveloppe de taille (« pruning »).

Le palmier a un tronc de Weber et Penn et une couronne de palmes (nervure courbe et deux limbes
en V), qui ne sont pas dans l'article.

### Touffes

Une touffe est une ou plusieurs couches d'éléments répétés autour d'un pied, chacun avec sa
variation de hauteur, d'écartement et de retombée :
- **brins** (ruban effilé) : pelouse, prairie, stipa, miscanthus, base de la lavande ;
- **feuilles** (limbe ovale au bout d'un pétiole) : hosta ;
- **frondes** (nervure et pennes) : fougère ;
- **tiges** fleuries (épi, plumet, boule ou fleur à plat, feuilles le long de la tige) : lavande,
  gaura, hampes du hosta, plumets des graminées ;
- **massif** (feuilles sur un ellipsoïde, cœur sombre dessous, fleurs en boules) : buis taillé,
  hortensia.

### Essences par défaut et références

| Clé | Nom | Référence | Hauteur type | Envergure |
|---|---|---|---|---|
| `chene` | Chêne pédonculé | *Quercus robur* | 14 m | 12 m |
| `bouleau` | Bouleau verruqueux | *Betula pendula* | 12 m | 6 m |
| `pin_parasol` | Pin parasol | *Pinus pinea* | 13 m | 11 m |
| `peuplier` | Peuplier d'Italie | *Populus nigra* 'Italica' | 22 m | 4 m |
| `palmier` | Palmier des Canaries | *Phoenix canariensis* | 8 m | 7 m |
| `tilleul_rue` | Arbre de rue jeune | *Tilia cordata*, tige de pépinière, tronc nu de 2,5 m | 6,5 m | 3,5 m |
| `cypres` | Cyprès de Provence | *Cupressus sempervirens* | 11 m | 2 m |
| `erable_japon` | Érable du Japon | *Acer palmatum* 'Atropurpureum', trois troncs | 3,5 m | 4 m |
| `olivier` | Olivier | *Olea europaea*, tronc court et tourmenté | 4,5 m | 4 m |
| `amelanchier` | Amélanchier en cépée | *Amelanchier lamarckii*, quatre troncs | 4,5 m | 3,5 m |
| `laurier_tin` | Laurier-tin | *Viburnum tinus* | 2 m | 1,8 m |
| `pelouse` | Pelouse (plaque) | gazon tondu à 6 cm, plaque de 70 cm qui se recouvre | 0,06 m | 0,6 m |
| `prairie` | Herbe haute | prairie de fauche, épis | 0,45 m | 0,6 m |
| `stipa` | Stipa cheveux d'ange | *Stipa tenuissima* | 0,55 m | 0,5 m |
| `miscanthus` | Miscanthus | *Miscanthus sinensis* 'Gracillimus' | 1,7 m | 1,2 m |
| `lavande` | Lavande | *Lavandula angustifolia* | 0,5 m | 0,6 m |
| `fougere` | Fougère mâle | *Dryopteris filix-mas* | 0,8 m | 1 m |
| `hosta` | Hosta | *Hosta sieboldiana* | 0,55 m | 0,9 m |
| `gaura` | Gaura | *Gaura lindheimeri* | 0,9 m | 0,8 m |
| `buis` | Buis taillé en boule | *Buxus sempervirens*, boule de 60 cm | 0,6 m | 0,6 m |
| `hortensia` | Hortensia | *Hydrangea macrophylla* | 1,2 m | 1,4 m |

Les dimensions sont celles de sujets courants en projet (hauteurs adultes moyennes en ville, pas
des records). Une essence s'ajoute par une entrée dans `ESPECES` (`gdl_vegetation_formes.py`).

## Poids

- **Maillages**, jamais de surfaces.
- **Blocs** : chaque essence est générée en quelques **variantes** (4 par défaut, 1 à 8), une
  graine par variante. Une variante est un bloc de un à trois maillages (bois, feuilles, fleurs ;
  le buis et l'hortensia ont en plus un cœur sombre). Chaque sujet planté est une instance d'une
  variante tirée au hasard, tournée et mise à sa taille : cent arbres pèsent quatre arbres.
- La plantation entière est un seul objet (un bloc de blocs).
- **Trois niveaux de détail**, avec un plafond de faces par plante, tenu par construction : le bois
  prend les tiges les plus grosses dans sa part du plafond, et s'il y a plus de bouquets de feuilles
  que le plafond n'en laisse, on en garde un sur k, agrandis d'autant pour que la couronne reste
  aussi couverte. Le générateur lève une erreur si un plafond est dépassé (jamais vu : contrôle sur
  toutes les essences, facteurs extrêmes compris).

| Genre | Silhouette (plan masse) | Intermédiaire | Feuillage complet |
|---|---|---|---|
| Arbre | 150 | 2 500 | 15 000 |
| Arbuste | 150 | 1 500 | 8 000 |
| Touffe | 40 | 400 | 3 000 |

Une face est un triangle ou un quadrilatère du maillage Rhino. La silhouette est l'enveloppe du
feuillage (rayon par tranche de hauteur et par secteur) posée sur le tronc : elle garde le port de
l'essence (colonne du peuplier, parasol du pin). Les trois niveaux partent de la même charpente :
un sujet garde sa forme quand on change de niveau.

### Mesures

Mesures prises dans Rhino 9 le 06/12 (premier passage, 21 essences × 3 niveaux × 4 variantes,
252 blocs en 164,8 s). Depuis, la partie Python pure a été allégée d'environ un tiers et le
remplissage des maillages se fait en bloc : **ces deux gains ne sont pas encore remesurés dans
Rhino**, les temps ci-dessous sont donc des majorants.

| Essence | Genre | Détail | Faces (pire des 4 variantes) | Plafond | Temps par variante |
|---|---|---|---|---|---|
| Chêne pédonculé | arbre | silhouette | 83 | 150 | 854 ms |
| Chêne pédonculé | arbre | intermediaire | 2500 | 2500 | 1124 ms |
| Chêne pédonculé | arbre | complet | 14156 | 15000 | 3132 ms |
| Bouleau verruqueux | arbre | silhouette | 63 | 150 | 315 ms |
| Bouleau verruqueux | arbre | intermediaire | 2500 | 2500 | 659 ms |
| Bouleau verruqueux | arbre | complet | 6196 | 15000 | 1211 ms |
| Pin parasol | arbre | silhouette | 63 | 150 | 669 ms |
| Pin parasol | arbre | intermediaire | 2500 | 2500 | 995 ms |
| Pin parasol | arbre | complet | 14999 | 15000 | 3616 ms |
| Peuplier d'Italie | arbre | silhouette | 63 | 150 | 438 ms |
| Peuplier d'Italie | arbre | intermediaire | 2500 | 2500 | 807 ms |
| Peuplier d'Italie | arbre | complet | 8212 | 15000 | 2047 ms |
| Palmier des Canaries | arbre | silhouette | 63 | 150 | 8 ms |
| Palmier des Canaries | arbre | intermediaire | 265 | 2500 | 45 ms |
| Palmier des Canaries | arbre | complet | 648 | 15000 | 100 ms |
| Arbre de rue jeune (tilleul tige) | arbre | silhouette | 63 | 150 | 192 ms |
| Arbre de rue jeune (tilleul tige) | arbre | intermediaire | 2304 | 2500 | 757 ms |
| Arbre de rue jeune (tilleul tige) | arbre | complet | 3187 | 15000 | 1217 ms |
| Cyprès de Provence | arbre | silhouette | 63 | 150 | 296 ms |
| Cyprès de Provence | arbre | intermediaire | 2500 | 2500 | 1402 ms |
| Cyprès de Provence | arbre | complet | 8296 | 15000 | 2762 ms |
| Érable du Japon | arbuste | silhouette | 93 | 150 | 236 ms |
| Érable du Japon | arbuste | intermediaire | 1500 | 1500 | 592 ms |
| Érable du Japon | arbuste | complet | 3842 | 8000 | 1306 ms |
| Olivier | arbuste | silhouette | 88 | 150 | 1054 ms |
| Olivier | arbuste | intermediaire | 1500 | 1500 | 1776 ms |
| Olivier | arbuste | complet | 8000 | 8000 | 3213 ms |
| Amélanchier en cépée | arbuste | silhouette | 108 | 150 | 242 ms |
| Amélanchier en cépée | arbuste | intermediaire | 1500 | 1500 | 667 ms |
| Amélanchier en cépée | arbuste | complet | 3712 | 8000 | 1075 ms |
| Laurier-tin | arbuste | silhouette | 108 | 150 | 480 ms |
| Laurier-tin | arbuste | intermediaire | 1500 | 1500 | 927 ms |
| Laurier-tin | arbuste | complet | 4898 | 8000 | 1624 ms |
| Pelouse (plaque) | touffe | silhouette | 24 | 40 | 26 ms |
| Pelouse (plaque) | touffe | intermediaire | 400 | 400 | 143 ms |
| Pelouse (plaque) | touffe | complet | 2800 | 3000 | 1022 ms |
| Herbe haute (prairie) | touffe | silhouette | 24 | 40 | 19 ms |
| Herbe haute (prairie) | touffe | intermediaire | 398 | 400 | 152 ms |
| Herbe haute (prairie) | touffe | complet | 2175 | 3000 | 499 ms |
| Stipa cheveux d'ange | touffe | silhouette | 24 | 40 | 20 ms |
| Stipa cheveux d'ange | touffe | intermediaire | 397 | 400 | 93 ms |
| Stipa cheveux d'ange | touffe | complet | 2270 | 3000 | 468 ms |
| Miscanthus (roseau de Chine) | touffe | silhouette | 24 | 40 | 16 ms |
| Miscanthus (roseau de Chine) | touffe | intermediaire | 397 | 400 | 89 ms |
| Miscanthus (roseau de Chine) | touffe | complet | 1930 | 3000 | 348 ms |
| Lavande | touffe | silhouette | 24 | 40 | 16 ms |
| Lavande | touffe | intermediaire | 398 | 400 | 104 ms |
| Lavande | touffe | complet | 1900 | 3000 | 284 ms |
| Fougère mâle | touffe | silhouette | 24 | 40 | 6 ms |
| Fougère mâle | touffe | intermediaire | 36 | 400 | 18 ms |
| Fougère mâle | touffe | complet | 432 | 3000 | 95 ms |
| Hosta | touffe | silhouette | 24 | 40 | 6 ms |
| Hosta | touffe | intermediaire | 64 | 400 | 9 ms |
| Hosta | touffe | complet | 248 | 3000 | 41 ms |
| Gaura (vivace fleurie) | touffe | silhouette | 24 | 40 | 13 ms |
| Gaura (vivace fleurie) | touffe | intermediaire | 400 | 400 | 91 ms |
| Gaura (vivace fleurie) | touffe | complet | 1020 | 3000 | 224 ms |
| Buis taillé en boule | touffe | silhouette | 24 | 40 | 13 ms |
| Buis taillé en boule | touffe | intermediaire | 400 | 400 | 104 ms |
| Buis taillé en boule | touffe | complet | 2840 | 3000 | 692 ms |
| Hortensia | touffe | silhouette | 24 | 40 | 9 ms |
| Hortensia | touffe | intermediaire | 400 | 400 | 73 ms |
| Hortensia | touffe | complet | 2564 | 3000 | 561 ms |

## Entrée par la géométrie existante

On sélectionne, puis on lance Curiosity et on choisit une essence dans Végétation (on peut aussi
lancer d'abord : la commande demande alors de désigner les objets). On ne dessine rien dans la
commande.

| Objet sélectionné | Résultat |
|---|---|
| point | un sujet |
| courbe ouverte | un alignement, à l'écart réglé (ajusté pour tomber juste aux deux bouts) |
| courbe fermée | un massif à l'intérieur (ou un alignement sur le contour, au choix) |
| surface, polysurface, maillage | un massif qui suit le relief |
| face d'un volume (on la clique) | un massif sur cette face seule |

Plusieurs objets de natures différentes peuvent être sélectionnés ensemble : une seule plantation.
Refus expliqués dans la ligne de commande : courbe de longueur nulle, surface verticale ou vide,
objet d'une autre nature.

Une surface est relevée vue de dessus en une grille d'altitudes (56 pas sur le grand côté), qui
donne le relief. Son contour (le bord et les trous) est lu à part, exactement : les bords de la
surface si elle est seule, la silhouette de son maillage pour une polysurface, un volume ou un
maillage. C'est ce contour qui dit où planter. S'il ne se lit pas, le rectangle de la grille sert
d'emprise, comme avant le 29/12.

**Face d'un volume.** Quand la commande demande où planter, un clic sur un volume fermé prend la
face cliquée, pas le volume : le dessus d'une dalle, d'une jardinière, d'un socle. C'est la
convention de la disposition dans une emprise (`gdl_disposer.designer`), et le lien mémorisé a le
même format (`identifiant|face`). Un volume sélectionné avant de lancer la commande est pris en
entier, vu de dessus, comme avant. Une surface seule, un maillage ou une polysurface ouverte (un
terrain en plusieurs nappes) sont toujours pris entiers. Une face verticale est refusée avec un
message. Par script : `curiosity.poser("vegetation:pelouse", volume, face=n)`.

**Rien ne dépasse d'un massif** (courbe fermée, surface ou face). Une touffe (herbes, vivaces, buis,
hortensia) reste à son rayon du bord. Le rayon est mesuré sur les blocs des variantes, pas pris à
l'envergure déclarée, que des brins retombants dépassent (pelouse : 0,38 m pour 0,30 déclaré). Un
arbre ou un arbuste a son pied dans l'emprise, sa couronne peut la déborder. À la pose, un dernier
contrôle réduit le sujet qui dépasserait malgré tout (variation de taille, essence ou échelle
modulées). Dans une emprise plus étroite que la touffe, les sujets sont réduits et la ligne de
commande le dit.

**Le bord est garni.** Le semis pose d'abord un rang le long du contour et des trous, un sujet dans
chaque angle, puis remplit l'intérieur en choisissant chaque fois, parmi quelques points tirés au
hasard, le plus éloigné des sujets déjà posés. Le nombre de sujets reste celui de la densité réglée.
Le « retrait depuis le bord » des réglages avancés s'applique aussi aux surfaces.

**Mise à jour après coup.** La plantation garde ses réglages (texte utilisateur `GDL_PARAMS`, comme
tous les objets Curiosity) et les identifiants de ses objets d'origine (`Curiosity Support`). Quand
on la sélectionne et qu'on relance Curiosity, elle relit ces objets s'ils existent encore : une
courbe modifiée est suivie. Sinon elle garde son tracé.

### La plantation suit son contour (31/12)

Quand un des objets d'origine change (contour, courbe longée, surface, face, points), la plantation se refait avec ses réglages et garde son
identifiant. Tous ses supports sont suivis.

- **Un point tiré ne redistribue pas les plantes.** Celles qui sont encore dedans restent en place ; les vides sont complétés, à la densité
  réglée. Déplacé ou tourné d'un bloc, le contour emporte ses plantes. Une touffe que le bord tenait petite reprend sa taille quand il
  s'éloigne.
- **Le résultat ne dépend que du contour et des réglages**, pas du chemin : le semis de départ est gardé dans les réglages (`depart`), et tout
  en est recalculé. C'est ce qui permet à Ctrl+Z de rendre exactement l'état d'avant.
- **Changer la graine** oublie le semis de départ : c'est le moyen de tout redistribuer.
- **Contour ouvert ou trop petit** : la plantation garde sa forme et une ligne dit pourquoi ; elle se refait dès que le contour redevient bon.
- **Contour effacé** : la plantation reste. **Plantation déplacée seule** : elle revient sur son contour à la modification suivante.
- **Copiés ensemble**, contour et plantation forment une paire à part. La courbe copiée n'est écoutée par le plugin qu'après une première mise
  à jour : si on tire d'abord la copie, `CuriosityRegenerer` la rattrape. Plantation copiée sans son contour : elle ne bouge plus, même si
  l'originale est effacée ou déplacée (l'objet porte son propre identifiant, `gdl_suivi.signer`).
- **Plantation posée avant** : elle ne suit pas, jusqu'à ce qu'on rouvre et valide ses options.

Mesuré dans Rhino 9.2 (Mac) le 31/12, un point tiré : lavande sur 60 m² 0,1 s, oliviers sur 1 000 m² 0,02 s, disposition de plantes 0,07 s,
parterre 0,2 s (1,4 s sur un Mac chargé), buis serré sur 1 000 m² (5 600 plants) 1,0 s. Contour déplacé : 0,1 s au plus.

Limites : pas de conservation avec une modulation active ; pour une ancienne plantation à plusieurs supports, l'allure des plantes change à la
première mise à jour, à partir du deuxième support.

Code : `gdl_constance.py` (garder et compléter, Python pur), `gdl_suivi.py` (lien, copies, bloc refait sur place), branchés à `gdl_lien.py`.
Essai : `tools/test_suivi.py` ; dans Rhino : `tools/rhino_essai_suivi.py`.

## Réglages

- **Plante** : essence, niveau de détail, hauteur, variation de taille d'un sujet à l'autre,
  nombre de variantes, graine, saison (été, automne, hiver : les caducs perdent leurs feuilles et
  montrent leurs rameaux ; les graminées sèchent). Avancés : courbure (branches des arbres,
  retombée des brins), densité du feuillage.
- **Disposition** : courbe fermée à remplir ou à longer, écart sur une courbe, sujets pour 100 m² et
  distance minimale dans un massif, rotation au hasard. Avancé : retrait depuis le bord.
- **Mélange** : deuxième et troisième essences avec leur part (tous genres confondus : on peut
  mêler un arbre, un arbuste et une graminée).
- **Modulation** : onglet retiré de l'interface, voir ci-dessous.

Changer d'essence remet sa hauteur et sa disposition types.

## Modulateurs

La plantation déclare un rôle, « Sujets plantés », et cinq cibles. `u` court le long de la courbe ;
dans un massif, `u` et `v` sont la place dans le rectangle englobant ; `p` est la position en
mètres depuis l'origine de la plantation (attracteur).

| Cible | Effet | Bornes par défaut | Pas |
|---|---|---|---|
| `hauteur` | hauteur du sujet (m), par l'échelle de l'instance : aucun bloc en plus | 0,3 à 2,5 fois la hauteur réglée | — |
| `densite` | facteur sur la densité : dans un massif, probabilité de garder un sujet ; sur une courbe, écart local = écart / facteur | 0 à 3 | — |
| `courbure` | facteur sur la courbure des branches ou la retombée des brins | 0 à 2 | 0,5 |
| `rotation` | degrés ajoutés à la rotation du sujet | — | — |
| `echelle` | facteur d'échelle | 0,2 à 3 | — |

La courbure change la forme : chaque valeur demande ses propres blocs. D'où le pas de 0,5 par
défaut (cinq jeux de variantes au plus). Les bornes et le pas par défaut sont dans
`gdl_vegetation.BORNES` et exposés par `spec["modulation_bornes"](values)` →
`{cible: (minimum, maximum, pas)}`, en attendant l'interface de `docs/modulation-interface.md`
(absente de la branche `modulation` au moment d'écrire). Les bornes et le pas que l'utilisateur
règle sur un branchement (champs min, max, pas de l'onglet) s'appliquent d'abord ; celles du
générateur servent de garde-fou. Les valeurs ramenées dans les bornes sont annoncées dans la ligne
de commande.

## Interface pour l'outil de semis de `dispositions`

`docs/disposition-interface.md` n'existe pas encore sur la branche `dispositions`. En attendant,
`gdl_vegetation` expose ce qu'un outil de semis attend, au format des sources de
`gdl_repartition` (`"bloc:<nom>"`) :

```python
import gdl_vegetation as G
G.especes()                    # [(clé, nom)] ; G.especes("arbre"), ("arbuste"), ("touffe")
G.encombrement("lavande")      # (diamètre, hauteur) en mètres : pour la distance minimale
G.sources(doc, "lavande", detail="intermediaire", nombre=4, graine=1,
          courbure=1.0, feuillage=1.0, saison="ete")
# -> ["bloc:Curiosity végétation lavande intermediaire 1 3f2a1c", …] : les variantes, créées au
#    besoin, pied à l'origine, à l'échelle du modèle. À poser telles quelles (rotation et échelle
#    libres : la hauteur d'un sujet se règle par l'échelle de l'instance).
G.variantes(doc, "lavande", …) # les mêmes, en définitions de blocs
G.purger(doc)                  # retire les blocs de variantes qui ne servent plus
```

### Disposition dans une emprise (08/12)

`gdl_vegetation.DISPOSABLES` déclare les 21 essences à l'outil commun (`gdl_disposer`, qui lit déjà
ce module) : une entrée par essence, libellée avec sa famille (« Lavande (vivaces) »), à sa taille
réelle (envergure × envergure × hauteur), niveau intermédiaire. `disposable(dims, reglages)` rend
les maillages du sujet à la hauteur demandée, pied à l'origine. On sème donc un massif mêlé sans
placer les plantes une par une : courbe fermée, Curiosity, « Disposition dans une emprise », mode
semis, éléments choisis dans le menu.

Le générateur de végétation lui-même (points, courbes, surfaces) sème maintenant avec
`gdl_emprise.semis` ; le semis provisoire et `demo_semis` sont retirés.

### Modulation (08/12)

Réglages déclarés par `M.cible`, rôle « Sujets plantés », avec la portée (étendue en u, un sur n) :

| Réglage | Bornes proposées | Pas |
|---|---|---|
| hauteur | 0,6 à 1,4 × la hauteur réglée | continu |
| densité (facteur) | 0,2 à 2 | 0,05 |
| échelle | 0,7 à 1,3 | 0,05 |
| rotation | −180 à 180° | 15° |
| courbure | 0,5 à 1,5 | 0,5 |
| niveau de détail | 1 (silhouette) à 3 (complet) | entier |
| essence du mélange | 1 à 3, quand il y a un mélange | entier |

Garde-fous appliqués ensuite, quoi qu'on règle : hauteur 0,3 à 2,5 × la hauteur réglée, densité 0 à 3,
courbure 0 à 2, échelle 0,2 à 3.

### Ce qui manque à l'outil commun pour la végétation

1. **Variantes par élément** : la disposition fait une définition de bloc par élément ; tous les
   chênes d'un semis sont donc le même. Il faudrait qu'un élément puisse déclarer n variantes
   (par exemple `"variantes": 4`, la fonction recevant `reglages["variante"]`), tirées au hasard.
2. **Niveau de détail et saison** : ce sont des réglages de l'élément, figés dans `DISPOSABLES`
   (intermédiaire, été). Il faudrait des réglages d'élément exposés dans la fenêtre, sinon il faut
   trois entrées par essence.
3. **Alignement le long d'une courbe ouverte** : `gdl_emprise.contour` suit un contour fermé.
4. **Relief** : le semis est plan ; sur une surface, la végétation garde sa propre pose.
5. **Proportions du mélange** : à confirmer dans Rhino (les parts existent dans `semis`, pas vues
   dans la fenêtre depuis cette branche).
6. **Distance minimale par élément** : une seule distance pour tout le mélange, alors qu'un arbre
   et une touffe n'ont pas le même encombrement (`encombrement` est déclaré, pas encore utilisé).

## Rangement dans la palette (30/12)

Retour sur la 0.5.2 : le semis de plantes était au bouton « Dispositions de mobilier », et le bouton Végétation ne
montrait qu'un arbre. Le catalogue, lui, rangeait déjà bien (catégorie « Végétation » : six familles, puis
« Dispositions, pour en poser plusieurs d'un coup » avec « Semis de plantes »). L'écart venait de la palette seule :
`gdl_palette` trie par **préfixe du choix** et non par catégorie du catalogue. `EMPRISE:vegetation` a le préfixe des
dispositions, donc il sortait au bouton Dispositions ; et le bouton Végétation avait un type par défaut
(`VEGETATION:chene`), donc il le posait sans ouvrir le catalogue.

Corrigé dans `rhino/gdl_palette.py` (fichier commun) : `OUTILS["vegetation"]` n'a plus de type par défaut, `REDUIT`
lui donne le préfixe `VEGETATION` et le choix `EMPRISE:vegetation`, `ECARTE` retire ce choix du bouton Dispositions.
`tools/test_palette.py` contrôle que le bouton Végétation montre exactement la catégorie « Végétation » du catalogue,
que le bouton Dispositions n'en montre rien, et que chaque entrée a sa vignette.

Ce qui ne change pas : l'identifiant d'un semis posé (`CURIOSITY-Emprise`), donc ses options et « Changer de type… ».
Reste : un semis de plantes sélectionné puis un clic sur le bouton Végétation ouvre le catalogue au lieu de ses
options (le bouton reconnaît ses objets à leur identifiant, et celui-ci est commun à toutes les dispositions) ;
`CuriosityModifier`, `Curiosity` et le bouton Dispositions les rouvrent. Alignement, haie et massif ne sont pas des
entrées du catalogue : c'est ce que fait une essence posée sur une courbe ou dans un contour. Les macros
« Alignement de tilleuls » et « Pelouse » restent au clic droit.

## Fichier commun modifié

`rhino/gdl.py` :
1. enregistrement du générateur (import, sélecteur, modification d'une plantation posée) ;
2. **changement de comportement** : une sélection qui ne contient aucun objet Curiosity n'affiche
   plus « La sélection ne contient aucun objet de Curiosity » ; le sélecteur s'ouvre, et le
   générateur choisi reprend la sélection. C'est le geste demandé par la consigne (« on sélectionne
   la courbe, puis on génère »), et il sert aussi au garde-corps, qui désigne déjà sa courbe avec
   la présélection. À faire reprendre par les autres branches si le coordinateur le valide.

`rhino/curiosity.py` (29/12) : `_poser_vegetation` passe les objets d'entrée à `creer` au lieu de
répondre à une question de la commande (la désignation ne passe plus par `rs.GetObjects`), et
l'outil `vegetation` accepte `face=n`, comme `emprise`.

## État au 08/12

### (a) Ce qui marche

Vu dans Rhino 9 le 08/12 (9.1, document vide en centimètres ; captures et journaux dans
`travail/revue/vegetation/`, scripts `tools/rhino_revue_vegetation.py` et `tools/rhino_revue_vegetation_2.py`,
sans erreur, document rendu vide) :
- les 21 essences aux trois niveaux de détail, tous les plafonds de faces tenus ;
- la fenêtre de réglages se construit (onglets Plante, Disposition, Mélange, Modulation), le changement
  d'essence garde les supports ;
- corrections du 06/12 : touffes sans forme de champignon, chêne aux branches basses relevées, densité
  modulée par un attracteur sur une surface en relief (49 sujets posés sur le relief), maillages
  remplis en bloc ;
- pose sur points, alignement le long d'une courbe ouverte (hauteur et courbure modulées), mélange de
  trois essences dans un contour fermé (204 sujets), feuillage d'hiver et d'automne, refus d'une
  surface verticale ;
- essence modulée par une rampe : lavande, puis stipa, puis miscanthus le long de la courbe ;
- niveau de détail modulé : silhouette, intermédiaire, complet le long de la courbe ;
- `gdl_disposer` voit les 21 éléments et les sème à leur taille : massif lavande, stipa, miscanthus
  (65 sujets sur 54 m²) et bosquet bouleau, chêne, amélanchier (36 sujets sur 3 150 m²).

Temps mesurés dans Rhino 9 le 08/12 :

| Opération | Temps |
|---|---|
| 252 blocs (21 essences, 3 détails, 4 variantes) | 12,8 s (165 s le 06/12, avant le remplissage en bloc) |
| Une variante, en moyenne | 51 ms |
| Une variante, au pire (pin parasol ou chêne complet, 14 000 à 15 000 faces) | 0,32 à 0,34 s |
| Mélange de trois essences, 204 sujets (blocs déjà créés) | 0,02 s |
| Alignement, détail modulé, 10 chênes (12 blocs créés) | 1,9 s |
| Massif par `gdl_disposer`, 65 sujets | 0,09 s |
| Bosquet par `gdl_disposer`, 36 arbres | 0,24 s |

### Remplissage des maillages : panne sous Rhino 9.2 et correction (29/12)

Le remplissage en bloc marchait sous Rhino 9.1 (08/12) et échouait sous Rhino 9.2 (Python 3.13) :
`AddVertices` a deux variantes (`Point3d`, `Point3f`) et ce Python refuse désormais un tableau de
`Point3f` (« cannot be converted to IEnumerable[Point3d] »). Curiosity retombait sans bruit sur le
remplissage sommet par sommet. Les sommets sont maintenant copiés dans un tableau de `Point3d`.

Mesuré dans Rhino 9.2 (`tools/rhino_mesure_maillage.py`, document neuf en centimètres) :

| Mesure | Sommet par sommet | En bloc |
|---|---|---|
| 164 maillages (21 essences, niveau complet, 4 variantes, 376 537 faces), remplissage seul | 6,8 s | 0,8 s |
| Plantation de 60 arbres (chêne, bouleau, amélanchier, niveau complet, 12 blocs créés) | 2,2 s | 0,6 s |

Le rapport est de 8,6 sur le remplissage seul et de 3,6 sur une pose, où le calcul des formes compte
aussi (1,5 s pour les 84 plantes de la première ligne). Avant la correction, la pose « en bloc »
prenait 2,2 s comme la voie lente. Non essayé : Rhino 7 (IronPython), Rhino 8, Windows.

### Bord des massifs, débord et face d'un volume (29/12)

La campagne « comme un utilisateur » avait vu un massif de buis au bord nu et une pelouse qui
débordait de sa surface de 20 à 40 cm. Les deux venaient du semis : des points tirés au hasard, sans
égard pour le rayon des sujets, donc des centres jusque sur le contour et des plages vides là où le
hasard n'avait rien tiré. Mesure hors Rhino, pose rejouée sur les vrais maillages (sommets des
touffes), buis sur 5 × 3 m et pelouse sur 6 × 4 m, réglages par défaut, trois tirages :

| | Avant | Après |
|---|---|---|
| Dépassement du contour | 0,33 à 0,40 m | 0 |
| Bord garni, à 10 cm du contour | 85 à 93 % | 97 à 100 % |
| Plus longue plage nue le long du bord | 0,45 à 1,50 m | 0,05 à 0,20 m |
| Nombre de sujets | 67 et 107 | 67 et 107 |

Temps du semis seul : 4 440 touffes sur 1 000 m² en 0,2 s, 17 760 sur 4 000 m² en 0,6 s, 1 758 dans
une ellipse de 240 sommets avec un trou en 1,6 s (Python 3 du poste, hors Rhino).

Une plantation posée avant garde son dessin tant qu'on ne rouvre pas ses réglages ; rouverte, elle
est replantée avec le nouveau semis (le tirage change).

**Vérifié par script hors Rhino** (`tools/test_vegetation.py`) **et dans Rhino 9.2, moteur
Python 3, Mac** (`tools/rhino_revue_vegetation_3.py`, 29/12, document en centimètres) : mesuré sur
les sommets posés, rien ne dépasse (0,000 m) pour le buis en rectangle (trois tirages) et en L, la
pelouse sur une surface plane, un disque troué (contour lu en deux boucles, rien dans le trou), une
nappe inclinée et la face du dessus d'une boîte ; bord garni à 97 à 99 %, plus longue plage nue
0,10 à 0,20 m ; face verticale et face disparue refusées avec leur message ; lien `id|face` écrit
et relu. Journal `journal3_py3.txt` et cinq captures `revue3_*.png` dans
`travail/revue/vegetation/`. **Pas essayé** : le clic sur la face d'un volume et la fenêtre
d'options (à la main), Rhino 7 et 8, Windows.

### (b) Défauts vus et ce qui reste

- **Semis de l'outil commun, réglage « éléments sans contact » (coché par défaut)** : le plus grand
  élément du mélange fixe la distance de tous, et sa demi-diagonale la marge. Le même massif passe de
  65 sujets à 6. Pour la végétation il faut le décocher ; le préréglage « Végétation » de
  `gdl_disposer` devrait le faire (`"sans_contact": 0`), à décider côté dispositions (fichier commun
  non touché). Décoché, une bande reste vide le long du bord (marge égale à la plus grande demi-diagonale).
- **Hauteur déclarée et hauteur réelle diffèrent** pour plusieurs éléments de `DISPOSABLES` (la taille
  déclarée est la hauteur nominale de l'essence) : hosta 1,01 m pour 0,55 (hampes florales),
  miscanthus 2,39 pour 1,70, prairie 0,66 pour 0,45, chêne 15,6 pour 14. L'encombrement au sol sert seul
  au semis ; à recaler si l'outil commun se met à lire la hauteur.
- **Envergure déclarée et rayon réel diffèrent** aussi (29/12) : chêne 8,8 m de rayon pour 6 déclarés,
  laurier-tin 1,6 pour 0,9, miscanthus 1,4 pour 0,6, stipa 0,7 pour 0,25. Le massif du générateur
  mesure maintenant le rayon réel des touffes ; `DISPOSABLES` déclare toujours l'envergure nominale à
  l'outil commun, et les valeurs par défaut (densité, distance) en sont tirées.
- Un arbuste bas (laurier-tin) est traité comme un arbre : son pied seul est tenu dans l'emprise.
- Mur végétal : une face verticale est refusée, la plantation se fait vue de dessus.
- Pots, jarres, jardinières (profil de révolution réutilisable) et plantes d'intérieur : **pas commencé**.
- Lien avec l'Historique de Rhino.

### (c) Non vérifié

- Rhino 7 (IronPython 2.7) : jamais exécuté, seulement une syntaxe prudente et `tools/verif_py27.py`.
- La fenêtre réellement ouverte et manipulée à la main (les scripts la construisent sans l'afficher) ;
  les gestes « créer » puis « modifier » une plantation existante ; le sélecteur et ses six familles à l'écran.
- La fenêtre de `gdl_disposer` avec les essences dans sa liste d'éléments (seul le calcul est passé).
- Unités autres que le centimètre ; un document déjà chargé.

### (d) Essais à la main

1. Dessiner une courbe fermée, la sélectionner, lancer Curiosity, choisir une vivace (Végétation > Vivaces) : le massif
   doit se semer dans le contour. Changer la densité, valider.
2. Dessiner une courbe ouverte, choisir Végétation > Arbres, tilleul de rue : un alignement.
3. Sélectionner la plantation, relancer Curiosity : la fenêtre doit rouvrir avec les réglages ;
   passer de « intermédiaire » à « silhouette » et regarder le poids du fichier.

Depuis la 0.5.3, la même règle vaut pour toutes les familles : le bouton « Dispositions » est retiré, et `gdl_palette.FAMILLES`
remplace `REDUIT` et `ECARTE` (voir `docs/palette.md`).
