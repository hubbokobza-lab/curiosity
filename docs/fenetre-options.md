# La fenêtre d'options

Une seule fenêtre sert à tous les outils (`gdl_core.OptionsDialog`). Elle a deux étages : **rangée** pour tous, **habillée** pour tous les générateurs qui ont plus de quelques réglages.

État au 30/12/2026 (plugin 0.5.2) : ouverte et manipulée hors Rhino, avec des contrôles factices (voir « Vérifier ») ; **pas encore vue dans Rhino**.

## Ce qu'elle montre

- À gauche, l'aperçu en volume, toujours visible. Dessous, le **contrôle** (norme, règlement) quand l'outil en a un, avec le choix du règlement et ses jauges.
- À droite, une barre d'onglets à icônes, puis les champs de l'onglet ouvert. L'unité est à côté du champ.
- En haut, le type en **images** (les vignettes du sélecteur) quand il se change sans refaire l'objet.
- Les « Réglages avancés » sont dépliés à l'ouverture. Un onglet qui n'a que des réglages avancés les montre directement, sans titre ni flèche.
- Chaque réglage de couleur, de finition ou de tissu a une pastille, « Teinte libre… » et « Image… » : [teintes.md](teintes.md).
- Dans une fenêtre habillée : un **schéma coté** par onglet, avec la même lettre sur la cote et sur le champ ; les réglages sans effet sont repliés ; la faute s'écrit sous le champ qui la cause, et un point rouge signale son onglet.

## Qui fait quoi

| Module | Rôle |
|---|---|
| `gdl_habillage.py` | Ce que la fenêtre montre : onglets, icônes, images. Sans Rhino. `pour(fiche)` rend l'habillage d'une fiche, le sien ou celui par défaut. |
| `gdl_options.py` | Les contrôles dessinés : barre d'onglets, images, schéma, lettre, contrôle. |
| `gdl_core.OptionsDialog` | L'assemblage. Les réglages (`ctrl`, `_collect`, `_push`) ne dépendent pas de l'habillage : un champ jamais montré garde sa valeur. |
| `garde_corps_habillage.py`, `escalier_habillage.py` | L'habillage de ces deux outils. Sans Rhino. |
| `gdl_blocs_fenetre.py` | « Mettre à jour depuis le bloc » : l'état des blocs de l'objet posé, et la phrase. Sans Rhino. |
| `gdl_plan.py` | Le plan coté : disposition dans une emprise, mobilier groupé, végétation. Sans Rhino. |
| `outils_habillage.py` | Mur-rideau, banquette, pieds, cadres, corniches, cuisine. Sans Rhino. |

## Habiller un outil

Le module de l'outil met dans sa fiche `"habillage": f`, où `f(fiche)` rend un dictionnaire. Tout est facultatif :

| Clé | Contenu |
|---|---|
| `onglets` | `[(titre, icône, [(groupe, [réglages])])]`. Un réglage oublié va dans « Autres réglages », au dernier onglet : rien ne se perd. |
| `courts` | `{réglage: libellé court}` |
| `lettres` | `{réglage: lettre}`, la même que sur le schéma |
| `schemas` | `{onglet: f(valeurs, largeur, hauteur)}`, liste de primitives : `("f", points, style, partie)` surface, `("l", …)` trait, `("c", réglage, lettre, x1, y1, x2, y2, décalage)` cote |
| `parties` | `{réglage: partie du schéma}` à colorer quand on le règle |
| `volume` | `{réglage: (pièces,)}` : pièces de l'aperçu en volume montrées en bleu pendant qu'on le règle |
| `images` | le type en images : `nom`, `choix` `[(valeur, libellé, fichier, dessin)]`, `courant(valeurs)`, et `valeurs(choix, valeurs)` si un type vaut plusieurs réglages |
| `images_dans` | `{réglage: choix}` : images à la place d'une liste, dans son onglet. Pour une matière : `gdl_finitions.pastilles` (style de dessin `rgb:r,v,b`) |
| `sans_effet` | `f(valeurs)`, l'ensemble des réglages à replier |
| `controle` | `f(valeurs)` : état, titre, jauges, et des points rattachés à un champ |
| `regle` | le réglage placé dans le contrôle (règlement, usage) |
| `caches` | réglages que le contrôle remplace |
| `vides` | `{onglet: phrase}` quand il n'a plus rien à montrer |
| `haut` | hauteur du schéma, 150 pixels sinon |
| `hauteur` | hauteur de la colonne de droite, si la fenêtre serait trop haute (cuisine) |
| `dessus` | réglages trop larges pour la colonne, placés au-dessus (plan du linéaire de la cuisine) |
| `apres` | vrai : schéma et contrôle sont tirés de ce que l'aperçu vient de calculer, donc dessinés après lui |

Une cote dont le champ est replié ou dans un autre onglet n'est pas dessinée ; un champ sans cote sur le dessin n'a pas de lettre.

## La pièce réglée, en bleu

Le troisième terme d'un élément rendu par `build` est le nom de sa pièce (`"poteau"`, `"marches"`, `"coussin"`…) ; seul `"guide"` a un sens à part : il n'est pas montré. `volume` relie les réglages à ces noms. Le bleu ne paraît ni à l'ouverture, ni si tout l'objet est concerné : une paillasse en béton est d'un seul tenant, rien ne s'y colore. Un réglage de couleur n'y est pas inscrit, le bleu cacherait la teinte. Branché : garde-corps, escalier, mur-rideau (traits de la trame), banquette, pieds.

## Le plan coté

`gdl_plan` dessine l'emprise réelle (une élévation, au mur) et les éléments à leur place, une couleur par élément du mélange.

- **Disposition dans une emprise, mobilier groupé** : `build` range ce qu'il vient de poser dans `_dernier["plan"]`. Rien n'est calculé deux fois.
- **Végétation** : l'aperçu ne montre qu'un sujet, le semis n'a donc pas eu lieu. `gdl_vegetation.plan` le fait, sans fabriquer les plantes, et le garde tant que les réglages qui comptent ne bougent pas. Une touffe y est tenue à l'envergure de son essence type : au bord du massif, une place peut différer de la pose. Au-delà de 2 500 sujets, pas de plan.
- Une cote mesure le réglage, là où il agit : deux voisins face à face pour l'écart, l'élément le plus proche du bord pour la marge.

## « Mettre à jour depuis le bloc »

Le bouton est dans l'onglet des réglages qui désignent un bloc (ses rôles, ou `<rôle>_src`), pour un objet déjà posé qui emploie un bloc du dessin. Il est gris quand rien n'a changé ou quand le bloc a disparu ; la phrase dessous dit pourquoi, puis ce qui a été fait. Il refait tout de suite l'objet posé, avec ses réglages enregistrés : « Annuler » ne le défait pas, et les réglages en cours dans la fenêtre restent en attente de « OK ».

- **Un générateur ouvert par `gdl_core.edit_object`** (garde-corps, moulure) n'a rien à écrire pour la fenêtre : dès qu'il est branché sur `gdl_bloc_source`, le bouton paraît.
- **S'il a sa propre commande** (banquette, mur-rideau) : `blocs = gdl_blocs_fenetre.pour(doc, oid)`, le passer à `options_ou_type` ou à `ask_options`, puis relire l'objet par `blocs.oid` si `blocs.refait` : son identifiant peut avoir changé.
- **Un objet en plusieurs pièces** (mur-rideau) se désigne par n'importe laquelle ; il est refait en entier.

## Outil par outil

| Outil | Schéma | Pourquoi |
|---|---|---|
| Garde-corps | élévation cotée ; constat de norme sous l'aperçu | hauteur, vides et appuis se jugent ensemble |
| Escalier | schémas des marches, du tournant et de la construction ; règlement sous l'aperçu, onglet « Règlement » | les cotes dépendent de l'usage choisi |
| Mur-rideau, boiseries | trame dépliée ; coupe d'un montant | la suite de largeurs se lit mal en chiffres |
| Banquette | coupe | sept cotes qui dépendent les unes des autres |
| Pieds | un pied de face ; plan | hauteur, sections, ceinture ; retrait depuis le bord |
| Cadres | face et profil | baguette, passe-partout, dimensions hors tout ou de la feuille |
| Corniches | profil | hauteur et saillie |
| Cuisine | coupe | le plan du linéaire est déjà dans la fenêtre |
| Dispositions, mobilier groupé, végétation | plan | voir plus haut |
| Parterre de sièges | plan : salle, scène, rangs, allées, places PMR | recul, entre-rangs, entraxe, largeur de chaque allée, emplacement PMR ; compteur de places sous l'aperçu |
| Fenêtre d'après une courbe | élévation pour « Petits bois », « Dimensions » et, avec une guillotine, « Ouvrants » ; coupe en plan pour « Autour » | largeur d'un petit bois, vitrage partagé en largeur et en hauteur ; traverse de rencontre, course du châssis ; dimensions, embrasure, encadrement |
| Moulure | aucun | une échelle et des choix ; les formes sont en images. Les réglages sans effet sont repliés |
| Mobilier | aucun | deux ou trois réglages |

Les silhouettes de pieds et de meubles sont simplifiées ; leurs cotes sont exactes.

Moulure, pieds et végétation ont leurs images sans rien écrire : `gdl_habillage` les tire des vignettes du sélecteur.

## Règles

- **Rien ne sort de la fenêtre.** On montre et on cache par `Visible` ; un contrôle retiré ne serait jamais rendu à la fermeture.
- **On ne reconstruit pas de ligne pendant la saisie** : le champ perdrait le curseur.
- Le calcul d'un schéma ou d'un contrôle est refait à chaque réglage : quelques millisecondes au plus.
- Les longueurs s'affichent au millimètre dans toutes les unités (`gdl_core.decimales`). Eto arrondit la valeur à ce qu'il affiche.

## Vérifier

`python3 -B tools/test_fenetres.py` ouvre et manipule toutes les fenêtres sans Rhino (contrôles factices de `tools/faux_eto.py`) ; `--page dossier` les écrit en pages HTML à regarder. La mise en page est alors celle du navigateur. Dans Rhino : `tools/rhino_revue_reglages.py`, et `tools/rhino_revue_plans.py` (document neuf et vide) pour les plans, leur vitesse et la pièce en bleu.

Pas encore fait : images des préréglages de banquette et de cadre. Les habillages du garde-corps et de l'escalier sont décrits dans [normes-garde-corps.md](normes-garde-corps.md) et [generateur-escalier.md](generateur-escalier.md).
