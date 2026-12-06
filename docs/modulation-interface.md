# Modulation : interface des générateurs

Pour les branches qui ajoutent un générateur (banquette, cadres, pieds-corniches, végétation…).
Code : `rhino/gdl_modulation.py` (moteur, pur Python, IronPython 2.7 et Python 3) et
`rhino/gdl_modulation_fenetre.py` (onglet). Tests : `python3 tools/test_modulation.py`.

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
`{"module", "role", "param", "mode": "bornes", "min", "max", "pas", "entier", "unite", "couleur_a", "couleur_b"}`.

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
| `sequenceur` | 0/1 ou valeur | nombre de pas (1 à 8), mode « marche/arrêt » (`marche1..8`) ou « curseurs » (`valeur1..8`, 0 à 1, affichés dans l'unité du branchement), cadence, tours |

`M.euclide(n, k, rotation)` rend le motif de Bjorklund : E(3, 8) = 1 0 0 1 0 0 1 0.

## 5. Compatibilité

- **Rhino 7 (IronPython 2.7) et Rhino 9 (Python 3) :** ni f-strings, ni annotations ; vérifié par
  `python3 tools/verif_py27.py`.
- **Réglages existants** : un lien sans `"mode"` reste additif ; un réglage enregistré en patch
  (`"version": 2`, `gdl_patch.py`) est toujours lu. La vue patch est en pause, et les séquenceurs
  euclidien et 8 pas n'y existent pas encore.
