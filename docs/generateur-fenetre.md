# Fenêtre d'après une courbe

Demande d'origine (30/12/2026) : désigner une courbe fermée sur un mur, et qu'elle dessine une fenêtre, quelle qu'elle soit, comme celles des tours
Nuages ; l'outil repère ce qui peut s'ouvrir, et met des panneaux fixes ailleurs. Mur droit et mur courbe.

**État au 30/12/2026. Vérifié dans Rhino 9 (Mac) par script : pose, percement, suivi de la courbe, bavette, « Retourner », courbe qui suit la fenêtre, bois,
parois, embrasure, encadrement, imposte et allège vitrées.
Vérifiés hors de Rhino seulement : le Ctrl+Z unique et la reprise du suivi dans un fichier rouvert. Pas encore manipulé à la main.**

**Ne pas modifier un fichier qui contient ces fenêtres avec un plugin d'avant la 0.5.3** : son suivi des murs ne les connaît pas et rebouche tous les trous (vu le
30/12/2026 avec `recette`). Rien n'est perdu : déplacer une fenêtre ou lancer `CuriosityRegenerer` avec la bonne version les reperce.

## Emploi

1. Tracer une courbe fermée sur la face d'un mur en volume fermé (à moins de 60 cm du mur, elle y est projetée), la sélectionner, lancer `CuriosityFenetre`.
2. Sans courbe, Entrée : une forme prête (rectangle, cintre, anse, rond, carré arrondi, goutte, feuille), puis un clic sur le mur.
3. Rouvrir la fenêtre pour changer les ouvrants, les dimensions, la pose dans un mur courbe, les matières.

Une fois posée, tout se suit seul, à la fin de la commande (voir « Ce qui suit quoi »). Par script : `curiosity.poser("fenetre", courbe)`. Tous les réglages
se donnent en un seul appel : ceux qui en remettent d'autres à zéro (`gdl_fenetre_options.REINITIALISENT` : forme, découpage, vantaux, traverses) passent d'abord, puis les autres.
Exemple : `curiosity.poser("fenetre", (mur, point), l=1.0, h=1.8, decoupage="aucun", choix={"0.0": "guillotine"}, ouverture=60)`.

## Ce que l'outil propose

Dans l'ordre, pour chaque compartiment :

| Ouverture | Ce qu'il faut |
|---|---|
| Battant | un côté droit vertical assez long pour deux paumelles, au bord de la forme |
| Pivotant, basculant | un axe près du centre de gravité, pas de creux devant lui, deux parts équilibrées |
| Soufflet | un côté droit horizontal en bas |
| Rectangle inscrit | sinon, le plus grand rectangle utile, avec des fixes autour ; à chaque coin, un seul bout de barre le tient, du côté où le bord est le plus près |
| Fixe | sinon, avec la raison |
| Guillotine | jamais proposée d'elle-même, au choix : deux côtés verticaux et un bas horizontal (voir « Guillotine ») |

Le découpage se change d'un clic, en images : au mieux, fixe (un seul vitrage, sans découpage), un seul ouvrant, grille, rectangle, ou rectangle entre deux
montants qui vont d'un bord à l'autre. La poignée est posée là où le cadre de l'ouvrant est assez large pour elle : jamais dans une pointe.

Partout, le débattement est calculé : un ouvrant qui toucherait son dormant est refusé, avec la valeur de l'accroc. Jusqu'à 3 mm au bout d'une pointe,
un pivotant est admis et l'outil signale le chant à délarder. Au-delà de 1 m de large, il préfère deux vantaux. Un battant qui bute contre
l'embrasure avant 80 degrés est signalé.

**Feuillure.** Entre un ouvrant et son dormant il y a 6 mm de jeu. Une battue le ferme sur tout le tour : elle recouvre l'ouvrant de 12 mm, côté rue pour un ouvrant à
frapper. Un pivotant a la sienne côté rue sur la part qui entre dans la pièce, côté pièce sur celle qui sort, et un joint brosse au droit de l'axe, où l'ouvrant balaie
les deux faces. Entre deux vantaux dos à dos, c'est le battement qui ferme, avec un joint entre les chants. Jusqu'à la 0.5.3 le jeu n'était pas recouvert, et on voyait le jour au travers ; une fenêtre
posée avant reçoit sa battue quand elle est refaite.

Les tailles minimales et maximales, en tête de `rhino/fenetre_plan.py`, sont des ordres de grandeur choisis pour l'outil, pas des données de fabricant ni de norme.

## Petits bois

Onglet « Petits bois ». Des barres partagent chaque vitrage en carreaux. 1 x 1, la valeur de départ, n'en met aucune ; une fenêtre déjà posée ne change pas.

- **Carreaux en largeur et en hauteur** (`colonnes`, `rangs`) : comptés par vantail, ou par châssis d'une guillotine. La croisée parisienne courante : 1 x 3 sur deux vantaux.
- **Hauteur des rangs** (`placement`) : égaux, ou à la suite (`rangs_suite`), en proportions du bas vers le haut. « 2 ; 1 ; 1 » fait un grand carreau en bas.
- **Largeur** (`petit_bois`) : 28 mm au départ.
- **Imposte et allège vitrées** : leur propre nombre (`imposte_colonnes`, `imposte_rangs`, `allege_colonnes`, `allege_rangs`).
- Autour d'un ouvrant inscrit, les fixes restent d'un seul carreau.

**Ce qui est dessiné** : un petit bois **rapporté** sur chaque face du double vitrage, qui reste d'un seul tenant. Ce n'est pas un petit bois traversant, qui sépare de vrais
carreaux. Les verticaux filent d'un bord à l'autre, les horizontaux sont coupés entre eux. Barres à section rectangulaire, sans moulure, à la matière du cadre (celle de la rue
côté rue), le fil dans leur longueur.

**Sur une forme courbe**, les barres sont coupées par la parclose. Elles sont au même niveau d'un vantail à l'autre. Une barre qui laisserait un éclat de carreau (moins de 3 cm)
est retirée, et un constat le dit. Si les carreaux font moins de 5 cm, aucun petit bois n'est posé, et c'est dit aussi.

**Sources.** Roubo donne deux dessins : plusieurs carreaux dans la largeur, ou « à glaces », un seul carreau de large et deux ou trois traverses
([L'Art du menuisier, p. 98](https://archive.org/details/gri_33125009321551/page/n107)). La largeur de 28 mm est une cote du commerce actuel
([exemple](https://www.izi-by-edf-renov.fr/blog/petit-bois)) ; vers 1900 on trouve plutôt 30 à 35 mm : **usage, à vérifier** sur la fenêtre à refaire. Les seuils de 3 et 5 cm sont ceux de l'outil.

## Guillotine

Deux châssis superposés, dans deux plans, qui se recouvrent à la traverse de rencontre. Le châssis du haut est côté rue, celui du bas passe devant, côté pièce. On la choisit
en cliquant le compartiment dans l'élévation ; pour une fenêtre d'un seul tenant, prendre d'abord le découpage « Un seul ouvrant ».

- **Ouverture dessinée** (`ouverture`, de 0 à 100 %) : fermée au départ. C'est le seul ouvrant qui se dessine ouvert.
- **Hauteur de la traverse de rencontre** (`rencontre`) : 0 la met au mieux, à mi-hauteur, ou plus bas sous un cintre pour garder de la course.
- **Les deux châssis coulissent** (`deux_chassis`) : chacun fait la moitié de la course. Seulement si le haut est droit. Sinon le bas seul monte
  ([un châssis mobile](https://vitrinelinguistique.oqlf.gouv.qc.ca/fiche-gdt/fiche/2085453/fenetre-a-guillotine-a-un-chassis-mobile)).

| Il faut | Sinon |
|---|---|
| deux côtés droits, verticaux, au bord de la forme | refusée : rond, goutte, feuille, carré très arrondi |
| un bas droit et horizontal, d'un côté à l'autre | refusée : rectangle arrondi |
| 51 cm de côté vertical, 61 cm de haut | refusée, avec la mesure |
| 1,40 x 2,60 m au plus | refusée, avec la mesure |

Le haut est libre : cintre, anse, ogive ou biais, car ce châssis reste fixe. La course s'arrête où les côtés cessent d'être droits.

**Pièces** : battue côté rue, baguette entre les deux plans, joint brosse entre les traverses de rencontre, coulisses et appui posés sur la face du dormant, une prise de tirage, ou deux
au-delà de 70 cm, sur la traverse basse. Pas de béquille ni de paumelle. Rien ne dépasse côté rue : garde-corps, bavette et encadrement extérieur ne sont pas gênés. Côté pièce, la coulisse avance de
6 cm sur le dormant et la prise de 8 cm. Contrepoids, ressorts et verrou ne sont **pas dessinés**. Les cotes, en tête de `rhino/fenetre_guillotine.py`, sont des ordres de grandeur : **usage, à vérifier** avec le menuisier.

## Intérieur et extérieur

La face du mur qui porte la courbe est prise pour la façade. Si la courbe a été tracée côté pièce, le bouton « Retourner » de l'onglet « Ouvrants » (réglage
`retourne`) fait faire demi-tour à la menuiserie, sur place : le trou, la position et le retrait ne changent pas ; poignée, paumelles et sens d'ouverture passent de
l'autre côté, et les ouvertures choisies restent sur les mêmes compartiments. Au-dessus, une coupe en plan montre l'intérieur, l'extérieur et la face dessinée. Le
retrait se compte toujours depuis cette face.

## Bavette

Une tôle posée sur le bas de la baie, du dormant jusqu'au-delà de la façade : pente vers la rue, retombée au nez, relevé contre chaque tableau. Elle est mise
d'office quand le bas du contour a un côté droit et horizontal d'au moins 20 cm (rectangle, cintre, anse, contour libre à base plate), sur la longueur de ce
côté. Un rond, une goutte, une feuille ou un bas courbe n'en ont pas, une porte ou une baie qui descend au pied du mur non plus. Avec « Retourner » elle passe de l'autre côté ;
sur un mur courbe, son nez suit la façade. Réglages : « Bavette », son débord (4 cm) et sa matière. Une fenêtre posée avant la reçoit quand elle est refaite.

**Pas de bavette qui suit une courbe** (décision du 30/12/2026) : sous un rond, une goutte ou une forme libre, l'encadrement extérieur en tient lieu, avec son débord. Il
fait alors tout le tour, bas compris, et l'onglet « Autour » le dit. Sous un bas droit qui a les deux, l'encadrement s'arrête sur la bavette, et la tôle est coupée au nu de
ses montants, même quand ils se resserrent (mur creux) ou penchent (pied d'un triangle). Un encadrement dans la baie n'a trois côtés que si le bas a des angles francs
(plus de 20 degrés) : raccordé en douceur, comme un rectangle arrondi, il fait tout le tour et remplace la bavette.

## Matières

- **Cadre** : laqués et métaux, chêne clair, chêne, noyer, bois peint, teinte libre. En bois, le cadre est débité en pièces coupées d'onglet, et le fil suit la
  longueur de chacune, donc la courbe pour un cadre cintré. Un carré très arrondi n'est pas débité : le fil y suit le contour.
- **Cadre côté rue** : comme le cadre, ou une autre matière, en capot de 12 mm sur la face extérieure.
- **Parois du trou** : un habillage de 8 mm posé dans la baie, qui fait partie de la fenêtre. Les faces du mur ne sont pas touchées, donc rien à remettre quand
  la fenêtre part. Pièce et rue se règlent séparément ; « Comme le mur » n'ajoute rien.

## Embrasure et encadrement

- **Angle d'embrasure**, de 0 à 70 degrés, côté pièce et côté rue, compté depuis la perpendiculaire au mur. « Appui horizontal » garde le bas à plat.
- L'embrasure évasée remplace le percement perpendiculaire : le trou est fait de surfaces réglées, du châssis à chaque face du mur.
- **Encadrement** : dedans, dehors ou des deux côtés ; largeur et débord sur le mur communs aux deux côtés. Il s'arrête sur la bavette et au sol.
- **Place de l'encadrement** (31/12/2026) :
  - **Dans la baie** (par défaut) : son bord extérieur est la courbe dessinée, sa largeur est prise vers l'intérieur, et le châssis tient dans ce qui reste. Le trou ne
    change pas. L'encadrement va du châssis, qu'il entoure, jusqu'au nu du mur, plus le débord ; il habille donc le trou de son côté, et la matière des parois n'y sert plus.
    Avec une embrasure, il en suit l'évasement. Du côté sans encadrement, on voit le trou entier.
  - **Autour de la baie** : posé sur le mur, au-delà de la courbe ; le châssis occupe toute la baie. C'est le placement de la 0.5.3 : une fenêtre dessinée avec elle le garde.
- Une baie trop petite, ou trop découpée, pour la largeur demandée est refusée avec la largeur possible. Avec une imposte ou une allège sur une pointe, l'encadrement peut
  être plus large que demandé par endroits ; un constat le dit.
- « Retourner » échange aussi angles, parois et encadrements.
- Refusé, avec la raison : une baie qui sort du mur ou qui se recoupe. Un contour à creux n'accepte presque pas d'embrasure ni d'encadrement large.

## Imposte et allège vitrées

La fenêtre garde sa dimension ; le trou s'agrandit de la hauteur de chacune. Deux cas :

| Haut (ou bas) de la fenêtre | Ce qui est posé |
|---|---|
| un côté droit horizontal d'au moins 25 cm | un vitrage de la largeur de ce côté, séparé par une traverse |
| courbe, pointe, biais | un rectangle de la largeur hors tout, dont le vitrage descend jusqu'à la courbe (écoinçons vitrés) |

Le rectangle hors tout a été préféré à un prolongement de la courbe : il se fabrique, et il vaut pour toutes les formes. L'allège ne descend pas sous le pied du mur.
Allège vitrée : protection contre la chute et vitrage de sécurité sont **à vérifier** ; l'outil le rappelle, il ne donne aucune valeur.

## Ce qui suit quoi

| Geste | Ce qui se passe |
|---|---|
| la courbe est déformée ou déplacée | la fenêtre est refaite, le mur est repercé ; si la forme est impossible, la fenêtre reste et un message dit pourquoi |
| la fenêtre est déplacée | le trou la suit, **et sa courbe vient avec elle** : une mise à jour ne la ramène jamais à son ancienne place |
| la fenêtre est copiée | la copie perce le mur et reçoit sa propre courbe |
| la fenêtre est supprimée | le mur est rebouché, la courbe reste |
| la courbe est verrouillée et la fenêtre déplacée | le lien est rompu, un message le dit |

Un seul Ctrl+Z défait le geste et ce qui a suivi, un seul Ctrl+Y les refait. Le rattrapage est un second pas d'annulation, que la veille
(`gdl_menuiserie.Veille`) enchaîne sur le premier. Dans un fichier rouvert, le plugin lance cette veille au premier mouvement d'une fenêtre ou d'un mur percé
(`plugin/Fenetres.cs`) ; si le premier geste est de déformer une courbe, il peut demander deux Ctrl+Z, cette fois-là seulement.

**À essayer dans Rhino, au clavier** : après chaque geste du tableau, un Ctrl+Z puis un Ctrl+Y.

## Mur courbe

- **Châssis plan** (par défaut) : seul à pouvoir s'ouvrir. L'écart avec le mur est signalé quand il dépasse l'épaisseur du mur.
- **Châssis qui suit le mur** : cintré, toujours fixe.
- **Percement** parallèle à l'axe (par défaut) ou perpendiculaire au mur en chaque point.

## Comment c'est fait

- `fenetre_contour.py` : un contour est une suite de côtés, droits ou courbes, avec leurs tangentes. Le décalage se fait point par point, coupe les
  noeuds et garde les îlots ; les courbes sont rendues à Rhino en splines, à 0,02 mm près. Une pointe reste une pointe.
- `fenetre_plan.py` : découpage, ouvertures possibles, pièces. `fenetre_mur.py` : trace du mur, baie, avertissements.
- `fenetre_baie.py` : imposte et allège, embrasure, encadrement, parois, débit des bois. Python pur.
- `fenetre_petits_bois.py` : niveaux, découpe et pose des petits bois sur des vitrages déjà posés. `fenetre_guillotine.py` : ce qu'il faut, course, pièces. Python pur.
- `tools/references/fenetre_058.json` : l'empreinte de 540 fenêtres de la 0.5.8. `tools/test_fenetre_carreaux.py` y compare le code : une fenêtre sans les réglages neufs doit ressortir identique. Ne la
  refaire (`tools/fenetre_reference.py`) que si la géométrie d'origine change exprès.
- Encadrement dans la baie : `fenetre_mur.loger` rentre le contour de la largeur demandée, la fenêtre est calculée dedans (`r["net"]`), et la baie reste celle de la
  courbe. `fenetre_baie.debiter` fait les morceaux entre les deux. Une fenêtre enregistrée sans `enc_place` et avec un encadrement est lue « autour » (`normaliser`).
- `gdl_fenetre_courbe.py` : une extrusion par pièce, enroulée le long du mur si le châssis le suit ; pose, lien avec la courbe et le mur.

**Piège : `Brep.SolidOrientation`.** Rhino se trompe sur les fins croissants d'une imposte dans un châssis cintré, puis retourne la pièce en l'ajoutant au dessin :
elle s'affiche en noir. `cintrer` fait donc juger la pièce sous un autre angle quand la première réponse est fausse (3 729 pièces contrôlées dans Rhino 9).
L'essai hors de Rhino ne voit pas cette erreur.

## Reste à faire

- Petits bois et guillotine : vérifiés hors de Rhino seulement, pas encore vus dans Rhino ni manipulés à la main.
- Petits bois moulurés, traversants, ou rayonnants dans un cintre : non faits.
- Un cintre de 1,30 x 1,00 m est refusé à tort (« un cadre de 6 cm remplit toute cette courbe ») ; 1,30 x 1,10 m passe. Défaut de la 0.5.8, non corrigé.
- Essayer à la main : fenêtre d'options, clavier (Ctrl+Z, Ctrl+Y), Gumball ; Rhino 8, Windows.
- Largeur et débord d'encadrement différentes dedans et dehors, si le besoin se présente.
