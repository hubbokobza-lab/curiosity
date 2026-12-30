# La fenêtre d'options

Une seule fenêtre sert à tous les outils (`gdl_core.OptionsDialog`). Elle a deux étages : **rangée** pour tous, **habillée** pour les outils qui le demandent (garde-corps et escalier aujourd'hui).

## Ce qu'elle montre

- À gauche, l'aperçu en volume, toujours visible. Dessous, le **contrôle** (norme, règlement) quand l'outil en a un, avec le choix du règlement et ses jauges.
- À droite, une barre d'onglets à icônes, puis les champs de l'onglet ouvert. L'unité est à côté du champ.
- En haut, le type en **images** quand il se change sans refaire l'objet.
- Dans une fenêtre habillée : un **schéma coté** par onglet, avec la même lettre sur la cote et sur le champ ; les réglages sans effet sont repliés ; la faute s'écrit sous le champ qui la cause, et un point rouge signale son onglet.

## Qui fait quoi

| Module | Rôle |
|---|---|
| `gdl_habillage.py` | Ce que la fenêtre montre : onglets, icônes, images. Sans Rhino. `pour(fiche)` rend l'habillage d'une fiche, le sien ou celui par défaut. |
| `gdl_options.py` | Les contrôles dessinés : barre d'onglets, images, schéma, lettre, contrôle. |
| `gdl_core.OptionsDialog` | L'assemblage. Les réglages (`ctrl`, `_collect`, `_push`) ne dépendent pas de l'habillage : un champ jamais montré garde sa valeur. |
| `garde_corps_habillage.py`, `escalier_habillage.py` | L'habillage de ces deux outils. Sans Rhino. |

## Habiller un outil

Le module de l'outil met dans sa fiche `"habillage": f`, où `f(fiche)` rend un dictionnaire. Tout est facultatif :

| Clé | Contenu |
|---|---|
| `onglets` | `[(titre, icône, [(groupe, [réglages])])]`. Un réglage oublié va dans « Autres réglages », au dernier onglet : rien ne se perd. |
| `courts` | `{réglage: libellé court}` |
| `lettres` | `{réglage: lettre}`, la même que sur le schéma |
| `schemas` | `{onglet: f(valeurs, largeur, hauteur)}`, liste de primitives : `("f", points, style, partie)` surface, `("l", …)` trait, `("c", réglage, lettre, x1, y1, x2, y2, décalage)` cote |
| `parties` | `{réglage: partie du schéma}` à colorer quand on le règle |
| `images` | le type en images : `nom`, `choix` `[(valeur, libellé, fichier, dessin)]`, `courant(valeurs)`, et `valeurs(choix, valeurs)` si un type vaut plusieurs réglages |
| `images_dans` | `{réglage: choix}` : images à la place d'une liste, dans son onglet |
| `sans_effet` | `f(valeurs)`, l'ensemble des réglages à replier |
| `controle` | `f(valeurs)` : état, titre, jauges, et des points rattachés à un champ |
| `regle` | le réglage placé dans le contrôle (règlement, usage) |
| `caches` | réglages que le contrôle remplace |
| `vides` | `{onglet: phrase}` quand il n'a plus rien à montrer |

Moulure, pieds et végétation ont leurs images sans rien écrire : `gdl_habillage` les tire des vignettes du sélecteur.

## Règles

- **Rien ne sort de la fenêtre.** On montre et on cache par `Visible` ; un contrôle retiré ne serait jamais rendu à la fermeture.
- **On ne reconstruit pas de ligne pendant la saisie** : le champ perdrait le curseur.
- Le calcul d'un schéma ou d'un contrôle est refait à chaque réglage : quelques millisecondes au plus.
- Les longueurs s'affichent au millimètre dans toutes les unités (`gdl_core.decimales`). Eto arrondit la valeur à ce qu'il affiche.

## Vérifier

`python3 -B tools/test_fenetres.py` ouvre et manipule toutes les fenêtres sans Rhino (contrôles factices de `tools/faux_eto.py`) ; `--page dossier` les écrit en pages HTML à regarder. La mise en page est alors celle du navigateur. Dans Rhino : `tools/rhino_revue_reglages.py`.

Pas encore fait : colorer dans l'aperçu en volume la pièce qu'on règle ; schémas des autres outils.
