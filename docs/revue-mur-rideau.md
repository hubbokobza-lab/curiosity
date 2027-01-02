Note historique du 30/12/2026.

# Revue qualité — branche mur-rideau (5 décembre 2026, soir)

Générateur de mur-rideau (`rhino/gdl_mur_rideau.py`, commande Mur-rideau) : trame sur une face de surface quelconque (plane, cintrée, à double courbure, détourée), avec des montants, des traverses, des cadres de bord, des panneaux, une porte, des fenêtres et une loi de variation.

**Passage dans Rhino : 22 h 22 à 22 h 27** (Rhino 7, document en cm, par Almond et un script Python). Quatre cas ont été posés loin de l'origine puis entièrement effacés : objets, calques, définitions et groupes. Les captures sont dans `travail/revue/mur-rideau/`.

| Cas | Durée | Pièces | Doublons | Solides ouverts ou invalides | Pièces à plus de 50 cm de la surface |
|---|---|---|---|---|---|
| A. Plan 4 × 3 m, réglages par défaut | 14 s | 3 panneaux, 2 montants, 8 cadres de bord | 0 | 0 | 0 |
| B. Pignon détouré 8 m, égout 4 m, faîtage 6 m, avec porte et fenêtres | 13 s | 10 panneaux, 1 porte, 4 fenêtres, 12 montants, 10 traverses, 17 cadres de bord | 0 | 0 | 0 |
| C. Quart de cylindre, R = 6 m, h = 6 m | 4 s | 12 panneaux (6 travées × 2 rangs) | 0 | 0 | 0 |
| D. Paraboloïde hyperbolique 9 × 6 m | 9 s | 24 triangles (12 panneaux gauches coupés en deux) | 0 | 0 | 0 |

Plan 4 × 3 m : on obtient bien 3 travées de 1,333 m et 1 rang. Le cadre fait 4,06 × 3,06 m hors tout (une demi-largeur de 3 cm de chaque côté du contour), et sa boîte part de −0,03 m. Les cadres de bord vont jusqu'aux angles, coupés d'onglet. Les captures `A_coin_haut_gauche.png`, `A_coin_bas_droit_arriere.png` et `B_faitage.png` montrent des onglets nets, sans encoche ni recouvrement. Le chargement des composants a pris 175 s, la première fois seulement, sur le serveur.

Les captures plus anciennes de la voile de type Fondation Vuitton (600 m², 670 pièces en environ 1 min) sont dans `travail/revue/mur-rideau/avant-onglets/`.

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Commit |
|---|---|---|
| Aux angles du contour, les cadres de bord étaient coupés droit. Il manquait un carré d'une demi-largeur sur l'angle extérieur, et les cadres se recouvraient côté intérieur. | Chaque cadre de bord est coupé d'onglet avec ses deux voisins, sur la bissectrice de l'angle (plan de coupe `CWFRAME_TOP/BOTTOM_CUTPLANE` du Cadre 27). Quand deux cadres sont alignés, la coupe reste droite. Au-delà de 120°, on garde une coupe droite pour ne pas créer de pointe. Cela vaut pour les contours plans (rectangle, pignon) comme pour les contours gauches. | 460d5ed |
| Sur une grande voile (6 min), la pose restait sans aucun retour et ne pouvait pas être arrêtée. | Une barre de progression s'affiche dans la barre d'état de Rhino. Échap arrête la pose et retire ce qui était déjà posé. | 460d5ed |
| Retard sur main (12 commits). | Fusion de origin/main, puis f54fd77. Fichier commun `gdl/library.py` : main avait supprimé `MAITRE_SEUL`, ce qui faisait disparaître 6 cadres et 2 panneaux de mur-rideau (pièces sans `3d.gdl`). Je l'ai rétabli dans `has_3d()`, par-dessus le cache de main. **À reprendre dans main.** | de9695e, b24bd2b |
| Correctifs communs demandés | Repris : 918f5fd (le_long, angles vifs ; le mur-rideau n'utilise pas `le_long`, sa trame n'est pas touchée), 4002f1a (Remplissage automatique, adapté à la main car en conflit), 44b9ce6 (seule la partie `gdl_repartition.py` : `gdl_dispositions.py` n'existe pas sur cette branche), 110b08c (`gdl_fenetre.py` repris de dispositions, avec a2892bf et 50f02c7 dont il dépend ; a2892bf touche aussi `gdl_core.py`). | 8550ae2, f5e2c58, 5209caf, 74651af |

| Sur un plan, le vitrage était recouvert de maillages verts d'analyse de planéité, sans utilité puisque tous les panneaux sont plans. | Les maillages ne sont posés que si au moins un panneau dépasse l'écart admis. La ligne de commande donne toujours l'écart maximal. | 1cb7972 |
| Correctifs communs, suite | Fusion de origin/catalogue (4b6f67d : `_sweep` de `gdl_scene.py`, `tools/controle_rhino.py`). Le Cadre 27 et le Panneau MR 27 sont des prismes, pas des balayages, et n'en profitent pas ; la Jonction, le Panneau persienne MR et la Fenêtre polygonale MR, oui. Repris aussi : garde-corps d936286 (onglet Variation grisé tant que « Aucune variation » est choisi ; la première liste de l'onglet Variation du mur-rideau a bien cette valeur). | ac42642, 7b1f724 |

## (b) Défauts trouvés et non corrigés

| Défaut | Gravité |
|---|---|
| « Incohérence » des niveaux de détail des Panneau MR, Panneau angle MR, Panneau Boîte MR, Jonction et Pare-soleil. Ce n'est pas un défaut du générateur. Il pose les panneaux et les cadres en « Entier » (`iDetlevel3D` = 4) : 3 formes par panneau, aucun doublon (vérifié hors Rhino avec signature matrice et contours). Les portes et fenêtres sont posées en « par options de vue » (1), et sortent 21 et 17 formes à tous les niveaux. Le nombre de formes qui varie vient de la liste de valeurs du Panneau MR : 1 = options de vue (renvoie à Entier par défaut), 2 = Schématique (1 plan), 3 = Simplifié, 4 = Entier, 5 = Ligne (1 plan). Il n'y a pas de valeur « Sans ». | Aucune (explication) |
| Pignon : un montant qui arrive sur un cadre de bord en pente est coupé droit, ce qui laisse un petit triangle (vide d'un côté, dépassement de l'autre) d'une demi-largeur de cadre fois la pente. On le voit sur `B_faitage.png`, en gros plan seulement. | Faible |
| Une largeur de cadre plus grande que le pas de la trame fait se chevaucher les cadres, sans message. | Faible |
| Sur une surface à double courbure, beaucoup de panneaux dépassent l'écart de planéité admis : 104 sur 127 au-delà de 5 mm, 41 mm au maximum sur la voile de 600 m². En mode « triangulés », ils sont bien coupés en triangles, et les écarts sont colorés (vert, jaune, rouge) sur le calque « Écart de planéité ». C'est la géométrie qui veut ça, pas un bug. | Information |
| En modification d'un mur existant, Échap pendant la pose laisse l'ancien mur supprimé. Ctrl+Z le rend. | Faible |
| Pose lente sur une grande voile : environ 1 minute pour 670 pièces sur Rhino 7. La progression et Échap atténuent le problème, sans l'accélérer. | Moyenne |

## (c) Ce que je n'ai PAS pu vérifier

- **La barre de progression et Échap** : le script ne peut pas appuyer sur Échap, et la pose de 4 cas ne dure que quelques secondes. C'est le test 3 pour Hubert.
- **La fenêtre d'options n'a pas été ouverte à l'écran** (le script appelle directement le générateur avec les valeurs par défaut). Je n'ai donc vérifié que dans le code les libellés, les unités, les réglages avancés repliés, l'aperçu, le menu « Choisir un bloc… » et l'onglet Variation grisé : libellés en français, longueurs en unités du modèle, « Inverser » et « Permuter » repliés. Les fenêtres reprises de dispositions (110b08c) et de garde-corps n'ont pas été vues.
- **Annulation (Ctrl+Z)** : non testée, puisque le script nettoie lui-même ce qu'il pose.
- **La voile de 600 m² n'a pas été reposée avec les onglets.** Le contour courbe passe par le même code que le pignon, mais je ne l'ai pas regardé.
- **Le mode « épouser la courbure » (FlowAlongSrf)** et les blocs remplaçants n'ont été vus que plus tôt dans la journée, avant les onglets.
- **La fusion de catalogue et d936286** sont arrivées après le passage dans Rhino.

## (d) Tests pour Hubert

1. **Plan 4 × 3 m par défaut.** Commande `_Plane`, vue Front, rectangle de 4 m × 3 m. Lancer Mur-rideau, cliquer la surface, puis OK sans rien changer. On doit voir 3 travées égales, 2 montants, un cadre tout autour et 3 vitrages. Zoomer sur un angle en vue ombrée : les deux cadres se rejoignent en onglet à 45°, sans encoche à l'extérieur ni recouvrement à l'intérieur.
2. **Pignon détouré.** Polyligne fermée (0,0) (8,0) (8,4) (4,6) (0,4) dans le plan Front, puis `_PlanarSrf`. Lancer Mur-rideau, onglet Éléments : choisir une porte et des fenêtres, puis OK. Au faîtage et aux deux angles d'égout, les cadres de bord sont coupés d'onglet. Les panneaux de bord suivent la pente. La porte est dans la travée du bas.
3. **Grande voile, progression et Échap.** Sur une surface gauche de plusieurs centaines de m², lancer Mur-rideau avec une trame de 1,5 × 3 m. Une barre de progression « Mur-rideau : pose (Échap pour arrêter) » s'affiche en bas. Appuyer sur Échap : la pose s'arrête, le message « pose arrêtée par Échap, rien n'a été posé » s'affiche, et il ne reste aucune pièce.
4. **Double courbure et planéité.** Sur la même voile, laisser « Plans, triangulés s'ils sont gauches ». Les panneaux gauches sont coupés en deux triangles, et le calque « Mur-rideau::Écart de planéité » colore chaque panneau du vert (plan) au rouge. La ligne de commande donne l'écart maximal et le nombre de panneaux au-delà de 5 mm.
5. **Annulation.** Après le test 1, faire Ctrl+Z une fois : tout le mur-rideau disparaît d'un coup (cadres, vitrages, groupe), et la surface d'origine reste.
6. **Choisir un bloc.** Dans la fenêtre, onglet Éléments, cliquer « Choisir un bloc… » pour les panneaux. Les composants proposés sont au premier niveau, celui en place est coché, et il n'y a pas d'entrée « Remplissage automatique » de macOS.

---

# Étape du 28 décembre 2026 : trame décalée, alternance de tailles, sélecteur

Ce qu'Hubert a demandé le 9/12 : des décalages en quinconce, sur plus de 2 rangs si besoin ; des panneaux de tailles différentes qui alternent ; peu de réglages visibles.

## Fait (commit cb15435)

- **Sélecteur de Curiosity** : nouvelle catégorie « Murs-rideaux et boiseries » avec deux entrées, « Mur-rideau » et « Boiseries ». C'est le même générateur ; Boiseries part d'autres valeurs par défaut (travées de 60 cm, cadres de 5 × 3 cm, panneaux de 19 mm, Panneau Boîte MR, pas d'analyse de planéité). On lance Curiosity sans sélection, puis on désigne la surface. Si une surface ou un mur est déjà sélectionné, le sélecteur s'ouvre sur cette catégorie et le mur-rideau est posé sur la surface sélectionnée. Une pièce de mur-rideau sélectionnée, puis Curiosity : on modifie le mur.
- **Trame décalée** : réglage « Décalage sur n rangs » (1 : aucun, 2 : quinconce, 3 : un tiers par rang… jusqu'à 9), et « Ce qui se décale » : les montants d'un rang à l'autre, ou les traverses d'une travée à l'autre. Dans une trame décalée, la famille qui reste continue (les traverses, ou les montants) est posée en tronçons bout à bout coupés d'onglet ; l'autre s'arrête contre elle. Les panneaux des bords sont coupés au bord. Une division qui laisserait un morceau plus étroit que deux largeurs de cadre est supprimée.
- **Alternance de tailles** : « Largeurs des travées » et « Hauteurs des rangs » acceptent une suite qui se répète, en unités du modèle (ex. « 120, 60, 60 » ou « 100, 50 » en cm). Le nombre de modules est celui dont le total est le plus proche de la longueur, puis le tout est mis à l'échelle pour tomber juste. Une seule valeur donne une trame régulière, comme avant. Les murs posés avant gardent leurs anciennes largeur et hauteur fixes. Ce n'est pas un modulateur (`gdl_modulation` n'est pas utilisé).
- **Marge au bord** : le mur-rideau est posé en retrait du contour de la surface, détourée ou non.
- **Réglages visibles** : seulement Sens, Largeurs, Hauteurs, Décalage, Ce qui se décale, Marge. Découpage, pose épousée, inversion, composants, porte et fenêtres sont dans « Réglages avancés » (dépliés) ; variation et finitions ont leur onglet, sans groupe repliable (29/12/2026).

## Vu dans Rhino 9.2 (IronPython 2.7.12), par script via Almond, dans un document à moi (cm), à x = −300 m, puis effacé

| Cas | Panneaux | Doublons, solides ouverts ou invalides, pièces flottantes |
|---|---|---|
| Plan 4 × 3 m, réglages par défaut | 3 (comme avant) | 0 |
| Plan 6 × 3 m, décalage sur 3 rangs (`decale_3_rangs.png`) | 28 | 0 |
| Plan 6 × 3 m, largeurs 120/60/60, hauteurs 100/50 (`alternance_tailles.png`) | 28 | 0 |
| Plan 4 × 3 m, quinconce des traverses par travée (`quinconce_colonnes.png`) | 22 | 0 |
| Quart de cylindre, décalage sur 3 rangs (`decale_cylindre.png`) | 43 | 0 |
| Pignon détouré, quinconce (`decale_pignon.png`) | 41 | 0 |
| Boiseries 4 × 2,7 m, marge 10 cm, quinconce (`boiseries.png`) | 19 | 0 |

Les captures sont dans `travail/revue/mur-rideau/`.

## Pas fait ou pas vu

- **La fenêtre d'options et le sélecteur n'ont pas été ouverts à l'écran** : ils sont modaux et je les ai testés par script. J'ai vérifié par script la liste des réglages visibles et la catégorie du sélecteur.
- **Unités des suites** : elles sont lues en unités du modèle. Un mur posé dans un fichier en cm puis modifié dans un fichier en mm lirait 120 mm.
- **L'aperçu de la fenêtre** dessine la nouvelle trame, mais reste orienté selon le sens d'ouverture si on change le Sens dans la fenêtre (c'était déjà le cas avant).
- **La marge est une seule valeur** pour les quatre côtés.

## Profil de `gdl_moulure` (origin/recette) pour les montants et traverses : comment, sans dépendre de la branche

`gdl_moulure` balaie un profil (bloc Rhino ou forme dessinée) le long d'un tracé. Le mur-rideau accepte déjà un bloc Rhino par rôle (« Choisir un bloc… », préfixe `bloc:`) : `_xf_bloc` le met à l'échelle de la longueur du cadre. Le plus simple serait un nouveau préfixe de source, `moulure:<forme>`, traité dans `construire()` : importer `gdl_moulure` seulement s'il existe (`try: import gdl_moulure`), et appeler `gdl_moulure.moulure(trace=[p0, p1], forme=…)` avec le tracé de chaque montant ou traverse dans le repère de pose. Sans le module, l'entrée n'apparaît pas dans le menu. Les coupes d'onglet viendraient du « motif_angle » de la moulure ou d'une coupe par le plan bissecteur déjà calculé (`coupe0` / `coupe1` de `_cadre`).

---

# Étape du 28 décembre 2026 (2) : n'importe quel bloc en panneau, montant ou traverse

Ce qu'Hubert a demandé : « fais juste en sorte qu'on puisse mettre n'importe quel bloc en tant qu'élément de mur-rideau ou garde-corps et ça ira. au pire, on modélisera ».

## Fait (commit b7acd04)

- **Onglet Éléments, trois réglages visibles : Panneau, Montant, Traverse.** Chacun propose « Par défaut », chaque bloc de ce fichier Rhino, ou « Bloc du dessin… ».
  - Avec « Bloc du dessin… », on désigne le bloc dans le modèle après OK. Si on désigne des objets ordinaires plutôt qu'un bloc, ils deviennent un bloc « Mur-rideau panneau » (ou montant, traverse). Son point de base est leur coin bas gauche, au milieu de leur épaisseur.
  - Les composants par défaut (Cadre 27, Panneau MR 27, Panneau Boîte MR pour les boiseries) sont passés dans les réglages avancés, avec les cadres de bord et le mode d'ajustement.
- **Une phrase dans l'onglet** donne la convention : « Bloc dessiné en vue de face : origine = coin bas gauche, X = largeur, Z = hauteur, Y = épaisseur (Y = 0 : plan des panneaux). Montant ou traverse : la plus grande dimension (Z ou X) devient la longueur. »
- **Ajustement d'un panneau** : le bloc est étiré à la largeur et à la hauteur de sa case, épaisseur conservée. Le réglage avancé « Bloc de panneau dans sa case » permet aussi de garder ses proportions et de le centrer.
- **Ajustement d'un montant ou d'une traverse** : le bloc est étiré sur sa longueur seulement, section conservée et centrée. Un profil dessiné couché (le long de X) est redressé.
- **Trame décalée et alternance de tailles** : chaque case est ajustée à sa propre taille, donc un même bloc suit des cases différentes.
- **Murs posés avant cette étape** : ils gardent leurs composants. Un ancien réglage `panneau` (ou `montant`, `traverse`) est relu comme « Par défaut » avec ce composant, ou comme le bloc s'il en désignait un.
- **Fonction réutilisable** : `rhino/gdl_ajuste_bloc.py`, petit module sans dépendance au mur-rideau, prévu pour que le garde-corps le reprenne. Il fournit :
  - `boite(idef)` : la boîte englobante d'une définition ;
  - `case(bb, largeur, hauteur, mode)` avec `ETIRER` ou `PROPORTIONS` ;
  - `barre(bb, longueur)` ;
  - `CONVENTION` et `MODES` : le texte de la convention et les libellés des modes.

  Les transformations rendues placent le bloc dans un repère normalisé (X largeur, Z hauteur ou longueur, Y épaisseur conservée). Chaque générateur passe ensuite de ce repère au sien ; dans le mur-rideau, c'est fait par `_VERS_PANNEAU` et `_VERS_CADRE`.

## Vu dans Rhino 9.2 (IronPython 2.7.12), par script, à x = −300 m, puis effacé

| Cas | Pièces | Doublons, invalides, solides ouverts, flottants |
|---|---|---|
| Plan 6 × 3 m, panneau, montant et traverse en blocs quelconques, décalage 3, largeurs 120/60/60 (`blocs_panneaux.png`) | 38 panneaux, 43 montants, 72 traverses | 0 |
| Même trame, panneau seul en bloc, proportions gardées (`blocs_proportions.png`) | idem | 0 |
| Quart de cylindre, blocs, quinconce (`blocs_cylindre.png`) | 66 panneaux | 0 |

- **Panneau de l'essai** : une plaque de 80 × 120 cm avec une cassette et un bouton sphérique en saillie côté extérieur. On le voit étiré dans des cases de 60 à 120 cm, la saillie tournée vers l'extérieur.
- **Montant de l'essai** : un tube de 50 cm, étiré à la hauteur de chaque rang.
- **Traverse de l'essai** : une barre dessinée couchée le long de X, redressée.

**Redéfinition du bloc** (`blocs_redefini.png`) : on modifie la géométrie de la définition dans Rhino, et les 142 instances posées changent de forme **immédiatement**. En revanche, la mise à l'échelle avait été calculée sur l'ancienne taille du bloc : si sa boîte englobante change, les cases ne tombent juste qu'après une régénération (sélectionner une pièce, Curiosity, OK).

## Limites

- **Panneaux non rectangulaires** (triangles, bords détourés) : le bloc est étiré au rectangle englobant de la case. Il n'est pas coupé au contour.
- **Montants et traverses en bloc** : ils ne reçoivent pas les coupes d'onglet (le bloc est étiré tel quel). Aux jonctions des chaînes continues et aux angles, c'est une coupe droite.
- **Cadres de bord** : ils restent au composant par défaut, sauf si on choisit un bloc dans les réglages avancés.
- **Surfaces courbes en pose épousée** : un bloc est déformé avec la surface, comme avant ; en pose facettée (par défaut), il est posé plan dans chaque case. Depuis la 0.5.7, le bloc est déformé sur la forme exacte du vitrage (case courbe, gauche ou en trapèze), relief et blocs imbriqués compris ; restent posés droits : « Proportions gardées », triangles et cases de bord découpées.
- **Pas vu à l'écran** : la fenêtre d'options et la désignation interactive « Bloc du dessin… ». Leur partie non interactive est vérifiée par script (liste des choix, migration des anciens murs).

## Gestes pour Hubert

1. Dessiner l'élément en vue de face, ou reprendre un bloc existant : le coin bas gauche à l'origine du bloc, la largeur selon X, la hauteur selon Z, l'épaisseur selon Y. Le côté Y négatif est l'extérieur.
2. Sélectionner la surface, lancer Curiosity, choisir Mur-rideau (ou Boiseries).
3. Onglet Éléments : Panneau → choisir le bloc, ou « Bloc du dessin… » puis OK et désigner le bloc ou les objets. Même chose pour Montant et Traverse.
4. Pour changer le bloc plus tard : le modifier dans Rhino (BlockEdit), puis sélectionner une pièce du mur-rideau, Curiosity, OK, pour recaler les tailles.

---

# Étape du 29 décembre 2026 : surfaces ondulées, dans un sens ou dans les deux

Demande d'Hubert : « fais moi des murs rideaux sur surfaces ondulées u et uv ».

Le générateur acceptait déjà une surface courbe ou une face de volume (lien « id|face »), mais posait des cadres droits et des
panneaux plans. L'autre mode, « Épouser », déformait chaque composant d'Archicad, donc lourdement. Ces deux modes restent.

## Fait

- **Suivre la surface** (`mode` = 2, `forme` = 2), par défaut pour un mur-rideau neuf. Le calcul est dans
  `rhino/mur_rideau_surface.py`, sans Rhino.
  - Cadres : la section du Cadre 27 est un rectangle ; elle est balayée le long de la ligne de trame et tournée selon la
    normale. Un montant est d'un seul tenant, les traverses s'arrêtent contre lui, les bords sont coupés d'onglet.
  - Panneaux : morceau de la surface en retrait des cadres, épaissi de part et d'autre. C'est un seul volume, pas le détail du
    double vitrage.
  - Le nombre de points est le plus petit qui reste à 0,5 mm de la vraie surface.
- **Trame** : isocourbes, pas en longueur réelle mesuré sur la ligne médiane, par défaut. En double courbure, une maille loin
  de la médiane peut être un peu plus longue ou plus courte ; « Longueurs égales sur chaque ligne » les égalise, mais les
  lignes dévient.
- **Facettes** : la fenêtre donne l'écart de planéité maximal et propose la triangulation au-delà du seuil (5 mm, réglable).
- **Blocs du dessin** : posés droits, sur le plan moyen de la maille. Ils ne sont plus coupés en deux par la triangulation.
- **Autre composant qu'un Cadre 27 ou un Panneau MR 27, élément qui varie, panneau coupé par un bord détouré** : le composant
  d'Archicad est déformé, comme en mode « Épouser ». Porte et fenêtres restent planes.
- **Boiseries** : pose à facettes par défaut, leurs moulures seraient perdues sinon.

## Vérifié hors Rhino

`tools/test_mur_rideau_surface.py` (géométrie contre l'équation de la surface) et `tools/test_mur_rideau_pieces.py` (le vrai
générateur, avec une doublure de Rhino). Mur de 6 x 3 m, travées de 1,20 m, rangs de 1,50 m, onde de 30 cm d'amplitude et de
3 m de période :

| Surface | Volumes | Faces de rendu prévues |
|---|---|---|
| Ondulée dans un sens (U) | 23 | 1 536 |
| Ondulée dans les deux (UV) | 23 | 4 362 |

Volumes fermés, panneaux à 0,4 mm de la surface au plus, section et onglets justes à 0,5 mm. Sur l'onde UV, une facette plane
par maille s'écarterait de 139 mm : les mailles de 1,20 x 1,50 m y sont trop grandes pour un vitrage plan.

## Limites

- Une section plus profonde que le rayon de courbure se croiserait : ce cadre est posé droit, et un message le dit.
- Cadres qui suivent la surface avec panneaux à facettes : le panneau plan s'écarte de ses cadres si la maille est grande.
- Le mur ne se refait pas seul quand on modifie la surface : sélectionner une pièce, Curiosity, OK.

## Pas vu dans Rhino

Rien de cette étape n'a été lancé dans Rhino : assemblage des nappes en volumes, faces de rendu réelles, bords détourés,
composants déformés, fenêtre d'options, désignation d'une face. `tools/rhino_revue_surfaces.py` pose 12 murs et 4
garde-corps, mesure et photographie.

## Mise à jour depuis les blocs (30/12/2026)

Le mur retient l'empreinte de ses blocs (`gdl_bloc_source`), pièces remplacées une à une comprises. `CuriosityRegenerer` refait le
mur entier quand l'un d'eux a changé, une seule fois par mur :
- le nouveau mur est posé avant de retirer l'ancien ; un refus ou Échap ne fait rien perdre ;
- un mur déplacé à part de sa surface y revient, comme à la modification ; si la surface a disparu, il n'est pas refait ;
- les pièces masquées ou verrouillées sont remplacées aussi (calque « Écart de planéité » masqué : ses anciens maillages restaient).

Vérifié hors Rhino (`tools/test_blocs_generateurs.py`), sans géométrie réelle. Pas vu dans Rhino.

## Trame, alternance et matières (0.5.3)

- **« Sens »** échangeait bien u et v à la pose, mais la fenêtre calculait son aperçu et son schéma sur une surface orientée une fois pour toutes à l'ouverture (la limite notée plus haut). `_apercu` réoriente maintenant la face selon « Pose de la trame » et « Inverser ».
- **`mur_rideau_trame.py`** (Python pur) calcule les rythmes, les deux décalages et l'alternance ; `gdl_mur_rideau.grille` en fait des points. Décaler rangs et travées d'un même bloc laisserait des trous : avec les deux décalages, montants et traverses sautent à tour de rôle, un nœud sur deux chacun.
- **Mur d'avant la 0.5.3** : `decalage`, `decalageSens` et `loi_*` ne sont plus dans la fiche mais restent lus dans les réglages rangés ; `CuriosityRegenerer` redonne la même géométrie. À la réouverture, `_migrer` reprend le décalage et `sans_variation` retire la loi. Une matière absente laisse les teintes d'avant.
- **`gdl_finitions.py`** : matières des profils, des vitrages et des panneaux, partagées avec le garde-corps. Le verre est celui des fenêtres, le fil du bois celui de la cuisine (`gdl_matieres.coordonner_solide`) ; une pièce cintrée suit sa ligne médiane (`le_long`). Le fil est posé dans le repère de la pièce, avant sa mise en place.
- **Non fait** : capots et profils intérieurs de matières différentes. Le cadre par défaut est un profil d'un seul tenant.
- L'outil demande une surface ou une face ; une courbe est refusée.

Vérifié hors Rhino par `tools/test_mur_rideau_trame.py` : plan, onde en u, onde en u et v, avec le vrai RhinoCommon, sans booléens, ni maillage des solides, ni fenêtre. Pas vu dans Rhino : le verre au rendu, le fil du bois sur les profils, les pastilles de la fenêtre.

### Panneau plein et boiseries

- **Panneau plein** (`PLEIN`) : la bibliothèque n'en a pas. Curiosity dessine la plaque (`_plaque`), en bloc sur un mur plan, en volume suivi (`mur_rideau_surface.panneau`, décalé par `milieu`) sur une surface courbe. Face au nu du verre moins le retrait, et toujours 3 mm derrière la face des cadres.
- **« Panneau Boîte MR 27 »** est une vitrine de 60 cm (`panelDepth`). Il servait de panneau aux boiseries depuis leur création ; leur vignette a été refaite dans Rhino le 30/12 (posée telle quelle : mise à plat, elle perdait le sens du fil).
- **Traits noirs des boiseries** dans les rendus du 30/12 : l'ombre des 3 cm laissés entre deux coffres. Ce n'était pas un joint voulu.
- **Coins noirs** dans les mêmes rendus : le banc hors Rhino ne fait pas les coupes d'onglet, les deux cadres s'y recouvraient. Les vues prises dans Rhino montrent des angles nets. Le banc relève maintenant les plans de coupe demandés (`coupes`) ; l'essai vérifie que les deux cadres d'un angle ont le même, et les rendus les appliquent.

### Passage dans Rhino 9.2 (Mac, Python 3), 30/12/2026

Pose par `curiosity.poser` dans un document neuf ; captures en Ombré et en Rendu. Aucun solide ouvert ni invalide, aucune face sans maillage.

| Cas (6 x 3 m) | Pose |
|---|---|
| Plat : témoin, décalages u, v, u et v, damier, trois types | 0,11 à 0,31 s |
| Plat, rythme aléatoire (24 panneaux) | 0,52 s |
| Boiseries : joint creux, à cadres, sur onde | 0,24 à 0,36 s |
| Surface ondulée en u et v : témoin, décalée, panneaux pleins | 0,91 à 1,09 s |
| Garde-corps sur courbe ouverte | 0,05 à 0,36 s |

Vu : angles nets, panneau plein dans la trame, joint creux, fil du bois vertical. Non vu : fenêtre d'options (bouton « Un autre tirage »), Rhino 7 et 8, Windows.

## Le mur suit sa surface (0.5.4, 31/12/2026)

### Branchement

- Le mur est fait de plusieurs pièces et range ses réglages sous `MR_ID` et `MR_PARAMS`. `gdl_lien.identifiant(obj)` rend « MUR-RIDEAU » pour une pièce de mur, sinon `GDL_ID` ; `etat`, `regenerer` et `mettre_a_jour` passent par elle. Le module est inscrit dans `GENERATEURS`, et son `prendre_lien` refait chaque mur une seule fois, pas une fois par pièce.
- Chaque pièce porte le lien (surface, face, empreinte), sa marque `MR_PIECE` et le repère de la face (`MR_REPERE` : nombre de faces, neuf points).
- `construire` calcule tout avant de toucher au dessin. Les identifiants des pièces viennent du mur, du rôle et du rang : une pièce qui existe encore garde le sien, avec son calque, ses groupes et son masquage.
- La surface d'origine reste dans le dessin, visible, comme avant.

### Comportement

| Cas | Ce qui se passe |
|---|---|
| Nombre de travées inchangé | les cases réglées à la main restent en place |
| Nombre de travées différent | même rang depuis la gauche et le bas ; une case sans travée disparaît, son réglage est gardé |
| Volume dont le nombre de faces change | la face la plus proche de l'ancienne est suivie ; sinon refus, le mur reste |
| Surface plus étroite que ses cadres, ou plus de 3 000 panneaux | refus, le mur reste, une ligne le dit |
| Mur déplacé seul | il reste où il est, puis revient sur sa surface quand elle change (comme le garde-corps) |
| Surface effacée | le mur reste |
| Mur et surface copiés | la copie est rattachée à sa surface quand l'original se refait, à l'ouverture de ses options ou par `CuriosityRegenerer`. Si la surface copiée est modifiée avant, ou si la copie a changé d'échelle, elle reste sans surface |
| Mur d'avant la 0.5.4, copié | ancien défaut gardé : refaire l'un efface l'autre |

### Temps, Rhino 9.2 (Mac, Python 3)

| Cas | Pose | Suivi |
|---|---|---|
| Plat 6 x 3 m, un point tiré (devient courbe) | 0,1 à 0,2 s | 0,5 s |
| Ondulé 6 x 3 m, un point tiré | 0,7 s | 0,9 s |
| Boiseries 6 x 3 m, un coin monté | 0,2 s | 0,3 s |
| Face d'un volume, 6 à 8 m | 0,1 s | 0,2 s |
| Ondulé 12 x 6 m (111 pièces) | 2,2 s | **2,7 à 4,3 s** |
| Plat 20 x 9 m (373 pièces), un coin monté | 0,6 s | **3,9 à 5,7 s** |
| Plat 20 x 9 m, déplacé | | 1,0 s |

Les plus longs temps des deux grands murs sont mesurés sous profileur, machine chargée. Sur le grand mur plat, un coin monté rend presque tous les panneaux différents : chacun a son bloc à construire.

### Vérifié, non vérifié

- `tools/test_mur_rideau_suit.py` (hors de Rhino, 20 s) : suivi, refus et reprise, copies, coller, Échap, face de volume, annuler et refaire.
- Dans Rhino, par script : les cas du tableau, annuler et refaire deux fois de suite, géométrie identique à chaque fois.
- La chaîne complète n'a pas été vue : le script appelait lui-même la mise à jour que le plugin lance. Ni souris, ni Ctrl+Z au clavier, ni fenêtre d'options, ni Rhino 8, ni Windows.
- Annuler : tenu par le socle (`gdl_menuiserie.suivre_courbes`) ; `tools/test_lien_annuler.py mur-rideau` va jusqu'avant la pose.
- Grand mur plat, coin monté de 1 m : deux cadres de bord sur 841 solides sont invalides (écart de 0,03 à 0,04 mm entre une face et son arête). Cause non cherchée.

### Surface libre, tirée dans l'espace

Surface de 8,1 x 4,2 m à 4 x 4 points de contrôle, celle de la démo de la palette.

- **Même mur qu'une pose neuve** sur la forme obtenue : mêmes pièces, mêmes sommets, mêmes calques. Essayé avec les réglages d'origine, ceux de la démo et les facettes planes, sur cinq formes : point du milieu tiré de 1 m, puis un coin du haut, surface vrillée, bord du haut décalé, gestes de la démo.
- **Calque.** Une pièce refaite gardait le calque de l'ancienne, or un vitrage cintré n'est pas sur le même calque qu'un vitrage plan. Elle ne garde plus que le calque où l'utilisateur l'a rangée.
- **Panneaux gauches.** Réglages d'origine : cadres et vitrages suivent la surface, donc un vitrage cintré, à double courbure s'il le faut (produit sur mesure). Les vitrages plans se demandent par « Facettes planes », coupées en triangles au-delà de l'écart admis.
- **Couleurs d'écart de planéité** : éteintes d'origine. Elles n'existent que pour les facettes.

Mesuré dans Rhino 9.2 (Mac, Python 3), par script, le 31/12/2026, machine chargée. Écart avec une pose neuve : 0,0 mm partout.

| Surface de 8,1 x 4,2 m | Pièces | Suivi |
|---|---|---|
| Point du milieu tiré de 1 m | 33 | 0,5 s |
| Puis un coin du haut | 33 | 0,5 s |
| Vrillée | 33 | 0,5 s |
| Bord du haut décalé de 1,2 m | 33 | 0,4 s |
| Les deux gestes de la démo | 39 | 1,0 puis 1,1 s |
| Les mêmes, réglages d'origine | 15 | 0,7 puis 0,8 s |
| Les mêmes, facettes planes | 134 | 2,0 puis 2,0 s |

- **Jours** : aucun. Tous les points relevés au bord des vitrages cintrés (648 à 1 944 par mur) sont dans un cadre. Non mesuré pour les facettes.
- Tous les vitrages sont cintrés, sauf en facettes ; tous les volumes sont fermés et valides.
- **Facettes planes** : la surface dessinée, laissée visible, passe par endroits devant les panneaux plans. La masquer pour présenter.
- Annuler et refaire avec le nouveau socle : essayé hors de Rhino seulement (`tools/test_lien_annuler.py`, mur-rideau et boiseries).

## Ouvrants : une étoile dans les suites (02/01/2027)

`largeurs` = `10, 50*, 10`, `hauteurs` = `10, 100*, 10` : neuf cases, seule celle du milieu s'ouvre. `50*` et `50 *` se valent, avec les trois séparateurs et les décimales. Un ouvrant = une largeur étoilée **et** une hauteur étoilée ; des étoiles d'un seul côté ne donnent rien, et la fenêtre le dit.

### Où va l'étoile

Elle appartient à une taille de la suite, pas à un endroit du mur (`mur_rideau_trame`, section « Étoiles »).

| Cas | Règle |
|---|---|
| Suite répétée, mise à l'échelle | l'étoile se répète avec sa taille |
| Rythme | la travée n° q prend l'étoile de la taille n° q de la suite, en boucle |
| Rythme « proportions » | de même ; si les proportions ont des étoiles (`1, 2*, 1`), elles seules comptent |
| Décalage | la rangée glisse avec ses étoiles ; le morceau qui entre au bord prend celle de la taille d'avant |
| Pose couchée | largeurs et hauteurs changent de sens avec leurs étoiles |
| Tapis (même lecture) | l'étoile n'y fait rien ; elle survit au changement d'unité |

**Travées étroites.** Sans étoile, l'outil retire depuis toujours un montant à moins de deux largeurs de cadre du bord : `10, 50, 10` cm avec des cadres de 6 cm donne une seule colonne. Ce tri est gardé pour ne pas changer les murs posés. Avec des étoiles dans les deux suites et sans décalage, le montant reste tant que les deux cadres ne se touchent pas. Ajouter des étoiles peut donc faire apparaître un montant.

### Ce qui est posé (`mur_rideau_ouvrant`, `gdl_mur_rideau.ouvrants`)

- Jeu de 6 mm contre les cadres (jusqu'à 12 mm si l'épaisseur le demande pour tourner), châssis de 55 mm, puis le panneau de la case, pris dans le châssis comme il l'est dans les montants. Un bloc est ajusté avec le mode choisi, jamais coupé ni modifié.
- « Le panneau plein ou le bloc est l'ouvrant » : pas de châssis, seulement jeu et poignée. Un vitrage a toujours un châssis.
- Type et angle (0 à 90 degrés, 0 d'origine) communs au mur. Gauche et droite se lisent de l'intérieur, comme pour la fenêtre. Châssis, panneau et poignée tournent ensemble. L'italienne s'ouvre vers l'extérieur, les autres vers l'intérieur.
- Rôles « chassis|i|j » et « poignee|i|j », calques « Ouvrants » et « Poignées » : suivi de la surface, annulation et remplacement pièce par pièce passent par le chemin des autres pièces. Le châssis a la matière des cadres.

### Panneau fixe gardé, et dit en une ligne

Case découpée par le bord, pliée en deux triangles, de moins de 20 cm, prise par une porte ou une fenêtre, ou « Aucun » panneau. Sur une surface courbe, l'ouvrant est toujours **plan** : refusé si la surface sort de l'épaisseur des cadres ou rentre de plus de 15 mm dans la case. Des cases plus petites ou des facettes planes le permettent.

### Vérifié, non vérifié

- Hors Rhino : `tools/test_mur_rideau_ouvrants.py` ; `tools/test_mur_rideau_suit.py` (déplacer, étirer, annuler, refaire avec des ouvrants). Les 36 murs sans étoile de `test_mur_rideau_trame.py` sont identiques à ceux de la 0.5.8.
- Vu dans Rhino 9 (Mac), posé par script : l'exemple fermé, à la française, à soufflet, à l'italienne, en plein, en plein affleurant, avec un bloc en relief ; une surface courbe de 6 x 3 m à trois ouvrants. 721 volumes, tous fermés et valides.
- Vu dans Rhino 9 (Mac) : la vraie fenêtre d'options, actionnée par une minuterie (étoiles saisies, schéma et aperçu à jour, OK, mur posé avec son ouvrant) ; un châssis remplacé par un bloc puis annulé d'un seul coup, par script.
- Pas essayé : la fenêtre à la souris et au clavier, le remplacement d'un châssis ou d'une poignée par les fenêtres, Ctrl+Z et Ctrl+Y au clavier (refaire est essayé hors de Rhino), Rhino 8, Windows.
- Limites : pas de battue, le jeu se voit. Un réglage par ouvrant n'existe pas. Les suites restent dans l'unité du document, comme avant : si l'unité change, le texte et ses étoiles restent tels quels.

## Calepinage : recouvrement, calage, coupe, grands murs, Façade (02/01/2027)

Pour comparer vite des façades de petits éléments (tuiles, plaques, pierre agrafée) sans nouvel outil. Calcul dans `mur_rideau_calepin`, pose dans `gdl_mur_rideau`. Sans ces réglages, un mur est identique à celui de la 0.5.8.

### Recouvrement (`recouvrement`, une longueur)

- La taille saisie est la **partie vue** ; la pièce a cette hauteur plus le recouvrement. Elle s'incline juste assez pour passer devant **tous** les rangs qu'elle couvre (une tuile plate en couvre deux), avec 0,5 mm de jeu. L'angle est affiché.
- Le premier rang ne descend pas sous le mur : pas de rallonge, mais la même inclinaison. De même au-dessus d'une baie, d'un vitrage, d'une porte ou d'un ouvrant, qui restent droits.
- Décalage en u (quinconce) ou en v : l'un ou l'autre, pas les deux.
- **Avec montants ou cadres de bord** : les pièces passent devant. **Avec traverses** : sans effet, et dit.
- **Surface courbe** : sans effet, et dit ; les panneaux y restent posés à joint ouvert. Un mur en biais ou en trapèze est traité de même.

### Calage sur les baies (`calage`, `calage_max`)

- Les niveaux à atteindre sont les côtés droits des trous et les bords du mur. Entre deux niveaux, un nombre entier de rangs est mis à l'échelle : 2,00 m en rangs de 10,5 cm font 19 rangs de 10,53 cm.
- La limite est un pourcentage, 5 d'origine. Si tout ne tient pas dedans, le calcul garde le plus de niveaux possible, puis le plus petit écart, et nomme le reste : « 3 bords de baie sur 6 tombent juste ».
- Un rythme (aléatoire, proportions…) n'est pas calé, et c'est dit.

### Blocs coupés (`bloc_bord`)

Le bloc est posé comme dans la case entière, puis coupé par un volume pris 2 cm plus large que les côtés qui ne sont pas des bords : la coupe ne passe jamais dans une face du bloc. Chaque volume obtenu doit être fermé ; sinon tout le bloc est étiré comme avant, et le nombre est annoncé. Une surface ouverte ou une courbe dans le bloc ne se coupe pas.

### Grands murs

Le texte des réglages (2 ko) était écrit sur chaque pièce. Au-delà de 3 000, une sur 50 le porte ; les autres n'ont qu'une clé, et le texte est rangé une fois dans les textes du document. Effacer ou remplacer les porteuses, enregistrer et rouvrir, annuler : le mur reste modifiable. Plafond de confirmation et de suivi : 12 000 pour des panneaux pleins ou en bloc sans cadre sur un mur plan, 3 000 sinon. Mesuré hors de Rhino, tuiles de 22 x 10,5 cm, 9 975 pièces :

| | 0.5.8 | maintenant |
|---|---|---|
| Fichier | 56,7 Mo | 24,9 Mo |
| Pose | 9,9 s | 10,6 s |
| Suivi de la surface | 6,2 s | 5,1 à 5,4 s |

La vitesse ne change donc presque pas ; c'est le poids qui baisse. Limite : quelques pièces copiées seules dans un autre fichier peuvent y perdre leurs réglages ; elles sont alors refusées, jamais refaites par défaut.

### Façade

Troisième départ du même outil dans le catalogue, à côté de « Mur-rideau » et « Boiseries ». Pas de bouton de palette en plus. Plaques de 60 x 30 cm, joint ouvert de 8 mm, demi-décalage, calage et coupe activés.

L'aperçu de la fenêtre montre les baies et arrête la trame à leur bord, pour « Façade », le calage et le recouvrement. Pour les autres murs percés il reste comme avant : la trame entière, sans les baies.

### Vérifié, non vérifié

- Hors Rhino : `tools/test_mur_rideau_calepin.py`.
- Dans Rhino 9 (Mac), par script, le 02/01/2027, avec `tools/rhino_essai_blocs_coupes.py` : blocs plat, en relief, creux et en maillage coupés autour d'une baie droite, plat autour d'une baie ronde, tous fermés, volume juste à 0,1 % près ; bloc à surface ouverte étiré, et annoncé ; bloc du dessin intact. Un mur de 10 050 pièces : posé en 11,5 s, 23,1 Mo, modifié en 12,2 s après réouverture, porteuses effacées.
- Vu dans Rhino 9 (Mac), sur captures en mode Rendu : une façade à six baies en trois versions (tuiles à recouvrement, plaques à joint ouvert, blocs à bossage coupés), 1 625 pièces, aucun volume ouvert. Fenêtre « Façade » ouverte et validée par une minuterie.
- Sur cette façade, le calage ne tombe pas juste partout : des baies décalées laissent parfois une bande de quelques centimètres contre un tableau. La fenêtre dit combien de bords tombent juste.
- Pas essayé : la fenêtre à la souris, Ctrl+Z au clavier sur une façade, Rhino 8, Windows.
