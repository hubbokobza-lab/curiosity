# Générateur de pieds et de corniches — rapport

Branche `pieds-corniches`, 06/12/2026. Interface pour les autres branches :
[pieds-corniches-interface.md](pieds-corniches-interface.md).

## Ce qui est livré

- `rhino/gdl_pieds.py` : 14 modèles de pieds, une fonction pour un pied (`pied`), une pour répartir
  sous un contour (`repartir`), une pour le piètement complet en instances de bloc (`pietement`).
- `rhino/gdl_corniches.py` : 12 profils de moulure, balayés le long d'une courbe ouverte ou fermée
  (`corniche`), onglets exacts aux angles, retours en bout, quatre emplois (corniche, couronnement,
  plinthe, cimaise).
- Sélecteur : catégorie « Pieds et corniches », familles **Pieds** (14 variantes) et **Corniche**
  (12 variantes), fenêtre d'options commune avec aperçu et onglet Modulation.
- `tools/rhino_revue_pieds_corniches.py` (et `_py3.py`) : la revue rejouable dans Rhino.

## Références des modèles par défaut

### Pieds

| modèle | style | référence |
|---|---|---|
| Fuseau conique à sabot | années 50 | pieds fuselés à sabot de laiton des meubles italiens des années 50 (Gio Ponti, Ico Parisi) |
| Compas | années 50 | table Compas de Jean Prouvé (1953), jambe en tôle d'acier pliée |
| Sabre | années 30 | pieds sabre d'André Arbus (années 30-40), d'après le klismos grec |
| Tourné à bagues | bohème | tournage en chapelet (« bobbin ») du mobilier anglais du XVIIe siècle |
| Gaine à sabot | Art déco | pieds en gaine à sabot de bronze de Jules Leleu et d'É.-J. Ruhlmann (années 20-30) |
| Gradins | Art déco | meubles « Skyscraper » de Paul T. Frankl (1926) |
| Épingle en fil d'acier | années 50 | pied épingle (« hairpin leg ») de Henry P. Glass, 1941 |
| Rond droit | japandi | buffets de Børge Mogensen (années 50) ; série Hiroshima de Naoto Fukasawa pour Maruni (2008) |
| Boule | années 30, bohème | pieds boule de Jean Royère (canapé Ours polaire, 1947) |
| Bloc massif | années 70 | piètements en orme massif de Pierre Chapo (années 60-70) |
| Tulipe (pied central) | années 50, 70 | piètement Pedestal d'Eero Saarinen pour Knoll (1957) |
| Piètement en X | années 30, 70 | tabouret Barcelona de Mies van der Rohe (1929) ; Maison Jansen (années 70) |
| Patin (cadre en fer plat) | années 70 | cadres de fer plat chromé de Milo Baughman pour Thayer Coggin |
| Plinthe en retrait | Art déco, années 70 | socles en retrait de Ruhlmann ; tables de Willy Rizzo (années 70) |

### Corniches et moulures

| profil | style | référence |
|---|---|---|
| Doucine | bohème | doucine (cyma recta) des ordres classiques d'après Vignole ; staff parisien du XIXe |
| Talon | bohème | talon (cyma reversa) des ordres classiques ; moulures de lambris |
| Quart-de-rond | années 50 | ove classique ; chants arrondis du mobilier de série des années 50 |
| Cavet | années 30 | cavet classique ; corniches creuses simplifiées des années 30 |
| Gorge | années 30 | gorges de plafond à éclairage indirect des intérieurs « paquebot » |
| Gradins | Art déco | Paul T. Frankl ; couronnement du Chrysler Building (William Van Alen, 1930) |
| Paquebot | années 30 | immeuble de Pierre Patout, boulevard Victor à Paris (1934) |
| Bandeau plat | japandi | nageshi, le bandeau de bois qui file autour de la pièce japonaise |
| Biseau | années 50, japandi | chants en sifflet des enfilades scandinaves ; corniches du mobilier Shaker |
| Tore | années 70 | tore des bases classiques ; gros chants arrondis de Pierre Paulin et Joe Colombo |
| Joncs | Art déco, années 70 | frises de joncs (« reeding ») Regency, reprises par l'Art déco |
| Corniche composée | bohème | corniches de staff haussmanniennes (bandeau, doucine, filet, cavet) |

Les cotes par défaut sont des proportions plausibles, pas des relevés : aucune cote n'a été prise sur
un original.

## Modulateurs

Chaque réglage déclare un minimum, un maximum et un pas (`PI.REGLAGES`, `CO.REGLAGES`, tableau dans
l'interface). L'interface de la branche `modulation` (`docs/modulation-interface.md`)
est suivie : cibles déclarées par `M.cible` (bornes et pas) dans `PI.cibles()` et `CO.cibles()`.

- Pieds, rôle « pied », le long du contour : inclinaison, section en tête, section au sol, rotation.
  La hauteur n'est pas modulable pied par pied (le meuble doit rester d'aplomb).
- Corniche, rôle « corniche », le long de la courbe : hauteur et saillie du profil (sections tous les
  5 cm, surfaces lissées).

## (a) Ce qui marche — vu dans Rhino 9 le 07/12 (6 h 02 – 6 h 05, verrou tenu)

Script `tools/rhino_revue_pieds_corniches.py`, lancé par Almond en IronPython (le moteur de Rhino 7)
puis en Python 3. Document vide, calque « revue pieds-corniches » vidé et retiré en partant, aucune
définition laissée. Rapports `travail/revue/pieds-corniches/rapport_ipy.txt` et `rapport_py3.txt`,
28 captures d'ensemble (`pieds_*`, `corniches_*`, `couronnements_*`).

- **54 objets posés dans chaque moteur : 0 volume ouvert, 0 invalide, 0 vide.**
- Les 14 pieds sous un contour de 0,90 × 0,45 m : posés au sol (z = 0), tête à la hauteur demandée.
- Variantes de pieds : cercle (4 pieds), tulipe, contour en L (6 pieds, angle rentrant compris),
  2,60 m (pieds intermédiaires), patin de 2,40 m (cadre intermédiaire), rectangle à coins arrondis,
  compas à 0,72 m, tourné modulé (section et inclinaison en rampe, entre bornes).
- Les 12 profils sur une ligne brisée ouverte (onglet rentrant, deux retours en bout) et en
  couronnement fermé (quatre onglets sortants) : un seul solide fermé à chaque fois.
- Variantes de corniche : plinthe autour d'un cercle, pièce à coins arrondis, courbe libre, arc non
  tangent entre deux droites, cadre sur un mur vertical, droite en pente, gorge modulée (saillie en sinus).
- Refus expliqués : courbe ouverte pour des pieds, droite verticale pour une corniche.
- Fenêtres d'options construites (onglets Pieds / Répartition / Modulation et Profil / Pose /
  Modulation) ; changement de modèle qui reprend les défauts.

Corrigé pendant la revue (a4c787a) : les pieds à section carrée (bloc, gaine, gradins) débordaient du
contour d'une demi-section ; leur retrait est maintenant compté jusqu'à la face du pied.

### Pièces et temps (Rhino 9, par objet posé)

| objet | pièces | faces | temps |
|---|---|---|---|
| 4 pieds fuseau, gaine, épingle, tourné (deux solides par pied) | 8 | 24 à 60 | 0,02 à 0,09 s |
| 4 pieds compas, sabre, rond, boule, bloc, gradins | 4 | 12 à 88 | 0,01 à 0,03 s |
| tulipe, plinthe | 1 | 5 à 6 | 0,01 s |
| X (2 cadres de 2 fers), patin (2 cadres) | 4, 2 | 24, 20 | 0,03 à 0,17 s |
| corniche ouverte en L, selon le profil | 1 | 12 à 36 | 0,02 à 0,04 s |
| couronnement fermé, selon le profil | 1 | 14 à 38 | 0,01 à 0,04 s |
| corniche composée, pièce à coins arrondis | 1 | 92 | 0,14 s |
| plinthe sous un cercle (contour échantillonné) | 1 | 130 | 0,11 s |

Le premier objet posé prend 4,5 s (chargement de la bibliothèque). Les pieds sont des instances de
bloc : une définition par modèle et jeu de réglages.

## (b) Ce qui reste

- Pied en X : pas d'entretoise entre les deux cadres.
- Plinthe sous une courbe : facettes (130 faces pour un cercle) au lieu d'une surface lisse.
- Tulipe posée par la commande : le socle garde le diamètre réglé (0,50 m) ; il ne se proportionne au
  plateau que par `PI.pietement` sans réglage `bas`.
- Pas de contrôle d'auto-intersection d'une corniche quand la saillie dépasse le rayon d'un creux.
- Régénération quand la courbe change : l'objet garde l'identifiant de sa courbe (`Curiosity Courbe`)
  et ses réglages, mais rien ne le relance encore (mécanisme commun attendu de `escaliers`).
- Vignettes du sélecteur : aucune pour ces deux familles.

## (c) Non vérifié

- **Rhino 7 lui-même** : l'essai IronPython tourne dans Rhino 9.
- **Les gestes à la main** : sélecteur, fenêtre d'options affichée, aperçu, onglet Modulation à la
  souris, Ctrl+Z. Les fenêtres ont été construites sans être montrées (pas de fenêtre modale en revue).
- Les captures sont des vues d'ensemble : pas de gros plan sur chaque onglet ni chaque retour.
- Un document en millimètres (l'essai était en centimètres).
- Les proportions face aux originaux (aucune cote relevée).

## (d) Tests pour Hubert

1. **Pieds par défaut.** Tracer un rectangle de 90 × 45 cm à 18 cm du sol, le sélectionner, lancer
   `Curiosity` › Pieds et corniches › Pieds › « Fuseau conique à sabot », OK. On doit voir quatre pieds
   fuselés à sabot de laiton, écartés vers l'extérieur, du sol jusqu'au rectangle.
2. **Changer de modèle.** Sélectionner les pieds, `Curiosity`, Modèle : « Bloc massif ». La hauteur
   passe à 30 cm (défaut du modèle) : quatre blocs à fleur du contour, descendus sous la courbe.
3. **Grande portée.** Rectangle de 260 × 50 cm, modèle « Rond droit » : huit pieds (deux
   intermédiaires par grand côté). Monter « Portée maximale » à 3 m (réglages avancés) : il en reste quatre.
4. **Corniche d'une pièce.** Tracer une polyligne ouverte en L de 3 m + 2 m à 2,50 m de haut,
   `Curiosity` › Corniche › « Corniche composée ». Onglet propre dans l'angle, retour à chaque bout ; si
   le profil est du mauvais côté, Pose › Côté : « À droite de la courbe ».
5. **Couronnement de meuble.** Rectangle fermé de 80 × 40 cm, Corniche › « Gradins », Pose › Emploi :
   « Couronnement de meuble ». Trois gradins qui débordent vers l'extérieur, au-dessus du rectangle.
6. **Modulation.** Sur la corniche du test 4, onglet Modulation : un LFO branché sur « Saillie du
   profil » entre 3 et 12 cm. La saillie ondule le long du mur, l'objet reste un solide.
