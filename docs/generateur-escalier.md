# Escalier

Trois façons de poser, une seule fenêtre de résultat :

- **en un point**, par sa forme (droit, avec palier, quart tournant, demi-tour) ;
- **sur une ligne de foulée** : une courbe ouverte, du bas vers le haut ;
- **dans une trémie** : un rectangle. Curiosity propose les types qui tiennent.

Sur une courbe ou dans un rectangle, l'escalier suit : modifier la courbe le régénère.

Code : `rhino/escalier_plan.py` (formes, règles), `rhino/escalier_tremie.py` (trémie), `rhino/escalier_construction.py` (ce qui porte les marches), `rhino/escalier_mains.py` (mains courantes et garde-corps), `rhino/escalier_fiche.py` (le règlement point par point), `rhino/escalier_habillage.py` (onglets, schémas cotés, contrôle), `rhino/escalier.py` (pose, géométrie). Tout sauf le dernier se teste sans Rhino : `python3 -B tools/test_escalier.py`, `tools/test_escalier_construction.py`, `tools/test_escalier_mains.py` et `tools/test_escalier_regles.py` (la vraie fenêtre, avec des doublures de Rhino).

Commandes : `Curiosity` (catégorie « Escaliers », sept entrées), `CuriosityEscalier` (ligne de foulée) et `CuriosityPoserEscalier` (bouton de la palette : la sélection décide entre trémie, ligne de foulée et point).

## La fenêtre (0.5.2)

Huit onglets : Marches, Trémie, Tournant, Construction, Rampe, Mains courantes, Règlement, Aspect. L'aperçu en volume reste à gauche, avec le règlement choisi et le contrôle dessous. Chaque onglet de cotes a son schéma, où la cote porte la lettre de son champ ; une faute s'écrit sous le champ qui la cause, avec sa source. Les réglages sans effet sur la forme ou la construction choisie ne sont pas montrés. La pièce qu'on règle (marches, limons, main courante…) passe en bleu dans l'aperçu, sauf quand tout l'objet est concerné. Détail : [fenetre-options.md](fenetre-options.md). Pas encore vue dans Rhino.

## Construction

Réglage « Construction », dans l'onglet du même nom, pour toutes les formes. Source de méthode : Compagnons du Devoir, *La maçonnerie et la taille de pierre*, tome 8 ; principes et proportions seulement, dits ici avec nos mots.

| Construction | Ce qui est dessiné | Réglages propres |
|---|---|---|
| Paillasse béton | dalle pliée, sous-face lissée sous les marches tournantes ; la sous-face d'une volée file jusqu'à celle du palier | épaisseur, d'équerre à la pente (10 cm au moins) |
| Béton sur crémaillères | une ou deux nervures découpées au profil des marches | nombre, largeur |
| Limons droits | deux limons minces, marches et contremarches | hauteur, épaisseur |
| Marches massives en pierre | un bloc par marche, qui recouvre le précédent ; dessous délardé, à ressauts, ou dalles en porte-à-faux | recouvrement, épaisseur, prise dans le mur |
| Massif | marches en pierre sur une maçonnerie pleine jusqu'au sol | recouvrement |
| Voûte sarrasine | voûte mince continue qui tourne avec l'escalier, droite en travers | épaisseur, débord côté jour |
| Voûte algérienne | la même, haute côté jour, retombant vers le mur et plus encore dans les angles | retombées |
| Voûte catalane | un demi-berceau par volée, le palier pris dans la voûte | épaisseur |
| Vis sur voûte rampante | berceau rampant entre le noyau et le mur | cintre |

Les marches des voûtes et des crémaillères sont rapportées (marche, contremarche, nez) ; le vide entre elles et la voûte est rempli marche par marche. En bas, un socle plein descend au sol jusqu'à la naissance de la voûte.

**Voûtes en brique : sous-face enduite au plâtre** (sarrasine, algérienne, catalane, vis sur voûte rampante). Réglage « Sous-face des voûtes en brique », onglet « Construction » : « Enduite au plâtre » par défaut, ou « Brique apparente ». L'enduit (1,5 cm, réglable) est une seule couche lisse du départ à l'arrivée, paliers et ressauts entre volées compris ; il couvre aussi le bout du socle, celui de l'arrivée, les deux rives sous les marches (on ne sait pas s'il y a un mur : contre un mur, il ne se voit pas) et, sans contremarches, la face des marches. L'essai `couvertes()` vérifie qu'on ne voit la brique de nulle part. L'aperçu de la fenêtre montre alors l'escalier en facettes, sans calculer la brique cachée ; la pose la calcule. L'épaisseur de la voûte est celle de la brique seule ; l'enduit s'ajoute dessous et compte dans l'échappée. Le débord des marches côté jour se mesure à la face finie. Le massif est en moellons, sans sous-face : il n'est pas concerné.

**Limon et rampe** (onglet « Rampe »). Limon en pierre ou en béton, côté jour ou des deux côtés, avec retombée facultative. Rampe d'appui maçonnée de 90 cm au-dessus des nez et 1 m sur palier, chaperon rampant, arrondi ou à redans, pilier de départ, mur d'échiffre jusqu'au sol en option. Les deux se prennent **sur** l'emmarchement : le passage contrôlé est réduit d'autant.

**Dessous de la rampe et du limon.** Une seule sous-face est calculée (`escalier_construction.SousFace`) et lue par l'escalier, l'enduit, la rampe et le limon : la rampe descend jusqu'à elle et la prolonge, sur la volée, le palier, le tournant et les raccords arrondis. Le limon fait de même, plus bas de sa retombée. Deux réglages pour la rampe :

- « Débord sous l'escalier » : 0 par défaut, jusqu'à 60 cm ; il compte dans l'échappée ;
- « Forme du dessous » : « En prolongement » (parallèle à la sous-face, plus bas du débord) ou « Droit » (une seule ligne par côté, mesurée le long de la rampe, qui passe sous la sous-face d'au moins le débord, sans suivre arrondis ni cassures).

Cas particuliers : marches en pierre à ressauts et dalles n'ont pas de sous-face lisse, la rampe passe au ras de leurs arêtes les plus basses ; un mur d'échiffre et un massif vont au sol, sans débord ; sous une crémaillère, la nervure est au milieu et ne touche pas la rampe. Un escalier en béton à palier qui porte une rampe ou un limon a une sous-face arrondie au raccord, comme le tournant ; sans eux, il garde sa dalle à arêtes vives. Essai : `tools/test_escalier_rampe.py`.

**Paliers.** Un palier a la largeur de l'escalier dans les deux sens, mesurée comme elle de bord à bord, rampes et limons compris : carré dans un quart tournant, aussi profond qu'une volée dans un demi-tour (il couvre les deux volées et le jour), aussi long que large entre deux volées droites, sur un perron et quand il est proposé au-delà de 25 marches. Il suit quand la largeur change : c'est le réglage « Palier : comme la largeur de l'escalier », coché par défaut. Saisir une longueur le décoche.

- **Dans une trémie**, les paliers sont carrés aussi. L'outil allonge d'abord les girons, puis le passage (15 cm au plus), pour aller jusqu'aux bords ; s'il reste plus de 2 cm de vide, l'escalier est dessiné compact et la fenêtre donne la largeur du vide à fermer. Avant, le dernier palier prenait tout le reste.
- **Escalier déjà posé** : inchangé tant qu'on ne le rouvre pas. À la réouverture, un palier de 1,20 m (l'ancienne valeur par défaut) ou égal à la largeur suit la largeur ; toute autre longueur est gardée.
- Essai : `tools/test_escalier_palier.py`.

**Perron** (une forme) : une montée, deux opposées, retour d'équerre, trois côtés, demi-hexagone, demi-cercle ; blocs qui se recouvrent sur un massif, le palier est la dernière marche.

**Quand ce n'est pas possible**, la fenêtre dit pourquoi et dessine la construction la plus proche : la catalane demande des volées droites et des paliers (sinon sarrasine) ; le massif ne peut pas passer au-dessus de lui-même (sinon marches en pierre). Les réglages sans effet ne sont pas montrés.

**Tracé.** Le quart tournant balancé posé en un point est maintenant balancé (collets d'au moins 10 cm si la place le permet, girons égaux sur la foulée) au lieu de faire rayonner trois marches d'un même angle ; « Rayonnant » redonne l'ancien tracé. Les objets déjà posés ne changent pas.

## Mains courantes et garde-corps

Onglet « Mains courantes », un réglage par côté : **sur garde-corps à barreaux**, **fixée au mur**, ou **aucune**. Un usage qui en demande deux propose le garde-corps côté jour et la main courante au mur de l'autre côté ; en logement, seulement le côté jour. Un escalier déjà posé reste sans main courante tant qu'on n'en choisit pas. Calcul : `rhino/escalier_mains.py` ; essai : `tools/test_escalier_mains.py`.

- **Hauteur** : 90 cm à l'aplomb des nez, réglable. Les arrêtés veulent 80 cm à 1 m ; la NF P01-012 (5.2) veut 90 cm au moins quand elle couronne un garde-corps. Sur palier, le garde-corps monte à 1 m (5.1.4) quand le palier est assez long.
- **Continuité** : une seule ligne, de niveau sur les paliers, coudée dans les tournants.
- **Prolongement** : un giron à l'horizontale en bas et en haut, selon le règlement, toujours ou jamais. Les bouts d'une main courante murale reviennent au mur : c'est un usage, aucun des textes lus ne le demande. Dans une cage fermée, un prolongement qui sort par le mur est signalé.
- **Prise en main** : 4 cm de diamètre, 5 cm derrière. Les textes disent « préhensible » sans donner de chiffre. Le dégagement vient du NF DTU 36.3 P3 (6.9), écrit pour les escaliers en bois : 3 cm en maison, 5 cm ailleurs. Il ne sort qu'en conseil.
- **Vides** : barreaux verticaux, 10 cm au plus entre eux, posés sur les marches ou dans le limon. Il n'y a donc de vide ni en pied, ni entre la rive des marches et le garde-corps. Pas de lisse basse : posée sur les nez, elle laisserait passer 12 cm dans l'angle d'une marche ordinaire, contre 11 cm admis. En trémie, un jeu de plus de 5 cm avec le mur est signalé.
- **Rampe maçonnée** : la main courante s'y fixe, par-dessus le débord du chaperon. **Noyau** : aucune main courante de ce côté.
- **Limite** : côté jour, au tournant d'un palier, elle passe d'une volée à l'autre sans prolongement d'un giron. Décaler la seconde volée d'une marche (« Décalage de la seconde volée ») le permet ; la fiche le rappelle.

## Ligne du garde-corps

Réglage « Ligne du garde-corps », en tête de l'onglet « Mains courantes » ; il vaut pour le dessus d'une rampe maçonnée, pour le garde-corps à barreaux et pour la main courante. Calcul : `rhino/escalier_ligne.py`, sans Rhino.

- **Tendue** (d'office pour un nouvel escalier) : les nez de marche ne donnent plus la hauteur, seulement un couloir. On y cherche la ligne qui change le moins souvent de pente, puis on arrondit les angles autant que le couloir le permet. Une seule pente quand elle tient.
- **Suit chaque marche** : l'ancien tracé, à hauteur constante au-dessus de chaque nez. Un escalier déjà posé le garde tant qu'on n'y touche pas.

Le couloir, au-dessus des nez :

| | Au moins | Au plus |
|---|---|---|
| Main courante au mur | 80 cm | 1 m (arrêtés du 24 décembre 2015, art. 6.1, et du 20 avril 2017, art. 7-1) |
| Garde-corps à barreaux | la hauteur demandée (90 cm : NF P01-012, 5.2) ; 1 m sur un palier (5.1.4) | 1 m, parce que sa lisse sert de main courante |
| Rampe maçonnée | la hauteur demandée, mêmes minimums | **aucun texte lu ne donne de maximum pour un mur plein** : 20 cm de plus que le minimum, soit la largeur du couloir de la main courante |

Le minimum tient en tout point, entre les nez aussi. Avec un palier, le minimum de 1 m règle aussi les volées : le garde-corps ne fait plus de ressaut à l'entrée du palier. Le long d'une rampe maçonnée, la main courante la suit au plus près de la parallèle et reste au moins 5 cm sous son dessus.

Le dépassement : quand les marches sont trop serrées au pivot, aucune ligne calme ne tient dans le couloir. La ligne monte alors plus haut, jamais plus bas, et la fenêtre dit de combien et à quelle marche. La pente y est limitée à 1,7 (choix de dessin, pas une règle). La fenêtre affiche la fourchette réelle, « 0,92 à 0,98 m », de chaque côté.

Non concernés : le chaperon à redans, qui suit les marches par définition, le dessus des limons, et le dessous de la rampe, réglé par « Forme du dessous ». Limite : un garde-corps à barreaux avec palier n'a aucun jeu (1 m au moins, 1 m au plus) ; l'angle y reste vif au bord du palier.

### Retournement côté jour

Au demi-tour, le côté jour n'a presque pas de longueur, et la rampe doit pourtant passer de la hauteur d'une volée à celle de l'autre : elle se tordait en éventail. Il faut choisir une forme. Réglage « Retournement côté jour », en images, sous la ligne du garde-corps. Calcul : `rhino/escalier_retour.py`, sans Rhino.

- **À plat** : la rampe tourne de niveau. La seconde volée part un peu plus loin que la première (« Décalage de la seconde volée », 0 = au plus juste), pour que les deux lignes arrivent à la même hauteur dans la fourchette.
- **En hélice** : la rampe monte régulièrement dans le tournant. Au demi-tour, il faut 20 cm de jour (choix de dessin) ; en dessous, elle se vrillerait et l'outil met un noyau.
- **Noyau** : un pilier au retournement, du sol à la rampe haute. Chaque rampe y arrive à sa hauteur, la différence de niveau se voit.
- **Automatique** (d'office pour un nouvel escalier) : à plat quand un petit décalage suffit, soit jusqu'à 21 cm de jour environ avec les réglages courants ; en hélice au-delà et dans les quarts tournants ; un noyau si rien d'autre ne tient.

En plan, la rampe, le chaperon et la main courante sont parallèles à un même contour de droites et d'arcs : demi-cercle jusqu'à 40 cm de jour, deux quarts de cercle de 15 cm de rayon au-delà. Le dessus est horizontal en travers. Sous 10 cm de jour, les deux volées partagent un seul mur, à nez rond. Avec un garde-corps à barreaux, un noyau n'a pas de sens : la lisse monte en hélice.

La fenêtre dit la forme retenue, le décalage appliqué et, quand la forme demandée est impossible, pourquoi. Un escalier déjà posé garde son ancien tournant (« Comme avant la 0.5.3 »). Limites : le décalage ne joue pas dans une trémie, dont les marches occupent toute la place ; le côté mur n'est pas concerné ; une hélice avec marches balancées reste pentue au pivot.

## Dans une trémie

Dessiner un rectangle horizontal, dans n'importe quelle orientation, puis choisir « Escalier, dans une trémie ». Donner la hauteur à franchir et l'usage. L'outil pose le type le plus simple qui tient ; l'onglet « Trémie » donne les autres et, pour ceux qui ne tiennent pas, la règle en cause et la cage qu'il faudrait.

Dix types : droit ; quart tournant, demi-tour, deux quarts tournants avec paliers ; paliers d'angle autour d'un jour ; quart tournant et demi-tour balancés (autour d'un jour, ou d'un mur d'échiffre) ; hélicoïdal à noyau ou à jour.

Réglages de l'onglet « Trémie » : sens du tournant, départ à l'opposé, côté de la première volée, nombre de marches et passage (proposés tant qu'on ne les change pas), rectangle dessiné en bas ou au niveau du plancher d'arrivée.

**Le jour est vide.** Un mur d'échiffre (15 cm d'épaisseur, réglable) se demande : case « Mur d'échiffre autour du jour », ou type « Demi-tour balancé autour d'un mur d'échiffre », jamais proposé d'office. Quand le jour est trop étroit pour deux murs, il n'y en a qu'un. L'hélice « à noyau » garde son fût rond de 40 cm au plus ; l'hélice « à jour » est vide.

## Sur une ligne de foulée

Aux angles vifs, l'escalier est balancé en continu : la foulée s'arrondit autour du jour, ses girons sont égaux, les collets se resserrent peu à peu (10 cm si possible). La foulée réelle est donc plus courte que la ligne dessinée, et le nombre de marches en tient compte. Vaut pour un L, un U, un Z et des angles autres que droits. Si un tournant n'a pas la place, ou si la ligne est une courbe lisse, l'ancien tracé (report sur les marches voisines) est repris. Quand l'escalier n'est pas conforme, le résultat dit quoi changer : la largeur à prendre, la longueur à ajouter à la ligne.

### Longueur : l'escalier s'arrête quand il est arrivé

Une courbe dessinée a rarement la longueur qu'il faut. Le réglage « Longueur de l'escalier » a deux valeurs :

- **S'arrête quand il est arrivé** (nouvel escalier) : marches de 16,5 cm environ, giron déduit du pas visé (63 cm), le tout dans les bornes de l'usage choisi (`escalier_plan.REGLES`) ; le reste de la courbe est laissé libre, en pointillé dans l'aperçu avec sa longueur. Quand la courbe entière reste dans Blondel avec ce nombre de marches, elle est occupée entière.
- **Occupe toute la courbe** : le nombre de marches et le giron s'adaptent à la courbe. Un escalier déjà posé garde ce comportement.

On garde le départ, l'arrivée, ou on centre. Le reste peut aussi devenir un palier : palier d'arrivée au niveau de l'étage, ou palier de départ, une marche plus haut que le sol (cette marche isolée est signalée en conseil). Il lui faut au moins la largeur de l'escalier. Le pas visé et le giron visé se règlent ; un nombre de marches saisi est gardé.

La contremarche du bout est perpendiculaire à la courbe, même arrêtée en plein tournant. Quand la coupe tombe dans un angle vif, ou trop près pour y balancer les marches, les angles du tracé s'arrondissent, avec un rayon de 15 cm côté jour. Marches, limons, rampe, main courante, garde-corps, échappée et règlement partent tous de la courbe coupée (`escalier_arret.py`) ; seuls les prolongements de main courante dépassent.

Courbe trop courte : l'escalier ne la dépasse pas. La fenêtre dit combien il manque, puis si des marches plus hautes y tiennent, ou la longueur la plus courte admise par l'usage.

**Cage minimale**, avec *p* le passage, du mur au noyau :

| Type | Cage |
|---|---|
| Tournant autour d'un noyau rond | carré de 2 × (rayon du noyau + *p*) |
| Demi-tour balancé | largeur 2 *p* + jour ; profondeur : longueur du jour + *p* |
| Droit | (nombre de hauteurs − 1) × giron, sur *p* |

La formule donne le départ ; le tracé est ensuite contrôlé en entier, et la cage agrandie de 2 cm en 2 cm s'il le faut (échappée, volée trop courte). Quand on peut échanger longueur contre largeur, la cage donnée est celle qui agrandit le moins la trémie dessinée. Si l'escalier tient dans une cage plus petite que la trémie, il est calé dans un coin et un conseil signale le vide à protéger.

## Ce qui est contrôlé, et d'où ça vient

Chaque programme suit sa colonne de la plaquette de la Fédération de l'industrie du béton (*Escalier en béton, savoir appliquer la réglementation*, février 2018), référence retenue par l'éditeur ; le texte officiel est cité quand il existe. Choisir un programme remet en accord les réglages qui ne le respectent pas : passage, hauteur de marche, giron, palier, nez.

« À revoir » : un texte ou une règle de l'art chiffrée n'est pas respecté. « Conseil » : un usage, qui n'empêche rien.

| Usage | Hauteur | Giron | Passage entre murs | Volée | Source |
|---|---|---|---|---|---|
| Habitation individuelle | 18 cm au plus | 24 cm au moins | 80 cm | 3 marches au moins | arrêté du 24/12/2015, art. 12 |
| Parties communes | 17 cm au plus | 28 cm au moins | 120 cm ; 110 cm autour d'un fût rond de 40 cm au plus | 3 marches au moins | arrêté du 24/12/2015, art. 6.1 |
| Parties communes existantes (ce qu'on modifie) | 17 cm au plus | 28 cm au moins | 120 cm ; 100 cm si un élément porteur l'impose | 3 marches au moins | arrêté du 26/02/2007, art. 4, qui renvoie à celui du 24/12/2015 |
| ERP | 16 cm au plus | 28 cm au moins | 140 cm | 3 à 25 marches | arrêté du 20/04/2017, art. 7-1 ; CO 35, 55, 56 |
| ERP existant (travaux) | 17 cm au plus | 28 cm au moins | 120 cm ; 110 cm avec une seule main courante | 3 à 25 marches | arrêté du 08/12/2014, art. 7 ; CO 35, 55, 56 |
| Lieux de travail | 13 à 17 cm (conseil : 16 sans ascenseur) | 28 à 36 cm | 140 cm (deux unités de passage) ; le code en admet une, 90 cm, à petit effectif | 3 à 25 marches | code du travail, R. 4216-5 et R. 4216-12 ; chiffres : plaquette FIB |

- **Passage** : les arrêtés le donnent *entre mains courantes* (1,20 m, 1,00 m, ou 0,80 m admis dans les parties communes existantes). Il est mesuré ainsi : largeur moins ce que prennent le garde-corps et la main courante dessinés, ou 10 cm pour une main courante exigée mais retirée. En logement, il se compte entre murs, sauf main courante de plus de 10 cm (art. 12). La largeur proposée garde 10 cm par main courante.
- **Mains courantes dans les lieux de travail** : l'outil en demande une de chaque côté dès 1,40 m de passage (deux unités de passage). C'est un choix de l'éditeur, plus sévère que la plaquette FIB, qui ne les demande des deux côtés qu'à partir de 1,50 m de large ou en l'absence d'ascenseur. La présence d'un ascenseur n'est pas prise en compte.
- **Giron d'un tournant** : à 60 cm du jour ou du noyau en ERP et au travail (CO 56, R. 4216-12), avec **moins de 42 cm** au mur. En logement, à 35 à 50 cm du mur selon la largeur. Dans les parties communes, l'arrêté ne dit pas où mesurer : 50 cm du mur par défaut (circulaire du 30/11/2007, annexe 8, et plaquette FIB) ; 60 cm ou 50 cm du jour en réglage avancé. La cage type de la plaquette (2,80 × 2,80 m, noyau de 30 cm) sert d'essai.
- **2h + g entre 60 et 64 cm** : règle de l'art ; bloquante au travail, où le code renvoie aux règles de l'art ; conseil ailleurs.
- **Volée** : jamais moins de 3 marches de suite, y compris entre deux paliers. Un texte l'exige en ERP (CO 35) et au travail (R. 4216-12) ; ailleurs la plaquette admet 1 ou 2 marches, mais l'éditeur ne le veut pas : même règle partout. Sans règlement choisi, c'est un conseil, sauf en trémie où l'outil ne le propose pas. On compte les marches seulement ; ni le palier ni le plancher d'arrivée ne comptent.
- **Volée trop longue** : 25 marches au plus avant un palier en ERP (CO 55, sauf les circulations qui desservent des gradins, que l'outil ne traite pas) et au travail (R. 4216-12) : « À revoir », avec le nombre de marches de la volée en cause. Aucun texte lu ne limite la volée en habitation, ni le nombre total de marches d'un escalier, pour aucun usage : en habitation, au-delà de 25 marches de suite, un conseil (NF DTU 36.3 P3). **Un palier est proposé de lui-même** quand la hauteur, le nombre de marches ou l'usage choisi fait passer une volée au-delà de 25 marches : l'escalier droit devient « droit avec palier intermédiaire », marches réparties par moitié, palier de la largeur de l'escalier et de plus de 1 m ; un escalier qui a déjà un palier voit ses marches réparties de part et d'autre. La fenêtre le dit une fois. Revenir ensuite à l'escalier droit reste possible : il est gardé et signalé. Au-delà de deux volées pleines (plus de 51 marches), il faudrait deux paliers, que les formes proposées n'ont pas : l'écart reste signalé ; une trémie ou une ligne de foulée permet alors de le traiter.
- **Palier** : aussi large que l'escalier ; plus de 1 m entre deux volées de même sens (CO 55, R. 4216-12). Un palier trop court est signalé, jamais agrandi sans le dire. Texte en ERP et au travail, conseil en habitation.
- **Échappée** : 2,00 m au moins, 2,20 m conseillés (plaquette FIB). Aucun texte trouvé ne la fixe pour un escalier. Contrôlée sous l'escalier lui-même, et sous le même escalier à l'étage du dessus en trémie. Pour les autres poses, le résultat donne la trémie à prévoir et le nombre de marches qui passent sous le plancher.
- **Nez** : débord de 1 cm au plus par rapport à la contremarche, sauf au travail et en ERP existant, dont les textes ne le limitent pas.
- **Sans contremarche** (marches ouvertes, dalles en porte-à-faux) : recouvrement de 5 cm en ERP (CO 51) et au travail (R. 4216-12, 2°). En ERP et dans les parties communes, la première et la dernière marche doivent en avoir une de 10 cm : l'outil ne sait pas dessiner ces deux-là seules, il le signale, et choisir un de ces usages remet toutes les contremarches.
- **Tournant** en ERP et au travail : balancement continu, sans marches rayonnantes ni palier intermédiaire (CO 56, R. 4216-12, 7°). Si une marche atteint 42 cm au mur, l'outil étale le balancement, puis règle les nez sur le mur.
- **Rampe maçonnée** : 90 cm au moins au-dessus des nez (NF P01-012 de novembre 2024, 5.2).
- **Collet** (largeur côté jour d'une marche balancée) : 10 cm conseillés, 6 cm au moins.

## Règlement : la fiche

L'onglet « Règlement » reprend l'usage choisi point par point : ce qui n'est pas respecté, ce qui l'est, les conseils, et ce qui reste **à prévoir parce que l'outil ne le dessine pas**. Chaque ligne porte sa référence. Rien n'empêche de poser un escalier hors norme (existant, pierre, brique) : les valeurs voulues sont gardées, même en rouvrant l'objet. « Aucun contrôle » ne vérifie rien.

Textes lus le 30/12/2026 dans leur version consolidée (base LEGI).

| Règle | Texte, article | Valeur | Dans l'outil |
|---|---|---|---|
| Main courante, nombre | 24/12/2015 art. 6.1 et 12 ; 20/04/2017 art. 7-1 ; 08/12/2014 art. 7 ; CO 51 ; R. 4227-10 et R. 4216-6 | chaque côté ; une seule autour d'un noyau de 40 cm au plus, ou en logement entre deux murs ; au travail, chaque côté dès deux unités de passage | dessinée ; si elle est retirée, rappelée |
| Main courante, position | mêmes arrêtés | 80 cm à 1 m, continue, prolongée d'une marche ou d'un giron en bas et en haut | dessinée et contrôlée ; la place à laisser au prolongement est rappelée |
| Main courante intermédiaire | CO 55 | au-delà de quatre unités de passage | rappelé |
| Unités de passage | CO 36, R. 4216-5 | 0,90 m, 1,40 m, puis 0,60 m chacune | comptées ; le nombre exigé dépend de l'effectif |
| Garde-corps du rampant | NF P01-012 (nov. 2024) 5.1, 5.2, 6.2 | 90 cm aux nez, 1 m sur palier, moins de 11 cm entre barreaux | dessiné et contrôlé ; sans garde-corps, rappelé |
| Bande d'éveil | 24/12/2015 art. 6.1 ; 20/04/2017 art. 7-1 ; 08/12/2014 art. 7 | à 50 cm de la première marche, en haut ; en ERP, sur chaque palier aussi | rappelé |
| Nez et contremarches contrastés | mêmes arrêtés | 3 cm sur le nez ; 10 cm sur la première et la dernière contremarche | rappelé |
| Dessous de l'escalier | art. 2 des mêmes arrêtés | sous 2,20 m : fermé ou signalé | rappelé |

**Lieux de travail, à partir du 01/01/2027.** Le chapitre R. 4216 du code du travail est abrogé. Les projets déposés ensuite suivent le code de la construction (R. 144-1 et suivants) et un arrêté auquel il renvoie pour les chiffres. Cet arrêté n'a pas été trouvé : l'outil garde les valeurs d'avant et le dit.

**À l'appréciation du dessinateur** : nombre et largeur des escaliers selon l'effectif (CO 38, R. 4227-5) ; élément porteur qui justifie 1,00 m dans l'existant ; effet équivalent ou dérogation ; où se trouvent les murs, donc les côtés à protéger ; appui qui permet de grimper et marche proche du garde-corps (NF P01-012) ; matériaux incombustibles en 3e et 4e familles (arrêté du 31/01/1986, art. 22), encloisonnement, désenfumage, éclairage ; accessibilité des lieux de travail, parcs de stationnement (0,80 m, arrêté du 31/01/1986, art. 87) et immeubles de grande hauteur, qui ne sont pas des usages de l'outil.

## Limites

- Quart tournant « rayonnant » : toutes les marches tournantes partent du même angle, donc jamais conforme en ERP ni au travail (42 cm au mur) ; le résultat le dit.
- Trémie rectangulaire seulement ; hélice ronde seulement ; noyau rond de 40 cm de diamètre au plus dans l'outil.
- Pas de palier au milieu d'une ligne de foulée : les tournants y sont balancés. L'excédent de longueur ne peut donc devenir qu'un palier de départ ou d'arrivée.
- Le plancher d'arrivée n'est pas dessiné ; il doit venir jusqu'à la dernière marche.
- Sur une ligne de foulée dessinée, la foulée passe par défaut au milieu, même au-delà de 1 m de large, où l'usage la place à 50 cm du jour ; la distance se règle.
- Pierre et voûtes : pas d'appareil dessiné (joints, claveaux), ni astragale, ni larmier sous le chaperon, ni feuillure sous les marches portantes. Pas d'arcs ni de trompes sous l'escalier, ni de noyau à colonnettes.
- Les marches s'arrêtent au nu du mur, sauf réglage « prise dans le mur » ; le mur lui-même n'est pas entaillé.
- Dans l'angle de la cage, la règle des 42 cm est vérifiée sur l'arc ; la longueur de la marche contre le mur est signalée en conseil quand elle dépasse.
- Pas de calcul de structure. Le garde-corps de l'étage, autour de la trémie, reste à poser avec l'outil Garde-corps. Désenfumage, nombre d'issues et bandes d'éveil ne sont pas contrôlés.
- Le contrôle aide à dessiner ; il ne remplace pas la vérification du projet.

## Vérifié

Le 29/12/2026. Hors Rhino : règles à leurs limites, trémies au hasard avec mesures refaites à part, cages minimales. Rhino 9.2 sur Mac, par script (`tools/rhino_revue_tremie.py`) : six trémies, solides fermés, dans l'emprise ; le lien avec le rectangle et avec la ligne de foulée ; fenêtres construites et leurs champs changés par script. **Non essayé** : la fenêtre à la main, Rhino 7 et 8, Windows.

Constructions (0.5.2), hors Rhino seulement : volumes fermés et à l'endroit pour chaque construction dans chaque forme et chaque type de trémie, rien au-dessus des marches ni sous le sol, échappée comptée au point le plus bas. **Pas encore vues dans Rhino** : `tools/rhino_revue_construction.py` est prêt (57 cas, captures de dessus et de dessous).

Ligne tendue (0.5.3), hors Rhino : `tools/test_escalier_ligne.py` contrôle, sur toutes les formes, le minimum en tout point, la fourchette ou son dépassement signalé, l'absence de saut, et compare à l'ancien tracé (deux fois moins de variations de pente, quatre fois moins d'inflexions) ; volumes fermés.

Retournement (0.5.3), hors Rhino : `tools/test_escalier_retour.py` contrôle, sur les demi-tours de 0 à 80 cm de jour, les quarts, les lignes brisées et les trémies, le dessus horizontal en travers et sans éventail, la main courante à distance et à hauteur constantes du mur, l'absence d'ondulation, la fourchette et les volumes fermés. Sans le réglage, la géométrie est identique à l'ancienne.

Arrêt avant la fin de la courbe (0.5.3), hors Rhino : `tools/test_escalier_arret.py` coupe une droite, un arc, un S, des L et un Z à quarante longueurs, de chaque côté et avec les deux balancements : jamais refusé, bonne longueur, contremarches perpendiculaires à la vraie courbe à un demi-degré près (1,3 mesuré au point d'inflexion d'un S dessiné en 60 segments) ; volumes fermés, rien au-delà de l'arrivée sauf les prolongements ; Blondel et règlement tenus pour chaque usage. En « Occupe toute la courbe », la géométrie est identique à l'ancienne.

Palier, ligne tendue, retournement et arrêt (0.5.3), vus dans Rhino 9.2 sur Mac le 30/12/2026, par script, dans un document neuf en millimètres : 29 escaliers posés, solides fermés et valides, arcs et courbe libre compris, une seconde environ chacun ; fenêtre de l'escalier sur courbe ouverte, ses sept onglets passés en revue. **Non essayé** : les réglages changés à la main, le lien quand la courbe bouge, Rhino 7 et 8, Windows.

Mains courantes, garde-corps et onglet « Règlement » (0.5.2), hors Rhino seulement : `tools/test_escalier_mains.py` remesure par usage la hauteur, les prolongements, les vides et le passage entre mains courantes. Le maillage de rendu en quadrilatères des volumes a été vu dans Rhino 9 sur Mac.
