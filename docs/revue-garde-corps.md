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

Mesures après correction, pour les 16 cas :
- aucune pièce en double, ni au raccord de deux tronçons, ni à l'angle ;
- aucun poteau à moins de 5 cm d'un autre ;
- rien sous le sol ;
- un poteau à chaque angle ;
- lisses et main courante d'un seul tenant sur toute la polyligne : une seule pièce par lisse, quel
  que soit le tracé.

## (b) Défauts trouvés et non corrigés

| Gravité | Défaut |
|---|---|
| Faible | **Type Fonte : petites bosses régulières le long du dessus de la main courante** (`fonte_L.png`, `fonte_droite.png`). Les boîtes mesurées ne dépassent pas : barreaux et main courante finissent tous à 1,00 m, et le barreau brut s'arrête à 0,88 m, juste sous la main courante. Ce n'est donc pas un barreau trop haut. L'origine est à chercher dans la « Lisse profilée 27 » ou dans l'ornement du poteau fer coulé. Je n'ai pas trouvé, et je n'ai rien changé. |
| Faible | **Panneaux sur une courbe libre.** Chaque panneau est plan, tendu entre deux poteaux, donc légèrement en retrait de la main courante, qui suit la courbe (`panneaux_libre.png`). Comportement attendu pour des panneaux plans. |
| Faible | **Pose lente du type Fonte sur une droite : 29 s.** Le temps passe dans la première exécution du poteau fer coulé (REVOLVE et CSG). Les poses suivantes réutilisent le bloc et prennent 1 à 3 s. |
| Faible (fenêtre) | **« Écart entre barreaux » affiché même quand il n'y a pas de barreau.** Le champ est alors sans effet. |

## (c) Ce que je n'ai pas pu vérifier

- **Ctrl+Z (annulation).**
  - Dans Rhino 9, une modification faite par un script lancé avec `_-RunPythonScript` n'est jamais
    annulable, même l'ajout d'un seul point : « Nothing to undo ». `doc.BeginUndoRecord` renvoie 0
    dans ce contexte.
  - Je n'ai donc pas pu tester l'annulation de la pose, du remplacement ou de la loi par ce chemin.
    Il faut la tester avec la commande Curiosity du plugin (test 4 ci-dessous).
  - Si Ctrl+Z n'annule rien non plus par la commande, il faudra lancer les scripts depuis le plugin
    avec un enregistrement d'annulation.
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
4. **Remplacement, loi et Ctrl+Z.**
   - Gestes :
     1. Créer un bloc quelconque (`_Block`).
     2. Sélectionner le garde-corps du test 3, lancer `Curiosity`, onglet Éléments, Barreaux >
        « Choisir un bloc… » > Bloc du modèle > ce bloc, puis OK.
     3. Rouvrir et, dans l'onglet Variation, choisir Barreaux, Rotation, Sinus, de 0 à 90, puis OK.
     4. Faire Ctrl+Z une fois, puis une deuxième fois.
   - À voir :
     - après l'étape 2, les barreaux remplacés par le bloc ;
     - après l'étape 3, les barreaux tournés en ondulant ;
     - au premier Ctrl+Z, la rotation disparaît et le bloc reste ;
     - au deuxième Ctrl+Z, les barreaux d'origine reviennent.
   - Ce test n'a pas pu être fait ce soir : voir (c).
5. **Garde-corps posé avant cette version.**
   - Gestes : sélectionner un garde-corps posé avant ce soir sur une courbe libre, `Curiosity`, OK
     sans rien changer.
   - À voir : il est reconstruit avec les poteaux répartis du test 1.
