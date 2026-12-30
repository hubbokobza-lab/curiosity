# Moulure : pinceau de motif le long d'une courbe

Module `rhino/gdl_moulure.py` (identifiant `MOULURE`), commande `CuriosityMoulure`, catégorie « Moulures et boiseries » du catalogue.
Corniche, plinthe et cimaise sont le même outil : on choisit une forme, on désigne
une courbe (ouverte ou fermée), on règle deux ou trois valeurs.

## État au 30/12/2026 (plugin 0.5.2)

- **Catalogue** : 14 entrées, les 12 formes prédéfinies, « Profil dessiné » et « Élément répété » ; la catégorie contient aussi « Boiseries », qui est l'outil mur-rideau. Les anciennes entrées « Corniche » n'y sont plus ; l'outil `corniche` reste disponible par script.
- **Fenêtre** : les formes se choisissent en images ; les réglages sans effet sur le motif choisi sont repliés ; pas de schéma coté (une échelle et des choix). L'onglet Modulation est retiré de l'interface.
- **Blocs du dessin** : une moulure faite d'un bloc (élément répété, motif d'angle, motif de bout) suit ce bloc. Après une modification du bloc, le bouton « Mettre à jour depuis le bloc » des options, la commande `CuriosityRegenerer` ou `curiosity.mettre_a_jour()` refont la moulure avec ses réglages (`rhino/gdl_bloc_source.py`, essai `tools/test_blocs_generateurs.py`).
- **Changer de type** : une moulure se change en une autre forme, ou en tout outil qui accepte la même courbe (`rhino/gdl_type.py`).
- **Maillage** : le maillage de rendu est en quadrilatères (`gdl_maillage_leger.finir`), essai `tools/test_quads.py`.
- **Courbe modifiée** : la moulure ne se refait pas seule et `modifier(objet)` sans réglage ne relit pas la courbe ; il faut la reposer. Le lien tenu par `rhino/gdl_lien.py` existe maintenant, mais seuls l'escalier et le garde-corps y sont branchés.
- Rien de ce qui précède n'a été vu dans Rhino, sauf le maillage en quadrilatères des volumes (Rhino 9, Mac). Les sections qui suivent datent du 09/12/2026.

## Ce que fait l'outil

- **Deux natures de motif courant** : un profil balayé en continu (reprend le
  balayage de `gdl_corniches.py`), ou un élément 3D répété le long de la courbe et
  déformé pour la suivre (équivalent de Flow, par `FlowSpaceMorph`, sans lancer la
  commande).
- **Trois sources** : 12 formes prédéfinies (6 corniches : doucine, quart-de-rond,
  gorge, à gradins, droite, haussmannienne ; 3 plinthes ; 3 cimaises), un profil
  dessiné (courbe fermée désignée, avec point d'accroche), un élément 3D désigné.
- **Angles et bouts** : motif d'angle facultatif, motif de début et de fin
  facultatif (blocs choisis dans la fenêtre). Sans motif d'angle, coupe d'onglet
  pour le profil ; l'élément répété s'arrête à l'angle et repart.
- **Élément répété** : pas (0 = longueur de l'élément) et ajustement — étirer pour
  tomber juste, espacer, couper le dernier.
- **Réglages visibles** : forme, échelle, pas, ajustement, motif d'angle, motif de
  bout. En avancé : retours d'onglet aux bouts, inverser le côté.

Appel par script : `gdl_moulure.moulure(trace, forme, echelle, pas, ajustement,
motif_angle, motif_bout, retours, inverser, profil_libre, element, doc, loi, ferme)`
rend un objet `Moulure` (`geometrie`, `pieces`, `solide`, `longueur`, `messages`).

## Vérifié dans Rhino 9, le 09/12/2026 (par script)

Script `tools/rhino_revue_moulure.py` (IronPython) et `_py3.py` (Python 3), à
x = −300 m, calque « revue moulure », nettoyé ensuite (146 objets avant et après).
**25 objets posés, 0 défaut dans les deux moteurs**, tous fermés et valides :

- les 12 formes sur une ligne brisée ouverte (onglet, retours) ;
- profil dessiné (droites et arc) : ligne brisée, rectangle fermé à l'échelle 0,5,
  cercle ;
- élément répété : droite de 2,05 m dans les trois ajustements, courbe libre,
  cercle, rectangle avec motif d'angle, ligne brisée sans motif d'angle ;
- profil balayé avec motif d'angle et motifs de bout ; côté inversé ;
- la fenêtre se construit et le sélecteur liste les formes (fenêtre d'alors, refaite depuis).

Captures : `travail/revue/pieds-corniches/moulure_profils_ipy.png` et
`moulure_elements_ipy.png` (et les mêmes en `_py3`).

## Non fait, non vérifié

- **Non essayé à la main** : la pose par la commande (désignation de la courbe, du
  profil dessiné et de son point d'accroche, de l'élément 3D), l'édition d'un objet
  posé, le choix des blocs d'angle et de bout dans la fenêtre. Seule la
  construction de la fenêtre a été vérifiée.
- **Rhino 7 non essayé** : le code est écrit pour IronPython 2.7 et passe dans
  l'IronPython de Rhino 9, pas plus.
- **Lien courbe-objet** : la moulure n'est pas branchée sur `rhino/gdl_lien.py`. L'objet garde
  l'identifiant de sa courbe en texte utilisateur (`Curiosity Courbe`), comme la corniche ; il ne
  se remet pas à jour seul quand la courbe change.
- **Élément répété sur un angle vif sans motif d'angle** : les deux travées
  s'arrêtent à l'angle, sans coupe d'onglet de l'élément (il reste un coin vide ou
  un recouvrement selon le côté).
- **Motifs d'angle** : posés droits, tournés selon la bissectrice ; pas de mise à
  l'échelle selon l'ouverture de l'angle.
- **Élément déformé** : chaque répétition est un Brep déformé (pas d'instance de
  bloc) dès que la travée est courbe ; lourd sur de longues courbes.

## Garde-corps et banquette (note du 09/12/2026)

Depuis, la banquette emploie ce pinceau pour ses blocs (`gdl_banquette._plan_bloc`), et le garde-corps suit sa courbe par son propre module (`gdl_garde_corps_courbe.py`).

Le pinceau peut les porter **en l'état, par appel direct**, pour ce qui est linéaire :
main courante, lisses, socle ou dossier continu (profil dessiné balayé) ; barreaux,
balustres ou potelets (élément répété au pas, ajustement « étirer » ou « espacer »,
poteau d'angle et de bout par les motifs). Deux limites, qui demanderaient un
changement ici et non chez eux :

- la courbe est lue **à plat** : un garde-corps rampant (qui suit une pente
  d'escalier) déformerait les barreaux au lieu de les garder d'aplomb ;
- **un seul motif par appel** : un garde-corps complet se fait en plusieurs appels
  (main courante, barreaux, lisse basse) sur la même courbe, à des hauteurs
  différentes — il n'y a pas encore de réglage de hauteur de pose, il faut déplacer
  le résultat ou la courbe.
