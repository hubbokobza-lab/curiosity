# Brancher un générateur sur la disposition dans une emprise

La disposition dans une emprise (`rhino/gdl_disposer.py`, calculs dans `rhino/gdl_emprise.py`) remplit une courbe fermée d'éléments. Elle sert, entre autres, à :

- accrocher des cadres sur un mur ;
- disposer des vitrines dans une pièce ;
- répartir des luminaires au plafond ;
- semer de la végétation.

Les éléments disposés peuvent être :

- un objet de la bibliothèque ;
- un bloc Rhino ;
- un gabarit (une boîte) ;
- un élément fourni par un générateur d'une autre branche (cadres, végétation, armoire…).

Cette page décrit comment brancher un tel générateur. Le branchement ne demande qu'**une fonction**.

## 1. Déclarer ses éléments

Dans le module de la branche (`rhino/gdl_cadres.py`, `rhino/gdl_vegetation.py` ou `rhino/gdl_armoire.py`, déjà listés dans `gdl_disposer.MODULES`), il suffit de définir une liste `DISPOSABLES` :

```python
# rhino/gdl_cadres.py
def cadre(dims, reglages):
    """Rend la géométrie du cadre à ces dimensions (mètres)."""
    A, B, Z = dims["A"], dims["B"], dims["ZZYZX"]
    ...
    return [(brep, (180, 150, 90), "solid"), ...]

DISPOSABLES = [
    {"nom": "Cadre Art déco", "objet": cadre,
     "tailles": [(0.4, 0.03, 0.5), (0.6, 0.03, 0.45), (0.3, 0.03, 0.3)],
     "reglages": {"style": "art-deco", "moulure": 0.04},
     "libelle": "Cadre Art déco (cadres)"},
]
```

Un module qui n'est pas dans `MODULES` peut aussi appeler directement :

```python
import gdl_disposer
gdl_disposer.enregistrer("Cadre Art déco", cadre, tailles=[...], reglages={...})
```

Les éléments déclarés apparaissent :

- en tête du menu « Choisir un bloc… » de l'onglet Éléments ;
- avec leur vignette, calculée à la première taille.

La disposition les mémorise sous la forme `gen:<nom>`.

## 2. Ce que la fonction reçoit et rend

`objet(dims, reglages)` → `[(géométrie, (r, g, b), kind)]`

| | |
|---|---|
| **dims** | `{"A": largeur, "B": profondeur, "ZZYZX": hauteur}`, en mètres. Ce sont les dimensions de la place (convention des objets d'Archicad). |
| **reglages** | Le dict `reglages` déclaré, transmis tel quel (style, essence, moulure…). |
| **géométrie** | Un `Brep`, un `Mesh` ou une courbe RhinoCommon, en mètres (sans facteur d'unité : Curiosity met à l'échelle du document). Préférer des maillages pour l'organique, pour rester léger. |
| **kind** | `"solid"` en général ; `"guide"` pour un trait de construction, qui ira sur le calque des guides et sera ignoré par l'aperçu. |

**Repère de l'élément** (comme un objet d'Archicad) :

- X est la largeur ;
- Y est la profondeur, l'avant étant le côté −Y ;
- Z est la hauteur.

Sa position dans le repère n'a pas d'importance : la disposition recentre la boîte de la géométrie sur la place.

- **Sol ou plafond** (emprise horizontale) : l'empreinte est le plan X Y. L'élément est posé sur le plan, ou suspendu dessous avec « Plafond : suspendre ». Les tailles de la fenêtre donnent A × B ; l'épaisseur ou la hauteur donne ZZYZX.
- **Mur** (emprise verticale) : l'empreinte est la face X Z, le dos (Y max) contre le mur et l'avant (−Y) vers la pièce. Les tailles donnent A × ZZYZX ; l'épaisseur donne B. Un cadre se dessine donc debout, face vers −Y.

La fonction doit rendre l'élément **à la taille demandée**. La disposition ne déforme pas la géométrie, sauf la mise à l'échelle uniforme du semis (variation de taille).

## 3. Champs facultatifs

| Champ | Rôle |
|---|---|
| `tailles` | Liste de `(A, B, ZZYZX)` proposées quand l'utilisateur ne saisit pas de tailles. En mode semis, seule la première sert. |
| `reglages` | Réglages propres de l'élément (une variante de style = une entrée de `DISPOSABLES`). |
| `encombrement(dims, reglages)` | Rend `(A, B, ZZYZX)`, la boîte réelle quand elle diffère de `dims` (un arbre plus large que son tronc…). Sert au semis : chaque élément reste à son rayon du bord, et « sans contact » tient deux éléments à la somme de leurs rayons. |
| `libelle` | Texte affiché dans la liste ; par défaut, le nom. |
| `famille` | Rubrique de la liste à cocher (« Arbres », « Assises »…). Par défaut, le texte entre parenthèses à la fin du libellé (« Chêne pédonculé (arbre) » → « Arbre »). |
| `variantes` | Nombre de variantes (défaut 1). Chaque place en tire une au hasard, de façon reproductible (même tirage, même résultat), et la fonction la reçoit dans `reglages["variante"]` (de 0 à n − 1). Le réglage « Variantes par élément » de la fenêtre peut en demander davantage. |

Un module peut exposer `disposables()`, une fonction qui rend la même liste, quand elle se calcule à la demande (`gdl_luminaires.py`).

## 4. Ce que fait la disposition

- **Une définition de bloc par élément et par taille.** Elle est réutilisée par toutes les occurrences, puis posée en instances.
  - En mode serré, six tailles de cadre donnent six définitions, quel que soit le nombre de cadres.
  - En mode semis, il y a une définition par élément du mélange, mise à l'échelle par instance.
- **Pas de chevauchement ni de débord.** En mode serré, les empreintes (rectangles A × B ou A × ZZYZX) sont séparées de l'écart et tenues dans l'emprise, à la marge près. En mode semis, ce sont les **points** qui sont tenus à la distance minimale : réglez-la au moins au diamètre de l'élément.
- **Modulation** (onglet Modulation, rôle « Disposition »). Ce qui peut varier selon la position :

  | Mode | Réglages modulables |
  |---|---|
  | Serré | écart, taille |
  | Semis | densité, distance minimale, taille, rotation |

  Les bornes et le pas proposés à chaque branchement sont déclarés par `M.cible`
  (`docs/modulation-interface.md`), autour des valeurs réglées :

  | Réglage | Bornes proposées | Pas |
  |---|---|---|
  | écart | ÷ 2 à × 2 de l'écart réglé | 1 cm |
  | taille | 0,7 à 1,3 | 0,05 |
  | densité | ÷ 2 à × 2 de la densité réglée | 0,05 |
  | distance | ÷ 2 à × 2 de la distance réglée | 5 cm |
  | rotation | −180 à 180° | 15° |

  Les limites physiques (`gdl_emprise.BORNES` : écart 0 à 5 m, taille 0,2 à 3, densité 0 à 50 par m²,
  distance 0,02 à 20 m) s'appliquent ensuite, quoi que l'utilisateur règle. Une densité modulée
  peut monter au-dessus de la valeur réglée : le semis vise la densité moyenne sur l'emprise et
  éclaircit en proportion de la densité locale.
  L'utilisateur les change dans chaque branchement (champs Minimum, Maximum, Pas). Les coordonnées sont : u, v = position dans la boîte de l'emprise (0 à 1) ; p = position en mètres dans le plan de l'emprise ; i = numéro de l'élément.
- **Couleur.** Le branchement « Couleur de l'élément » teinte chaque occurrence.

## 5. Ce qu'un générateur n'a pas à faire

Les éléments d'un générateur n'ont rien à prévoir pour :

- la courbe, son plan ou ses refus ;
- l'aléatoire (graine) ;
- la fenêtre d'options ;
- l'aperçu ;
- la régénération.

Tout est porté par la disposition. L'objet posé garde l'id de sa courbe (texte utilisateur « Curiosity Emprise ») et ses réglages ; en rouvrant ses options (objet sélectionné, commande Curiosity), on relit la courbe si elle a changé.

Depuis le 31/12, la disposition suit aussi son contour toute seule, dans tous ses modes (`gdl_disposer.prendre_lien`). Un semis au hasard garde ses éléments encore dedans et complète les vides (valeur `depart`) ; une trame, des rangées ou un rangement serré sont recalculés, donc leurs éléments peuvent tous bouger. Un générateur n'a rien à faire pour en profiter. Refus, annulation, copies et objets posés avant : voir « La plantation suit son contour » dans `generateur-vegetation.md`.

## 6. Autres éléments, sans rien déclarer

- **Objet de la bibliothèque** : à sa propre taille, quand on laisse « Tailles » vide. Son encombrement est la boîte de l'objet exécuté à ses réglages par défaut.
- **Groupe de `gdl_dispositions`** (`groupe:<type>`, par exemple `groupe:table_rect`) : posé comme un seul élément. Ses réglages sont ceux de `gdl_dispositions`, rangés dans la disposition sous `<type>__<réglage>` (`table_rect__par_cote`) ; absents, ceux de départ. `gdl_disposer.reglages_ensemble` les relit.
- **Choix modulé** : le réglage modulable « choix » (1 = A … 5 = E) impose l'élément à chaque place.
- **Le long du contour** : `gdl_emprise.contour(poly, tirer, pas, retrait, ecart, marge, passage, …)`, avec `tirer(rng, i, x, y, u) -> (type, largeur, profondeur)`, rend `[(type, cx, cy, rotation, largeur, profondeur)]`. Son `reglage` reçoit un 6ᵉ argument, `u` : l'abscisse sur le contour.

## 7. Essayer sans Rhino

Le placement se teste en Python pur :

```bash
python3 tools/test_emprise.py
```

On peut aussi appeler les fonctions directement :

- `gdl_emprise.serre(poly, tirer, strategie, ...)` ;
- `gdl_emprise.semis(poly, proportions, ...)` ;
- `gdl_emprise.ligne(points, tirer, pas, ...)`, le long d'une courbe ;
- `gdl_emprise.rangee(poly, tirer, hauteur, pas, ...)`, sur un mur.

Elles prennent un contour 2D en mètres et rendent des places. Il n'est pas nécessaire de passer par la disposition pour s'en servir : la branche armoire, par exemple, peut appeler `serre()` pour ranger des modules dans une façade.
