# Générateur de cuisine : une courbe, la meilleure cuisine, des modules remplaçables — 06/12/2026

Demande de départ : tracer une courbe, le générateur fabrique la meilleure cuisine dont il est
capable, et l'utilisateur peut sélectionner chaque module et les remplacer un par un.

## État au 30/12/2026 (plugin 0.5.2)

- L'outil est dans le plugin depuis la 0.4 : catégorie « Cuisines », deux entrées (cuisine complète, cuisine sans meubles hauts) ; commande directe `CuriosityCuisine` et bouton de la palette.
- Les meubles sont des pièces d'Archicad, téléchargées à la première utilisation avec celles du garde-corps et du mur-rideau (2,5 Mo), puis lues par l'interpréteur.
- **0.5.2** : les meubles déjà calculés sont gardés d'une commande à l'autre ; rouvrir les options ou changer un module ne les recalcule plus (pas encore mesuré dans Rhino). La fenêtre de toute la cuisine a un schéma coté en coupe, en plus du plan du linéaire. Le maillage de rendu est en quadrilatères.
- « Changer de type… » : une cuisine se change en tout outil qui accepte la même ligne (`rhino/gdl_type.py`).
- L'onglet Modulation est retiré de l'interface : l'« Ajout du 06/12 » décrit, pour les modulateurs, un code toujours présent mais caché.
- **0.5.4** : contre un mur, la cuisine suit sa courbe (section suivante).
- Le rapport qui suit est celui du 06/12/2026.

## Façades dessinées par Curiosity (0.5.3, à venir)

Vérifié hors de Rhino (`tools/test_cuisine_facades.py`, `tools/test_cuisine.py`, `tools/test_fenetres.py`) ; vu dans Rhino 9 sur Mac le 30/12/2026, posé par script (la fenêtre d'options n'y a pas été ouverte).

**Pourquoi les caissons aussi.** Les meubles de la bibliothèque portent leur façade : on ne la retire pas sans leur script de paramètres, leur hauteur reste à 90 cm et leur plinthe est la leur. Un caisson fermé est une boîte : le redessiner coûte moins que de masquer la façade d'origine, rend la hauteur et la plinthe réglables, supprime les 14 s de lecture à la première cuisine et donne des quadrilatères dès le départ. Restent tirés de la bibliothèque : évier posé, hotte encastrée, réfrigérateur posé.

- **Calcul** : `rhino/cuisine_facades.py`, sans Rhino. Un meuble est un `Lot` de morceaux fermés en quadrilatères `(sommets, faces, matière, pièce)`, dans le repère des meubles de la bibliothèque (origine au pied du mur à gauche, X le long du mur, la pièce vers -Y). `module_bas`, `module_haut`, `module_colonne`, `fileuse`, `coin_bas`, `coin_haut`, `etagere`, `joue`.
- **Pose** : `gdl_cuisine._Pose.lot` en fait des maillages (`_maillage`, arêtes vives), `_definition_piece` leur donne le matériau de rendu et l'image du bois (`gdl_matieres`). Un élément est dessiné en code quand la cuisine a un modèle de façade et que sa source est un meuble de la bibliothèque ; un bloc du dessin ou un appareil choisi est posé comme avant.
- **Réglages** (onglet « Façades ») : `facades`, `prise`, `decoupe`, `teinte_facades`, `teinte_prises`, `hauteur_plinthe`, `hauteur_hauts`, `profondeur_hauts` ; onglet « Plan de travail » : `teinte_plan`, `teinte_credence`, `joues`. Par module : `decoupe` (« Façade : … » dans les choix du module), type `four`, haut `etagere`.
- **Cuisine d'avant la 0.5.3** : sans réglage `facades`, elle vaut `origine` et tout se construit comme avant. `changer()` inscrit `origine` avant d'ouvrir la fenêtre : rien ne change tant qu'on ne choisit pas un modèle.

| Façade | Prises de main permises |
|---|---|
| Lisse | toutes |
| Panneaux entre montants | aucune, lèvre en bois, patte, bouton, barre |
| À cadre fin, à cadre, cannelée, à tasseaux | aucune, gorge, chant, patte, bouton, barre |

**Îlot et retombées.** `cuisine_facades.plan_de_travail(C, pts, disp, r)` rend le contour du plan (dessus et dessous), les joues, flancs, dos d'îlot, retombées et la crédence ; la pose et les rendus de contrôle passent par elle. Réglages : `ilot`, `sur_ilot`, `dos`, `profondeur_dos`, `assises` (onglet « Îlot »), `jambage` (onglet « Plan de travail »). Le tracé d'un îlot est le dos de ses meubles principaux, la face vue du côté de la pièce ; il faut une ligne droite, un tracé coudé reste contre ses murs. Passer en îlot, ou en revenir, recompose le linéaire (`disposition()["ilot"]`). Une retombée se pose hors du linéaire, comme une joue qu'elle remplace ; il n'y en a pas au bout occupé par une colonne. Le plan coupé d'onglet est un solide assemblé face par face (`gdl_cuisine_dalle.py`), vérifié avec RhinoCommon sans la découpe de l'évier, que seul Rhino sait percer.

**Arrondis** (onglet « Angles et bouts ») : `rayon_plan`, `rayon_credence`, `bouts_arrondis`, `angles_arrondis`, `rayon_meubles`. Un bout ne s'arrondit que s'il est libre, sans retombée, et tenu par un meuble bas dessiné en code ; la fileuse voisine est reprise par le meuble (`bouts_arrondis()`). Les meubles hauts de bout restent droits. Une façade cintrée (`facade_cintree`) est lisse, cannelée ou à tasseaux ; un modèle à cadre ou à montants y devient lisse, et une poignée incrustée n'y est pas fraisée. Dans Rhino, l'arrondi du plan est un vrai arc, sauf quand l'autre bout est coupé d'onglet : il est alors en douze facettes.

**Groupes** : `facades_hauts`, `teinte_hauts`, `facades_colonnes`, `teinte_colonnes`, « Comme les meubles bas » par défaut. `pour(r, groupe)` donne les réglages d'un groupe (la prise de main s'accorde à sa façade), `teinter(lot, groupe)` sa teinte. L'îlot est une cuisine à part : sa façade et sa teinte sont celles de son propre objet. La plinthe reste celle des meubles bas.

**Fil du bois** (`fil_facades`, onglet des façades). La règle est commune à tous les outils et sans Rhino : `gdl_fil.poser(S, F, sens, decal, travers, cadre)` rend les coordonnées d'image, en mètres, d'un morceau dessiné en code. Sans `sens`, le fil suit le plus grand côté. Elle s'applique morceau par morceau, avant que `Lot.habille` ne les réunisse par matière. `sens_du_fil` décide pour la cuisine : façades selon le réglage, colonnes, cannelures et tasseaux toujours debout, cadre à montants debout et traverses couchées. `decal`, la place du meuble le long du mur, fait continuer l'image d'un meuble au suivant ; une façade cintrée est déroulée. Images : `tools/textures_placage.py` (2 m de côté). Le plan en bois est un solide : `gdl_matieres.coordonner_solide` pose ses coordonnées sur son maillage de rendu, à vérifier dans Rhino.

**Évier sous plan** (`evier_pose`, onglet « Plan de travail ») : `evier_sous_plan` dessine la cuve, la bonde et le mitigeur, `cuve` donne la découpe du plan, et le caisson du meuble s'ouvre sous elle. La découpe elle-même est percée par Rhino : à vérifier là.

Cotes de principe (`cuisine_facades.py`, en tête) : façade de 19 mm, joint de 3 mm, gorge de 30 mm, jour de 20 mm au-dessus d'un chant profilé, poignée incrustée ronde de 48 mm ou oblongue de 102 × 30 mm, creuse de 12 mm, montant de 25 mm, lèvre de 24 mm.

**Rendus de contrôle sans Rhino** : `python3 -B tools/rendu_cuisine.py` (Blender en arrière-plan) écrit dans `travail/rendus/` huit cuisines d'essai, un détail de chacune et une planche de tous les couples façade et prise de main. L'évier posé et la hotte encastrée y sont des volumes simples ; les cinq hottes dessinées ont chacune leur rendu (`hotte_voile`…).

**Reste à faire** : vignettes du sélecteur (dans Rhino) ; tablette en couronnement de crédence ; crédence en carreaux ; four sous plan ; deux fours côte à côte ; hauts jusqu'au plafond d'un seul réglage ; prise de main découpée dans le chant ; charnières à gauche ou à droite par meuble.

## Angle de transition (0.5.3, à venir)

Réglage `angles` : `transition` (cuisines nouvelles) ou `meuble` (meuble d'angle de rangement ; c'est aussi ce que vaut un réglage absent, donc une cuisine déjà posée). Calcul dans `gdl_cuisine_plan.coins_transition`, pièce dans `cuisine_facades.coin_transition`, contour et cotes du plan dans `cuisine_facades.plan_angle`.

- **Avant** : seul un angle rentrant de 90° (à 2° près) recevait une pièce, le meuble d'angle. À un autre angle rentrant, les façades se touchaient, et les portes voisines se heurtaient. À un angle sortant, le coin restait ouvert sous le plan de travail.
- **Rentrant** : deux fileurs coupés d'onglet. Largeur calculée (`largeur_fileur`) d'après l'angle, ce que la prise de main dépasse (mesuré sur le meuble, `saillie`) et un vantail ou un tiroir de 65 cm ouvert à 90° ; `angle_fileur` (5 cm) est un minimum. Un angle fermé demande de larges fileurs : 38 cm à 60°, 1,14 m à 30°. Hypothèse : on n'ouvre qu'un côté à la fois ; deux tiroirs tirés ensemble de part et d'autre de l'angle se croisent.
- **Sortant** (`angle_sortant`) : arête vive, pan coupé ou arrondi, de rayon `rayon_meubles` (la profondeur des meubles au plus). Au-delà de 100° de virage, l'arête vive ferait une pointe : elle devient un pan coupé.
- **Presque droit** (moins de 10°) : coupe d'onglet, sans module.
- Le jeu qui reste contre l'angle est repris par la pièce (`absorbe`), au lieu d'une fileuse à côté d'un fileur. Aucun appareil n'est placé dans un angle.
- Mur trop court pour ses fileurs : ils se partagent la place ; si les façades se croisaient, le coin est laissé tel quel (`serre`). Segment de moins de 30 cm libres : un fileur. La fenêtre et la ligne de commande le disent (`alertes_angles`).
- Joints et gorges des tiroirs ne traversent l'angle que si les deux meubles voisins ont la même découpe ; sinon la pièce a une façade d'un seul tenant. En haut, la pièce n'est posée qu'entre deux meubles hauts.
- Une courbe lisse est toujours refusée par l'outil : rien de changé.

Vérifié hors de Rhino (`tools/test_cuisine_facades.py`) : angles de 30 à 150°, L, U, Z ; ni jour, ni chevauchement, ni choc à l'ouverture. Angles à 90° rentrants et sortants, 135° et U : vu dans Rhino 9 sur Mac le 30/12/2026, posé par script (la fenêtre d'options n'y a pas été ouverte).

## Table de cuisson, joues, image du plan (0.5.3, à venir)

- `cuisine_facades.table_cuisson` : verre de 4 mm posé sur le plan, corps dans la découpe (`decoupe_plaque`), rien dessous. Elle remplace le premier composant du rôle `plaques` ; un bloc du dessin ou l'autre modèle de la bibliothèque est posé tel quel, avec une découpe.
- `joues` vaut `deux` dans une cuisine nouvelle. L'outil ne sait pas si un bout touche un mur : `aucune` est là pour cela. Pas de joue à un bout arrondi ou à une retombée.
- `cuisine_facades.fil_du_plan` donne la place d'un point du plan sur son image : le fil suit le plus long mur, se plie sur les chants et descend dans la retombée. Posé sur les solides par `gdl_matieres.coordonner_plan`, sur la retombée par `plaquer_plan`. 
- `cuisine_facades.branches_plan` coupe un plan en bois d'onglet à chaque angle de plus de 5°, sur la bissectrice, pan coupé et arrondi partagés en leur milieu ; chaque morceau suit le fil de son mur. Une coupe qui traverserait une découpe n'est pas faite. Un plan de pierre reste d'un seul morceau.

Calcul vérifié hors de Rhino, puis dans Rhino 9 sur Mac le 30/12/2026 : sur les faces planes, l'image est à l'échelle vraie. Seule exception, le petit coin du chant où le plan tourne dans la retombée : l'image y est déformée sur l'épaisseur du plan.

## Contre un mur, la cuisine suit sa courbe (0.5.4)

Calcul dans `rhino/cuisine_suivi.py`, sans Rhino ; pose dans `gdl_cuisine.regenerer_lien`.

**Ce qui est gardé.** Un module est « choisi » s'il est autre chose qu'un meuble bas ordinaire (réfrigérateur, évier, lave-vaisselle, plaques, colonne, vide…) ou si l'utilisateur l'a touché : épinglé, façade propre, élément ou bloc choisi, dessus changé. Il garde sa largeur, son ordre et tous ses réglages ; deux modules choisis qui se touchent restent collés. Une fenêtre au-dessus de la cuisine n'a pas de réglage à elle : c'est le dessus « Rien » d'un module, donc un choix, gardé à sa place relative ; il ne se recale pas sur la fenêtre.

**Ce qui s'adapte.** Entre les modules choisis, les meubles bas ordinaires s'allongent ou se raccourcissent dans la même proportion que le mur, par pas de 15 cm : des 60, puis un 30 ou un 45, ou le dernier élargi à 75. Une suite de meubles dont la longueur change de moins de 15 cm n'est pas touchée. Le reste va à une fileuse en bout, de moins de 30 cm. Sans aucun meuble ordinaire, les nouveaux vont en bout.

**Un mur ajouté ou retiré.** Chaque module choisi va sur le mur le plus proche de l'endroit où il était, ou sur le suivant s'il n'y tient pas ; un mur neuf reçoit des meubles bas.

**Point de départ.** Le calcul part de la cuisine telle que l'utilisateur l'a réglée (`values["depart"]`), pas de la dernière étape : allonger puis raccourcir rend la cuisine d'avant. Valider les options remet ce point de départ à la cuisine du moment.

**Refus.** Les modules choisis ne tiennent plus, courbe penchée, arrondie, trop courte : la cuisine reste telle quelle, une ligne dit pourquoi, et elle suit de nouveau dès que la courbe convient.

**Copies et cas particuliers.**
- Copiée avec sa courbe, la copie prend la courbe copiée et devient une cuisine à part, quand l'une des deux courbes change. Copiée sans courbe, elle ne suit plus rien. L'original seul suit la courbe d'origine. (La copie d'un îlot, elle, continue de suivre la courbe de l'original, à sa place.)
- Déplacée sans sa courbe, la cuisine reste où on la met et revient sur sa courbe à la modification suivante, comme le garde-corps.
- Courbe effacée : la cuisine reste.
- Courbe retournée (`Inverser`) : la cuisine passe de l'autre côté du mur, puisque la pièce est à droite du tracé.
- Posée avant la 0.5.4 : elle ne bouge pas, jusqu'à ce qu'on valide ses options ; elle rejoint alors sa courbe.
- Une pièce qui reste à la même position dans le linéaire garde son identifiant, son calque et ses groupes.

**Annulation.** Un Ctrl+Z rend la courbe et la cuisine, un Ctrl+Maj+Z les refait. Limite commune à tous les objets liés sauf la fenêtre : si on annule jusqu'avant la pose, la courbe disparaît et la cuisine refaite peut rester.

**Essais** : `tools/test_cuisine_suivi.py` (règle, tirages au hasard, puis vrai RhinoCommon et vraie annulation, hors de Rhino). Vu dans Rhino 9 sur Mac le 31/12/2026, par script : mur allongé, raccourci, angle, troisième mur ajouté, cuisine d'origine ; de 0,07 à 0,17 s par reprise. Pas tiré à la souris, pas vu lancé par le plugin, ni Rhino 8, ni Windows.

## Îlot d'après une courbe (0.5.3)

Entrée « Îlot de cuisine » du sélecteur (`gdl_cuisine.ILOT`). Le calcul est dans `rhino/cuisine_ilot.py` (Python pur), la pose dans `gdl_cuisine._construire_ilot`, la fenêtre dans `outils_habillage.ilot`. À ne pas confondre avec la case « Îlot droit » d'une cuisine, qui garde le linéaire à modules remplaçables.

- **Entrée** : `values["contour"]` = `{"ferme": 0 ou 1, "morceaux": [["d" ou "c", points en mètres]]}`, relevé sur la courbe par `gdl_cuisine.forme_de`, relatif à son départ. Une droite reste une droite ; une courbe est coupée à ses angles vifs, puis réduite à une ligne brisée à moins de 0,5 mm (`alleger`). Fermée : le bord du plan. Ouverte : l'axe, décalé de part et d'autre (`largeur_ilot`).
- **Principe** : la face des meubles est le bord du plan décalé du débord (`decaler`). Façade, caisson, plinthe et gorge sont des bandes entre deux décalages de cette même face, coupées aux mêmes abscisses (`Corps.bande`) : elles ne peuvent ni se croiser ni sortir du plan.
- **Côtés** : `groupes` classe le tour en devant, derrière et bouts ; le devant est le long du plus long côté droit, sinon la grande longueur de la forme. « Devant de l'îlot » le passe de l'autre côté. Sur un tour lisse et bombé (cercle, ovale), le côté repas est coupé droit (`_dos_droit`).
- **Découpage** : pas visé de 60 cm par côté. Un meuble demande 28 cm de large, 30 cm de profondeur libre et une façade d'au moins 45 cm de rayon ; sinon, une pièce pleine (`_ouvrants`), qui garde sa raison.
- **Côté repas** : débord ramené à 25 puis 20 cm s'il ne reste pas 40 cm de meubles, puis abandonné ; c'est dit.
- **Plaque et évier** (`_garnir`) : devant d'abord, entiers dans les meubles et écartés l'un de l'autre ; sinon non posés, et c'est dit. L'évier est toujours sous plan.
- **Refus** (`Refus`) : contour qui se recoupe, courbe penchée, moins de 40 cm de large, ligne de moins de 60 cm, courbe ouverte qui revient trop près d'elle-même.
- **Pose** : un bloc par meuble ou panneau, un pour le plan avec ses appareils. Le plan porte l'empreinte de la courbe (`gdl_lien`) ; `regenerer_lien` refait l'ensemble. `Curiosity place` note la place de chaque pièce à la pose : `ensemble` distingue ainsi une copie de l'original, et chacun est refait à sa place.
- **Limites** : les meubles ne se remplacent pas un à un ; un plan en bois est d'une seule pièce, fil dans la longueur du devant, même en L ; pas de retombée.
- **Essais** : `tools/test_cuisine_ilot.py` (quinze formes de `tools/ilots_essai.py`, six jeux de réglages, contours au hasard ; volumes fermés, rien hors du plan, pièces qui ne se croisent pas), puis `tools/hors_rhino/ilot.py` (neuf vraies courbes, lien, copie, refus). Planche : `python3 -B tools/rendu_cuisine.py ilots`.

Vu dans Rhino 9 sur Mac le 30/12/2026, posé par script : haricot, cercle, L, S, ellipse, arc, trapèze, rectangle ; courbe agrandie, copie tournée et refaite, courbe trop étroite refusée. La fenêtre d'options n'y a pas été ouverte.

## Hottes dessinées (0.5.3)

`rhino/cuisine_hottes.py` (Python pur) dessine les hottes. **Cinq sont dans l'outil**, choisies par l'éditeur le 30/12/2026, dans l'onglet « Électroménager » : contre un mur, voile d'enduit, coffre plein, tablette aspirante ou aspiration dans le plan (réglage `hotte_mur`) ; en îlot, coupole ou aspiration dans le plan (`hotte_ilot`). La fenêtre ne montre que celles qui conviennent. Par défaut, rien ne change : hotte encastrée de la bibliothèque contre un mur, aucune en îlot. Une cuisine aux façades de la bibliothèque garde toujours la sienne.

- **Pose** (`implanter`) : dans l'axe de la plaque, sans sortir du linéaire ni entrer dans une colonne. Les meubles hauts qu'elle recouvre sont retirés ; le coffre et la tablette remplacent tous ceux du mur, d'une colonne ou d'un angle à l'autre. Un autre élément choisi au-dessus de la plaque (« Au-dessus : … ») l'emporte sur la hotte, sauf dans le plan.
- **Réglages** : `matiere_hotte` (celle du modèle : enduit, façades, plan de travail ou laiton), `hauteur_hotte`, `largeur_hotte` (0 : celle du modèle ; voile et coupole), `plafond` (0 : inconnu, la hotte s'arrête au niveau des meubles hauts ; sinon elle ou son conduit y monte). À côté de meubles hauts, le coffre s'aligne sur leur dessous.
- **Crédence** : à hauteur automatique, elle monte jusqu'à la tablette quand la cuisine tient sur un seul mur.
- **Sans hotte** (`hotte_mur` = « aucune ») : rien au-dessus de la plaque qu'un meuble haut, comme ses voisins ; en îlot, rien.
- **Dans le plan** : fente au milieu de la table de cuisson, foyers écartés ; un meuble haut prend la place de la hotte.

Les cinq hottes : vues dans Rhino 9 sur Mac le 30/12/2026, posées par script (la fenêtre d'options n'y a pas été ouverte).

Hotte encastrée de la bibliothèque (`hotte_mur` = « origine ») : `cuisine_facades.sur_hotte` pose au-dessus un meuble raccourci dont la façade descend au bandeau de la hotte ; `corps_de_hotte` règle la profondeur du corps (`depthCabinet`) pour qu'il tienne derrière. Pas de meuble ajouté dans une cuisine d'avant la 0.5.3, ni au-dessus d'un bloc ou d'un autre élément choisi à cette place. Vérifié hors de Rhino ; pas encore vu dans Rhino.

Les cinq autres (`demi_colonne`, `feuille`, `disque`, `barre`, `plafond`) sont dans le module et la planche, mais pas proposées.

| Clé | Nom | Où | Cotes de départ |
|---|---|---|---|
| `voile` | Voile d'enduit | mur | 130 × 52 cm, jusqu'au plafond |
| `demi_colonne` | Demi-colonne cannelée | mur | 96 × 50 cm, jusqu'au plafond |
| `coffre` | Coffre plein, matière des façades | mur | tout le linéaire × 40 cm, jusqu'au plafond |
| `feuille` | Feuille pliée | mur | 90 × 54 cm, jusqu'au plafond |
| `tablette` | Tablette aspirante, matière du plan | mur | tout le linéaire × 40 cm, 11 cm d'épaisseur |
| `coupole` | Coupole | îlot | Ø 96 cm, 41 cm de haut, conduit de 12 cm |
| `disque` | Galet, sur trois câbles | îlot | Ø 110 cm, 12 cm d'épaisseur |
| `barre` | Barre | îlot | 200 × 24 cm, 14 cm d'épaisseur |
| `plafond` | Ciel, caisson au plafond | îlot | 220 × 105 cm, 20 cm d'épaisseur |
| `plan` | Dans le plan de travail | îlot ou mur | fente de 11 × 45 cm |

- **Distance entre la plaque et la hotte** : 65 cm (`DISTANCE`), à régler. Ce n'est pas une règle : c'est l'usage des notices de fabricants (65 cm au-dessus du gaz, 55 à 70 cm au-dessus de l'induction). La notice de l'appareil choisi fait foi. Le texte de la norme de sécurité des hottes n'a pas été lu.
- Ce sont des formes, pas des appareils : ni débit, ni moteur, ni évacuation ne sont calculés. Le galet et la barre n'ont pas de conduit, donc air filtré et rendu à la pièce.
- Planche : `tools/planche_hottes.py` (rendus, Blender) puis `tools/planche_hottes_page.py` (mise en page). Essai : `tools/test_cuisine_hottes.py`.

## Comment ça marche

1. On trace une polyligne au pied des murs (la pièce est à **droite** du sens de tracé), on la
   sélectionne, on lance **Curiosity**. Sans fenêtre, la cuisine est composée et posée.
2. On sélectionne un module posé (meuble, évier, plaques, coin, plan de travail), on relance
   **Curiosity** : une liste propose les remplaçants de même largeur, ou deux meubles qui tiennent
   dans la même place, ou ce qu'il y a au-dessus (meuble haut, hotte, rien), et en dernier
   « Réglages de toute la cuisine… » (la fenêtre habituelle `gdl_fenetre`, avec aperçu).
   Le module est remplacé sur place. Les voisins, le plan de travail et la crédence sont recalculés.
   **Un Ctrl+Z** annule le remplacement.

## (a) Ce qui marche

Vu dans Rhino 9, par script, sur des calques d'essai vidés ensuite (`tools/essai_generateur_cuisine.py`,
`tools/essai_cuisine_annuler.py`) :

- **Refus expliqués.**
  - Arc ou courbe libre : « une cuisine suit des murs droits : la courbe doit être une ligne ou une
    polyligne… (Polyligne, ou Convertir en polyligne) ».
  - Courbe en pente : « la courbe doit être à plat, à hauteur constante ».
  - Courbe trop courte : « la courbe mesure 0.40 m : il faut au moins 0,60 m pour un module ».
  - Autres refus prévus dans le code : objet qui n'est pas une courbe, courbe qui se recoupe.
  - Une ligne droite est acceptée.
- **Composition sans question.**

  | Tracé | Modules | Pièces | Triangle évier–plaques–frigo |
  |---|---|---|---|
  | L 3,6 × 2,4 m | frigo, bas, évier, lave-vaisselle, fileuse ; coin ; plaques, bas, fileuse | 10 | 5,6 m |
  | I 4,2 m | frigo, bas, évier, lave-vaisselle, bas, plaques, bas | 8 | 6,0 m |
  | U 2,4 × 3,2 × 2,4 m | frigo, évier, fileuse ; lave-vaisselle, bas ; plaques, bas, fileuse | 11 | 4,8 m |

  Pièces : un objet par module, un par coin, un pour le plan de travail et la crédence.

  Le générateur applique ces règles de composition :
  - la colonne frigo est en bout de tracé ;
  - le lave-vaisselle est contre l'évier ;
  - il y a un meuble bas de plan de travail entre l'évier et les plaques ;
  - les plaques ne sont ni en bout de tracé ni contre une colonne ;
  - la hotte est au-dessus des plaques ;
  - les coins sont des meubles d'angle, ou des coins « serrés » quand la place manque ;
  - le plan de travail est d'un seul tenant, avec la crédence ;
  - une fileuse bouche le jeu.
- **Temps de génération.**
  - 13,9 s pour la première cuisine de la séance : lecture et interprétation des objets Archicad.
  - Moins de 0,1 s pour les suivantes (I et U), les définitions étant en cache.
- **Pièces légères.** Chaque pièce est une instance de bloc. Les éléments Archicad sont eux-mêmes
  des blocs partagés.
- **Remplacement sur place.**
  - L'évier remplacé par « Plaques électriques » : la hotte suit, toujours 10 pièces.
  - Le lave-vaisselle (60 cm) remplacé par « Deux meubles bas de 30 et 30 cm » : 11 pièces. Les
    meubles hauts au-dessus mesurent bien 0..0,30 m chacun, mesurés dans le repère du module. La
    capture qui paraissait fausse ne l'était pas.
  - « Sans hauts » depuis les réglages de toute la cuisine : la cuisine est régénérée, avec le même
    nombre de pièces.
- **Un seul Ctrl+Z par remplacement.**
  - Méthode : le remplacement est enveloppé dans un enregistrement d'annulation, comme le fait la
    commande Curiosity, puis `doc.Undo()` est lancé dans un appel séparé.
  - Résultat : on revient aux 10 pièces d'origine, avec le lave-vaisselle à sa place.
- **Courbe et position gardées sur chaque pièce**, en textes utilisateur :
  - `Curiosity cuisine` : l'identifiant commun ;
  - `Curiosity courbe` : l'id de la courbe, vérifié sur les 10 pièces ;
  - `Curiosity position` : `m:tronçon:rang`, `c:n` ou `plan` ;
  - `Curiosity origine` ;
  - les réglages complets (JSON).
- **Nettoyage.** Après l'essai, il ne restait ni calque d'essai, ni définition de la cuisine.
- **Tests hors Rhino.** `tools/test_cuisine.py` : 0 échec. `tools/verif_py27.py` : OK.

## (b) Ce qui reste

- **Régénération quand la courbe change.** Fait en 0.5.4, voir plus haut.
- **Modulateurs (bornes et pas).** Les réglages de la cuisine n'en déclarent pas encore (point 4 de
  la consigne). Candidats :
  - profondeur : 0,55 à 0,70 m, pas de 0,05 ;
  - largeur des modules : 0,30 à 0,90 m, pas de 0,15 ;
  - hauteur du plan de travail : figée par les meubles Archicad.
- **Styles et références.** Fait en partie en 0.5.3 : voir « Façades dessinées par Curiosity ». Les façades d'origine sont celles d'Archicad 27, sans style.
  - Les styles revival années 30, Art déco, japandi, bohème, années 50 et années 70 ne sont pas
    faits.
  - Il faudrait des façades et des poignées par style : briques `poignees` et `pieds-corniches`,
    à importer, pas à recopier.
- **Plinthe.** Elle n'est pas recalculée à part : chaque meuble Archicad porte la sienne.
- **Un remplacement qui change la largeur** (un meuble de 90 à la place de 60) n'est pas proposé.
  Seuls la même largeur, ou deux meubles qui la remplissent, le sont.
- **Commande dédiée.** Faite depuis : `CuriosityCuisine` (0.5.2).

## (c) Non vérifié

- **Rhino 7 (IronPython 2.7).** La syntaxe est vérifiée par `verif_py27.py`, mais rien n'a été
  lancé dans Rhino 7.
- **La liste de choix (`rs.ListBox`) et la fenêtre de réglages**, ouvertes à la main : les essais
  évitent les fenêtres modales et appellent directement les mêmes fonctions.
- **Le Ctrl+Z de l'utilisateur après la vraie commande Curiosity.** L'essai a reproduit
  l'enregistrement d'annulation de la commande, pas la commande elle-même.
- **Un tracé dessiné dans l'autre sens** (pièce à gauche), un tracé à plus de trois tronçons, et des
  angles qui ne sont pas droits.
- **Le rendu en Rendu ou en Arctique.** Les captures sont en Ombré.

## (d) Essais à la main

1. **Créer une cuisine.**
   - Tracez une polyligne en L au sol, dans le sens où la pièce est à droite : `Polyligne`, 0,0 →
     360,0 → 360,-240 (en cm), Entrée.
   - Laissez-la sélectionnée et lancez **Curiosity**.
   - Attendu : une cuisine en L sans aucune fenêtre (environ 14 s la première fois), et un résumé
     dans la ligne de commande avec les pièces et le triangle.
2. **Sélectionner un module.** Cliquez sur l'évier. Attendu : seul l'évier se sélectionne, et son nom
   est « Cuisine : Évier 60 cm (tronçon 1, module 3) ».
3. **Remplacer l'évier.**
   - Avec l'évier sélectionné, lancez **Curiosity** et choisissez « Évier : Évier Belfast (60 cm) ».
   - Attendu : l'évier est remplacé sur place, le plan de travail suit, la nouvelle pièce est
     sélectionnée.
4. **Annuler.** `Ctrl+Z` une fois : l'ancien évier revient, et tout le reste est identique.
5. **Couper un meuble en deux.**
   - Sélectionnez un meuble bas de 60, lancez **Curiosity**, puis « Deux meubles bas de 30 et 30 cm ».
   - Attendu : deux meubles de 30, avec deux meubles hauts de 30 au-dessus.
6. **Changer ce qu'il y a au-dessus.**
   - Sélectionnez les plaques, lancez **Curiosity**, puis « Au-dessus : Meuble haut ».
   - Attendu : la hotte est remplacée par un meuble haut.
7. **Changer les réglages de toute la cuisine.**
   - Sélectionnez une pièce, lancez **Curiosity**, puis « Réglages de toute la cuisine… ».
   - La fenêtre habituelle s'ouvre. Décochez « Meubles hauts », puis OK.
   - Attendu : la cuisine est régénérée sans hauts, en un seul Ctrl+Z.
8. **Vérifier les refus.**
   - Sélectionnez un arc, puis lancez **Curiosity**. Attendu : le refus expliqué dans la ligne de
     commande.
   - Même chose avec une ligne de 40 cm.
9. **Vérifier ce qui est gardé sur une pièce.** Sélectionnez une pièce et ouvrez
   `Propriétés > Attributs utilisateur`. Attendu : `Curiosity courbe` donne l'id de la polyligne, et
   `Curiosity position` donne la place du module.

## Références

- **Éléments.**
  - « Éléments de cuisine » et « Équipement ménager » de la bibliothèque Archicad 27 (CC BY 4.0,
    GRAPHISOFT) : meuble bas bloc, armoire murale, meuble d'angle, colonne, évier, tables de cuisson,
    hotte, lave-vaisselle, réfrigérateur.
  - Ils sont interprétés et assemblés par Curiosity.
- **Règles de composition.**
  - Le triangle de travail (évier, plaques, réfrigérateur) des études d'ergonomie de la cuisine.
  - Les recommandations professionnelles courantes : la somme des trois côtés va de 4 à 7,9 m, et
    les trois cuisines d'essai sont dans cette plage.
  - L'enchaînement évier – plan – cuisson le long d'un mur des cuisines rationnelles des années 20.

## Ajout du 06/12, 21 h 30 — modulateurs et remplacement qui change la largeur

- **Fusion de `origin/recette` (59a5e21).** Les réglages modulables sont déclarés (`spec["modulation"] = cibles`), avec leurs bornes et leur pas :
  - **Meubles bas de remplissage, Largeur** : 30 à 90 cm, pas de 15 cm, élément par élément le long du tracé. Les modules fixes (évier, plaques, électroménager, colonnes, modules épinglés) gardent leur place. Chaque course de remplissage est redécoupée, et le dernier meuble de la course prend le reste.
  - **Meubles hauts, Hauteur au-dessus du plan de travail** : 45 à 75 cm, pas de 5 cm, élément par élément.
  - **Cuisine** : profondeur de 55 à 70 cm par pas de 5 cm, épaisseur du plan de travail de 2 à 6 cm par pas de 1 cm. Ces deux réglages prennent une seule valeur pour toute la cuisine : celle du début du tracé.
  - La hauteur sous le plan de travail n'est pas proposée : les meubles Archicad la gardent à 90 cm.
- **Remplacement qui change la largeur.** Les choix d'un module proposent « Évier 80 cm au lieu de 60 (les voisins s'ajustent) ». Les largeurs disponibles par type :

  | Type | Largeurs |
  |---|---|
  | Meuble bas | 30, 45, 60, 75, 90 cm |
  | Évier | 60, 80, 90, 120 cm |
  | Plaques | 60, 75, 90 cm |
  | Lave-vaisselle | 45, 60 cm |
  | Colonne | 45, 60 cm |

  Quand le module s'élargit, la fileuse cède sa place en premier, puis les meubles de remplissage les plus proches se réduisent à une largeur standard ou sont retirés. Quand il rétrécit, le voisin contigu s'élargit, sinon un meuble standard est ajouté, puis une fileuse pour le jeu. Une largeur qui ne tient pas dans le tronçon n'est pas proposée. Le module changé reste sélectionné.
- **Tests.** `tools/test_cuisine.py` : 50 tests réussis, 0 échec. `tools/test_modulation.py` : OK. `tools/verif_py27.py` : OK.
- **Non vérifié dans Rhino.** Le script `tools/essai_cuisine_modulation.py` est prêt (cuisine en I de 6 m modulée, évier de 80 cm, mesures et capture), mais il n'a pas été lancé. L'onglet Modulation de la fenêtre de cuisine n'a pas été ouvert. La couleur, proposée d'office par l'onglet, n'est pas appliquée aux pièces de cuisine.
