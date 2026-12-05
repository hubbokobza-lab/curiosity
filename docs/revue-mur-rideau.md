# Revue qualité — branche mur-rideau (5 décembre 2026, soir)

Générateur de mur-rideau (`rhino/gdl_mur_rideau.py`, commande Mur-rideau) : trame sur une face de surface quelconque (plane, cintrée, à double courbure, détourée), avec des montants, des traverses, des cadres de bord, des panneaux, une porte, des fenêtres et une loi de variation.

**Ce soir, je n'ai pas pu passer dans Rhino.** Le verrou `rhino.lock` a été tenu sans interruption de 20 h 53 à 22 h 15, successivement par garde-corps, modulation, fenetres-portes, garde-corps puis cuisine. Le script de revue est prêt (4 cas, contrôles automatiques et captures dans `travail/revue/mur-rideau/`) : il tourne dès que j'ai un créneau. Seules les vérifications faites dans Rhino 7 plus tôt dans la journée, avant la revue, ont été vues à l'écran. Leurs captures sont dans `travail/revue/mur-rideau/avant-onglets/`.

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Commit |
|---|---|---|
| Aux angles du contour, les cadres de bord étaient coupés droit. Il manquait un carré d'une demi-largeur sur l'angle extérieur, et les cadres se recouvraient côté intérieur. | Chaque cadre de bord est coupé d'onglet avec ses deux voisins, sur la bissectrice de l'angle (plan de coupe `CWFRAME_TOP/BOTTOM_CUTPLANE` du Cadre 27). Quand deux cadres sont alignés, la coupe reste droite. Au-delà de 120°, on garde une coupe droite pour ne pas créer de pointe. Cela vaut pour les contours plans (rectangle, pignon) comme pour les contours gauches. | 460d5ed |
| Sur une grande voile (6 min), la pose restait sans aucun retour et ne pouvait pas être arrêtée. | Une barre de progression s'affiche dans la barre d'état de Rhino. Échap arrête la pose et retire ce qui était déjà posé. | 460d5ed |
| Retard sur main (12 commits). | Fusion de origin/main, puis f54fd77. Fichier commun `gdl/library.py` : main avait supprimé `MAITRE_SEUL`, ce qui faisait disparaître 6 cadres et 2 panneaux de mur-rideau (pièces sans `3d.gdl`). Je l'ai rétabli dans `has_3d()`, par-dessus le cache de main. **À reprendre dans main.** | de9695e, b24bd2b |
| Correctifs communs demandés | Repris : 918f5fd (le_long, angles vifs ; le mur-rideau n'utilise pas `le_long`, sa trame n'est pas touchée), 4002f1a (Remplissage automatique, adapté à la main car en conflit), 44b9ce6 (seule la partie `gdl_repartition.py` : `gdl_dispositions.py` n'existe pas sur cette branche), 110b08c (`gdl_fenetre.py` repris de dispositions, avec a2892bf et 50f02c7 dont il dépend ; a2892bf touche aussi `gdl_core.py`). | 8550ae2, f5e2c58, 5209caf, 74651af |

Contrôle hors Rhino de l'onglet : j'ai exécuté le Cadre 27 dans l'interpréteur avec deux plans à 45°. Le prisme est rallongé de la largeur aux deux bouts, puis coupé par les deux plans attendus, qui passent bien par les extrémités de l'axe. Je n'ai pas encore vu le rendu à l'écran : voir (c).

## (b) Défauts trouvés et non corrigés

| Défaut | Gravité |
|---|---|
| « Incohérence » des niveaux de détail des Panneau MR, Panneau angle MR, Panneau Boîte MR, Jonction et Pare-soleil. Ce n'est pas un défaut du générateur. Il pose les panneaux et les cadres en « Entier » (`iDetlevel3D` = 4) : 3 formes par panneau, aucun doublon (vérifié hors Rhino avec signature matrice et contours). Les portes et fenêtres sont posées en « par options de vue » (1), et sortent 21 et 17 formes à tous les niveaux. Le nombre de formes qui varie vient de la liste de valeurs du Panneau MR : 1 = options de vue (renvoie à Entier par défaut), 2 = Schématique (1 plan), 3 = Simplifié, 4 = Entier, 5 = Ligne (1 plan). Il n'y a pas de valeur « Sans ». | Aucune (explication) |
| Une largeur de cadre plus grande que le pas de la trame fait se chevaucher les cadres, sans message. | Faible |
| Sur une surface à double courbure, beaucoup de panneaux dépassent l'écart de planéité admis : 104 sur 127 au-delà de 5 mm, 41 mm au maximum sur la voile de 600 m². En mode « triangulés », ils sont bien coupés en triangles, et les écarts sont colorés (vert, jaune, rouge) sur le calque « Écart de planéité ». C'est la géométrie qui veut ça, pas un bug. | Information |
| En modification d'un mur existant, Échap pendant la pose laisse l'ancien mur supprimé. Ctrl+Z le rend. | Faible |
| Pose lente sur une grande voile : environ 1 minute pour 670 pièces sur Rhino 7. La progression et Échap atténuent le problème, sans l'accélérer. | Moyenne |

## (c) Ce que je n'ai PAS pu vérifier

- **Rien de ce qui a changé ce soir n'a été vu dans Rhino** (verrou occupé toute la soirée) : les onglets aux angles, la barre de progression, Échap, et les fenêtres reprises de dispositions et de garde-corps.
- **Le plan 4 × 3 m avec les réglages par défaut** n'a pas été posé à l'écran ce soir. Je m'attends à 3 travées de 1,33 m, 1 rang, 2 montants, 8 cadres de bord, 3 panneaux et aucune traverse. Le cas plan 12 × 6 m, vu plus tôt aujourd'hui (18 montants, 24 traverses, 7 panneaux, 1 porte, 8 fenêtres), était juste, mais c'était avant les onglets.
- **La fenêtre d'options n'a jamais été ouverte à l'écran par moi.** Je n'ai donc vérifié que dans le code les libellés, les unités, les réglages avancés repliés, l'aperçu et le menu « Choisir un bloc… ». Libellés en français, longueurs en unités du modèle, « Inverser » et « Permuter » repliés, réglages avancés des lois repliés.
- **Annulation (Ctrl+Z)** : non testée ce soir.
- Les captures de `avant-onglets/` montrent la voile détourée (triangulée, cintrée, épousée), le plan et l'analyse de planéité, toutes vues plus tôt dans Rhino 7. Elles datent d'avant les onglets.

## (d) Tests pour Hubert

1. **Plan 4 × 3 m par défaut.** Commande `_Plane`, vue Front, rectangle de 4 m × 3 m. Lancer Mur-rideau, cliquer la surface, puis OK sans rien changer. On doit voir 3 travées égales, 2 montants, un cadre tout autour et 3 vitrages. Zoomer sur un angle en vue ombrée : les deux cadres se rejoignent en onglet à 45°, sans encoche à l'extérieur ni recouvrement à l'intérieur.
2. **Pignon détouré.** Polyligne fermée (0,0) (8,0) (8,4) (4,6) (0,4) dans le plan Front, puis `_PlanarSrf`. Lancer Mur-rideau, onglet Éléments : choisir une porte et des fenêtres, puis OK. Au faîtage et aux deux angles d'égout, les cadres de bord sont coupés d'onglet. Les panneaux de bord suivent la pente. La porte est dans la travée du bas.
3. **Grande voile, progression et Échap.** Sur une surface gauche de plusieurs centaines de m², lancer Mur-rideau avec une trame de 1,5 × 3 m. Une barre de progression « Mur-rideau : pose (Échap pour arrêter) » s'affiche en bas. Appuyer sur Échap : la pose s'arrête, le message « pose arrêtée par Échap, rien n'a été posé » s'affiche, et il ne reste aucune pièce.
4. **Double courbure et planéité.** Sur la même voile, laisser « Plans, triangulés s'ils sont gauches ». Les panneaux gauches sont coupés en deux triangles, et le calque « Mur-rideau::Écart de planéité » colore chaque panneau du vert (plan) au rouge. La ligne de commande donne l'écart maximal et le nombre de panneaux au-delà de 5 mm.
5. **Annulation.** Après le test 1, faire Ctrl+Z une fois : tout le mur-rideau disparaît d'un coup (cadres, vitrages, groupe), et la surface d'origine reste.
6. **Choisir un bloc.** Dans la fenêtre, onglet Éléments, cliquer « Choisir un bloc… » pour les panneaux. Les composants proposés sont au premier niveau, celui en place est coché, et il n'y a pas d'entrée « Remplissage automatique » de macOS.
