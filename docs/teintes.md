# Couleurs, teintes libres et images

Tout réglage de couleur, de finition ou de tissu a la même commande, dans toutes les fenêtres d'options :

- une **pastille** de la couleur réelle à côté de chaque nom, dans la liste et sur le choix en cours ;
- **Teinte libre…** : teinte, saturation et luminosité par curseurs, ou code hexadécimal ; l'aperçu suit ;
- **Image…** : une image JPEG ou PNG du disque, avec la largeur réelle du motif en centimètres. Elle se répète à cette échelle sur l'objet et se voit en mode Rendu ; les autres modes montrent sa couleur moyenne.

Si le fichier d'une image a disparu, l'objet se pose quand même : il garde l'image déjà rangée dans le dessin, sinon la couleur moyenne, et un message donne le chemin manquant. L'image est copiée sur le poste et dans le fichier Rhino, qui peut donc être transmis.

## Ce qui n'a pas tout

| Réglage | Ce qu'il a | Pourquoi |
|---|---|---|
| Laines, bord et franges du tapis | pastille, teinte libre | le dessin du tapis est lui-même une image ; une image entière se pose par le modèle « Image » |
| Tissu du rideau (lin, voilage, velours…) | pastille | il décide de la façon dont l'étoffe tombe ; sa couleur est dans « Teinte », qui a tout |
| Ancienne fenêtre FRA-SUI, modulateurs, composition de panneaux | inchangés | outils qu'on ne développe plus, ou cachés |

La teinte d'un **voilage** ne change qu'avec une teinte libre ou une image : les couleurs de la liste n'y ont pas d'effet, comme avant, pour que les rideaux posés gardent leur aspect.

## Pour le code

| Module | Rôle |
|---|---|
| `rhino/gdl_teintes.py` | Codes, conversion en couleur d'objet, `marquer`. Python pur. |
| `rhino/gdl_teintes_fenetre.py` | `ChampTeinte`, la commande de la fenêtre. La seule. |
| `rhino/gdl_matieres.py` | `materiau`, `poser_images` : matériau et coordonnées d'image. |

Un réglage garde les codes de sa liste et en accepte deux de plus : `teinte:RRGGBB` et `image:RRGGBB|largeur en cm|rapport|chemin`. Un réglage `"color"` garde sa liste `[r, v, b]` et accepte une image.

**Ajouter un réglage de matière.**

1. `gdl_teintes.marquer(P(…), couleurs)`, où `couleurs` est la liste `[(code, libellé, rgb)]`, un dictionnaire ou une fonction. Un réglage `"color"` n'a rien à faire.
2. À la construction, passer par `gdl_teintes.rgb(code, genre)` ou `gdl_teintes.Table(couleurs, genre)`, jamais par un dictionnaire seul. `genre` donne métal et rugosité : `laque`, `etoffe`, `metal`, `bois`, `pierre`, `verre`, `email`…
3. Dans le mobilier, `e.mat("réglage", {code: rgb})` fait les deux.
4. Rien à faire pour l'image si l'objet passe par `gdl_maillage_leger.finir`. Un maillage qui a déjà ses coordonnées les garde ; les donner à l'échelle par `gdl_matieres.a_l_echelle`.

Les coordonnées d'image sont dans la pièce, pas dans le dessin : un bloc tourné ou en miroir ne les étire pas.

**Essai.** `python3 -B tools/test_teintes.py` ouvre chaque fenêtre, trouve les réglages de matière par leur nom et leurs choix, et échoue si l'un d'eux n'a ni pastille, ni teinte libre, ni image. Il pose ensuite chaque réglage avec une teinte et une image, avec le vrai RhinoCommon, et mesure l'étirement (2 min ; `--calcul` sans Rhino ; rend 2 sans Rhino 9). Une exemption s'écrit dans `EXEMPTS` ou `SANS_IMAGE`, avec sa raison.

`tools/hors_rhino/teintes.py … --releve` note couleur, matériau, coordonnées et nom de bloc de ce qui est posé : lancé sur deux versions du code, il dit si un objet existant a changé.
