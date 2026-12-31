# Générateur de pieds et de corniches

Rapport du 06/12/2026, mis à jour le 30/12/2026 (plugin 0.5.2). Interface pour les autres outils :
[pieds-corniches-interface.md](pieds-corniches-interface.md).

## Plateau (depuis la 0.5.3)

Retour d'Hubert sur la 0.5.2 : l'outil ne dessinait pas le plateau.

- **Ce que c'est** : un maillage en quadrilatères, calculé en Python pur par `pieds_plan.plateau(contour, réglages, z, reunir)` et posé par `gdl_pieds.build` (`maillage_plateau`), pièce `"plateau"` de l'aperçu. Le chant est un profil (`profil_chant`) porté par des décalages du contour ; dessus et dessous sont en bandes de quadrilatères quand le contour est convexe, triangulés puis réunis par `gdl_quads.reunir_faces` sinon.
- **Réglages** (onglet « Plateau », préfixe `pied_`, longueurs en mètres par script) :

| Réglage | Défaut | Bornes |
|---|---|---|
| `plateau` | `plateau` pour un objet neuf | `plateau`, `aucun` |
| `plateau_epaisseur` | 0,030 | 0,006 à 0,150 ; limitée pour qu'il reste 3 cm de pied |
| `plateau_debord` | 0 (le plateau suit le contour) | 0 à 0,40 |
| `plateau_angles` (avancé) | 0 | 0 à 1 ; contour rectangulaire seulement, limité au demi petit côté |
| `plateau_chant` | `droit` | `droit`, `arrondi`, `quart`, `biseau`, `aminci` |
| `plateau_rayon` | 0,010 | limité à la demi-épaisseur (arrondi : demi-rond) ou à l'épaisseur (quart-de-rond) |
| `plateau_biseau_cote` | `dessus` | `dessus`, `dessous`, `deux` |
| `plateau_biseau` | 0,006 | hauteur du biseau sur le chant ; pour `aminci`, le chant qui reste visible |
| `plateau_biseau_angle` (avancé) | 45 | 10 à 80 degrés, mesuré depuis le dessus |
| `plateau_matiere` | `chene` | `chene`, `noyer`, `orme`, `laque_noire`, `laque_blanche`, `marbre`, `pierre`, `libre` |
| `plateau_teinte` | couleur du chêne | pour la matière `libre` |

- **Hauteurs** : la courbe désignée est le dessus du plateau ; « Hauteur totale » va du sol à ce dessus. Les pieds font la hauteur moins l'épaisseur (`hauteur_exacte`, passée à `pietement`, sans arrondi au pas). Sans plateau, rien ne change : la courbe est le dessus des pieds.
- **Objets déjà posés** : `pied_etat` vaut 4 pour un objet posé avec ces réglages. Un objet de la 0.5.2 (état 3) ou plus ancien est reconstruit sans plateau et rouvre sur « Aucun ». `pietement()` n'a pas changé : les autres générateurs n'ont pas de plateau.
- **Fenêtre** : schéma « Plateau » (coupe du bord : épaisseur F, débord H), plateau sur le schéma des pieds, profils de chant en images dessinées, réglages sans effet repliés, plateau en bleu quand on le règle.
- **Vérifié hors Rhino** : `tools/test_pieds.py` (5 contours × 7 chants × 2 débords : maillage fermé et orienté, volume, moins de 8 % de triangles ; limites des chants ; objets anciens), `test_fenetres`, `test_quads` (pieds : 0 triangle), `test_type`, `test_reglages`. Rendus de contrôle : `python3 -B tools/rendu_plateau.py` écrit `travail/revue/pieds-corniches/plateau_chants.svg`.
- **Non vu dans Rhino** : l'ombrage (arêtes vives séparées par `Mesh.Unweld` à 25 degrés), le plateau dans l'aperçu et dans le bloc posé, les vignettes de chant dans la fenêtre, Rhino 7. Les 14 vignettes du sélecteur montrent encore des pieds sans plateau.
- **Limites** : le contour reste une courbe fermée, plane et horizontale (pas de surface) ; une matière est une teinte, sans matériau de rendu ; un chant aminci ou biseauté dont le recul dépasse le rayon des angles en plan laisse quelques triangles à ces angles ; les hauteurs par défaut des pieds restent celles de meubles bas (9 à 40 cm).

## État au 30/12/2026 (plugin 0.5.2)

- **Catalogue** : les pieds ont leur catégorie, « Pieds de meuble » (14 modèles, une vignette chacun). Les corniches sont devenues l'outil Moulure, catégorie « Moulures et boiseries » ([moulure.md](moulure.md)) ; `gdl_corniches.py` lui sert de moteur de balayage et reste disponible par script (outil `corniche`). La catégorie « Pieds et corniches » n'existe plus.
- **Cadre sous le plateau** : « Cadre sous le plateau : aucun / ceinture », en tête des options. La ceinture relie les pieds en retrait du bord, coupée d'onglet aux angles ; elle s'arrête sur la face des pieds carrés et suit la courbe sous un plateau rond ou ovale. Hauteur, épaisseur et retrait sont en réglages avancés ; elle est de la matière du pied. Proposée d'office pour le fuseau, le compas, le sabre, le tourné, la gaine, le rond et le bloc ; pas pour l'épingle, les gradins et la boule.
- **Pieds intermédiaires** : automatiques (un pied de plus quand l'écart entre deux pieds dépasse la portée, 1,60 m avec une ceinture), aucun, ou un nombre imposé par grand côté. **Traverse centrale** entre les deux longs côtés d'une grande table : automatique, aucune ou toujours.
- Calcul dans `rhino/pieds_plan.py` (Python pur), essai `python3 -B tools/test_pieds.py` (positions, pieds intermédiaires, ceinture, traverse) ; revue à lancer dans Rhino : `tools/rhino_revue_pieds_cadre.py` (et `_py3.py`). Par script : `pied_cadre`, `pied_intermediaires`, `pied_nombre`, `pied_traverse` ([piloter-curiosity.md](piloter-curiosity.md)).
- **Fenêtre** : modèles en images, schéma coté (un pied de face, plan), ceinture et pied en bleu quand on les règle ; commande directe `CuriosityPieds`. L'onglet Modulation est retiré de l'interface : la section « Modulateurs » décrit un code toujours présent mais caché.
- Un jeu de pieds déjà posé garde son aspect ; rouvrir ses options permet d'y ajouter le cadre. Une courbe introuvable et une courbe ouverte donnent deux messages différents.
- Les nouveautés de la 0.5.2 sont vérifiées hors Rhino ; la revue du 07/12 ci-dessous porte sur les pieds et les corniches d'alors.

## Ce qui est livré

- `rhino/gdl_pieds.py` : 14 modèles de pieds, une fonction pour un pied (`pied`), une pour répartir
  sous un contour (`repartir`), une pour le piètement complet en instances de bloc (`pietement`).
- `rhino/gdl_corniches.py` : 12 profils de moulure, balayés le long d'une courbe ouverte ou fermée
  (`corniche`), onglets exacts aux angles, retours en bout, quatre emplois (corniche, couronnement,
  plinthe, cimaise).
- Sélecteur (au 06/12) : catégorie « Pieds et corniches », familles **Pieds** (14 variantes) et **Corniche**
  (12 variantes), fenêtre d'options commune avec aperçu et onglet Modulation. Voir l'état ci-dessus.
- `tools/rhino_revue_pieds_corniches.py` (et `_py3.py`) : la revue rejouable dans Rhino.

## Styles des modèles par défaut

Les modèles sont des archétypes, décrits par leur forme. Aucun ne reproduit une pièce, un modèle ni un fabricant précis.

### Pieds

| modèle | style | forme |
|---|---|---|
| Fuseau conique à sabot | années 50 | pied fuselé, écarté vers l'extérieur, sabot de laiton |
| Compas | années 50 | jambe en tôle d'acier pliée, large en haut, fine au sol |
| Sabre | années 30 | pied courbé vers l'extérieur, d'après le siège grec antique |
| Tourné à bagues | bohème | tournage en chapelet |
| Gaine à sabot | Art déco | pied carré effilé vers le bas, sabot de bronze |
| Gradins | Art déco | ressauts successifs |
| Épingle en fil d'acier | années 50 | fil d'acier plié en épingle |
| Rond droit | japandi | cylindre droit en bois |
| Boule | années 30, bohème | sphère |
| Bloc massif | années 70 | bloc de bois massif à fleur du contour |
| Tulipe (pied central) | années 50, 70 | fût central évasé sur un socle rond |
| Piètement en X | années 30, 70 | deux cadres de fers plats croisés |
| Patin (cadre en fer plat) | années 70 | cadre de fer plat posé au sol |
| Plinthe en retrait | Art déco, années 70 | socle plein en retrait du bord |

### Assises autour de la table (depuis la 0.5.3)

L'onglet « Assises » pose des sièges autour du plateau. Sans siège choisi (« Aucun », la valeur de départ), rien ne change : une table déjà posée se rouvre comme avant.

- **Siège** : les chaises, fauteuils, tabourets et bancs du mobilier (`gdl_pieds.sieges`), ou un bloc du dessin (`gdl:gen:<nom>`, `bloc:<nom>`). L'avant du siège est son côté -Y, comme dans les dispositions.
- **Calcul** : `rhino/assises_plan.py`, en Python pur. `places(contour, réglages, pieds)` rend la place de chaque siège. Un contour à angles (8 côtés au plus) est servi côté par côté ; sinon les sièges sont à intervalles égaux le long du bord. Un côté trop court pour les gardes d'angle (le bout d'une table étroite) reçoit un siège au milieu s'il ne touche aucun voisin.
- **Pose** : `gdl_dispositions._Pose`, le code des dispositions de mobilier. Le siège est mesuré sur sa géométrie, pas sur sa taille annoncée.
- **Pieds de la table** : un siège qui tomberait sur un pied glisse le long de son côté s'il en a la place, sinon il s'arrête devant le pied ; un message le dit.
- **Partage avec les dispositions** : `gdl_dispositions` garde pour l'instant son propre calcul (`_table_rect`, `_table_ronde`) ; il peut appeler `assises_plan.places`, qui ne dépend pas de l'outil pieds.

Essais : `tools/test_assises.py` (`--pose` : posé par le vrai RhinoCommon hors de Rhino ; `--rendus` : la planche `travail/revue/pieds-corniches/assises.svg`).

### Vu dans Rhino 9 le 30/12/2026 (plateau, ceinture, assises)

Par script, en IronPython et en Python 3, images regardées : `tools/rhino_revue_tables.py` et `tools/rhino_revue_pieds_cadre.py` (0 défaut). Les fenêtres d'options n'ont pas été manipulées à la main ; ni Rhino 7, ni Rhino 8, ni Windows.

Deux défauts trouvés à cette occasion et corrigés :

- six fauteuils de 70 cm se chevauchaient autour d'une table ronde de 1,20 m : le nombre tient maintenant compte de la place sous le plateau, où les sièges se rapprochent (cinq) ;
- pieds et plateau sortaient en blanc au rendu : ils ont une matière unie de leur couleur (`gdl_pieds.habiller`), sans veinage.

### Corniches et moulures

| profil | style | forme |
|---|---|---|
| Doucine | bohème | doucine des ordres classiques, staff du XIXe siècle |
| Talon | bohème | talon des ordres classiques, moulures de lambris |
| Quart-de-rond | années 50 | ove, chant arrondi |
| Cavet | années 30 | cavet, corniche creuse simplifiée |
| Gorge | années 30 | gorge de plafond à éclairage indirect |
| Gradins | Art déco | ressauts successifs |
| Paquebot | années 30 | bandeaux arrondis du style « paquebot » |
| Bandeau plat | japandi | bandeau de bois qui file autour de la pièce |
| Biseau | années 50, japandi | chant en sifflet |
| Tore | années 70 | tore, gros chant arrondi |
| Joncs | Art déco, années 70 | frise de joncs |
| Corniche composée | bohème | corniche de staff haussmannienne (bandeau, doucine, filet, cavet) |

Les cotes par défaut sont des proportions plausibles, pas des relevés.

## Modulateurs

Chaque réglage déclare un minimum, un maximum et un pas (`PI.REGLAGES`, `CO.REGLAGES`, tableau dans
l'interface). L'interface de la branche `modulation` (`docs/modulation-interface.md`)
est suivie : cibles déclarées par `M.cible` (bornes et pas) dans `PI.cibles()` et `CO.cibles()`.

- Pieds, rôle « pied », le long du contour : inclinaison, section en tête, section au sol, rotation.
  La hauteur n'est pas modulable pied par pied (le meuble doit rester d'aplomb).
- Corniche, rôle « corniche », le long de la courbe : hauteur et saillie du profil (sections tous les
  5 cm, surfaces lissées).

## (a) Ce qui marche — vu dans Rhino 9 le 07/12/2026, par script

Script `tools/rhino_revue_pieds_corniches.py`, lancé en IronPython (le moteur de Rhino 7)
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
  et ses réglages, mais rien ne le relance : le lien de `rhino/gdl_lien.py` ne sert qu'à l'escalier et au
  garde-corps.

## (c) Non vérifié

- **Rhino 7 lui-même** : l'essai IronPython tourne dans Rhino 9.
- **Les gestes à la main** : sélecteur, fenêtre d'options affichée, aperçu, onglet Modulation à la
  souris, Ctrl+Z. Les fenêtres ont été construites sans être montrées (pas de fenêtre modale en revue).
- Les captures sont des vues d'ensemble : pas de gros plan sur chaque onglet ni chaque retour.
- Un document en millimètres (l'essai était en centimètres).
- Les proportions (aucune cote relevée).

## (d) Essais à la main (écrits le 07/12 : les noms de catégories ont changé depuis)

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
