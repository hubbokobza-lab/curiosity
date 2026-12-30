Note historique du 28/12/2026.

# Modulation : interface des générateurs

Pour les branches qui ajoutent un générateur (banquette, cadres, pieds-corniches, végétation…).
Code : `rhino/gdl_modulation.py` (moteur, pur Python, IronPython 2.7 et Python 3) et
`rhino/gdl_modulation_fenetre.py` (onglet). Tests : `python3 tools/test_modulation.py`.

> **28/12 : modulateurs retirés de l'interface.** Plus d'onglet Modulation (drapeau
> `MODULATION_VISIBLE` de `gdl_modulation_fenetre.py`, faux par défaut). Le moteur et ce qui suit
> restent valables : les objets déjà posés avec une modulation se régénèrent à l'identique. Pour
> rétablir l'onglet : `MODULATION_VISIBLE = True`, ou Rhino lancé avec `CURIOSITY_MODULATION=1`.

## 1. Déclarer ce qui peut varier

Dans le `spec` du générateur :

```python
import gdl_modulation as M

def cibles(values):
    """[(rôle, libellé du rôle, [réglages])] : ce que l'onglet Modulation propose de faire varier."""
    return [
        ("barreau", "Barreaux", [
            M.cible("rotation", "Rotation", -30, 30, 5, unite="°"),
            M.cible("A", "Largeur", 0.02, 0.06, 0.005, unite="m"),
        ]),
        # réglages du générateur lui-même, évalués le long de la courbe
        ("banquette", "Banquette", [
            M.cible("assise", "Hauteur d'assise", 0.40, 0.48, 0.01, unite="m"),
            M.cible("coussins", "Nombre de coussins", 2, 6, entier=True),
            M.cible("module", "Largeur de module", 0.6, 2.4, 0.6, unite="m"),  # module de 60 cm
        ]),
    ]

spec = {..., "modulation": cibles}
```

- **L'onglet Modulation n'apparaît que si le spec a la clé `"modulation"`.** Un objet seul n'en a
  pas.
- **`M.cible(nom, libellé, mini, maxi, pas=0, entier=False, unite="")`** déclare les bornes et le pas
  par défaut d'un réglage. Ils deviennent les champs Minimum, Maximum et Pas du branchement, que
  l'utilisateur peut changer.
  - `pas` : arrondi des valeurs, compté à partir du minimum (0 : continu).
  - `entier` : valeur entière, avec un pas d'au moins 1 (nombre de travées, de barreaux…).
- **Un réglage déclaré en paire `(nom, libellé)`, sans bornes**, prend celles des transformations
  (`M.BORNES_TRANSFO` : rotation de −30 à 30° par pas de 5°, échelles de 0,8 à 1,2, décalage de 0 à
  10 cm), sinon de 0 à 1.
- **`M.bornes_auto(valeur, entier)`** propose ±50 % autour de la valeur réglée, pour un paramètre GDL
  dont on ne connaît que le défaut. C'est ce que fait le garde-corps.
- **La couleur (`M.COULEUR`) est toujours proposée.** On la pose avec `M.teinter(doc, definition, rgb)`.
- **Ne proposez pas ce qui casse l'objet.** Le garde-corps retire par exemple la hauteur de chaque
  poteau pour ne garder que la prise « Hauteur », qui fait tout suivre (`HORS_CIBLES` dans
  `gdl_garde_corps.py`).

## 2. Lire les valeurs modulées

### Éléments répétés (poteaux, barreaux, cases)

```python
loi = M.loi(values, None, base)   # base(role, param) -> valeur réglée, ou None
for i, (p, u) in enumerate(elements):
    vals = loi("barreau", i, 0, u, 0.0, {}, p)   # i, j : indices ; u, v : 0 à 1 ; p : point (m)
    couleur = vals.pop(M.COULEUR, None)
    ...  # vals["rotation"], vals["A"]…
```

### Objet continu (profil qui varie le long d'une courbe)

```python
h = M.valeur(values, "banquette", "assise", u, base=0.45)          # en un point u (0 à 1)
profil = M.echantillonner(values, "banquette", "assise", n=32, base=0.45)  # [(u, valeur)] de 0 à 1
```

- **Sans indice d'élément,** les séquenceurs « élément par élément » avancent avec u : le motif est
  parcouru une fois sur la longueur, ou `repetitions` fois.
- **Sans modulation active,** `valeur` rend `base`.

### La courbe d'entrée (module « Courbure »)

Le module « Courbure » vaut 0 là où la courbe d'entrée du générateur est droite et 1 là où elle tourne
le plus serré, puis passe par les bornes et le pas du branchement, comme les autres modules.
Il lit la courbe sous forme de **points `[x, y, z]` en mètres**, à l'abscisse u. Cette abscisse
doit être la longueur d'arc divisée par la longueur, mesurée sur ces mêmes points.

- **Courbe déjà dans `values["courbe"]`** (liste de points, comme le garde-corps et la cuisine) :
  rien à faire. `M.loi(values)`, `M.valeur` et `M.echantillonner` la lisent d'eux-mêmes.
- **Courbe gardée par identifiant** (`values["courbe_id"]` : banquette, dispositions) : passez les
  points.

  ```python
  crv = rs.coercecurve(values["courbe_id"])
  pts = M.points_de_courbe(crv, n=200, k=core.unit_factor(doc))  # polyligne : ses sommets
  loi = M.loi(values, None, base, courbe=pts)
  h = M.valeur(values, "banquette", "assise", u, base=0.45, courbe=pts)
  ```
- **Corniches** (profil balayé le long d'une courbe) : comme la banquette.
- **Cuisine** : comme le garde-corps. Le module ne voit que le tracé, pas les meubles.
- **Dispositions :** passez la courbe le long de laquelle les objets sont répartis.
  - Pour une répartition sur une surface (grille en u, v), il n'y a pas de courbe : le module vaut 0,
    ou 1 s'il est inversé.
- **Repère :** la courbure ne dépend pas de l'origine. Des points relatifs au premier sommet, comme
  dans le garde-corps, conviennent.
- **Courbe lisse :** échantillonnez-la finement (`points_de_courbe` : 200 points à longueur égale).
- **Polyligne :** elle n'a de courbure qu'à ses angles. C'est le réglage « Lissage » (en m) qui
  l'étale : somme des angles de virage dans une fenêtre de cette longueur, divisée par la longueur.
- **Sens :**
  - la courbure est signée dans le plan de la courbe : positive à gauche, négative à droite, vue du
    côté de la normale ;
  - la normale est le haut pour une courbe à plat ;
  - « à gauche seulement » ne garde que les virages à gauche, donc l'intérieur d'un virage à gauche
    pour un garde-corps posé dans le sens du tracé.
- **Courbe absente** (moins de 2 points) : le module vaut 0, ou 1 s'il est inversé.

### Garde-fous

Après les bornes du branchement, `M.garde_fou(param, x, limites)` ramène une valeur dans les limites
physiques de l'objet (échelles de 0,05 à 20, valeurs infinies…).
- À la pose, appelez `M.remettre_bornes()` au début, puis affichez `M.message_bornes()` à la fin
  (dans la ligne de commande, une seule fois par réglage).
- Pour un réglage propre au générateur (une hauteur, par exemple), passez vos propres limites :
  `M.garde_fou("assise", v, (0.3, 0.6))`.

## 3. Ce que fait un branchement « entre deux bornes »

- **Conversion.** La sortie du module est ramenée entre 0 et 1 (`M.normaliser`) : un module
  bipolaire va de −1 à 1 et passe en (f + 1) / 2 ; une formule ou une suite de valeurs est bornée à
  0..1. Puis `M.dans_bornes(t, lien)` la convertit en valeur.
- **Formule.** valeur = minimum + t × (maximum − minimum), arrondie au pas compté depuis le minimum.
  Elle ne sort jamais de [minimum, maximum], y compris quand le maximum est plus petit que le minimum
  (le module parcourt alors l'intervalle à l'envers).
- **Plusieurs branchements « bornes » sur un même réglage :** leurs t s'additionnent, bornés à 0..1,
  et ce sont les bornes du premier qui s'appliquent.
- **Ancien réglage additif.** Un branchement « Ajouter à la valeur réglée (profondeur) » ajoute
  profondeur × f + décalage, puis il est borné. Il est gardé pour les réglages d'avant le 06/12 et
  reste disponible dans les réglages avancés.

Stockage, dans `values["modulation"]["liens"][k]` :
`{"module", "role", "param", "mode": "bornes", "min", "max", "pas", "entier", "unite", "couleur_a", "couleur_b",
"roles", "u_min", "u_max", "un_sur", "depart", "indice"}`.

### Portée d'un branchement : sur quoi il agit (07/12)

Chaque branchement choisit ce qu'il module ; hors de sa portée, l'élément garde sa valeur de base.
Par défaut, la portée est tout l'objet, comme avant : un réglage enregistré sans ces clés ne change
pas.

| Clé | Défaut | Effet |
|---|---|---|
| `role` | `""` | un rôle (« Barreaux ») ; vide : « Tous les éléments » |
| `roles` | `[]` | quand `role` est vide, rôles cochés (vide : tous) ; un rôle choisi dans `role` passe avant |
| `u_min`, `u_max` | 0, 1 | étendue le long de la courbe ou de la surface (u, 0 à 1) |
| `un_sur`, `depart` | 1, 0 | un élément sur n, à partir du n° `depart` |
| `indice` | `"i"` | `"i"` : compté sur les éléments ; `"j"` : sur les rangées (une rangée sur deux) |

- **Dans l'onglet :** une ligne « Portée » sous chaque branchement : cases des rôles (quand il vise
  tous les éléments), « de u … à … », « un sur n », puis éléments/rangées et « à partir du n° ».
- **Dans le code :** `M.dans_portee(lien, role, u, i, j)` dit si un lien agit ; `M.appliquer`,
  `M.loi` et `M.valeur` le font d'eux-mêmes. `M.portee_texte(lien)` la dit en mots (texte
  utilisateur « Modulation »).
- **Objet continu** (`M.valeur`, sans indice) : `u_min`/`u_max` s'appliquent ; « un sur n » est
  ignoré, faute d'élément à compter.
- **Ce que le générateur doit faire pour que la portée marche :** déclarer un rôle par famille
  d'éléments dans `cibles` (§ 1 : poteaux, barreaux, lisses ; façades, caissons ; baguette…), puis
  appeler la loi avec ce même nom de rôle et avec le vrai `u` et les vrais `i`, `j` de chaque élément.
  Un rôle non déclaré ne se coche pas ; un `u` toujours nul rend l'étendue inopérante.
- **Pas dans la vue patch** (`"version": 2`), en pause.

## 4. Modules

| Type | Sortie | Réglages |
|---|---|---|
| `lfo` | 0..1 (−1..1 si bipolaire) | forme (sinus, triangle, carré, scie, aléatoire lissé), périodes, axe u/v, déphasage |
| `courbe` | 0..1 | points « u:valeur » |
| `bruit` | 0..1 | taille des taches, tirage, octaves |
| `attracteur` | 0..1 (1 au point) | x, y, z, rayon (m) |
| `rampe` | 0..1 | u, v, 1 − u, diagonale, radiale |
| `pas` | suite de valeurs | « 0 1 0.5 », élément par élément ou rangée par rangée |
| `formule` | expression | u, v, i, j, x, y, z, fonctions math, `bruit1(x, graine)` |
| `euclidien` | 0 ou 1 | pas (nombre), impulsions, rotation ; cadence (élément par élément, le long de u, le long de v), tours |
| `courbure` | 0 (droit) à 1 (virage le plus serré) | sens (les deux, gauche, droite), lissage (m), rayon qui donne 1 (m ; 0 : le plus serré de la courbe), inverser |
| `sequenceur` | 0/1 ou valeur | nombre de pas (1 à 8), mode « marche/arrêt » (`marche1..8`) ou « curseurs » (`valeur1..8`, 0 à 1, affichés dans l'unité du branchement), cadence, tours |

`M.euclide(n, k, rotation)` rend le motif de Bjorklund : E(3, 8) = 1 0 0 1 0 0 1 0.

## 5. Compatibilité

- **Rhino 7 (IronPython 2.7) et Rhino 9 (Python 3) :** ni f-strings, ni annotations ; vérifié par
  `python3 tools/verif_py27.py`.
- **Réglages existants** : un lien sans `"mode"` reste additif ; un réglage enregistré en patch
  (`"version": 2`, `gdl_patch.py`) est toujours lu. La vue patch est en pause, et les séquenceurs
  euclidien et 8 pas n'y existent pas encore.

## 6. Vérifié dans Rhino 9 (06/12, 21 h 00 – 21 h 09, verrou tenu)

Script `tools/rhino_modulation_bornes.py`. Il pose un garde-corps de 9 m (« Barreaux », entraxe
0,6 m, tracé en L), avec trois modules :
- un LFO bipolaire de 2 périodes sur la hauteur du garde-corps, bornes déclarées 0,90 à 1,20 m par
  pas de 5 cm ;
- un euclidien E(3, 8) sur la rotation des barreaux, de 0 à 45° par pas de 45° ;
- un séquenceur 8 pas, 5 pas en curseurs, sur la couleur des poteaux, du bleu au rouge.

| | Python 3.13 | IronPython (copie en `#! python 2`) |
|---|---|---|
| Pièces, temps de pose (bibliothèque chargée à froid) | 93 pièces, 22,7 s | 93 pièces, 38,8 s |
| Hauteurs des 16 poteaux | 0,90 / 0,95 / … / 1,20 : aucune hors bornes ni hors pas | idem |
| Barreaux (modulo 180°, tracé en L) | 0, 45, 90, 135 : le motif tourne bien de 0 ou 45° | idem |
| Couleurs des poteaux | 5 teintes du bleu au rouge, une par pas | idem (une teinte arrondie à 183 au lieu de 182) |
| Profil continu `M.echantillonner` (9 points) | 1,05 → 1,20 → 1,05 → 0,90 …, tout sur le pas | idem |
| Graphes de l'onglet (`_courbe_lien`) | hauteur de 0,9 à 1,2 ; rotation de 0 à 45 | idem |
| Nettoyage | 0 objet avant, 0 après, aucune définition, calque retiré | idem |

- **Captures :** `travail/revue/modulation/bornes_garde_corps_py3.png` et `bornes_garde_corps_ipy.png`.
- **Fenêtre de l'onglet :** construite et ouverte sans erreur dans une fenêtre non modale, dans les
  deux moteurs, puis fermée. Je n'ai pas pu la capturer à l'écran (accès à Rhino non accordé
  pendant l'essai).
- **Pas vérifié :**
  - les gestes à la souris dans l'onglet (cases du séquenceur, curseurs, champs Minimum, Maximum
    et Pas) ;
  - Rhino 7 lui-même. L'essai IronPython tourne dans Rhino 9.

## 7. Module Courbure vérifié dans Rhino 9 (07/12, 6 h 31 – 6 h 33, verrou tenu)

Script : `tools/rhino_modulation_courbure.py`.
- Garde-corps posés à x = −50 m, loin du tri d'Hubert, avec un entraxe de 1 m.
- Hauteur pilotée par la courbure, entre 0,90 et 1,20 m par pas de 5 cm.
- Document rendu tel quel dans les deux passes : 1 194 objets avant et après en Python 3, 1 189 avant et après
  en IronPython. L'écart de 5 objets entre les deux passes vient d'ailleurs, pas de cet essai.

| Cas | Python 3.13 | Ce qu'on voit poteau par poteau |
|---|---|---|
| S lisse, les deux sens | 210 pièces, 9,5 s | 0,90 m aux deux bouts et à l'inflexion (u = 0,5), 1,20 m aux deux virages les plus serrés (courbure 0,17 m⁻¹, à gauche puis à droite) |
| S, à gauche seulement | 0,6 s | Premier virage comme ci-dessus ; tout le second virage à 0,90 m |
| S, à droite seulement | 0,6 s | L'inverse |
| Zigzag (polyligne) sans lissage | 2,0 s | Courbure étalée entre les angles (0,95 à 1,20 m) : à éviter sur une polyligne |
| Zigzag, lissage 1,5 m | 0,3 s | 0,90 m partout sauf aux poteaux des angles : 1,05 m aux deux angles de 45°, 1,20 m à l'angle droit |

- **IronPython (copie en `#! python 2`) :** mêmes nombres de pièces et mêmes plages de hauteurs ;
  82,6 s au total, chargement à froid de la bibliothèque compris.
- **Captures :** `travail/revue/modulation/courbure_py3.png` et `courbure_ipy.png`. Elles sont peu
  lisibles : les étiquettes du document d'Hubert sont dans la vue. Les hauteurs ci-dessus font foi.
- **Pas vérifié :**
  - l'onglet à l'écran (champs du module, graphe qui suit la courbe) ;
  - Rhino 7 lui-même ;
  - un générateur qui passe `courbe=` par identifiant (banquette, corniches) : seul le garde-corps
    est branché, et la cuisine l'est d'office par `values["courbe"]`.
