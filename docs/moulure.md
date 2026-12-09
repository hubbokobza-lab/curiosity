# Moulure : pinceau de motif le long d'une courbe

Branche `pieds-corniches`, module `rhino/gdl_moulure.py` (identifiant `MOULURE`).
Corniche, plinthe et cimaise sont le même outil : on choisit une forme, on désigne
une courbe (ouverte ou fermée), on règle deux ou trois valeurs.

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

## Vérifié dans Rhino 9, le 09/12 (7 h 19 – 7 h 21, verrou tenu)

Script `tools/rhino_revue_moulure.py` (IronPython) et `_py3.py` (Python 3), à
x = −300 m, calque « revue moulure », nettoyé ensuite (146 objets avant et après).
**25 objets posés, 0 défaut dans les deux moteurs**, tous fermés et valides :

- les 12 formes sur une ligne brisée ouverte (onglet, retours) ;
- profil dessiné (droites et arc) : ligne brisée, rectangle fermé à l'échelle 0,5,
  cercle ;
- élément répété : droite de 2,05 m dans les trois ajustements, courbe libre,
  cercle, rectangle avec motif d'angle, ligne brisée sans motif d'angle ;
- profil balayé avec motif d'angle et motifs de bout ; côté inversé ;
- la fenêtre se construit (onglets Moulure et Modulation) et le sélecteur liste
  les formes.

Captures : `travail/revue/pieds-corniches/moulure_profils_ipy.png` et
`moulure_elements_ipy.png` (et les mêmes en `_py3`).

## Non fait, non vérifié

- **Non essayé à la main** : la pose par la commande (désignation de la courbe, du
  profil dessiné et de son point d'accroche, de l'élément 3D), l'édition d'un objet
  posé, le choix des blocs d'angle et de bout dans la fenêtre. Seule la
  construction de la fenêtre a été vérifiée.
- **Rhino 7 non essayé** : le code est écrit pour IronPython 2.7 et passe dans
  l'IronPython de Rhino 9, pas plus.
- **Lien courbe-objet** : `rhino/gdl_lien.py` n'existe ni sur cette branche ni dans
  `origin/recette` ; rien n'y est branché. L'objet garde l'identifiant de sa courbe
  en texte utilisateur (`Curiosity Courbe`), comme la corniche ; il ne se remet pas
  à jour seul quand la courbe change.
- **Élément répété sur un angle vif sans motif d'angle** : les deux travées
  s'arrêtent à l'angle, sans coupe d'onglet de l'élément (il reste un coin vide ou
  un recouvrement selon le côté).
- **Motifs d'angle** : posés droits, tournés selon la bissectrice ; pas de mise à
  l'échelle selon l'ouverture de l'angle.
- **Élément déformé** : chaque répétition est un Brep déformé (pas d'instance de
  bloc) dès que la travée est courbe ; lourd sur de longues courbes.
- Les anciennes entrées « Corniche » du sélecteur sont toujours là, à côté de
  « Moulure » ; à retirer quand Hubert aura validé.

## Garde-corps et banquette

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
