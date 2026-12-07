# Générateur de banquette — branche `banquette`, 06/12/2026

Demande d'Hubert : « un générateur de banquette à partir d'une courbe déjà dessinée : la différence
avec l'outil garde-corps, c'est que les modulateurs doivent avoir un effet sur un objet linéaire, et
pas dans un objet répété. Il faut travailler plusieurs options pour les angles et début et fin ».

## Le principe

- **Entrée** : une courbe déjà tracée (droite, polyligne, arc, courbe libre, ouverte ou fermée). On la
  sélectionne, on lance Curiosity, on choisit « Banquettes > Banquette sur une courbe » et un modèle.
  La courbe est le **fond de la banquette, côté mur** ; l'assise est à gauche du sens de la courbe, une
  case « Assise de l'autre côté de la courbe » l'inverse.
- **Objet continu** : la banquette n'est pas une suite d'éléments. À chaque abscisse, le générateur
  calcule la section (socle, caisse, coussin d'assise, dossier, passepoils) puis relie les sections
  entre elles. Le résultat est une poignée de maillages fermés dans un seul bloc.
- **Modulateurs le long de la courbe** : les réglages de la section sont évalués à chaque abscisse t
  (0 au début, 1 à la fin). Six réglages sont modulables, chacun avec ses bornes :

  | Réglage | Minimum | Maximum | Pas |
  |---|---|---|---|
  | Hauteur du dossier | 0,55 m | 1,80 m | continu |
  | Profondeur d'assise | 0,30 m | 0,90 m | continu |
  | Épaisseur du dossier | 0,04 m | 0,40 m | continu |
  | Inclinaison du dossier | 0° | 25° | continu |
  | Rythme (largeur d'une cannelure, d'un losange ou d'un coussin) | 0,05 m | 1,50 m | continu |
  | Relief du motif | 0 | 0,08 m | continu |

  Aucun de ces réglages n'est discret : le pas est donc 0 (continu) partout, mais la table
  `banquette_plan.MODULABLES` porte une colonne « pas » qui est appliquée si on la remplit.
  L'utilisateur resserre les bornes d'un branchement dans l'onglet Modulation (Réglages avancés :
  Min., Max., Arrondi) ; les bornes ci-dessus sont le garde-fou du générateur, et une valeur ramenée
  dans les bornes est signalée dans le champ « Résultat ».
  Le rythme est intégré le long de la courbe : quand la largeur des cannelures est modulée, elles
  s'élargissent ou se resserrent en continu, et il y en a toujours un nombre entier par tronçon.
- **Un seul point de branchement** : `gdl_banquette.evaluateur(values)` rend la fonction
  « réglages de la section à l'abscisse t ». Aujourd'hui elle appelle `gdl_modulation.loi` (rôle
  `banquette`). `docs/modulation-interface.md` n'existait pas encore sur `origin/modulation` au moment
  d'écrire : quand il arrivera, c'est cette fonction, et elle seule, qu'il faudra rebrancher.

## Les modèles et leurs références

| Modèle | Référence | Ce qui en est repris |
|---|---|---|
| Brasserie capitonnée | banquettes en moleskine des brasseries parisiennes (type Le Grand Colbert, Bofinger) ; capitonnage Chesterfield | dossier haut (1,10 m) capitonné en losanges avec boutons, assise lisse, passepoil, joues en bois aux bouts |
| Art déco cannelée | dossiers cannelés du mobilier Art déco, repris par India Mahdavi à la Gallery du Sketch (Londres, 2014) et par David Collins Studio à Bob Bob Ricard (Londres, 2008) | cannelures verticales de 11 cm, velours, passepoil laiton, angles arrondis, retours arrondis aux bouts |
| Japandi sur socle bois | banquettes basses sur plateforme en chêne, esprit Karimoku Case Study (Norm Architects, Keiji Ashizawa) | assise basse (40 cm) et profonde, socle bois débordant, caisse en bois apparente, coussins de 75 cm séparés par des coutures |
| Fer à cheval années 70 | canapé DS-600 « Non Stop » de de Sede (1972), Camaleonda de Mario Bellini (1970), salons en fosse | bourrelets de 24 cm sur l'assise et le dossier, cuir cognac, assise basse et profonde, angles et bouts arrondis |
| Dossier haut de restaurant | box à haut dossier des diners américains et des brasseries | dossier de 1,40 m, coussins de 60 cm, module d'angle plein, joues |
| Vague (modulée) | variante pilotée par modulateurs | hauteur du dossier qui ondule (LFO, deux périodes), cannelures qui s'élargissent du début à la fin (rampe), sifflets aux bouts |

Les cotes sont des cotes d'usage (assise 38 à 46 cm, profondeur 47 à 62 cm), pas des relevés de ces
lieux ou de ces meubles : les références donnent l'allure, pas les dimensions exactes.

## Angles, débuts et fins

**Aux angles de la courbe** (un angle = un changement de direction de 10° ou plus) :

1. *Coupe d'onglet* : les deux côtés se rejoignent sur la bissectrice.
2. *Arrondi (rayon réglable)* : le rayon est celui de la ligne la plus serrée (nez d'assise pour un
   angle rentrant, fond pour un angle sortant). S'il ne tient pas entre deux angles, il est réduit, et
   s'il ne tient pas du tout, l'angle passe en coupe d'onglet ; c'est écrit dans « Résultat ».
3. *Module d'angle plein* : une pièce d'angle à part, sans motif, entre deux joints droits ; chaque
   tronçon droit porte un nombre entier de motifs. (Interprétation « module d'angle » des banquettes
   modulaires : à confirmer par Hubert, voir plus bas.)
4. *Assise continue, dossier interrompu* : l'assise tourne en onglet, le dossier s'arrête à une
   distance réglable de part et d'autre de l'angle.

**Au début et à la fin** (réglés séparément ; ignorés sur une courbe fermée) :

1. *Coupe droite*.
2. *Joue pleine* : panneau qui suit la silhouette de la banquette et la déborde de 2 cm.
3. *Accoudoir* : bloc garni, hauteur réglable au-dessus de l'assise.
4. *Retour arrondi* : le dossier tourne d'un quart de cercle et vient fermer le bout.
5. *Dossier qui descend en sifflet* : le dossier descend en biais jusqu'à l'assise, sur une longueur
   réglable.

## Refus expliqués

Le générateur refuse, en disant pourquoi et quoi faire : une courbe qui n'est pas plane, une courbe
plane mais en pente, une courbe de moins de 40 cm, une courbe qui se recoupe, un rayon de courbure
plus serré que la profondeur totale du côté de l'assise (avec l'abscisse et le rayon), un segment
trop court entre deux angles, un demi-tour sur un point, une courbe trop courte pour les bouts
choisis. Les refus qui dépendent des réglages (profondeur, côté) s'affichent dans le champ
« Résultat » de la fenêtre, et l'aperçu ne montre plus que la courbe en rouge.

## Régénération quand la courbe change

L'objet posé garde : l'identifiant de sa courbe (texte utilisateur `Curiosity Courbe`), ses réglages
et le tracé relevé (`GDL_PARAMS`), un résumé (`Banquette`). Il a sa propre définition de bloc.

- Curiosity lancé sur une banquette sélectionnée : la courbe est relue, la fenêtre s'ouvre, la
  géométrie est refaite **dans le même objet**.
- `rhino/banquette_maj.py` (par `_-RunPythonScript`) : refait toutes les banquettes dont la courbe a
  changé. `gdl_banquette.recalculer(doc, ids_de_courbes)` est l'entrée prévue pour le mécanisme
  commun étudié par la branche `escaliers` (Historique ou lien tenu par Curiosity).
- Le lien n'utilise pas la clé `Curiosity Ligne de foulée` des escaliers : `escalier.recalculer` ne
  vérifie pas le type de l'objet et aurait reconstruit une banquette en escalier.

## Pieds

Appui au sol : socle plein, socle en retrait (ou débordant), pieds. Les pieds sont pour l'instant un
fuseau à huit pans. `banquette_plan.plan` rend leurs emplacements (`pieds` : x, y, hauteur) et
`gdl_banquette._pieds` est le seul endroit à remplacer quand `docs/pieds-corniches-interface.md` sera
disponible (il ne l'était pas sur `origin/pieds-corniches` au moment d'écrire).

## Fichiers

| Fichier | Rôle |
|---|---|
| `rhino/banquette_plan.py` | calcul en Python pur : tracé, refus, section, balayage, angles, bouts |
| `rhino/gdl_banquette.py` | lecture de la courbe, fenêtre, modèles, maillages, pose, modification, régénération |
| `rhino/banquette_maj.py` | commande de régénération |
| `rhino/gdl.py` | entrée au sélecteur ; une courbe sélectionnée n'empêche plus d'ouvrir le sélecteur |
| `tools/test_banquette.py` | essai hors Rhino : 1 200 combinaisons, chaque pièce doit être un volume fermé |
| `tools/rhino_revue_banquette.py` | revue dans Rhino : pose, captures, refus, régénération, nettoyage |

Changement dans un fichier commun : `rhino/gdl.py`. Avant, lancer Curiosity avec une courbe
sélectionnée affichait « La sélection ne contient aucun objet de Curiosity » ; maintenant le
sélecteur s'ouvre et la courbe sert au générateur choisi (banquette, garde-corps, cuisine).
