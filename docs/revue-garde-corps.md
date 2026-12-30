Note historique du 30/12/2026.

# Revue de la branche garde-corps (5 décembre 2026, soir)

La branche intègre `main` (commit de fusion `d3bc413`, conflits résolus dans `gdl/library.py` et
`tools/diag_template.html`). Les 8 composants Archicad utilisés par défaut se chargent toujours
après la fusion. Aucun n'est dans la liste « Supprimé » de `tri_manuel.csv`.

Méthode : un script pose les 4 types (Panneaux, Lisses, Barreaux, Fonte) sur 4 tracés dans Rhino 9.
Les tracés sont une droite de 5 m, un L de 4 + 3 m, une courbe libre d'environ 8 m et une courbe en
pente de 1,80 m de dénivelé. Le script mesure chaque pose :
- pièces en double (même bloc, même position) ;
- poteaux à moins de 5 cm l'un de l'autre ;
- pièces sous le tracé ;
- poteau manquant à un angle ;
- écart entre poteaux ;
- durée de construction.

Il prend aussi une capture par cas, en vue ombrée. Les captures sont dans
`travail/revue/garde-corps/` (`<type>_<tracé>.png`).

## (a) Défauts trouvés et corrigés

1. **Un poteau à chaque sommet du découpage d'une courbe libre. Grave.** Commit `918f5fd`, module
   commun `rhino/gdl_repartition.py`.
   - Symptôme : une courbe libre est découpée en polyligne, et `le_long(..., sommets=True)` traitait
     chaque sommet de ce découpage comme un angle. Résultat : 64 poteaux sur 8 m, parfois à 5 cm
     l'un de l'autre, et des panneaux réduits à des lamelles.
   - Correction : seuls les angles vifs (plus de 10°) reçoivent un poteau, et chaque tronçon entre
     deux angles est réparti à l'entraxe.
   - Vérifié à l'écran : 7 poteaux, écart de 1,28 à 1,36 m. La droite et le L sont inchangés, avec
     un poteau à l'angle du L.
   - Seul le garde-corps appelle `le_long`, sur toutes les branches.
2. **Panneaux horizontaux sur un tracé en pente. Moyen.** Commit `c5232d3`.
   - Symptôme : ils descendaient en escalier et s'enfonçaient de 6 à 10 cm dans le sol du côté bas.
   - Correction : chaque panneau est maintenant cisaillé selon la pente de sa travée. Cela marche
     aussi pour un bloc du modèle.
   - Vérifié à l'écran : `panneaux_pente.png`, plus rien sous le tracé.
3. **Texte utilisateur « Loi » resté sur l'objet quand on retire la loi. Faible.** Commit `c5232d3`.
   - Correction : il est remis à vide.
   - Vérifié en Python seulement, pas à l'écran.
4. **Garde-corps posés avant ces corrections. Moyen.** Commit `c5232d3`.
   - Problème : ils réutilisaient l'ancien bloc, car le nom ne dépend que des valeurs.
   - Correction : `spec["version"]` vaut maintenant version du moteur + `gc2`, comme les objets de
     `gdl_lib`. Un garde-corps déjà posé est reconstruit à sa prochaine modification.
5. **Entrée « Remplissage automatique » de macOS dans le menu « Choisir un bloc… ».** Correction de
   la branche cuisine (`0d93012`), reprise telle quelle : commit `4002f1a`.
6. **Loi de variation peu parlante. Faible.**
   - Problème : avec 0 → 1 par défaut, une rotation d'un degré ou un décalage d'un mètre ne disent
     rien, et l'unité n'apparaissait pas.
   - Correction : quand on choisit ce qui varie, la fenêtre propose une plage visible, par exemple
     0 → 30° pour une rotation ou 1 → 1,2 pour une échelle, si l'utilisateur n'a pas déjà réglé ses
     valeurs.
   - Libellés avec unité : « Décalage vertical (m) », « Linéaire (du début à la fin) ».
   - Repris de dispositions (`44b9ce6`), identique dans `gdl_repartition.py`.
   - Non vérifié à l'écran.
7. **Type Fonte : une bosse sur la main courante à chaque barreau. Moyen.** Commit `00c6530`.
   - Origine : les barreaux montaient jusqu'au dessus de la main courante, à 1,00 m, comme les
     lisses. Un barreau simple y disparaît, mais le barreau du type Fonte est un poteau fer coulé
     dont le haut est orné. Ce haut dépassait de la lisse profilée, arrondie, et faisait une bosse
     à chaque barreau, tous les 11 cm environ.
   - Ce n'était ni un raccord de la main courante, ni un embout : la main courante est une seule
     lisse continue sur tout le tracé, comme dans le type Lisses.
   - Correction : quand la main courante est un composant, les barreaux s'arrêtent sous elle. La
     hauteur de la lisse est mesurée une fois par composant. Version du générateur : `gc3`, donc
     les garde-corps déjà posés sont reconstruits à leur prochaine modification.
   - Vérifié par la mesure, pas à l'écran. Avant correction, la main courante occupe 0,93 à
     1,00 m et les barreaux montent jusqu'à 1,00 m. Après correction, ils doivent s'arrêter à
     0,93 m. Le créneau Rhino a expiré avant la capture de contrôle (test 6 ci-dessous).
8. **Onglet Variation actif sans variation. Faible.** Commit `d936286`, module commun
   `rhino/gdl_core.py`. Les champs de l'onglet sont grisés tant que « Aucune variation » est
   choisi ; la règle vaut pour tous les générateurs dont l'onglet commence par ce choix. Non vu
   à l'écran.
9. **Menu « Choisir un bloc… ».** Correction commune de dispositions (`110b08c`), reprise telle
   quelle : commit `6beb772`.

Mesures après correction, pour les 16 cas :
- aucune pièce en double, ni au raccord de deux tronçons, ni à l'angle ;
- aucun poteau à moins de 5 cm d'un autre ;
- rien sous le sol ;
- un poteau à chaque angle ;
- lisses et main courante d'un seul tenant sur toute la polyligne : une seule pièce par lisse, quel
  que soit le tracé.

## (e) Bloc quelconque comme élément (28 décembre)

Demande d'Hubert : « fais juste en sorte qu'on puisse mettre n'importe quel bloc en tant qu'élément
de mur-rideau ou garde-corps et ça ira ». Commit `6d4db94`.

- **Onglet Éléments.** Un réglage par rôle (poteaux, barreaux, panneaux, main courante, lisses
  intermédiaires) : « Par défaut », les blocs du fichier, ou « Bloc du dessin… ». Ce dernier
  reprend un bloc désigné, ou convertit des objets désignés en bloc : point de base au coin bas
  gauche, au milieu de l'épaisseur. Une phrase rappelle la convention, la même que pour le
  mur-rideau.
- **Par défaut.** C'est le choix initial : le composant Archicad du type choisi. Les composants
  par défaut et les deux ajustements sont en réglages avancés.
- **Ajustement.** Il passe par `rhino/gdl_ajuste_bloc.py` du mur-rideau, non modifié.
  - Poteau, barreau : posé debout, centré en X, pied au sol. En avancé, il est soit étiré à la
    hauteur (par défaut), soit gardé à sa taille.
  - Panneau : `case`, mis à la largeur de la travée et à la hauteur entre la garde au sol et le jour
    sous la main courante. Il est étiré, ou garde ses proportions (avancé), et il est cisaillé selon
    la pente.
  - Main courante, lisse : `barre`, étirée sur chaque segment, section conservée, cisaillée selon la
    pente. La main courante est sous sa ligne, comme le composant ; une lisse est centrée sur la
    sienne. Sur une courbe cintrée, il y a un bloc par segment du découpage (écart d'au plus 1 cm),
    sans déformation le long de la courbe. Les raccords ne sont pas coupés d'onglet.
  - Les barreaux s'arrêtent sous une main courante en bloc comme sous un composant.
- **Vu dans Rhino 9**, par script (`tools/rhino_revue_garde_corps.py`), sans la fenêtre :
  - 6 cas × 3 tracés (droite, pente, courbe libre), avec des blocs dessinés exprès : barreau
    torsadé à boule, panneau en croix, main courante en T dessinée couchée ;
  - poses, boîtes et 18 captures dans `travail/revue/garde-corps-blocs/` ;
  - rien sous le sol, panneaux inclinés selon la pente, main courante en T sur la courbe libre en
    63 segments ;
  - « Par défaut » donne le garde-corps d'avant.
- **Non vu** : la fenêtre d'options elle-même (liste, phrase de convention, « Bloc du dessin… »
  à la souris), et Rhino 7.
- **Onglet « Variation »** : dans la recette, il n'existe plus pour le garde-corps. Il a été remplacé
  par « Modulation » le 5 décembre, elle-même masquée aujourd'hui (`CURIOSITY_MODULATION=1` pour la
  revoir). Les tests 4 et 6 ne le citent plus. Une ancienne loi posée reste lue et convertie. La
  règle commune de grisage (`d936286`) ne vaut plus que pour dispositions et mur-rideau.

## (f) Le garde-corps suit la courbe (29 décembre 2026)

Demande d'Hubert : « permet de faire en sorte que les panneaux et les motifs suivent la courbe dessinée ».

Réglage « Sur une courbe » (`sur_courbe`), onglet Tracé : « Suivre la courbe » par défaut, « Facettes droites » pour
le comportement d'avant.

| Rôle | Avant, et « Facettes droites » | « Suivre la courbe » |
|---|---|---|
| Main courante, lisses (composant) | Droites d'un poteau à l'autre depuis la 0.5.3 ; avant, balayées sur le découpage fin de la courbe | Section du composant balayée sur la courbe, onglets aux angles vifs |
| Main courante, lisse en bloc | Un bloc écrasé par segment du découpage | Un bloc par portion entre deux angles vifs, étiré puis déformé |
| Panneau (composant ou bloc) | Plan, sur la corde entre deux poteaux | Large comme la portion de courbe est longue, déformé sur elle |
| Barreaux | Alignés sur la corde, hors de l'aplomb de la main courante | Sur la courbe, tournés selon la tangente ; droits et verticaux |
| Poteaux | Sur la polyligne | Sur la courbe ; droits et verticaux |

Un tronçon qui s'écarte de moins de 0,5 mm de sa corde est droit : il est posé comme avant.

**Comment.**
- La courbe exacte (NURBS) est rangée dans les réglages, `courbe_exacte`, à côté de la polyligne `courbe`.
- `gdl_garde_corps_courbe.Cintrage` plaque l'élément droit sur la surface verticale élevée sur la courbe
  (`SporphSpaceMorph`). `gdl_moulure` emploie `FlowSpaceMorph`, qui incline les verticales dès que la courbe monte et
  refuse une courbe en pente ; il n'a pas été repris pour cette raison.
- Des travées superposables (un arc) partagent un seul bloc cintré.
- Si Rhino ne sait pas déformer une pièce, l'élément est posé droit et un message le dit.
- `garde_corps_plan.py` : la répartition, sans Rhino (`tools/test_garde_corps.py`).

**Garde-corps déjà posé.** Il n'a pas le réglage : il s'ouvre sur « Facettes droites » et garde son aspect, aussi quand
on modifie sa courbe. Passé à « Suivre », il relit sa courbe dans le dessin ; si elle a disparu, une courbe est tracée
par les sommets du découpage (écart de 4 mm sur la courbe d'essai).

**Temps** (Rhino 9, Python 3, à froid : aucun bloc d'élément dans le document ; à chaud, de 0 à 0,06 s partout).

| Garde-corps | Tracé | Facettes | Suivre la courbe | Faces, facettes puis suivre | Objets dans le bloc |
|---|---|---|---|---|---|
| Panneaux | arc de 20 m | 0,99 s | 0,13 s | 3 884, 1 616 | 30 |
| Panneaux | courbe libre de 24 m | 3,30 s | 0,92 s | 5 436, 1 836 | 34 |
| Lisses | arc de 20 m | 3,56 s | 0,21 s | 9 794, 722 | 19 |
| Lisses | courbe libre de 24 m | 11,52 s | 0,25 s | 15 198, 798 | 21 |
| Barreaux | arc de 20 m | 1,93 s | 0,18 s | 11 566, 7 030 | 185 |
| Barreaux | courbe libre de 24 m | 6,07 s | 0,22 s | 15 826, 8 626 | 227 |
| Bloc en panneau (9 pièces) | arc de 20 m | 0,96 s | 0,10 s | 3 632, 1 364 | 30 |
| Bloc en panneau (9 pièces) | courbe libre de 24 m | 2,99 s | 0,28 s | 5 148, 1 548 | 34 |

Le nombre d'objets ne change pas. Le temps d'avant passait dans la main courante, balayée segment par segment.

**Limites.**
- Un bloc fait d'un maillage n'est déformé qu'à ses sommets : un maillage grossier reste facetté. Textes, cotes et
  hachures d'un bloc sont laissés de côté.
- Un bloc cintré est une copie : après une modification du bloc d'origine (BlockEdit), rouvrir le garde-corps ou
  toucher à sa courbe pour le refaire. Les éléments droits, eux, suivent tout de suite.
- Un bloc de main courante ou de lisse est étiré sur toute sa portion, comme sur une droite : un ornement s'allonge.
- La hauteur modulée (réglage caché) repasse en facettes.
- « Suivre la courbe » cintre aussi un vitrage ; il n'y a pas de réglage « main courante courbe, verres plans ».

**Essais** : `tools/rhino_essai_garde_corps_courbe.py` (géométrie, lien, captures),
`tools/rhino_essai_garde_corps_fenetre.py` (sélecteur et fenêtre d'options), `tools/rhino_mesure_garde_corps.py`.
- 6 garde-corps × 9 tracés (droite, angle, arc, S, droite-arc-droite avec angle vif, cercle, pente droite, rampant
  tournant, S en pente) : pièces valides et fermées, écart à la courbe égal à celui de la droite, hauteurs et volume
  par mètre gardés.
- Tracés droits : mêmes éléments aux mêmes places dans les deux réglages.
- Courbe remplacée après la pose : garde-corps refait en 0,7 s.
- Fenêtres (Rhino 9, Python 3, boutons actionnés par script) : pose par le sélecteur, réouverture, passage aux facettes et
  retour, bloc du dessin en panneau ; 4 essais sur 4.
- Sous IronPython (Rhino 9), lancés par la campagne d'essais du 29/12/2026 : géométrie et fenêtres, aucun raté.
- À passer dans Rhino, écrits mais pas encore lancés : le pilotage par script
  (`sur_courbe` dans `curiosity.poser` et `modifier`), et les captures après avoir masqué les isocurves des surfaces
  cintrées (elles dessinaient une grille sur les vitrages).
- Non vu : Rhino 7, Rhino 8, Windows, l'écoute automatique du plugin (le lien est appelé par le script), la fenêtre
  manipulée à la main.

## (g) Poids et vitesse (29 décembre 2026)

**D'où venaient les faces.** La campagne d'essais a relevé 1 278 096 faces de rendu pour une ligne de 4 m en fonte ornée, et
56 141 pour la même en barreaux. Les pièces répétées étaient bien des occurrences d'un même bloc ; le poids venait de chaque
pièce. GDL décrit un rond par 36 côtés : un poteau devenait 36 bandes planes larges de 3,5 mm, que Rhino recoupe en travers
pour que ses mailles ne soient pas trop allongées, soit plus de 1 300 faces par barreau. Dans la fonte, chaque poteau porte en
plus trois ornements de 2 cm à 61 côtés.

**Ce qui change** (`rhino/garde_corps_pieces.py`, sans Rhino, et `gdl_garde_corps.maillage_leger`) :
- un tube rond droit devient un vrai cylindre, une boule tournée une vraie sphère. Un poteau à huit pans reste à huit pans ;
- le contour d'un petit ornement est simplifié à un dixième de millimètre près ; celui d'une main courante est presque inchangé (54 sommets, 49 après) ;
- les pièces portent leur propre réglage de maillage : une face plane n'est pas recoupée, un arrondi est suivi à 1 mm ;
- une forme déjà convertie est recopiée : la fonte en convertit 10 au lieu de 18 à l'ouverture ;
- si une pièce allégée n'est pas un volume fermé, la forme d'origine est reprise.

**Aperçu des fenêtres** (`gdl_apercu.py`, commun à tous les outils) : les arêtes entre les facettes d'un arrondi ne sont plus
tracées, ni les traits de moins d'un demi-pixel, et les pièces d'un bloc sont réunies avant d'être recopiées. Auparavant,
chaque arête de chaque barreau était recopiée une à une. Le calcul attendait déjà 0,35 s sans frappe (`gdl_core`).

| Ligne de 4 m | Pièces | Faces mesurées avant | Faces prévues |
|---|---|---|---|
| Panneaux | 23 | non mesuré | 772 |
| Lisses | 8 | non mesuré | 544 |
| Barreaux | 42 | 56 141 | 2 856 |
| Fonte | 330 | 1 278 096 | 46 213 |

Les faces prévues sont **calculées hors Rhino** par `tools/test_garde_corps.py <dossier hsf>`, d'après les vrais composants.

**Pas encore vu dans Rhino** : que Rhino suive bien ce réglage de maillage dans un bloc, les temps de la fenêtre et de
l'aperçu, l'aspect des pièces. `tools/rhino_mesure_garde_corps_poids.py` mesure le tout et compare chaque pièce à celle
d'origine (volume fermé, boîte, volume) ; `sc.sticky["gc_code"]` lui fait mesurer un autre dossier du code, pour l'avant.
Les essais de la section (f) sont à refaire, la main courante balayée partant maintenant d'un vrai cercle.

**Réglage renommé** (29 décembre, soir) : « Sur une courbe, panneaux et lisses », avec « Suivent la courbe (cintrés) » et
« Facettes droites entre poteaux ». Il est dans l'onglet Tracé, hors des réglages avancés, pour les quatre types.

## (b) Défauts trouvés et non corrigés

| Gravité | Défaut |
|---|---|
| Corrigé en (f) | **Panneaux sur une courbe libre.** Chaque panneau était plan, tendu entre deux poteaux, donc en retrait de la main courante. |
| Faible | **Pose lente du type Fonte sur une droite : 29 s.** Le temps passe dans la première exécution du poteau fer coulé (REVOLVE et CSG). Les poses suivantes réutilisent le bloc et prennent 1 à 3 s. |
| Faible (fenêtre) | **« Écart entre barreaux » affiché même quand il n'y a pas de barreau.** Le champ est alors sans effet. |

## (c) Ce que je n'ai pas pu vérifier

- **Ctrl+Z (annulation).** Je n'ai pas pu le tester, et la lecture du code donne une raison de
  s'en inquiéter.
  - Ce que fait le code : aucun fichier de `rhino/` ni `plugin/Curiosity.cs` n'appelle
    `BeginUndoRecord` ou `EndUndoRecord`. La commande `Curiosity` est de style ScriptRunner et
    lance `_-RunPythonScript gdl.py`. La pose et la modification reposent donc entièrement sur
    l'enregistrement d'annulation de cette commande imbriquée.
  - Cela tient en une seule exécution du script : la fenêtre d'options est modale, et la
    modification ajoute le nouvel objet, supprime l'ancien et supprime l'ancien bloc s'il ne sert
    plus. Si Rhino enregistre l'annulation, une pose et une modification font chacune un seul pas.
  - Ce qui inquiète : dans Rhino 9, tout ce que fait un script lancé avec `_-RunPythonScript`
    est inannulable, même l'ajout d'un seul point (« Nothing to undo »). Pendant le script,
    `doc.BeginUndoRecord` renvoie 0, parce qu'un enregistrement est déjà ouvert, et pourtant rien
    n'est annulable après. Ouvrir un enregistrement depuis Python ne changerait donc rien ; je ne
    l'ai pas fait.
  - Correction faite dans le plugin, commit `356c1d3`, qui ne touche que `plugin/Curiosity.cs`.
    Les commandes `Curiosity` et `GDL` ouvrent un enregistrement d'annulation en C# autour de toute
    l'exécution du script. La commande reste ScriptRunner, car la pose d'un maillage lance
    `_-Insert`.
  - Compilé, avec `tools/paquet.sh` sans publication : 0 erreur, paquet `curiosity-0.3.0-rh7_38-any.yak`.
    Non vérifié dans Rhino.
  - Ce que j'ai essayé :
    - Dans Rhino 9, par Almond : ce contexte a déjà un enregistrement ouvert, donc `_Undo` n'y
      défait rien et l'essai ne prouve rien.
    - Avec la vraie commande `Curiosity` sur un garde-corps sélectionné : Rhino était bloqué
      par la fenêtre d'erreur du script d'une autre session, pendant mon créneau. Je n'y ai pas
      touché.
  - Le test 4 dit comment essayer le plugin corrigé. Si Ctrl+Z ne défait toujours rien, il faudra
    exécuter le Python dans la commande elle-même (`Rhino.Runtime.PythonScript`, disponible dans
    Rhino 9) et remplacer le `_-Insert` des maillages.
- **Remplacement puis loi : seulement en script, pas dans la fenêtre.**
  - Vérifié par le même chemin que la fenêtre, sans la fenêtre :
    - barreau remplacé par un bloc du modèle ;
    - loi sinus sur la rotation ;
    - l'objet garde son identité Curiosity, ses valeurs et sa loi, et se reconstruit avec ses
      propres valeurs (70 éléments).
  - Pas fait à la souris : le menu « Choisir un bloc… » n'a pas été cliqué ce soir.
- **La fenêtre d'options, regardée en entier comme un premier utilisateur.** Je ne l'ai pas rouverte
  ce soir. La revue de l'interface ci-dessus vient du code et des essais de la veille (onglets,
  vignettes, graphe, aperçu de largeur fixe).
- **Rhino 7 (IronPython de Rhino 7 lui-même).** Les scripts tournent sous l'IronPython de
  `_-RunPythonScript` de Rhino 9, pas dans Rhino 7.
- **Tracé fermé** (garde-corps qui fait le tour d'une trémie). Non essayé.

## (d) Tests pour Hubert

1. **Courbe libre.**
   - Gestes : dessiner une courbe libre d'environ 8 m (`_InterpCrv`), lancer `Curiosity`, choisir
     Garde-corps > Panneaux, cliquer la courbe, puis OK.
   - À voir : 6 ou 7 poteaux à peu près régulièrement espacés (environ 1,30 m), un panneau entre
     chaque paire de poteaux, une main courante d'un seul tenant. Pas de forêt de poteaux.
2. **Tracé en pente.**
   - Gestes : `_Polyline` de (0,0,0) à (5,0,1.5), puis même pose que le test 1.
   - À voir : panneaux inclinés comme le tracé, parallèles à la main courante, sans enfoncement
     dans le sol du côté bas.
3. **L : angle.**
   - Gestes : `_Polyline` en L de 4 m puis 3 m, Garde-corps > Barreaux.
   - À voir : un poteau exactement à l'angle, des barreaux réguliers sur chaque côté, aucun barreau
     doublé à l'angle.
4. **Remplacement, loi et Ctrl+Z.** Avec la commande `Curiosity`, pas avec un script.
   - Préparation, dans Rhino 7. Pour voir le défaut, faire d'abord les gestes avec le plugin
     installé aujourd'hui, puis installer le plugin corrigé :
     1. Installer le plugin corrigé : faire glisser
        `branches/garde-corps/plugin/bin/Curiosity.rhp` dans la fenêtre de Rhino 7, ou passer par
        `_PluginManager` > Installer. Relancer Rhino si l'ancien Curiosity était chargé.
     2. `CuriosityDev` > Branche > `garde-corps`.
   - Gestes :
     1. Fichier neuf. `_Polyline` de (0,0,0) à (4,0,0), puis `Curiosity`, Garde-corps >
        Barreaux, cliquer la ligne, OK.
     2. Ctrl+Z une fois.
     3. Ctrl+Y (refaire), ou reposer le garde-corps.
     4. Créer un bloc quelconque (`_Block`, avec un petit cylindre par exemple).
     5. Sélectionner le garde-corps, `Curiosity`, onglet Éléments, Barreaux > ce bloc, puis OK.
     6. Rouvrir et passer la hauteur à 1,10 m, puis OK.
     7. Ctrl+Z une fois, puis une deuxième fois.
   - À voir :
     - à l'étape 2, le garde-corps disparaît en entier, et la ligne reste ;
     - après l'étape 5, les barreaux remplacés par le bloc ;
     - après l'étape 6, le garde-corps plus haut, les barreaux en bloc étirés à la nouvelle hauteur ;
     - au premier Ctrl+Z de l'étape 7, la hauteur revient à 1,00 m et le bloc reste ;
     - au deuxième, les barreaux d'origine reviennent.
   - Si Rhino répond « Nothing to undo » / « Rien à annuler » à l'étape 2, c'est le défaut décrit
     en (c) : le dire, la correction est dans le plugin.
   - Si un Ctrl+Z ne défait qu'une partie (garde-corps disparu sans que l'ancien revienne, ou
     deux garde-corps superposés), le noter aussi.
5. **Garde-corps posé avant cette version.**
   - Gestes : sélectionner un garde-corps posé avant ce soir sur une courbe libre, `Curiosity`, OK
     sans rien changer.
   - À voir : il est reconstruit avec les poteaux répartis du test 1.
6. **Fonte : plus de bosses.**
   - Gestes : `_Polyline` droite de 5 m, `Curiosity`, Garde-corps > Fonte, OK. Regarder le dessus
     de la main courante de près, en vue ombrée.
   - À voir : une main courante lisse, avec les têtes ornées des barreaux juste en dessous.
7. **N'importe quel bloc comme élément.**
   - Gestes :
     1. Dessiner un barreau de fantaisie en vue de face, pied en bas : par exemple une boîte
        torsadée de 1 m de haut avec une boule en tête. `_Block`, point de base au pied.
     2. `_Polyline` droite de 5 m, `Curiosity`, Garde-corps > Barreaux. Onglet Éléments :
        Barreaux > « Bloc « … » », puis OK.
     3. Refaire avec Panneaux : Panneaux > « Bloc du dessin… », OK, puis cliquer quelques objets
        dessinés de face (un cadre, une croix) : ils deviennent un bloc.
     4. Refaire sur une courbe libre et sur une polyligne en pente (de (0,0,0) à (5,0,1.5)).
   - À voir :
     - les barreaux en bloc entre les poteaux, à la hauteur du garde-corps, sous la main
       courante ;
     - les panneaux en bloc étirés à chaque travée, inclinés comme le tracé en pente ;
     - « Par défaut » partout : le même garde-corps qu'avant ;
     - en avancé, « Gardé à sa taille » : le bloc garde sa hauteur dessinée, même s'il dépasse
        de la main courante.

---

# Hauteur changée dans les options : gel de 1,7 s (30 décembre 2026)

Relevé de la passe 2 dans Rhino 9.2, cas 169 (panneaux, arc de 4 m de corde, facettes droites) : 1,69 et 1,80 s de gel quand la
hauteur passe de 1,00 à 1,10 m, contre 0,18 s pour le même modèle en « Suivent la courbe » (cas 04, arc).

**Cause.** En facettes, la main courante est un tube à 36 pans sur 25 tronçons : 900 faces étroites. Sa hauteur était écrite dans
ses points, donc dans le nom de son bloc : chaque nouvelle hauteur la refaisait, la maillait et retraçait ses arêtes.

**Corrigé** (générateur version 7)
- Main courante et lisses faites une fois à la hauteur 0, puis montées. Même chose en « Suivent la courbe ». Les lisses
  intermédiaires d'un garde-corps partagent une seule définition.
- Tube rond coudé : un cylindre exact par tronçon, coupé d'onglet (`garde_corps_pieces.coudes`), au lieu de 36 pans. Si le calcul
  ou Rhino refuse (ligne fermée, coude trop serré, ligne qui monte et tourne à la fois), le balayage d'origine sert.
- Seuls le poteau, le barreau et les panneaux, qui changent vraiment de taille, sont refaits.

| Cas 169, hauteur 1,00 -> 1,10 m | Avant | Après |
|---|---|---|
| Pièces refaites | 4, dont la main courante | 3 (poteau, deux largeurs de panneau) |
| Faces de la main courante | 900 | 25 |
| Gel dans Rhino | 1,69 et 1,80 s | à mesurer |

Comptes par `tools/test_garde_corps_hauteur.py` (le vrai générateur, doublure de Rhino) et `tools/test_garde_corps.py <hsf>`.
**Reste lent, à surveiller** : la main courante profilée de la fonte garde 49 pans par tronçon. Elle n'est plus refaite quand la
hauteur change, mais elle l'est à l'ouverture. `tools/rhino_mesure_garde_corps_poids.py` mesure les quatre modèles en facettes.

## Mise à jour depuis les blocs (30/12/2026)

Le garde-corps retient l'empreinte de ses blocs (`gdl_bloc_source`). `CuriosityRegenerer` le refait quand l'un d'eux a changé :
- à sa place, sous le même identifiant, avec ses réglages et son lien avec la courbe ;
- un bloc posé tel quel est remis à la taille de sa place, une copie cintrée est refaite, l'ancienne est retirée ;
- l'empreinte entre dans le nom de la définition : sans cela, à réglages égaux, l'ancienne serait reprise.

Un bloc fait à partir d'objets désignés est suivi comme les autres. C'est le bloc qu'il faut modifier : retoucher les objets
d'origine, restés à côté, ne change rien. Un élément teinté par une modulation (outil masqué) garde l'ancienne copie teintée.

Vérifié hors Rhino (`tools/test_blocs_generateurs.py`), sans géométrie réelle. Pas vu dans Rhino.
