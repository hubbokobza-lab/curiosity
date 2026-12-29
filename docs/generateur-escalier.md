# Escalier

Trois façons de poser, une seule fenêtre de résultat :

- **en un point**, par sa forme (droit, avec palier, quart tournant, demi-tour) ;
- **sur une ligne de foulée** : une courbe ouverte, du bas vers le haut ;
- **dans une trémie** : un rectangle. Curiosity propose les types qui tiennent.

Sur une courbe ou dans un rectangle, l'escalier suit : modifier la courbe le régénère.

Code : `rhino/escalier_plan.py` (formes, règles), `rhino/escalier_tremie.py` (trémie), `rhino/escalier.py` (pose, géométrie). Les deux premiers se testent sans Rhino : `python3 -B tools/test_escalier.py`.

## Dans une trémie

Dessiner un rectangle horizontal, dans n'importe quelle orientation, puis choisir « Escalier, dans une trémie ». Donner la hauteur à franchir et l'usage. L'outil pose le type le plus simple qui tient ; l'onglet « Types possibles » donne les autres et, pour ceux qui ne tiennent pas, la règle en cause et la cage qu'il faudrait.

Dix types : droit ; quart tournant, demi-tour, deux quarts tournants avec paliers ; paliers d'angle autour d'un noyau ; quart tournant et demi-tour balancés (autour d'un fût ou d'un jour) ; hélicoïdal à noyau ou à jour.

Réglages de l'onglet « Trémie » : sens du tournant, départ à l'opposé, côté de la première volée, nombre de marches et passage (proposés tant qu'on ne les change pas), rectangle dessiné en bas ou au niveau du plancher d'arrivée.

**Cage minimale**, avec *p* le passage, du mur au noyau :

| Type | Cage |
|---|---|
| Tournant autour d'un noyau rond | carré de 2 × (rayon du noyau + *p*) |
| Demi-tour balancé | largeur 2 *p* + fût ; profondeur : longueur du fût + *p* |
| Droit | (nombre de hauteurs − 1) × giron, sur *p* |

La formule donne le départ ; le tracé est ensuite contrôlé en entier, et la cage agrandie de 2 cm en 2 cm s'il le faut (échappée, volée trop courte). Quand on peut échanger longueur contre largeur, la cage donnée est celle qui agrandit le moins la trémie dessinée. Si l'escalier tient dans une cage plus petite que la trémie, il est calé dans un coin et un conseil signale le vide à protéger.

## Ce qui est contrôlé, et d'où ça vient

Chaque programme suit sa colonne de la plaquette de la Fédération de l'industrie du béton (*Escalier en béton, savoir appliquer la réglementation*, février 2018), référence retenue par l'éditeur ; le texte officiel est cité quand il existe. Choisir un programme remet en accord les réglages qui ne le respectent pas : passage, hauteur de marche, giron, palier, nez.

« À revoir » : un texte ou une règle de l'art chiffrée n'est pas respecté. « Conseil » : un usage, qui n'empêche rien.

| Usage | Hauteur | Giron | Passage entre murs | Volée | Source |
|---|---|---|---|---|---|
| Habitation individuelle | 18 cm au plus | 24 cm au moins | 80 cm | 3 marches au moins | arrêté du 24/12/2015, art. 12 |
| Parties communes | 17 cm au plus | 28 cm au moins | 120 cm ; 110 cm autour d'un fût rond de 40 cm au plus | 3 marches au moins | arrêté du 24/12/2015, art. 6.1 |
| Parties communes existantes | 17 cm | 28 cm | 100 cm | 3 marches au moins | arrêté du 26/02/2007, **à confirmer** |
| ERP | 16 cm au plus | 28 cm au moins | 140 cm | 3 à 25 marches | arrêté du 20/04/2017, art. 7-1 ; CO 35, 55, 56 |
| Lieux de travail | 13 à 17 cm (conseil : 16 sans ascenseur) | 28 à 36 cm | 140 cm (deux unités de passage) ; le code en admet une, 90 cm, à petit effectif | 3 à 25 marches | code du travail, R. 4216-5 et R. 4216-12 ; chiffres : plaquette FIB |

- **Passage** : les arrêtés donnent 1,00 m ou 1,20 m *entre mains courantes*. On ajoute 10 cm par main courante. Autour d'un fût de 40 cm au plus, une seule est exigée.
- **Giron d'un tournant** : à 60 cm du jour ou du noyau en ERP et au travail (CO 56, R. 4216-12), avec **moins de 42 cm** au mur. En logement, à 35 à 50 cm du mur selon la largeur. Dans les parties communes, l'arrêté ne dit pas où mesurer : 50 cm du mur par défaut (circulaire du 30/11/2007, annexe 8, et plaquette FIB) ; 60 cm ou 50 cm du jour en réglage avancé. La cage type de la plaquette (2,80 × 2,80 m, noyau de 30 cm) sert d'essai.
- **2h + g entre 60 et 64 cm** : règle de l'art ; bloquante au travail, où le code renvoie aux règles de l'art ; conseil ailleurs.
- **Volée** : jamais moins de 3 marches de suite, y compris entre deux paliers. Un texte l'exige en ERP (CO 35) et au travail (R. 4216-12) ; ailleurs la plaquette admet 1 ou 2 marches, mais l'éditeur ne le veut pas : même règle partout. Sans règlement choisi, c'est un conseil, sauf en trémie où l'outil ne le propose pas. On compte les marches seulement ; ni le palier ni le plancher d'arrivée ne comptent.
- **Palier** : aussi large que l'escalier ; plus de 1 m entre deux volées de même sens (CO 55, R. 4216-12). Texte en ERP et au travail, conseil en habitation.
- **Échappée** : 2,00 m au moins, 2,20 m conseillés (plaquette FIB). Aucun texte trouvé ne la fixe pour un escalier. Contrôlée sous l'escalier lui-même, et sous le même escalier à l'étage du dessus en trémie. Pour les autres poses, le résultat donne la trémie à prévoir et le nombre de marches qui passent sous le plancher.
- **Nez** : débord de 1 cm au plus, sauf au travail ; au travail sans contremarche, les marches se recouvrent de 5 cm.
- **Collet** (largeur côté jour d'une marche balancée) : 10 cm conseillés, 6 cm au moins.

## Limites

- Quart tournant balancé posé en un point : trois marches rayonnent du même angle, donc jamais conforme en ERP ni au travail (42 cm au mur) ; le résultat le dit. Prendre un palier, ou la pose en trémie.
- Trémie rectangulaire seulement ; hélice ronde seulement ; noyau rond de 40 cm de diamètre au plus dans l'outil.
- Pas de palier au milieu d'une ligne de foulée : les tournants y sont balancés.
- Le plancher d'arrivée n'est pas dessiné ; il doit venir jusqu'à la dernière marche.
- Sous les marches tournantes, la paillasse est en gradins et non lissée.
- Dans l'angle de la cage, la règle des 42 cm est vérifiée sur l'arc ; la longueur de la marche contre le mur est signalée en conseil quand elle dépasse.
- Pas de calcul de structure ni de garde-corps (outil Garde-corps). Désenfumage, nombre d'issues et bandes d'éveil ne sont pas contrôlés.
- Le contrôle aide à dessiner ; il ne remplace pas la vérification du projet.

## Vérifié

Le 29/12/2026. Hors Rhino : règles à leurs limites, trémies au hasard avec mesures refaites à part, cages minimales. Rhino 9.2 sur Mac, par script (`tools/rhino_revue_tremie.py`) : six trémies, solides fermés, dans l'emprise ; le lien avec le rectangle et avec la ligne de foulée ; fenêtres construites et leurs champs changés par script. **Non essayé** : la fenêtre à la main, Rhino 7 et 8, Windows.
