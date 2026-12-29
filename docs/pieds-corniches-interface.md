# Pieds et corniches : interface pour les autres générateurs

Branche `pieds-corniches`. Deux modules sans dépendance entre eux, à **importer** (ne pas recopier) :

```python
import gdl_pieds as PI
import gdl_corniches as CO
```

Tout est en **mètres**, dans le repère local du générateur appelant (celui de son `build(values)`), z vers
le haut. La géométrie rendue est une liste `[(géométrie, (r, v, b), kind)]`, la même forme que le
résultat d'un `build` : on l'ajoute telle quelle à sa propre liste. Compatible Rhino 7 (IronPython 2.7)
et Rhino 9.

---

## 1. Pieds — `rhino/gdl_pieds.py`

### Modèles

`PI.MODELES` : clés dans l'ordre du catalogue. `PI.CATALOGUE[cle]` : `nom`, `style`, `reference`,
`genre`, `defauts`.

| clé | nom | genre | styles |
|---|---|---|---|
| `fuseau` | Fuseau conique à sabot | ponctuel | années 50 |
| `compas` | Compas | ponctuel | années 50 |
| `sabre` | Sabre | ponctuel | années 30 |
| `tourne` | Tourné à bagues | ponctuel | bohème |
| `gaine` | Gaine à sabot | ponctuel | Art déco |
| `gradins` | Gradins | ponctuel | Art déco |
| `epingle` | Épingle en fil d'acier | ponctuel | années 50 |
| `rond` | Rond droit | ponctuel | japandi |
| `boule` | Boule | ponctuel | années 30, bohème |
| `bloc` | Bloc massif | ponctuel | années 70 |
| `tulipe` | Tulipe (pied central) | central | années 50, années 70 |
| `croix` | Piètement en X | lineaire | années 30, années 70 |
| `patin` | Patin (cadre en fer plat) | lineaire | années 70 |
| `plinthe` | Plinthe en retrait | contour | Art déco, années 70 |

Genres : **ponctuel** (un pied par angle, plus des intermédiaires), **central** (un seul, au centre du
contour), **lineaire** (un cadre par petit côté du contour), **contour** (une pièce qui suit le contour).

`PI.modeles(style=None)` → `[(cle, nom)]`, filtré par style (`"annees30"`, `"artdeco"`, `"japandi"`,
`"boheme"`, `"annees50"`, `"annees70"`).

### Réglages, bornes et pas

`PI.reglages(modele)` → liste de dictionnaires `{"nom", "libelle", "genre", "defaut", "min", "max", "pas"}`
(genre `length`, `angle`, `int` ou `bool`). Ce sont les bornes et le pas par défaut à déclarer aux
modulateurs ; le défaut dépend du modèle.

| nom | libellé | min | max | pas |
|---|---|---|---|---|
| `hauteur` | Hauteur du pied | 0,03 | 1,20 | 0,005 |
| `haut` | Section en tête | 0,010 | 0,40 | 0,001 |
| `bas` | Section au sol | 0,005 | 0,80 | 0,001 |
| `inclinaison` | Inclinaison (degrés) | 0 | 25 | 1 |
| `retrait` | Retrait depuis le bord (jusqu'à l'axe du pied ; jusqu'à sa face pour sabre, gaine, gradins, bloc) | 0 | 0,50 | 0,005 |
| `portee` | Portée maximale entre pieds | 0,30 | 3,00 | 0,05 |
| `sabot` | Hauteur du sabot | 0 | 0,20 | 0,005 |
| `bagues` | Nombre de bagues (tourné, gradins) | 1 | 12 | 1 |
| `cadre_hauteur` | Hauteur de la ceinture | 0,020 | 0,30 | 0,005 |
| `cadre_epaisseur` | Épaisseur de la ceinture | 0,008 | 0,10 | 0,001 |
| `cadre_retrait` | Retrait de la ceinture depuis le bord (jusqu'à sa face extérieure) | 0 | 0,60 | 0,0005 |
| `nombre` | Nombre de pieds intermédiaires par grand côté | 0 | 8 | 1 |

Les quatre derniers n'existent que pour les pieds ponctuels (ceux de `PI.CADRES`).

`PI.valeurs(modele, **reglages)` → dictionnaire complet (défauts du modèle, surcharges ramenées dans les
bornes et arrondies au pas).

### Un pied

```python
p = PI.pied("fuseau", hauteur=0.18, haut=0.038, bas=0.020, inclinaison=8, direction=0.0)
```

- Repère : **le sol est z = 0, l'axe de fixation en tête passe par (0, 0)**, la tête est à z = `hauteur`.
- `inclinaison` (degrés) écarte le bas du pied dans la direction `direction` (radians, 0 = +x). Tête et
  semelle restent horizontales. Les sections carrées (sabre, gaine, gradins, bloc) restent parallèles
  aux axes x et y du pied, quelle que soit `direction`.
- Tout réglage omis prend le défaut du modèle. Autres réglages par mot-clé (`sabot=…`, `bagues=…`).
- Pour un genre `lineaire` : `longueur=` (m), le cadre est centré sur l'origine et court le long de x local.

Résultat `PI.Pied` :

| attribut | contenu |
|---|---|
| `geometrie` | `[(Brep, couleur, "pied")]` en mètres |
| `boite` | `Rhino.Geometry.BoundingBox` (encombrement, m) |
| `hauteur` | hauteur réelle (m) |
| `tete` | `(lx, ly)` : emprise de la fixation en tête (m), pour prévoir la platine ou vérifier qu'elle tient sous le meuble |
| `debord` | distance horizontale (m) dont le bas dépasse l'axe de tête du côté de `direction` |
| `pieces` | nombre de solides |
| `valeurs` | réglages effectivement appliqués |

### Un piètement sous un contour

```python
poses = PI.repartir(contour, modele="fuseau", retrait=0.04, portee=1.2)
pt = PI.pietement(contour, "fuseau", {"hauteur": 0.18, "retrait": 0.04}, doc=sc.doc, z=0.0)
out.extend(pt.geometrie)          # dans build(values) du meuble
dessous = pt.hauteur              # cote du dessous du meuble
```

- `contour` : liste de points `(x, y)` ou `(x, y, z)` en mètres (polygone, fermé d'office), ou une
  `Rhino.Geometry.Curve` fermée et plane **en mètres**. Le contour est l'emprise du dessous du meuble.
- `PI.repartir(contour, modele="fuseau", retrait=None, portee=None, intermediaires="auto", nombre=None)` → liste de poses
  `{"p": (x, y), "direction": radians, "angle": radians, "local": radians, "role": "angle" | "intermediaire" | "centre" | "cote" | "contour", "longueur": m, "u": 0..1}`.
  `direction` : vers l'extérieur du meuble. Pour poser soi-même : `PI.pied(modele, direction=pose["local"])`
  tourné de `pose["angle"]` autour de z puis déplacé en `pose["p"]` (`pietement` le fait).
  - ponctuel : un pied à chaque angle, rentré de `retrait` par rapport aux deux bords, dirigé vers
    l'extérieur (bissectrice) ; un pied intermédiaire dès qu'un côté dépasse `portee` (autant qu'il en
    faut, à entraxes égaux, dirigés perpendiculairement au bord). Cercle ou ellipse : pieds à entraxes
    égaux (trois si le périmètre est sous 2 m, quatre au-delà, plus selon la portée). Autre courbe (coins
    arrondis, forme libre) : quatre pieds aux points les plus proches des angles du rectangle englobant.
  - central : une pose au centre de gravité. lineaire : une pose au milieu de chacun des deux petits
    côtés (rentrée de `retrait`), `longueur` = longueur du côté moins deux retraits ; une troisième au
    milieu si la longueur du meuble dépasse `portee`. contour : une pose, le contour rentré de `retrait`.
- `PI.pietement(contour, modele, valeurs=None, doc=None, z=0.0, loi=None)` → `PI.Pietement` :
  `geometrie`, `poses`, `boite`, `hauteur`, `pieces` (nombre de pieds), `messages` (liste de textes : pied
  qui dépasse du contour, contour trop petit…).
  - `doc` fourni : chaque pied est une **instance de bloc** (une définition par modèle et jeu de
    réglages, nommée `Curiosity Pied …`), à préférer. `doc=None` : solides copiés.
  - `z` : cote du sol dans le repère de l'appelant.
  - `loi` : fonction de modulation `f(role, i, j, u, v, vals, p)` (celle de `gdl_modulation.loi`) ;
    rôle `"pied"`, `u` = position du pied le long du contour (0..1). Paramètres modulables :
    `inclinaison`, `haut`, `bas`, `rotation` (degrés, autour de l'axe du pied). La hauteur n'est pas
    modulable pied par pied (le meuble doit rester d'aplomb).

### Cadre sous le plateau, pieds intermédiaires, traverse centrale (0.5.2)

Trois options à choix, à passer dans les réglages de `pietement` à côté des valeurs numériques :

| option | valeurs | sans l'option |
|---|---|---|
| `cadre` | `"aucun"`, `"ceinture"` | `"aucun"` |
| `intermediaires` | `"auto"` (un pied de plus dès que l'écart entre deux pieds dépasse `portee`), `"aucun"`, `"nombre"` (`nombre` pieds sur chaque grand côté) | `"auto"` |
| `traverse` | `"auto"`, `"aucune"`, `"une"` (toujours au moins une) | `"aucune"` |

**Rien ne change pour qui n'en parle pas** : `pietement(contour, modele, {...})` sans ces options rend le
même piètement qu'avant, sans cadre. C'est la commande Pieds qui propose le cadre du modèle
(`PI.CATALOGUE[modele]["choix"]`), par `PI.parametres` et `PI.contraindre`.

```python
pt = PI.pietement(contour, "rond", {"hauteur": 0.72, "cadre": "ceinture", "cadre_hauteur": 0.08,
                                    "intermediaires": "auto", "traverse": "auto"}, doc=sc.doc)
pt.cadre          # nombre de pièces du cadre ; elles sont dans pt.geometrie avec le genre "cadre"
```

- **Ceinture** : traverses sous le contour, dessus au dessous du plateau, face extérieure à
  `cadre_retrait` du bord, de section `cadre_hauteur` × `cadre_epaisseur`, de la couleur du pied.
  Pieds ronds, fuselés, compas : une traverse par côté, coupée d'onglet aux angles, qui file à travers
  les pieds intermédiaires. Pieds à section carrée (sabre, gaine, gradins, bloc) : la traverse s'arrête
  sur la face de chaque pied. Contour rond ou ovale : un anneau qui suit la courbe. Angles rentrants (L)
  traités comme les autres.
- Par défaut la ceinture est **dans l'axe des pieds** (`PI.cadre_dans_l_axe(modele, valeurs)`).
  `PI.contraindre` l'y remet quand le retrait des pieds, leur section en tête ou l'épaisseur de la
  ceinture change ; un retrait de ceinture saisi ensuite est gardé. Si la ceinture ne touche plus les
  pieds, un message le dit.
- La ceinture est limitée à 60 % de la hauteur du pied (message). Sans objet pour la tulipe, le
  piètement en X, le patin et la plinthe (message).
- **Traverse centrale** (seulement avec une ceinture) : en travers du grand sens, d'un long côté à
  l'autre, au droit des pieds intermédiaires ; sans pied intermédiaire, une traverse tous les `portee`.
- **Nombre imposé** : sur les côtés qui font au moins les deux tiers du plus long ; contour rond : ajouté
  au nombre de pieds du tour.
- Défauts de la commande Pieds :

| modèle | cadre proposé | ceinture (hauteur × épaisseur) | portée |
|---|---|---|---|
| fuseau | ceinture | 5 × 2,2 cm | 1,60 |
| compas | ceinture | 5 × 3 cm (tube d'acier) | 1,60 |
| sabre | ceinture | 7 × 2,5 cm | 1,60 |
| tourné | ceinture | 5 × 2,5 cm | 1,60 |
| gaine | ceinture | 6 × 2,2 cm | 1,60 |
| rond | ceinture | 6 × 2,5 cm | 1,60 |
| bloc | ceinture | 8 × 3 cm | 1,80 |
| gradins, épingle, boule | aucun | 4 × 2,2, 3 × 3, 3 × 2,2 cm si on l'active | 1,20, 1,40, 1,00 |
| tulipe, X, patin, plinthe | sans objet | | |

  Ces sections sont proportionnées aux pieds par défaut, qui sont des pieds de meuble bas (9 à 40 cm).
  Pour une table (pieds de 72 cm), 8 × 2,5 cm.

Le calcul (positions, ceinture, traverses) est dans `rhino/pieds_plan.py`, sans Rhino :
`PL.repartir(contour, modele, retrait, portee, intermediaires, nombre)`,
`PL.ceinture(contour, modele, valeurs, poses, traverse)` → `{"pieces": [{"pts", "trou", "role"}], "hauteur", …}`.
Essai : `python3 -B tools/test_pieds.py`.

**Objet posé avant la 0.5.2.** Ses réglages n'ont pas ces options : il est reconstruit sans cadre, et
rouvrir ses options montre « Cadre : aucun » (valeur cachée `pied_etat`, absente des anciens objets).
On peut alors activer le cadre. Sa portée enregistrée est gardée.

`PI.cibles()` : `[("pied", "Pieds", [M.cible(…), …])]` avec bornes et pas, à ajouter aux cibles de modulation de son
générateur (`spec["modulation"]`).

`PI.parametres(prefixe="pied_", modele="fuseau")` → liste de `gdl_core.P` (modèle, cadre, pieds
intermédiaires, hauteur, sections, inclinaison, retrait ; en réglages avancés : sabot, bagues, portée,
nombre de pieds intermédiaires, hauteur, épaisseur et retrait de la ceinture, traverse centrale) à glisser dans un onglet
« Pieds » de sa fenêtre ; `PI.contraindre(values, changed, prefixe)` à appeler dans son `constrain` (au
changement de modèle, les réglages reprennent ses défauts) ; `PI.lire(values, prefixe="pied_")` →
`(modele, valeurs)` à passer à `pietement`. `PI.decrire(courbe_rhino, k)` → contour en mètres
(`{"pts", "forme", "z"}`) à ranger dans ses `values` (k = unités du document par mètre).

---

## 2. Corniches et moulures — `rhino/gdl_corniches.py`

### Profils

`CO.PROFILS` : clés dans l'ordre. `CO.CATALOGUE[cle]` : `nom`, `style`, `reference`, `defauts`.

| clé | nom | styles |
|---|---|---|
| `doucine` | Doucine | bohème |
| `talon` | Talon | bohème |
| `quart_de_rond` | Quart-de-rond | années 50 |
| `cavet` | Cavet | années 30 |
| `gorge` | Gorge | années 30 |
| `gradins` | Gradins | Art déco |
| `paquebot` | Paquebot (quart-de-rond et filets) | années 30 |
| `bandeau` | Bandeau plat | japandi |
| `biseau` | Biseau (chant en sifflet) | années 50, japandi |
| `tore` | Tore | années 70 |
| `joncs` | Joncs | Art déco, années 70 |
| `haussmann` | Corniche composée (bandeau, doucine, cavet) | bohème |

`CO.profils(style=None)` → `[(cle, nom)]`. `CO.reglages(profil)` → même forme que pour les pieds :

| nom | libellé | min | max | pas |
|---|---|---|---|---|
| `hauteur` | Hauteur du profil | 0,010 | 0,60 | 0,005 |
| `saillie` | Saillie du profil | 0,005 | 0,60 | 0,005 |
| `gradins` | Nombre de gradins ou de joncs | 1 | 12 | 1 |
| `decalage` | Décalage vertical | −3,0 | 3,0 | 0,005 |

`CO.profil(cle, hauteur=None, saillie=None, renverse=False, gradins=None)` → `CO.Profil` : `segments`
(courbes NURBS dans le plan xy : x = saillie depuis le support, y = hauteur), `hauteur`, `saillie`. Le
profil est fermé ; forme canonique « corniche » : dos contre le support en x = 0, le plus saillant en haut.
`renverse=True` : le plus saillant en bas (plinthe).

### Balayage

```python
c = CO.corniche(courbe, "gradins", hauteur=0.08, saillie=0.06, emploi="couronnement")
out.extend(c.geometrie)
```

`CO.corniche(courbe, profil="doucine", hauteur=None, saillie=None, emploi="corniche", cote=None,
accroche=None, renverse=None, retours=True, ferme=None, decalage=0.0, gradins=None, loi=None)`

- `courbe` : liste de points en mètres (polyligne ; `ferme=True` pour la refermer), ou
  `Rhino.Geometry.Curve` plane **en mètres**, ouverte ou fermée (droites, arcs, courbes libres). C'est
  **l'arête d'appui** : la ligne où le support (mur, flanc du meuble) rencontre le niveau de référence.
- `emploi` fixe l'accroche et le sens par défaut :

| emploi | la courbe est… | accroche | renversé |
|---|---|---|---|
| `corniche` | la ligne mur/plafond | `haut` (le profil descend sous la courbe) | non |
| `couronnement` | l'arête haute du meuble | `bas` (le profil monte au-dessus) | non |
| `plinthe` | la ligne mur/sol ou l'arête basse du meuble | `bas` | oui |
| `cimaise` | l'axe de la moulure sur le mur | `axe` | non |

- `cote` : `"gauche"` ou `"droite"` de la courbe dans son sens de parcours ; pour une courbe fermée,
  `"exterieur"` (défaut : couronnement, plinthe de meuble) ou `"interieur"` (corniche d'une pièce).
  Défaut d'une courbe ouverte : `"gauche"`.
- Angles : **onglets exacts** (section placée dans le plan bissecteur). Parties courbes : surfaces lisses.
- `retours=True` : à chaque bout d'une courbe ouverte, le profil se retourne à 90° vers le support
  (retour d'onglet) ; la moulure dépasse alors le bout de la courbe de sa saillie. `False` : coupe droite.
- `loi` : modulation, rôle `"corniche"`, `u` le long de la courbe ; paramètres `hauteur` et `saillie`.

Résultat `CO.Corniche` : `geometrie` (`[(Brep, couleur, "corniche")]`), `boite`, `pieces`, `solide`
(True si tous les volumes sont fermés), `longueur` (m), `messages`.

`CO.cibles()`, `CO.parametres(prefixe="corniche_", cle="doucine", emploi="corniche")`, `CO.contraindre` :
comme pour les pieds. `CO.lire(values, prefixe)` → dictionnaire d'arguments : `CO.corniche(trace, **CO.lire(values))`.
`CO.decrire(courbe_rhino, k)` → `(tracé en mètres, None)` ou `(None, texte du refus)` : le tracé (droites,
parties courbes échantillonnées, tangentes) se range dans ses `values` et se passe à `corniche`.
`CO.tracer(points, ferme=False)` fait le même tracé depuis des points.

Quand `loi` est donnée, les sections sont rapprochées (5 cm) et les surfaces lissées : plus lourd, à
réserver au cas où l'onglet Modulation est actif (`CO._loi(values)` rend `None` sinon).

---

## 3. Dans le sélecteur

Catégorie « Pieds et corniches » : **Pieds** (un jeu de pieds sous un contour fermé sélectionné) et
**Corniche** (le long d'une courbe sélectionnée), avec la fenêtre d'options commune, l'aperçu et l'onglet
Modulation. L'objet posé garde l'identifiant de sa courbe (texte utilisateur `Curiosity Courbe`) et ses
réglages, pour la régénération quand le mécanisme commun de la branche `escaliers` sera arrêté.

## 4. Ce que les modules ne font pas

- Pas de platine ni de quincaillerie de fixation : le pied s'arrête à z = `hauteur`.
- Pas d'adaptation au meuble (décision du 06/12) : c'est l'appelant qui passe son contour et sa cote.
- Corniche : courbe plane seulement (un refus expliqué sinon) ; pas de contrôle d'auto-intersection quand
  la saillie dépasse le rayon d'une courbe rentrante.
