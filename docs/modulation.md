Note historique du 05/12/2026.

# Modulation — conception (à valider)

Branche `modulation`, 05/12/2026. Demande d'Hubert : « une extension activable à toutes les
fenêtres des objets, un peu comme cubase, qui permette d'ajouter des lfo, ou d'autres modules,
connectable à n'importe quelle variable (même couleur), qu'on puisse faire varier des variables
selon u et v (les générateurs) ».

## 1. Le principe en une phrase

Un onglet **Modulation**, présent dans toutes les fenêtres d'options et éteint par défaut : on y
ajoute des **modules** (LFO, courbe, bruit, attracteur, rampe) qui produisent une valeur selon
**u et v**, et on **branche** chaque module sur n'importe quel paramètre de l'objet, avec une
profondeur, un décalage et des bornes.

## 2. Ce qu'on reprend des logiciels de musique et de Grasshopper

| Logiciel | Idée reprise | Idée écartée |
|---|---|---|
| Bitwig | la modulation **s'ajoute** à la valeur réglée (le paramètre garde sa valeur de base, le module le fait bouger autour) ; un module peut piloter plusieurs paramètres, un paramètre peut recevoir plusieurs modules (somme) ; repère visuel sur le paramètre modulé | glisser le module sur le bouton : impossible proprement en Eto, on passe par une liste |
| Cubase 14 (Modulators, zone inférieure) | modules rangés dans un onglet à part, chacun avec son **aperçu de forme d'onde** ; LFO, Shaper (courbe), Step ; polarité unipolaire / bipolaire | synchronisation au tempo (ici : nombre de périodes sur la longueur) |
| Grasshopper | Graph Mapper (courbe dessinée), Remap (bornes), attracteur = distance à un point, bruit | le câblage en graphe : trop lourd dans une fenêtre d'options |

## 3. Les modules (sources)

Chaque module rend une valeur **f entre 0 et 1** (unipolaire), ou entre −1 et 1 s'il est réglé
« bipolaire ». Ses entrées : **u** (position le long de la courbe ou en largeur de trame, 0 → 1),
**v** (hauteur de trame, 0 → 1), **i, j** (numéro de l'élément), **p** (position en mètres).

| Module | Réglages principaux | Avancés (repliés) | Repris de `gdl_repartition` |
|---|---|---|---|
| **LFO** | forme : sinus, triangle, carré, dents de scie, aléatoire lissé ; nombre de périodes ; selon u ou v | phase, largeur du créneau (carré), graine (aléatoire lissé) | `sinus` (étendu aux autres formes) |
| **Courbe** | points dessinés « 0:0 0.5:1 1:0 » ; selon u ou v | lissage | `graphe` |
| **Bruit** | échelle, graine ; sur u et v à la fois (bruit 2D lissé) | octaves | `aleatoire` (bruit pur, par élément) |
| **Attracteur** | point (x, y, z depuis le départ) ou point choisi dans Rhino ; rayon | décroissance linéaire / douce, inverser | `attracteur` |
| **Rampe u‑v** | u, v, 1−u, diagonale (u+v)/2, radiale (distance au centre de la trame) | | `lineaire` |
| **Pas à pas** | une liste de valeurs répétée (A B A A…) | | `alterner` |

Les lois de la branche garde-corps (`R.evaluer`, `R.graphe`) sont **réutilisées** : un module est
un dict de même forme qu'une loi, avec des types en plus. Les lois déjà enregistrées dans un
garde-corps restent lisibles.

## 4. Les branchements (cibles)

Une ligne par branchement : **module → paramètre**, profondeur, décalage, bornes.

    valeur = borne( base + décalage + profondeur × f )

- **base** = la valeur réglée dans les autres onglets (comme Bitwig). Un réglage « remplacer »
  (avancé) donne l'ancienne loi « de a à b » : valeur = a + (b − a) × f.
- plusieurs modules sur un même paramètre : leurs apports s'additionnent.
- **arrondi** (avancé) : pas de quantification, déjà dans les lois.

Selon le genre du paramètre :

| Genre | Effet de f |
|---|---|
| longueur, réel, entier | formule ci-dessus (entier : arrondi) |
| case à cocher | cochée si la valeur dépasse 0,5 |
| liste (style, profil…) | f choisit une entrée de la liste (tout ou une partie cochée) |
| matériau, plume | f choisit dans une **palette** de matériaux choisis par l'utilisateur |
| couleur (paramètre `color`) | **dégradé** entre deux couleurs (ou plusieurs : palette) |
| **Couleur de l'élément** (cible ajoutée pour tout bloc, comme Rotation ou Échelle) | couleur d'affichage de chaque occurrence, en dégradé : marche aussi pour un bloc qui n'est pas un objet GDL |

Les cibles « pour tout bloc » restent celles de `gdl_repartition.TRANSFORMATIONS` (rotation,
échelles, décalage vertical), plus la couleur.

## 5. u et v selon l'objet

| Cas | u | v |
|---|---|---|
| Garde-corps | abscisse le long du tracé | 0 (ou hauteur pour les lisses) |
| Mur-rideau | colonne de la trame | rangée de la trame |
| Dispositions | rang dans la disposition | rangée |
| Cuisine | position le long du linéaire | 0 |
| **Objet seul** | voir question 1 | |

Un objet GDL seul n'a pas de répétition : il n'y a rien à faire varier dans un seul bloc. Deux
choix possibles (question 1) :

- **a. inactif** : l'onglet dit « La modulation agit dans les générateurs » et se grise ;
- **b. varier une sélection** : on sélectionne plusieurs exemplaires posés du même objet et on
  lance Curiosity ; u = rang le long de la plus grande dimension de la sélection, v = l'autre ;
  chaque exemplaire est reconstruit avec ses propres valeurs (ce sont des **variantes**). Exemple :
  vingt chaises posées à la main, hauteur du dossier qui ondule de la première à la dernière.

## 6. La fenêtre

Onglet **Modulation** ajouté à la fin des onglets de chaque fenêtre d'options :

    ┌ Modulation ─────────────────────────────────────────────┐
    │ [ ] Activer la modulation                               │
    │                                                         │
    │ Modules                         [+ Ajouter ▾]           │
    │  ● LFO 1   sinus · 3 périodes · selon u   [~~~~~]  [×]  │
    │  ● Bruit 1 échelle 0,5 · graine 4          [▒▒▒▒]  [×]  │
    │                                                         │
    │ Branchements                    [+ Brancher]            │
    │  LFO 1   → Hauteur du dossier   profondeur 0,20  [×]    │
    │  Bruit 1 → Couleur de l'élément  bleu → ocre      [×]    │
    │  ▸ Réglages avancés (décalage, bornes, arrondi, remplacer)
    │                                                         │
    │ Résultat : [petit graphe de chaque paramètre modulé]    │
    └─────────────────────────────────────────────────────────┘

- regroupé par intention : *quoi fait varier* (modules), *quoi varie* (branchements), *ce que ça
  donne* (graphe du résultat, avec la valeur de base en pointillé) ;
- graphe de forme d'onde à côté de chaque module ; pour un module en u et v (bruit, attracteur,
  rampe radiale) : une petite carte en niveaux de gris ;
- le paramètre modulé porte un « ∿ » devant son nom dans son propre onglet (repère à la Bitwig) ;
- l'aperçu 3D de la fenêtre montre le résultat modulé ;
- l'onglet est toujours là, même éteint, pour qu'on le trouve ; décoché, ses réglages sont
  gardés mais sans effet.

Dans les générateurs, l'onglet **Variation** actuel (une seule loi) est **remplacé** par
Modulation : l'ancienne loi est convertie à l'ouverture en un module + un branchement (question 2).

## 7. Enregistrement

- `values["modulation"]` : `{"actif": 0|1, "modules": [...], "liens": [...]}`, dans
  `GDL_PARAMS` comme les autres paramètres (le nom de bloc change donc avec la modulation : bon
  comportement) ;
- texte utilisateur « Modulation » lisible dans les propriétés de l'objet (comme « Loi »).

## 8. Code

- `rhino/gdl_modulation.py` (nouveau) : évaluation **sans Rhino ni Eto** (testable en Python
  pur, Python 2.7 et 3) : `module(m, u, v, i, j, p)`, `appliquer(mod, vals, u, v, i, j, p, genres)`,
  `loi(values, loi_existante)` qui rend une fonction de la même signature que `R.loi`
  (`f(role, i, j, s, t, vals, p)`) : les générateurs n'ont qu'une ligne à changer.
- `rhino/gdl_fenetre.py` : fabriques `modules_modulation`, `liens_modulation`, `graphe_module`.
- `rhino/gdl_core.py` : `OptionsDialog` ajoute l'onglet si `spec.get("modulable", True)`,
  repère ∿ sur les libellés ; couleur d'élément posée par `ensure_definition`/la pose.
- `tools/test_modulation.py` : tests hors Rhino ; `tools/verif_py27.py` sur tout.

## 9. Fusion à prévoir (conflits)

- La branche part de `origin/main` et **fusionne `origin/garde-corps`** (lois, `gdl_fenetre`,
  paramètres « widget » et réglages avancés de `gdl_core`). Elle ne peut donc rejoindre `main`
  **qu'après** garde-corps.
- `gdl_repartition.py` et `gdl_fenetre.py` existent en copies légèrement différentes dans
  garde-corps, mur-rideau, dispositions et cuisine : conflits sur ces deux fichiers à chaque
  fusion ; mes ajouts y seront limités (types de lois en plus) pour les réduire.
- `gdl_core.OptionsDialog` (onglet ajouté) : conflit probable avec dispositions et cuisine qui y
  ont touché.
- Le branchement dans mur-rideau, dispositions, cuisine se fera après leur fusion dans `main`
  (une ligne chacun). Dans cette branche : objet seul (selon question 1) + garde-corps.

## 10. Décisions d'Hubert (05/12)

1. **Objet seul** : l'onglet est présent mais inactif (il explique que la modulation agit sur les
   éléments répétés d'un générateur). Ce qu'Hubert a en tête : la hauteur des poteaux le long d'un
   garde-corps, un élément de mur-rideau qui varie en cos(u) selon u et autrement selon v.
   « Varier une sélection » d'exemplaires posés : écarté pour l'instant.
2. Modulation **remplace** l'onglet Variation des générateurs.
3. Un branchement **s'ajoute** à la valeur réglée (« remplacer de a à b » en réglage avancé).
4. Couleur : **dégradé entre deux couleurs** d'abord.

Ajout suite à la réponse 1 : un module **Formule** (expression en u, v, i, j : `cos(2*pi*u)`,
`0.5*v + 0.1*sin(6*u)`…), évaluée avec les seules fonctions mathématiques, résultat pris tel quel
(pas ramené entre 0 et 1). Deux modules branchés sur le même paramètre, l'un en u, l'autre en v,
s'additionnent : c'est le cas « cos selon u et autre chose selon v ».

## 11. Essais (05/12, Rhino 9, document « Untitled », tout retiré après)

`tools/rhino_modulation_test.py` : garde-corps en L (barreaux), LFO sinus + formule
`0.5*cos(2*pi*u)` sur l'échelle en z des poteaux, bruit sur la rotation des barreaux, rampe u
sur leur couleur (bleu → ocre).

| Moteur | Résultat |
|---|---|
| Python 3.13 (Rhino 9) | poteaux de 0,59 à 1,42 m, 52 barreaux, 52 couleurs, 42 orientations ; capture `travail/modulation_py3.png` |
| IronPython 2.7 (Rhino 9, moteur de Rhino 7) | mêmes hauteurs et couleurs ; capture `travail/modulation_ipy.png` |
| Fenêtre d'options | onglet Modulation affiché, graphes et aperçu 3D suivent les réglages, OK rend la modulation ; captures `travail/modulation_onglet_*.jpg` |
| Objet seul (Table rectangulaire 01) | fenêtre ouverte sans erreur, pas de clé « modulation » dans les valeurs |

Corrigé pendant l'essai : la fenêtre dépassait l'écran (1184 px) -> onglet défilant de hauteur fixe ;
listes de paramètres trop larges ; caméra de la vue rendue telle quelle.

Pas vérifié : Rhino 7 lui-même (seul son moteur IronPython l'a été) ; ajout et retrait de modules
et de branchements à la souris (les listes déroulantes ne s'ouvrent pas en pilotage en arrière-plan) ;
l'onglet de l'objet seul n'a pas été affiché : avec dix onglets, il est caché dans le débordement
des onglets sur Mac.

## 12. Vers VCV Rack (demande d'Hubert du 05/12 : « c'est limite plus VCV rack qu'il faut que tu ailles voir »)

### Ce que fait VCV Rack

- Des **modules** côte à côte dans un rack ; chacun a des boutons, des **entrées** et des **sorties** (prises).
- Des **câbles** tirés à la souris d'une sortie vers une entrée, **n'importe laquelle** : un LFO peut
  régler la fréquence d'un autre LFO, une enveloppe le gain d'un mixeur, etc. Une sortie part vers
  autant d'entrées qu'on veut.
- À côté de chaque bouton, une **entrée CV** et un petit **atténuverteur** : la valeur réelle = bouton +
  atténuverteur × câble. L'atténuverteur dose, et inverse s'il est négatif. Le module 8VERT en fait huit d'un coup.
- Les modules utilitaires font tout le langage : **échantillonneur-bloqueur** (S&H : fige une valeur à
  chaque impulsion), **horloge** et **séquenceur** (SEQ-3 : une valeur par pas), **slew** (lisse les
  sauts), **mixeur**, **quantifieur**, **atténuverteurs**, **oscilloscope** (voir le signal).
- Polyphonie : un câble porte jusqu'à 16 voies. Ici, c'est déjà le cas : chaque élément répété est une « voie ».

### Ce qui change par rapport à aeb1ed9

| aeb1ed9 (version 1) | Patch (version 2, `rhino/gdl_patch.py`) |
|---|---|
| modules = sources seules, sans entrées | chaque réglage d'un module est une **entrée** (bouton + câbles) |
| « branchement » module → paramètre de l'objet, avec profondeur et décalage | **câble** de n'importe quelle sortie vers n'importe quelle entrée, avec atténuverteur (= profondeur) ; décalage = câble depuis une constante, ou bouton de l'atténuverteur |
| u, v implicites dans chaque module | module **Position** (sorties u, v, i, j, x, y, z) : on peut câbler v dans un LFO, déformer u par une courbe avant un bruit… |
| 7 sources | + **mixeur**, **atténuverteur**, **S&H**, **horloge**, **séquenceur 8 pas**, **slew**, **quantifieur** ; LFO à 4 sorties (sin, tri, scie, carré) et entrée « pos » |
| liste de cartes dans l'onglet | **patch visuel** : modules, prises, câbles (proposition ci-dessous) |

Le moteur v2 est écrit et testé : un LFO qui module la fréquence d'un autre LFO, atténuverteur
négatif, mixeur, séquenceur, S&H, slew, quantifieur, boucle de câbles. Les réglages version 1
sont convertis en patch. Sur 300 réglages tirés au hasard, les deux moteurs donnent les mêmes
valeurs (`tools/test_modulation.py`). `gdl_modulation.loi()` lit les deux formats : les garde-corps
déjà posés et l'onglet actuel continuent de marcher.

Adaptations au cas présent :
- le « temps » du patch est la position de l'élément (u le long du tracé, v sur la trame). Les modules
  à mémoire (S&H, séquenceur sur horloge câblée, slew) relisent leur entrée le long de u, de 0 jusqu'à
  l'élément, en 128 pas : le résultat ne dépend pas de l'ordre de calcul ;
- plusieurs câbles sur une même entrée **s'additionnent**. VCV n'accepte qu'un câble par entrée et
  passe par un mixeur ; ici, c'est plus direct ;
- une boucle de câbles ne plante pas : le câble qui la ferme donne 0. VCV, lui, la décale d'un échantillon ;
- le module **Objet** est la sortie du patch : une prise par paramètre d'élément (« Poteaux · Échelle en z »,
  « Barreaux · Couleur »…), avec ses bornes, son arrondi et « remplacer » (comme l'interface Audio de VCV).

### Le patch visuel proposé (pas encore codé)

    ┌ Modulation ───────────────────────────────────────────────────────────────┐
    │ [x] Activer    [+ Module ▾]  (glisser d'une prise à l'autre pour câbler)  │
    │ ┌Position┐  ┌─LFO 1──┐   ┌─LFO 2──┐   ┌Mixeur──┐   ┌──── Objet ────────┐ │
    │ │  u ●───┼──┼→○ pos  │   │ (freq) │   │ ○ in1  │   │ ○ Poteaux·hauteur │ │
    │ │  v ●   │  │ (freq) │ ╭─┼→○freq  │   │ ○ in2  │   │ ○ Poteaux·rotation│ │
    │ │  i ●   │  │ ∿∿∿∿∿  │ │ │ ∿∿∿∿∿  │   │ (g1)   │ ╭─┼→○ Barreaux·couleur│ │
    │ └────────┘  │ sin ●──┼─╯ │ sin ●──┼───┼→○ ...  │ │ └───────────────────┘ │
    │             └────────┘   └────────┘   │ out ●──┼─╯                       │
    │                                        └────────┘                       │
    │ Câble sélectionné : LFO 1.sin → LFO 2.freq   atténuverteur [ 0.50 ]  [×] │
    └───────────────────────────────────────────────────────────────────────────┘

- Une zone de dessin Eto (comme l'aperçu 3D, déjà tournable à la souris). Chaque module est un
  panneau vertical : titre, petit oscilloscope de sa sortie le long de u, boutons ronds (glisser
  verticalement, double-clic pour taper une valeur), prises d'entrée ○ et de sortie ●.
- On **glisse d'une sortie vers une entrée** pour poser un câble (courbe colorée, une couleur par
  câble), on clique un câble pour régler son **atténuverteur** ou le retirer.
- Le module **Objet**, à droite, est toujours présent : ses prises sont les paramètres des éléments
  du générateur (même liste que les branchements actuels).
- Réglages fins (texte d'une formule, points d'une courbe) : sous le patch, pour le module sélectionné.
- Repli : la vue en liste actuelle reste accessible (« Vue liste ») pour régler au clavier.

### Étapes proposées

1. **Fait** : moteur patch (`gdl_patch.py`), conversion v1 → v2, tests. Rien ne change pour
   l'utilisateur.
2. Vue patch dans l'onglet Modulation : dessin des modules, prises et câbles, poser et retirer un
   câble, atténuverteur. À tester dans Rhino 9 à la souris, par Hubert, car le pilotage en arrière-plan
   ne sait pas glisser fiablement dans une zone de dessin.
3. Boutons ronds et oscilloscopes dans les modules ; la vue liste devient le repli.
4. Ensuite : enveloppe ou courbe à poignées, logique et comparateur, sous-patch réutilisable
   (« module enregistré », comme un preset VCV).

### Questions à Hubert

1. Patch visuel **à la place** de la liste (recommandé), ou les deux, avec un bouton pour basculer ?
2. Plusieurs câbles sur une même entrée : **somme automatique** (recommandé) ou un seul câble par entrée, comme dans VCV ?
3. Faut-il aussi des **entrées vers le générateur lui-même** (nombre de barreaux, entraxe, hauteur) ?
   Aujourd'hui, seuls les éléments répétés sont modulés.

### Décisions d'Hubert (05/12, sur le §12)

1. **Les deux vues** restent pour l'essai : liste (première version) et patch, avec un bouton pour
   passer de l'une à l'autre. Passer en patch convertit la liste ; « Revenir à la liste » rend la
   liste d'avant (les changements faits dans le patch sont perdus).
2. **Plusieurs câbles sur une même entrée** : ils s'additionnent.
3. **Des entrées partout** : les réglages du générateur deviennent aussi des prises du module Objet.
   Premier essai : la **hauteur du garde-corps** varie le long du tracé (poteaux, barreaux, panneaux
   et main courante suivent). Les réglages qui ne dépendent pas d'une position (nombre de lisses,
   entraxe) viendront ensuite : ils demandent de recalculer la répartition elle-même.

### Essais de la vue patch (05/12, Rhino 9, « Untitled », tout retiré, vue rendue)

- Scénario : LFO lent → fréquence du LFO rapide (×3) → quantifieur (pas 0,05) → prise
  « Garde-corps · Hauteur » (min 0,6 m) ; séquenceur 3 pas → « Poteaux · Couleur » (bleu → rouge).
- Python 3.13 et IronPython 2.7 donnent les mêmes valeurs : poteaux de 0,90 à 1,35 m, main courante
  qui suit (z de 0,59 à 1,35 m), 24 poteaux en 3 couleurs. Captures `travail/modulation_patch_py3.png`,
  `modulation_patch_ipy.png`.
- Fenêtre d'options : l'onglet Modulation s'ouvre en vue patch (modules, oscilloscopes, câbles
  colorés, module Objet), l'aperçu montre la hauteur variable. Capture `travail/modulation_vue_patch.jpg`.
- Pas vérifié : la souris dans la zone de dessin (poser un câble, déplacer, sélectionner un module) :
  le pilotage en arrière-plan n'y a pas accès. À essayer par Hubert.
