# Journal des modifications

Les changements de Curiosity visibles par un utilisateur de Rhino : commandes, fenêtres, objets, corrections. Une entrée par version, la plus récente en premier.

Deux sortes de versions :
- **le plugin** (`0.3.0`…), installé et mis à jour par le Gestionnaire de paquets de Rhino ;
- **les données**, publiées dans les [versions du dépôt](https://github.com/hubbokobza-lab/curiosity/releases) et téléchargées seules par le plugin : `pieces-AAAA.MM.JJ` depuis la 0.5, `objets-AAAA.MM.JJ` (bibliothèque complète) pour la 0.4 et les précédentes.

Pour signaler une anomalie : h.bokobza@bouchaudarchitectes.com

## Plugin 0.5.9 (2 janvier 2027)

- **Mur-rideau, ouvrants** : une étoile après une taille (`10, 50*, 10`) la rend ouvrante ; là où une largeur et une hauteur étoilées se croisent, la case reçoit un châssis, une poignée et un jeu, autour du même panneau. À la française, à soufflet, à l'italienne ou fixe, à l'angle voulu. Le bloc choisi comme panneau n'est pas modifié. Un mur sans étoile ne change pas.
- **Façade**, nouveau départ du mur-rideau dans le catalogue : tuiles, plaques ou pierre agrafée, sans cadre. Les réglages utiles sont en tête : format, joint ou recouvrement, décalage, calage sur les baies, teintes alternées.
- **Mur-rideau, recouvrement** : chaque panneau couvre celui du dessous de la longueur voulue et s'incline pour reposer dessus. La taille saisie reste la partie vue. Pour un panneau plein ou un bloc du dessin, sur un mur plan.
- **Mur-rideau, calage sur les baies** : les tailles sont ajustées pour tomber juste aux bords des baies et du mur, dans une limite réglable. La fenêtre donne l'écart et les baies qui ne tombent pas juste.
- **Mur-rideau, blocs au bord** : un bloc dans une case découpée peut être coupé au contour au lieu d'être étiré. Un mur déjà posé ne change pas.
- **Mur-rideau, grands murs** : un mur de 10 000 petites pièces pleines suit sa surface sans rien demander (la limite était 3 000), et pèse moins de la moitié dans le fichier.
- **Fenêtre, petits bois** : un onglet partage chaque vantail en carreaux, en largeur et en hauteur, à rangs égaux ou de hauteurs choisies. Les barres suivent la forme (cintre, anse, rond, courbe libre) et s'alignent d'un vantail à l'autre. L'imposte et l'allège vitrées ont leur propre nombre. Aucun petit bois d'origine : les fenêtres déjà posées ne changent pas.
- **Fenêtre, ouvrant à guillotine** : un type de plus dans le menu de chaque compartiment. Le châssis du bas monte devant celui du haut, ou les deux coulissent ; l'ouverture dessinée se règle. Il faut deux côtés verticaux et un bas horizontal ; le haut peut être cintré. Note : [docs/generateur-fenetre.md](docs/generateur-fenetre.md).
- **Fenêtre, pilotage par script** : `curiosity.poser` et `curiosity.modifier` retiennent la taille et les ouvertures données en même temps que la forme ou le découpage.

## Plugin 0.5.8 (1er janvier 2027)

- **Mur-rideau, panneau en bloc fait d'un maillage** : ses bords suivent la case même sur une forte courbure. Un maillage à grandes faces y laissait un jour sous le cadre. Rouvrir les options et valider pour corriger un mur déjà posé.
- **Table, pied pris dans un bloc du dessin** : deux pieds qui se chevauchaient n'en font plus qu'un, à leur milieu. Le schéma des options dessine la vraie section du bloc, à sa taille, au lieu de petits carrés.

## Plugin 0.5.7 (1er janvier 2027)

- **Aide** : un bouton dans la palette et dans le catalogue, et la commande `CuriosityAide`, ouvrent le guide, les vidéos de démonstration ou la page des questions.
- **Palette ancrée en haut ou en bas** : tous les boutons tiennent sur la même rangée. Le catalogue, les mises à jour et l'aide passaient dessous, hors de vue.
- **Plateau de table** : sur un contour arrondi, le dessus et le dessous sont d'un seul tenant, sans lignes qui partent en éventail ; le maillage est fait de bandes de quadrilatères, à moins de 1 mm de la courbe. Une table déjà posée le prend quand on rouvre ses options et qu'on valide.
- **Tables** : un pied « Bloc massif », ou un pied pris dans un bloc du dessin, ne reçoit plus de ceinture en bois d'office (elle reste au choix). La largeur d'une place suit le siège choisi : sa largeur et 14 cm, au lieu de 60 cm pour tous. Les tables déjà posées ne changent pas.
- **Tableaux** : sur un mur, chaque cadre a sa propre image, sans répétition. La banque libre de droits compte plus de 230 images au lieu de 63. « Mon dossier d'images… » emploie les vôtres. Les cadres déjà posés gardent la leur.
- **Couleurs, finitions et tissus** : dans toutes les fenêtres d'options, chaque choix montre une pastille de sa couleur. Deux choix s'ajoutent partout : « Teinte libre… » (teinte, saturation, luminosité ou code hexadécimal) et « Image… » (une image du disque, à sa largeur réelle). Les laines du tapis ont la teinte libre, pas l'image. Un objet déjà posé garde son aspect. Note : [docs/teintes.md](docs/teintes.md).
- **Garde-corps en ferronnerie** : la teinte du fer se choisit ; il reste noir par défaut.
- **Parterre** : les places qui voient mal la scène, derrière un poteau ou un angle de mur, sont retirées. La part de scène à voir se règle, la case se décoche. Les parterres déjà posés gardent leurs places.
- **Mur-rideau, panneau en bloc du dessin** : il prend la forme exacte de sa case sur un mur courbe, vrillé ou en biais. Il dépassait ou laissait un vide dans les angles.
- **Coussins** : ils suivent la banquette ou le meuble qui les porte quand on le déplace, le tourne ou l'allonge.
- **Végétation, dispositions, parterre** : une copie sans son contour ne bouge plus quand l'original est modifié, déplacé ou effacé.
- **Escalier** : en épingle, quand l'échappée manque, l'outil le signale au lieu de s'arrêter sur une erreur.

## Plugin 0.5.6 (1er janvier 2027, essai seulement : contenue dans la 0.5.7)

- **Des calculs bien plus courts**, pour les mêmes formes. Mesuré dans Rhino 9 sur Mac, avant puis après : garde-corps en ferronnerie sur une courbe de 8 m, 5,7 s puis 0,9 s ; moulure à ornement répété sur 7,70 m et six angles, 10,5 s puis 2,1 s ; banquette faite d'un bloc répété, 4,1 s puis 1,2 s ; coussin, 4,0 s puis 0,8 s ; rideau qui traîne, 5,7 s puis 2,5 s ; rideau retenu par une embrasse, 11,8 s puis 3,2 s. Les plus gros gains suivants : rideau courbe de 5 m qui traîne, 83 s puis 13 s ; tapis posés les uns sur les autres, 5,5 s puis 1,9 s.
- **Moulure et banquette** : valider après l'aperçu, ou rouvrir les options, ne recalcule plus les motifs s'ils n'ont pas changé.

## Plugin 0.5.5 (31 décembre 2026)

- **Profil** (nouvel outil) : on compose un balustre, un poteau, un pied de table ou une moulure en empilant des éléments (dé, tore, gorge, poire, fût…), ou d'après une courbe dessinée. Les points de l'élévation se tirent à la souris. « Enregistrer comme bloc » propose la pièce au garde-corps, aux pieds de meuble et à la moulure ; un balustre plus haut garde ses dés. Note : [docs/generateur-profil.md](docs/generateur-profil.md).
- **Céramiques et verres** (nouvel outil) : 22 pièces creuses réglables (vases, vaisselle, bougeoir, pied de lampe, verres), en terre, en émail ou en verre, avec anse, bec, couvercle, coulure et légères irrégularités. Elles se posent en un point ou par une disposition. Note : [docs/generateur-ceramiques.md](docs/generateur-ceramiques.md).
- **Garde-corps en ferronnerie** : quatorze motifs (arceaux, ogives, anneaux, volutes, cœurs, lyres, losanges, barreaux ondulés ou torsadés…) répétés dans chaque travée, avec frises haute et basse, ou un module dessiné par vous. Le motif suit la courbe et la pente ; ses vides sont mesurés et comparés à la norme. Note : [docs/generateur-ferronnerie.md](docs/generateur-ferronnerie.md).
- **Palette** : Profil et Céramiques ont leur démonstration animée au survol, comme les quinze autres outils.

## Plugin 0.5.4 (31 décembre 2026, essai seulement : contenue dans la 0.5.5)

- **On part de ce qu'on a dessiné.** Lancer `Curiosity` avec une courbe, un rectangle, une surface, un mur ou des points sélectionnés ouvre le catalogue sur « Avec cette courbe » : huit propositions au plus, une par outil, seulement ce qui peut s'y poser. Un clic pose l'outil. Si un outil est écarté pour une raison simple (courbe trop courte, pas à plat), une ligne le dit ; si rien ne convient, la page dit pourquoi et quoi dessiner. « Tout le catalogue » reste à un clic. Sans sélection, rien ne change.
- **Annuler.** Quand un objet suit sa courbe (escalier, garde-corps, cuisine, banquette, moulure, table, cadre, mur-rideau, végétation, dispositions, tapis, coussin, rideau), un seul Ctrl+Z rend la courbe et l'objet, un seul Ctrl+Maj+Z les refait, sans rien recalculer. Un objet pouvait rester en double, ou seul après avoir annulé sa pose.
- **Copier.** Un objet copié avec sa courbe suit la courbe copiée ; copié seul, il reste où il est. Avant, retoucher la courbe ramenait toutes les copies sur l'original.
- **Végétation : l'emprise d'abord.** « Végétation dans une emprise » ouvre le catalogue des plantes : on dessine une courbe fermée, arbres, arbustes et plantes se répartissent dedans.
- **Végétation, dispositions et parterre suivent leur contour.** Tirer un point, déplacer ou tourner la courbe refait l'objet avec ses réglages, sans redistribuer les plantes : celles qui sont encore dedans restent en place, et une espèce trop large pour le premier contour arrive quand on l'agrandit. Une forme impossible laisse l'objet comme il est et dit pourquoi. Un objet posé avant suit dès qu'on rouvre et valide ses options.
- **Éléments d'une disposition : les familles se replient.** Un clic sur leur nom les ouvre ou les ferme, « Tout replier » les ferme toutes ; repliée, une famille dit combien d'éléments elle a et combien sont cochés.
- **Rhino 7 n'est plus pris en charge.** Curiosity n'y fonctionne pas : le paquet s'adresse désormais à Rhino 8 et 9, et Rhino 7 ne le proposera plus.
- **La palette montre ce que fait chaque outil.** Laisser la souris une demi-seconde sur un bouton ouvre une petite démonstration animée : la courbe tracée, l'objet posé dessus, refait quand on tire un point, puis changé de type. Les quinze outils en ont une. Clic droit sur la palette, « Démonstrations au survol », pour les couper.
- **Rideau** (nouvel outil) : une surface verticale, plane ou courbe, découpée ou non, devient un rideau plissé pendu à sa tringle ; on désigne ensuite le sol. Cinq tissus, six têtes, ampleur, un ou deux vantaux plus ou moins tirés, doublure, tringle ou rail. Le rideau suit sa surface. Trop long, il traîne : le tissu se casse et s'étale au sol, par simulation. Avec une embrasse, un rectangle horizontal devient la corde qui le serre, accrochée à un point du mur ; la tête reste fixe ou coulisse, plus librement sur un rail que sur une tringle. Note : [docs/generateur-rideau.md](docs/generateur-rideau.md).

### Fenêtre

Posé par script et vu dans Rhino 9 (Mac) le 31/12/2026. Pas essayé à la main, ni dans Rhino 8, ni sous Windows.

- **L'encadrement tient dans la baie.** Son bord extérieur est la courbe dessinée, et sa largeur est prise vers l'intérieur : le châssis se réduit d'autant, le trou dans le mur ne change pas. Le débord sur le mur reste réglable.
- **« Autour de la baie »** garde l'ancien placement, au choix dans l'onglet « Autour ». Une fenêtre déjà posée ne change pas de forme.
- Une baie trop petite pour la largeur demandée est refusée, avec la largeur possible.
- **Plus de jour autour des ouvrants.** Le dormant recouvre le vantail de 12 mm sur tout le tour ; on voyait au travers par un jeu de 6 mm. Une fenêtre déjà posée est corrigée quand elle est refaite.

### Mur-rideau et boiseries

Posé par script et vu dans Rhino 9 (Mac) le 31/12/2026. Pas essayé à la main, ni dans Rhino 8, ni sous Windows.

- **Le mur suit sa surface.** Tirer un point, déplacer, tourner, étirer ou plier la surface, ou le volume dont il suit une face : le mur est refait avec ses réglages. Ctrl+Z ramène la surface, et le mur avec elle.
- **Les cases réglées à la main gardent leur rang**, compté depuis la gauche et le bas. Si la surface raccourcit, une case sans travée disparaît ; elle revient quand la surface rallonge.
- **Une forme impossible ne casse rien** : le mur reste tel quel et une ligne dit pourquoi. Il se refait dès que la surface redevient bonne. Échap pendant le calcul garde aussi l'ancien mur.
- **Un mur copié devient un mur à part.** Copié avec sa surface, il suit la sienne après une ouverture de ses options ou la commande `CuriosityRegenerer`.
- Un mur posé avant cette version ne bouge pas ; il suit sa surface une fois ses options ouvertes et validées.
- **Une surface libre, tirée dans l'espace**, vrillée ou penchée, donne le même mur qu'une pose neuve sur la forme obtenue. Avec les réglages d'origine, cadres et vitrages sont cintrés.
- **« Colorer les panneaux selon leur écart de planéité » est éteint d'origine.** L'option reste dans la fenêtre ; un mur déjà posé garde son réglage. Elle ne sert qu'aux facettes planes : un vitrage cintré n'a jamais été coloré.
- **Loin de l'origine, plus d'attente.** À 130 m de l'origine, un mur ondulé de 6 x 3 m demandait 48 secondes ; il en demande une, comme à l'origine. La correction est dans le maillage commun à tous les outils ; seul le mur-rideau a été mesuré.

### Coussins

- **Un outil nouveau, « Coussins »** : on dessine une ou plusieurs formes fermées à plat (carré, rond, haricot) ou des surfaces planes, on désigne ce qui les reçoit (canapé, banquette, bloc, sol), et chaque forme devient un coussin cousu, gonflé, tombé sur son support. Une forme dressée contre un dossier donne un coussin adossé. Les coussins se posent aussi les uns sur les autres.
- **Un coussin après l'autre**, affiché dès qu'il est prêt ; Échap arrête et garde ceux qui sont finis. Environ 2, 6 ou 10 secondes par coussin selon la finesse.
- Gonflage, fermeté, épaisseur, fronces, plis de coin, passepoil, bouton ou capiton, matière de chaque face. Changer une matière ne relance pas le calcul.
- Vu dans Rhino 9 (Mac), posé par script. La fenêtre et la désignation à la souris n'ont pas été essayées à la main ; ni Rhino 8, ni Windows.

### Tapis (nouveau)

Posé par script et vu dans Rhino 9 (Mac) le 31/12/2026 ; rien n'est essayé à la main, ni dans Rhino 8, ni sous Windows.

- **Un tapis d'après n'importe quelle image**, ou l'un des 16 modèles dessinés par Curiosity ; rectangle, ovale, rond ou courbe fermée quelconque.
- **Une surface dessinée devient un tapis**, trous et découpes compris ; si elle ondule doucement, il la suit.
- **Motifs réglables** : uni, damier, rayures, losanges, chevrons, cercles, filets, avec les rythmes, décalages et alternances du mur-rideau.
- **Ras, tissé, bouclé ou à vrais poils**, avec franges nouées ou libres. Le nombre de faces et le temps sont annoncés avant le calcul.
- **Tapis superposés** : de 2 à 6 tapis qui se chevauchent, avec leurs épaisseurs. Un tapis posé sur un autre se met dessus de lui-même.
- Commande `CuriosityTapis` et bouton « Tapis » de la palette.

### Cuisine

Posé par script et vu dans Rhino 9 (Mac) le 31/12/2026 ; pas essayé à la main, ni dans Rhino 8, ni sous Windows.

- **Contre un mur, la cuisine suit sa courbe**, comme l'îlot : on tire un point, on déplace, on tourne, elle se refait en moins de 0,2 seconde.
- **Vos choix restent** : évier, plaques, réfrigérateur, façades, modules et blocs choisis gardent leur largeur et leur place relative ; les meubles bas entre eux s'ajoutent, s'élargissent ou se retirent. Ramener la courbe rend la cuisine d'avant.
- Un mur trop court pour les appareils est refusé, avec la longueur qu'il faut ; la cuisine ne bouge pas.
- Une copie devient une cuisine à part : la régler ne change plus l'original.
- Une cuisine posée avant cette version ne bouge pas ; valider ses options la relie à sa courbe.

### Moulure, table, cadre et banquette

Posé par script et vu dans Rhino 9 (Mac) le 31/12/2026. Pas essayé à la main, ni dans Rhino 8, ni sous Windows.

- **La table suit son contour.** Un point tiré, le contour déplacé ou agrandi : plateau, pieds et sièges se refont avec leurs réglages.
- **Corniche, plinthe et cimaise suivent leur courbe**, du même côté du mur, onglets recalculés. Le cadre suit aussi son rectangle. Un seul Ctrl+Z rend la courbe et l'objet.
- **La banquette suit sa courbe** : l'assise reste du même côté, les travées et les angles se recalculent.
- Un objet posé avant cette version ne bouge pas ; il suit sa courbe une fois ses options ouvertes et validées.
- Des coussins posés sur une banquette ne la suivent pas : les refaire par leurs options.

## Plugin 0.5.3 (30 décembre 2026)

Posé par script et vu dans Rhino 9 (Mac) le 30/12/2026. Les fenêtres n'ont été ouvertes et manipulées que par script, hors de Rhino ; rien n'est essayé à la main, ni dans Rhino 7 et 8, ni sous Windows.

### Pieds de meuble

- **Le plateau est dessiné.** Un nouvel onglet « Plateau » : le plateau suit le contour désigné, avec son épaisseur (3 cm par défaut) et un débord au-delà du contour. « Aucun » le retire. Sous un contour rectangulaire, le rayon des angles en plan se règle, jusqu'au bout arrondi.
- **Profil du chant, choisi en images** : droit, arrondi (rayon réglable, jusqu'au demi-rond), quart-de-rond, biseauté (dessus, dessous ou les deux ; taille et angle réglables), aminci par dessous (le plateau paraît fin).
- **La hauteur réglée est celle du dessus du plateau** : les pieds sont raccourcis de son épaisseur, le sol ne bouge pas. Il reste toujours au moins 3 cm de pied.
- **Des sièges autour de la table.** Un nouvel onglet « Assises », sur « Aucun » au départ : une chaise, un fauteuil, un tabouret ou un banc de Curiosity, ou n'importe quel bloc du dessin, réparti autour du plateau et tourné vers la table. Plateau à angles : côté par côté, le nombre calculé d'après une place de 60 cm (réglable) ou fixé pour chaque côté, 0 laissant un côté vide contre un mur ; sièges en bout ou non. Plateau rond, ovale ou libre : à intervalles égaux, nombre automatique ou choisi. Recul du siège (glissé dessous ou tiré), un siège sur deux tiré. Un siège qui tomberait sur un pied de la table est glissé ou reculé, et c'est dit. Le plan coté de l'onglet montre la table et ses sièges ; « Mettre à jour depuis le bloc » suit un siège dessiné par vous. Choisir un siège porte à 74 cm une table restée à la hauteur d'un pied de meuble.
- **Matière au rendu** : pieds, ceinture et plateau sont rendus de leur couleur ; ils sortaient en blanc.
- **Matière du plateau à part de celle des pieds** : chêne, noyer, orme, laque noire ou blanche, marbre clair, pierre sombre, ou une teinte au choix.
- Le schéma de la fenêtre cote l'épaisseur et le débord ; le plateau passe en bleu dans l'aperçu quand on le règle. Le plateau est un maillage en quadrilatères.
- Un piètement déjà posé reste sans plateau ; rouvrir ses options permet de l'ajouter.

### Moulure

- **Le motif principal se choisit dans la fenêtre, avec les autres.** Quatre lignes de même forme, dans l'ordre : motif principal, motif d'angle, motif de début, motif de fin. Pour chacune, « Choisir un bloc… » propose un bloc du dessin, une géométrie à désigner après OK, ou « Aucun » ; le motif principal propose en plus les douze profils prédéfinis et le profil dessiné. Un bloc choisi comme motif principal est répété le long du tracé, au pas et avec l'ajustement réglés dessous (étirer, espacer, couper). Jusqu'ici le motif principal ne se changeait que par les images du haut de la fenêtre, sous le nom « Forme », et le bloc répété ne pouvait plus être changé une fois la moulure posée.
- **Début et fin séparés** : un motif différent à chaque bout, ou à un seul. Le motif de fin est posé tel que dessiné, celui de début en miroir.
- **« Aucun » motif principal** : les motifs d'angle et de bout seuls.
- Une moulure déjà posée garde son aspect ; son motif de bout devient son motif de début et son motif de fin.

### Cuisine

Vérifié par calcul et par script hors de Rhino. Façades, prises de main, îlot, retombée, arrondis, teintes, fil du bois, évier sous plan, angle de transition, table de cuisson, joues, image du plan, hottes et îlots sur courbe ont été vus dans Rhino 9 sur Mac (30/12/2026), posés par script ; la fenêtre d'options n'y a **pas encore** été ouverte. Rien n'a été essayé dans Rhino 7 et 8, ni sous Windows.

- **Façades et prises de main au choix.** Les meubles bas, hauts, d'angle et les colonnes sont désormais dessinés par Curiosity, et non plus tirés de la bibliothèque d'Archicad. Un nouvel onglet « Façades » règle toute la cuisine, chaque modèle avec son image :
  - façades : lisse, panneaux entre montants, à cadre fin, à cadre, cannelée, à tasseaux ;
  - prise de main : aucune (pousse-lâche), gorge filante, prise de main en chant, poignée incrustée ronde ou oblongue (fraisée dans la façade, avec ou sans cuvette de métal), lèvre en bois filante, patte en chant haut, bouton, barre fine. Une prise de main qui ne va pas avec la façade choisie est remplacée (pas de poignée incrustée dans des cannelures). Les meubles hauts n'ont pas de poignée rapportée : la porte descend sous le caisson ;
  - meubles bas : portes, trois tiroirs, deux grands tiroirs, un tiroir et une porte, niche ouverte. Un meuble se règle à part : le sélectionner, lancer Curiosity, « Façade : … ».
- **Teintes et matières** des façades (neuf laques, chêne clair, chêne, noyer, inox), des prises de main (comme les façades, laiton, inox, noir), du plan de travail et de la crédence (pierres, marbres, travertin, béton ciré, inox, bois, stratifié), avec leur matériau de rendu.
- **Hauteurs réglables** : la hauteur sous le plan de travail agit enfin (elle était figée à 90 cm par les meubles de la bibliothèque) ; hauteur de la plinthe (0 : meubles jusqu'au sol), hauteur et profondeur des meubles hauts. Les colonnes s'alignent sur le dessus des meubles hauts.
- **Nouveaux éléments** : colonne avec four, lave-vaisselle derrière une façade, étagère à la place d'un meuble haut, joue en bout de linéaire (le plan de travail la recouvre).
- **Îlot de cuisine d'après n'importe quelle courbe**, nouvelle entrée du sélecteur. Vu dans Rhino 9 sur Mac, posé par script, sur huit courbes ; la fenêtre d'options n'y a pas encore été ouverte.
  - courbe fermée (rectangle, L, trapèze, cercle, ovale, haricot, contour libre) : c'est le bord du plan de travail ; courbe ouverte (droite, arc, S) : c'est l'axe de l'îlot, de la largeur voulue ;
  - meubles, façades et plinthe suivent la courbe en retrait du plan, cintrés là où elle tourne. Une pièce pleine prend la place d'un meuble qui ne pourrait pas s'ouvrir : pointe, courbe trop serrée, îlot trop étroit ;
  - au choix : les côtés qui ont des meubles, le devant, le côté repas et son débord, plaque, évier ou les deux. Un appareil qui ne tient pas n'est pas posé, et la fenêtre le dit ;
  - l'îlot est refait quand sa courbe change ; une copie garde sa place. Une forme impossible (contour qui se recoupe, trop petite, trop étroite) est refusée avec la raison, sans toucher à l'îlot déjà posé.
- **Îlot droit** : dans les réglages d'une cuisine, sur une ligne droite, un linéaire libre sans mur, avec plaques, évier ou rien. Son dos est habillé comme les façades, d'un panneau lisse ou de la matière du plan, ou reçoit une seconde rangée de meubles ; le plan déborde à l'arrière pour des assises, de la profondeur voulue.
- **Retombée du plan de travail jusqu'au sol**, au début, à la fin ou aux deux bouts, contre un mur ou en îlot : même épaisseur, même matière, coupe d'onglet.
- **Arrondis**, à rayon réglable : bouts du plan de travail, angle supérieur de la crédence, meuble bas en bout de linéaire et meubles d'angle à façades cintrées. Le plan et la plinthe suivent.
- **Une façade et une teinte par groupe** : meubles hauts et colonnes peuvent quitter celles des meubles bas, qu'ils suivent par défaut. Un îlot, posé à part, a ses propres réglages.
- **Fil du bois** : il suit le plus grand côté de chaque morceau, vertical sur les montants, les joues et les colonnes, horizontal sur les traverses, les plinthes, les lèvres et les plans. Sur les façades il se règle, vertical ou horizontal, et se continue de l'une à l'autre. Placages de chêne clair, de chêne et de noyer redessinés à l'échelle réelle, noyer plus sombre.
- **Évier sous plan** : cuve en inox accrochée sous le plan, avec bonde et mitigeur, au choix à la place de l'évier posé.
- **Angle de transition.** Quand la courbe fait un angle, une pièce pleine, sans porte ni tiroir, relie les deux linéaires, à tout angle, rentrant ou sortant, meubles hauts compris. Elle remplace le meuble d'angle dans les cuisines nouvelles ; le meuble de rangement reste au choix pour les angles droits rentrants (onglet « Angles et bouts »).
  - angle rentrant : deux fileurs assez larges pour qu'une porte ou un tiroir voisin s'ouvre sans heurter l'autre côté, poignée comprise ; largeur minimale réglable ;
  - angle sortant, resté ouvert jusqu'ici : un panneau ferme le coin, à arête vive, en pan coupé ou arrondi ; le plan de travail suit ;
  - façade, teinte, plinthe, gorge et lèvre filent d'un linéaire à l'autre. Un segment trop court pour un meuble est fermé par un fileur, et la fenêtre le dit.
- **Table de cuisson** en verre noir, dessinée par Curiosity, posée sur le plan avec sa découpe. Celle de la bibliothèque, noyée dans le plan, ne montrait que ses foyers et dépassait dessous.
- **Joues** : une cuisine nouvelle a une joue jusqu'au sol à chaque bout, dans la façade des meubles ; « Sans joue, contre un mur » les retire. Elles s'ajoutent à la longueur du tracé (2 cm par bout). Les côtés des colonnes et des meubles hauts prennent aussi la teinte des façades.
- **Image du plan de travail** à l'échelle vraie sur toutes les faces, continue sur les chants et dans la retombée, pour les pierres comme pour le bois : elle était étirée sur chaque face.
- **Plan de travail en bois à angles** : une pièce par mur, coupée d'onglet à l'angle, le fil dans la longueur de chaque mur. Les plans de pierre restent d'un seul morceau.
- **Cinq hottes au choix**, en images dans l'onglet « Électroménager » : contre un mur, voile d'enduit, coffre plein dans la matière des façades, tablette aspirante dans celle du plan, ou aspiration dans le plan de travail ; en îlot, coupole ou aspiration dans le plan. Matière, largeur et hauteur au-dessus du plan réglables ; avec la hauteur sous plafond, la hotte ou son conduit y monte. Les 65 cm proposés sont l'usage des notices : suivre celle de l'appareil. La hotte encastrée reste le choix de départ.
- **Sans hotte** : contre un mur aussi, la hotte peut être retirée ; les meubles hauts passent alors sans interruption au-dessus de la plaque.
- **Hotte encastrée fermée au-dessus** : un meuble haut raccourci, aligné sur ses voisins en haut et en façade, cache le corps de la hotte ; elle pendait seule entre deux meubles. Une cuisine déjà posée ne change pas.
- La première cuisine d'une séance n'attend plus la lecture des meubles d'Archicad ; évier posé, hotte encastrée et réfrigérateur posé restent ceux de la bibliothèque.
- **Une cuisine déjà posée garde ses meubles et ses coins d'origine**, y compris quand on remplace un de ses modules. Dans ses réglages, « Façades » est sur « De la bibliothèque » : choisir un autre modèle la redessine.

### Mur-rideau et boiseries

Posé et regardé dans Rhino 9 (Mac), en Ombré et en Rendu, par script ; les fenêtres n'ont pas été manipulées à la main. Un mur déjà posé ne change pas tant qu'on ne le rouvre pas.

- Corrigé — **« Sens » semblait ne rien faire** : il tournait la trame à la pose, mais ni l'aperçu ni le schéma de la fenêtre ne bougeaient. Il s'appelle maintenant « Pose de la trame » (debout : montants verticaux ; couchée : montants horizontaux) et la fenêtre le suit, comme elle suit « Inverser la face extérieure ».
- **Deux décalages au lieu d'un** : un rang sur deux en u, une travée sur deux en v, chacun de 1/2, 1/3, 1/4 ou d'une valeur libre. Montants, traverses et panneaux suivent, les panneaux de rive sont recoupés. Les deux ensemble donnent un appareillage croisé : aucun joint ne file d'un bord à l'autre et chaque panneau reste un rectangle. L'ancien décalage « sur n rangs » devient, à la réouverture, 1/n sur un rang sur deux.
- **L'onglet « Variation » disparaît.** À la place, dans l'onglet Trame : un **rythme** pour les largeurs et un pour les hauteurs (régulier, alterné, progressif, aléatoire avec son tirage et ses limites, ou des proportions comme 1, 2, 1), avec une largeur que les travées ne passent jamais, et l'**alternance des panneaux** (suite de deux ou trois types qui se répète d'une travée à l'autre, d'un rang à l'autre ou en damier ; vitrage, panneau plein, bloc du dessin ou vide). Un tirage aléatoire reste le même quand on change un autre réglage ; le bouton « Un autre tirage » en essaie un nouveau. Un mur posé avec une ancienne variation la garde jusqu'à ce qu'on valide sa fenêtre ; il revient alors à ses composants d'origine.
- **Matières, dans l'onglet Finitions**, choisies par pastilles : profils en aluminium naturel, bronze ou noir, en acier, laqués (six teintes ou une couleur libre), en chêne ou en noyer avec le fil dans la longueur de chaque profil ; vitrages en verre clair, extra-clair, fumé, réfléchissant ou dépoli, sur le calque « Curiosity vitrage » ; panneaux pleins en laque, aluminium, bois ou pierre. Un mur neuf est en aluminium et en verre clair, des boiseries neuves sont en chêne. Les blocs du dessin gardent leurs propres matières.
- **Panneau plein** : une plaque au nu du verre, prise dans la trame, de 4 cm par défaut ; épaisseur et retrait se règlent. Il suit aussi une surface courbe.
- Corrigé — **boiseries posées en coffres de 60 cm.** Leur panneau était le « Panneau Boîte » de la bibliothèque, qui est une vitrine saillante. Les boiseries sont maintenant des panneaux pleins de 19 mm, séparés par un joint creux de 6 mm réglable, dans un cadre de bord. Le joint laisse voir le mur derrière. Pour un lambris à cadres, remettre « Par défaut » à Montant et à Traverse. Des boiseries déjà posées ne changent pas : choisir « Panneau plein » dans leurs options, ou les reposer. Dans la liste des composants, l'ancien panneau s'appelle « Vitrine saillante (60 cm) ».

### Garde-corps

- Corrigé — **garde-corps en facettes droites qui se refermait sur une courbe ouverte.** Pour certaines longueurs de tracé, le dernier poteau se posait au départ au lieu de l'arrivée, et un panneau (ou une file de barreaux) traversait d'un bout à l'autre ; le type Lisses y perdait seulement son poteau d'arrivée. Cela touchait environ un tracé sur vingt, des quatre types. Un garde-corps qui suit une vraie courbe n'était pas concerné. Pour réparer un garde-corps déjà posé, rouvrir ses options et valider. Vérifié par script hors de Rhino, pas encore vu dans Rhino.
- Corrigé — **garde-corps en facettes droites : barreaux et panneaux à côté de la main courante.** Sur une courbe, la main courante et les lisses suivaient la courbe alors que le reste allait droit d'un poteau à l'autre (une dizaine de centimètres d'écart sur un arc de 2,2 m de rayon). Tout va maintenant droit d'un poteau à l'autre. Un garde-corps posé avant la 0.5.2 garde son aspect.
- **Panneaux en verre** : le même verre que le mur-rideau, au choix dans l'onglet Éléments, sur le même calque. Un garde-corps neuf a un verre clair ; un garde-corps déjà posé garde sa teinte. Vu dans Rhino 9 (Mac), pose par script.

### Fenêtre d'après une courbe (nouvel outil)

- **N'importe quelle courbe fermée posée sur un mur devient une fenêtre** : rond, goutte, galet, contour à creux. Le mur, droit ou
  courbe, est percé sur toute son épaisseur ; si la courbe change, la fenêtre est refaite. Sans courbe, sept formes prêtes.
- **L'outil cherche ce qui peut s'ouvrir** : battant s'il y a un côté droit vertical, soufflet s'il est en bas, sinon pivotant ou basculant, sinon un
  rectangle ouvrant inscrit avec des fixes autour, sinon fixe. Un ouvrant qui toucherait son dormant en tournant est refusé.
- Découpage en images : « Fixe » (un seul vitrage) s'obtient d'un clic ; le rectangle ouvrant est tenu par le moins de barres possible.
- Onglet « Ouvrants » : on clique un compartiment dans l'élévation ; une ouverture impossible est grisée, avec sa raison.
- **Mur courbe** : châssis plan (ouvrable) ou qui suit le mur (fixe) ; percement parallèle à l'axe ou perpendiculaire au mur.
- Il ne demande plus la bibliothèque FRA-SUI. Les fenêtres déjà posées gardent leur moteur et restent modifiables.
- Vérifié dans Rhino 9 (Mac) par script : 20 fenêtres posées, mur droit et mur de 6 m de rayon, murs percés restés des volumes fermés, courbe
  changée après la pose, verre en mode Rendu. **Pas encore manipulé à la main** : désignation de la courbe, fenêtre d'options ; ni Rhino 7 et 8,
  ni Windows.
- **Bois** : chêne clair, chêne, noyer ou bois peint, avec le fil dans la longueur de chaque pièce, le long de la courbe pour un cadre cintré. La
  matière côté rue peut être différente de celle de la pièce. Teinte libre partout.
- **Parois du trou** : comme le mur (par défaut), enduit, pierre, bois, métal, teinte libre ; le reste du mur ne change pas.
- **Angle d'embrasure**, côté pièce et côté rue, sur toutes les formes, avec appui horizontal ou non.
- **Encadrement** dedans, dehors ou des deux côtés : largeur, débord, matière ; il suit la courbe, le mur courbe et l'embrasure.
  Sous un rond ou une goutte, sans bavette, il fait tout le tour et en tient lieu ; sous un bas droit, il s'arrête sur la bavette sans la traverser.
- **Imposte et allège vitrées**, en plus de la dimension de la fenêtre : le trou s'agrandit d'autant. Autour d'un rond ou d'une goutte, elles remplissent le
  rectangle jusqu'à la courbe. Une allège vitrée affiche un rappel : protection contre la chute et vitrage de sécurité à vérifier.
- Un réglage qui ferait sortir la baie du mur, ou la ferait se recouper, est refusé avec sa raison. Une fenêtre déjà posée ne change pas toute seule.
- Ces cinq points sont posés par script et vus dans Rhino 9 (Mac), en Ombré et en Rendu : 13 fenêtres, murs droits et mur de 6 m de rayon. Le Ctrl+Z
  unique est vérifié hors de Rhino ; la fenêtre d'options, par script seulement. **Rien n'est encore manipulé à la main.**
- La face du mur qui porte la courbe est prise pour la façade. **« Retourner »**, dans les options, échange intérieur et extérieur sans déplacer la
  fenêtre ni le trou ; une coupe en plan montre les deux côtés. Vu dans Rhino 9, sauf le bouton lui-même.
- **Bavette** sur tout bas horizontal (rectangle, cintre, anse, contour libre à base plate), avec son débord et sa matière. Vu dans Rhino 9.
- **La courbe suit la fenêtre** : déplacée, elle emmène sa courbe ; copiée, elle reçoit la sienne. **Un seul Ctrl+Z** défait un geste et le trou refait
  derrière lui, un seul Ctrl+Y les remet ; cela vaut aussi pour les fenêtres déjà posées. Dans un fichier rouvert, le trou suit dès le premier
  mouvement, sans relancer l'outil. Vérifié hors de Rhino avec sa vraie annulation, **pas au clavier**.
- **Attention** : ouvert et modifié avec un plugin plus ancien, un fichier qui contient ces fenêtres voit leurs trous rebouchés ; la 0.5.3 les reperce.

### Fenêtre dans un mur (fenêtres déjà posées)

- **Anse de panier corrigée, aperçu et objet posé.** L'aperçu coupait les angles et traçait des diagonales. La fenêtre posée
  était fausse aussi : hauteur des côtés ignorée, vitre arrêtée à mi-hauteur sur un vantail. Les deux suivent maintenant le
  même arc à trois centres, du plus plat au plein cintre, et l'arc posé est plus lisse. Une fenêtre déjà posée se corrige quand
  on rouvre ses options et qu'on valide.
- L'arc ne descend plus sous la flèche que le battant peut suivre (environ 15 cm pour 1,20 m de large et un cadre de 6 cm).
- Toutes les formes : le réglage « Largeur du cadre » vaut aussi en haut et en bas, et les montants restent à leur place quand
  on le change. Une fenêtre rectangulaire a donc 6 cm de cadre en haut, au lieu de 7.
- **Sens d'ouverture lisible.** L'aperçu dessine les paumelles sur le montant du dormant, à la pointe du triangle, et le triangle
  de bascule d'un oscillo-battant. Une croisée sans meneau n'y a plus qu'une poignée, comme l'objet posé.
- Objet posé : l'anse de panier n'avait pas de poignée ; avec une tête en pente à droite et trois vantaux, celui du milieu
  s'ouvrait à l'envers. Un vantail en anse de panier fait au moins 22 cm de large, sinon il était posé fixe.
- **Baie nette.** Le trou est coupé par un seul volume sur toute l'épaisseur, plus la place de l'appui, avec une face par côté :
  tableaux, linteau et appui plans, arcs vrais. Avant, ses côtés formaient une seule face pliée, ombrée en arrondi aux angles.
- Dans un mur courbe, le trou va jusqu'au bout de l'épaisseur au droit des tableaux.
- **Matières.** Nouvel onglet : vitrage (clair, extra-clair, fumé, dépoli, réfléchissant, miroir), cadre et appui extérieur (laqués, acier, aluminium
  anodisé, PVC). Le vitrage est un vrai verre au rendu, transparent, et il est rangé sur le calque « Curiosity vitrage ». Avant, la
  fenêtre n'avait que des couleurs, et une vitre opaque. Le bois n'y est pas encore. Une fenêtre déjà posée ne change pas tant
  qu'on ne valide pas ses options.
- Vérifié par script sur 146 réglages, 72 baies et 12 murs courbes (`tools/test_baie.py`), sans Rhino ; pas encore vu dans Rhino.

### Escalier

- **Schéma de l'onglet « Marches » : l'élévation d'un perron n'est plus en dents de scie.** Dans la 0.5.2, la sous-face était une droite tirée du haut de l'escalier jusqu'à son pied : elle recoupait les marches dès qu'il y en avait moins d'une douzaine (un perron, un escalier de quelques marches), et le dessin se déchirait en triangles. L'élévation est maintenant celle des marches calculées, à l'échelle : un perron et un massif sont pleins jusqu'au sol, avec leur palier ; les autres escaliers ont une sous-face qui suit les marches, et un palier intermédiaire se voit. La cote A va du sol au dessus de la dernière marche. Le détail d'une marche (cotes C et D) est plein lui aussi pour un perron et un massif. Vérifié hors de Rhino pour toutes les formes, toutes les constructions et de 2 à 30 hauteurs (`tools/test_escalier_schema.py`) ; pas encore vu dans Rhino.
- **Un palier vient de lui-même quand une volée dépasse 25 marches** en ERP, en ERP existant et dans les lieux de travail (règlement ERP, CO 55 ; code du travail, R. 4216-12). Dès que la hauteur à franchir, le nombre de marches ou l'usage choisi donne plus de 25 marches de suite, l'escalier droit devient « droit avec palier intermédiaire », marches réparties par moitié ; un escalier qui a déjà un palier mal placé voit ses marches réparties. La fenêtre le dit. On peut revenir à l'escalier droit : il est gardé, et l'onglet « Règlement » le marque « À revoir » avec le nombre de marches de la volée et la source, comme avant. En habitation, aucun texte ne limite la volée : rien ne change, le conseil au-delà de 25 marches reste. Aucun texte lu ne limite le nombre total de marches. Au-delà de 51 marches il faudrait deux paliers : l'écart reste signalé. Vérifié par script hors de Rhino (`tools/test_escalier_regles.py`) ; pas encore vu dans Rhino.
- **Un escalier très court ne fait plus d'erreur.** Dans la 0.5.2, la fenêtre échouait sur un quart tournant de 2 hauteurs ou un quart balancé de 2 à 4 hauteurs : le côté intérieur s'y réduit à un point, où l'on cherchait à tracer une main courante. Elle est maintenant omise de ce côté. Un quart balancé qui demande plus de marches rayonnantes qu'il n'a de marches montait plus haut que la hauteur à franchir : il est dessiné avec moins de marches rayonnantes, ou avec un palier pour 2 hauteurs, et l'encadré sous l'aperçu le dit ; les réglages sont gardés et reviennent quand l'escalier redevient assez haut. Dans une trémie, une seule marche ne fait plus d'erreur non plus. Vérifié par script hors de Rhino, de 1 à 6 hauteurs (`tools/test_escalier_courts.py`) ; pas encore vu dans Rhino.
- **La rampe maçonnée prolonge la sous-face de l'escalier.** Dans la 0.5.2, l'escalier et sa rampe calculaient chacun leur sous-face : au palier et dans les tournants, le bas du muret et le dessous de l'escalier ne se rejoignaient pas (jusqu'à 14 cm en béton, plus sous les voûtes). Il n'y a plus qu'une sous-face, lue par les deux, par le limon et par l'enduit. Deux réglages nouveaux dans l'onglet « Rampe » : « Débord sous l'escalier » (0 par défaut) et la forme du dessous, « En prolongement » (parallèle à la sous-face) ou « Droit » (une seule ligne). L'onglet a son schéma en élévation. Un escalier en béton à palier avec une rampe ou un limon a maintenant un raccord arrondi sous le palier, au lieu d'une arête vive ; sans rampe ni limon, rien ne change. Un escalier déjà posé ne change que si on rouvre ses réglages. Vérifié hors de Rhino sur toutes les formes et constructions, à 3 mm près (`tools/test_escalier_rampe.py`) ; pas encore vu dans Rhino.
- **Le palier a la largeur de l'escalier, dans les deux sens, et la suit quand elle change.** Dans la 0.5.2, un palier droit ou de demi-tour avait sa propre longueur, 1,20 m, quelle que soit la largeur, et le dernier palier d'une trémie prenait toute la place restante. Il est maintenant carré, partout. Le réglage « Palier : comme la largeur de l'escalier » est coché ; saisir une longueur le décoche. Un palier trop court pour le règlement est signalé, pas agrandi. Dans une trémie trop grande, le vide qui reste au bord est annoncé avec sa largeur. Un escalier posé ne change qu'à sa réouverture, et une longueur choisie est gardée. Vérifié par calcul ; pas encore vu dans Rhino.
- **Le garde-corps et la main courante dessinent une ligne tendue.** Ils suivaient chaque nez de marche et ondulaient dès que les marches tournaient. La hauteur est maintenant une fourchette (80 cm à 1 m pour une main courante ; jamais moins de 90 cm, ni de 1 m sur un palier, pour un garde-corps), dans laquelle l'outil cherche la ligne la plus simple : une seule pente quand elle tient. La fenêtre affiche la hauteur réelle, par exemple « 0,92 à 0,98 m », et dit à quelle marche ça bloque quand les marches sont trop serrées. Réglage « Ligne du garde-corps » : « Tendue » ou « Suit chaque marche ». Un escalier déjà posé garde son ancien tracé. Vérifié hors de Rhino seulement. Détail : `docs/generateur-escalier.md`.
- **La rampe ne se tord plus au retournement entre deux volées.** Dans la 0.5.2, côté jour, son dessus se pinçait en éventail et la main courante tournait à angles vifs sans suivre le mur. La rampe tourne maintenant à plat (la seconde volée est décalée de quelques centimètres), en hélice quand le jour est assez large, ou bute sur un noyau. L'outil choisit seul ; le réglage « Retournement côté jour », en images, permet d'imposer. La main courante reste parallèle au mur, en plan et en hauteur. La fenêtre dit la forme retenue et le décalage. Un escalier déjà posé garde son ancien tournant. Vérifié hors de Rhino seulement. Détail : `docs/generateur-escalier.md`.
- **Sur une courbe, l'escalier s'arrête quand il est arrivé.** Dans la 0.5.2, il occupait toujours toute la courbe : trop longue, elle donnait trop de marches, très basses et très profondes. Un nouvel escalier prend maintenant le nombre de marches et le giron confortables pour la hauteur à monter, et laisse le reste libre, en pointillé dans l'aperçu avec sa longueur. On garde le départ, l'arrivée ou le centre ; le reste peut devenir un palier de départ ou d'arrivée ; le pas et le giron visés se règlent. Sur une courbe trop courte, la fenêtre dit combien il manque et ce qui tiendrait. « Occupe toute la courbe » reste au choix, et un escalier déjà posé ne change pas. Vu dans Rhino 9 sur Mac, par script.
- **Un escalier sur un arc ou une courbe libre se calcule en une seconde au lieu de cinq à douze** dans un dessin en millimètres : la courbe était découpée en un millier de points, bien plus qu'il n'en faut (0,2 mm près maintenant).

### Parterre, dispositions, luminaires et végétation

- **Parterre de sièges face à une scène**, nouvelle entrée de « Chaises et tabourets ». On désigne la salle et la ligne de scène, droite ou courbe ; l'outil la remplit de rangs droits, en arc ou parallèles à la scène, avec allées, quinconce et places PMR, en évitant les poteaux, sans laisser de chaise isolée (3 au moins par morceau de rang, réglable). Les places PMR bordent une allée, ou sont signalées. Chaise du mobilier, fauteuil fixe, bloc du dessin ou emplacements seuls. La fenêtre et la pose annoncent les places, dont les PMR. Deux règles d'accessibilité des ERP existants sont signalées avec leur article, sans bloquer ; la sécurité incendie et les ERP neufs ne sont pas contrôlés. Vu dans Rhino 9 (Mac), posé par script ; la fenêtre d'options n'y a pas encore été vue.
- **Tables et chaises dans une salle : l'ensemble répété se règle.** Premier onglet « Table et chaises » : modèle de chaise et de table (proposés, tout le mobilier du genre en vignettes, bloc du dessin, ou « Aucun »), chaises par grand et par petit côté, dimensions, table rectangulaire ou ronde, avec le plan coté de l'ensemble. La fenêtre annonce le nombre d'ensembles et de places à table. Avant, l'outil répétait une table à six chaises sans rien laisser choisir. De même pour les salons. Une disposition déjà posée garde sa géométrie, et reçoit ces réglages quand on la rouvre. Pas encore vu dans Rhino.
- **Dispositions posées en un point, de retour au catalogue** avec le mobilier : table rectangulaire ou ronde et ses chaises, rangs de chaises, rangs de sièges, salon, lit et chevets, poste de travail, îlot et ligne de bureaux. Pas encore vu dans Rhino.
- **Tables, salons, bibliothèques : grille réglable en U et en V**, nombre de rangs ou entraxe dans chaque sens, comme les luminaires. Régler des rangs passe la disposition en grille ; sans réglage, rien ne change.
- **Chaque famille avec ses dispositions.** Plus de bouton « Dispositions » dans la palette : Cadres, Mobilier, Luminaires et Végétation ouvrent chacun le catalogue réduit à leur famille, objets un à un puis dispositions, avec le dernier choix montré d'avance. Le bouton Cadres posait un cadre sans montrer l'accrochage. La commande `CuriosityDispositions` marche toujours, et les macros enregistrées passent au bouton de ce qu'elles posent. Pas encore vu dans Rhino.
- **Luminaires**, nouvelle famille : son bouton, son icône, la commande `CuriosityLuminaires` et la catégorie « Éclairer » du catalogue. Les 43 luminaires y sont rangés par usage (appliques, suspensions, lampes à poser, lampadaires, plafonniers), les lampes Rivage en tête, et ne sont plus au bouton Mobilier. Ces types sont aussi des sous-catégories de la liste de gauche, sous « Luminaires ». Quinze entrées de plus montrent les autres usages d'une même pièce (plafonnier en papier, suspension à boule de verre…). Pas encore vu dans Rhino.
- **Trame réglable en U et en V** (semis en trame ou en quinconce, luminaires comme plantes) : nombre de rangs ou pas dans chaque sens. **Alignement** : plusieurs files parallèles à la courbe, à entraxe réglé, en quinconce au choix. **Suspensions** : hauteur totale réglable, et verticales sous un plafond en pente. Le plan de la fenêtre montre et cote la trame. Les surfaces courbes ne sont pas acceptées. Pas encore vu dans Rhino.
- **Trois dispositions de luminaires**, en plus de la trame : alignement à pas régulier le long d'une courbe, ouverte ou fermée ; grappe de suspensions à câbles de longueurs variées ; rangée d'appliques sur un mur, hors des ouvertures. Pas encore vu dans Rhino.
- **Luminaires sur trame** : la trame se compte entre les marges. Dans une pièce de 5 × 4 m, l'outil posait une seule suspension au milieu ; il en pose quatre. Un semis en trame déjà posé prend ce compte quand on modifie ses réglages.
- **Palette : tout le végétal est au bouton Végétation.** Le bouton ouvre le catalogue réduit aux plantes : les 21 essences, de l'arbre à la pelouse, et la disposition « Semis de plantes ». Avant, il posait un chêne (ou la dernière essence choisie) sans montrer les autres, et le semis de plantes était au bouton « Dispositions de mobilier », qui ne montre plus que du mobilier. Un semis déjà posé se modifie et change de type comme avant. Vérifié par script hors de Rhino ; pas encore vu dans Rhino.
- **Végétation en mode Rendu** : feuilles, bois et fleurs ont un matériau mat à leur couleur, semis de plantes compris ; ils sortaient blancs. Une plantation déjà posée en profite quand on rouvre ses options et qu'on valide. Vu dans Rhino 9 (Mac).

### Palette et fenêtres d'options

- Aperçu des fenêtres d'options : une polyligne garde ses angles (elle était redécoupée en 16 parts égales). Vérifié avec RhinoCommon hors de Rhino ; pas encore vu dans la fenêtre.
- Fenêtres d'options : plus de barre horizontale inutile sur Mac ; cliquer une lettre du schéma fait défiler la page jusqu'à son champ et colore sa pièce, même si le curseur y était déjà. Vu dans Rhino 9.

### Modèle d'objet

- **Fabriquer son propre objet** : un modèle à copier (`modeles/objet/`), un tutoriel écrit pour une IA (`docs/creer-un-objet.md`) et un contrôle hors de Rhino (`tools/controle_objet.py`). Rien de cela n'est dans le paquet ni dans le catalogue. Banc et claire-voie d'exemple vus dans Rhino 9 (Mac).

## Plugin 0.5.2 (2026-12-30)

Les entrées sont rangées par outil. Ce qui a été vu dans Rhino est dit à l'entrée concernée ; le reste est vérifié par calcul ou par script hors de Rhino, ou n'a pas encore été essayé. Rien n'a été essayé dans Rhino 7 et 8, ni sous Windows.

### Pour tous les outils

- **Palette Curiosity.** Un panneau ancrable avec un bouton par outil, installé et désinstallé avec le paquet. Il s'ouvre seul une fois ; `CuriosityPalette` le montre ou le cache. Un clic lance l'outil sur la sélection, sans passer par le catalogue ; un clic droit ouvre le catalogue sur la bonne catégorie et propose des macros. On ajoute les siennes en enregistrant un objet déjà réglé. Chaque outil a maintenant sa commande (`CuriosityGardeCorps`, `CuriosityMoulure`…), utilisable en alias. Le plugin se charge désormais au démarrage de Rhino, sans rien lancer ni télécharger ; décocher « Ouvrir la palette avec Rhino » (clic droit) l'évite. Détail : `docs/palette.md`.
- **Fenêtres d'options refaites.** L'aperçu reste visible à gauche, les réglages sont rangés à droite en onglets à icônes, l'unité est à côté du champ. Moulures, pieds et végétation se choisissent en images. Détail : `docs/fenetre-options.md`.
- **Schéma coté.** Garde-corps et escalier : chaque cote du schéma porte la même lettre que son champ, et cliquer la cote mène au champ ; un réglage sans effet disparaît ; une faute s'écrit sous le champ qui la cause, avec sa source, et le contrôle reste sous l'aperçu. Mur-rideau, banquette, pieds, cadres et cuisine ont aussi leur schéma coté (trame, coupe, face ou profil), et leurs réglages sans effet sont retirés.
- **Le plan dans la fenêtre**, pour les dispositions et la végétation : l'onglet Disposition montre l'emprise dessinée et chaque élément à sa place, avec les cotes (marge, écart, passage, entraxe). Le plan change à chaque réglage et à chaque tirage. Les réglages d'un autre mode disparaissent.
- **La pièce qu'on règle passe en bleu dans l'aperçu en volume** : main courante, poteaux, marches, limons, dossier, socle, ceinture… (garde-corps, escalier, mur-rideau, banquette, pieds).
- Les « Réglages avancés » sont dépliés par défaut. Un onglet qui n'avait que des réglages avancés les montre directement, sans titre ni flèche : « Forme » et « Garnissage » de la banquette, « Variation » et « Finitions » du mur-rideau et des boiseries.
- L'aperçu ne dessine plus une à une les facettes d'un arrondi, ce qui l'allège.
- **Changer de type** : le bouton « Changer de type… » est dans les options de tous les objets posés, sauf la fenêtre dans un mur (un seul type, dont la forme se règle dans ses options). Un objet se change en tout ce qui se pose sur la même géométrie : un garde-corps en moulure, en banquette ou en cuisine sur sa courbe, un cadre en un autre cadre sur son rectangle, un escalier droit en quart tournant, un meuble en un autre meuble ou en une plante. Le sélecteur ne montre que ce qui est possible. Le nouvel objet garde la place, le calque et le lien à la courbe ; les dimensions changées à la main sont reprises quand elles existent dans le nouveau type. Annuler la fenêtre ne change rien.
- **Sélecteur mieux rangé** : la catégorie « Dispositions » disparaît. Chaque disposition est avec ce qu'elle pose, après les objets seuls : semis de plantes avec la végétation, accrochage avec les cadres, tables avec leurs chaises avec les tables, salons et assises le long des murs avec les canapés, bibliothèques en rangées avec les rangements, luminaires sur trame avec les luminaires. Boiseries avec les moulures, pieds de meuble avec le mobilier, chevet avec les lits, console avec les tables et bureaux.
- **Les objets suivent les blocs dont ils sont faits** (banquette, garde-corps, moulure, mur-rideau). Après avoir modifié un bloc du dessin employé comme élément, la commande `CuriosityRegenerer` refait les objets concernés, avec leurs réglages : tailles recalées, éléments cintrés redessinés. Curiosity dit quel bloc a changé, ou que rien n'a changé ; si le bloc n'existe plus, l'objet reste tel quel. Les options de ces objets ont le même bouton : « Mettre à jour depuis le bloc ». Par script : `curiosity.mettre_a_jour()`.
- **Blocs dans un garde-corps ou un mur-rideau** : la règle d'orientation est réécrite et accompagnée d'un petit schéma des axes.
- **Des quadrilatères plutôt que des triangles.** Les maillages écrits par Curiosity (mobilier, cadres, banquettes, végétation) sont en quadrilatères, sans déplacer un sommet ni changer une arête : les dessus de table, tablettes et lattes n'ont plus de triangles en étoile autour de leur centre. Les volumes aussi : garde-corps, escalier, cuisine, moulure, pieds, mur-rideau et cadres. Le garde-corps en fonte ornée passe de 257 000 triangles à 3 400 et s'affiche cinq fois plus vite ; le poser prend environ un dixième de seconde de plus. L'aspect ne change pas. Un objet déjà posé garde son maillage tant qu'on ne rouvre pas ses réglages. Les volumes ont été vus dans Rhino 9 sur Mac.
- Corrigé — **dessin en mètres ou en pieds** : les longueurs des fenêtres d'options gardent le millimètre. Elles étaient arrondies à une décimale (une épaisseur de 0,18 m devenait 0,2 m).
- Corrigé — **un bloc dessiné par l'utilisateur n'est plus jamais effacé.** Changer un réglage d'un mur-rideau dont le panneau, le montant ou la traverse est un bloc du dessin pouvait faire disparaître ce bloc et les panneaux. Tous les outils passent maintenant par la même règle : seul un bloc fabriqué par Curiosity, posé nulle part et contenu dans aucun autre, est retiré.
- Corrigé — **Mac, plusieurs documents ouverts** : Curiosity travaille maintenant toujours dans le document actif, celui de la fenêtre où l'on vient de cliquer. Avant, il pouvait chercher l'objet désigné, ou poser, dans un autre document ouvert : « L'emprise n'existe plus dans le modèle » (disposition de cadres), « la courbe doit être fermée » sur une courbe fermée (pieds), meubles et plantes qui ne se posaient pas. Correction préparée à la lecture du code.
- `CuriosityDev` : le code lu sur un serveur est copié sur le poste, et les pièces d'Archicad installées sur le poste sont préférées à celles du serveur. La cuisine y gelait 15 à 20 s.

### Garde-corps

- **Le garde-corps suit la courbe dessinée.** Sur un arc ou une courbe libre, les panneaux sont cintrés, la main courante et les lisses glissent sur la vraie courbe, et un bloc du dessin employé comme panneau, main courante ou lisse est déformé avec elle, pente comprise. Poteaux et barreaux restent droits et verticaux, posés sur la courbe et tournés selon elle.
- Réglage « Sur une courbe, panneaux et lisses » (onglet Cotes) : « Suivent la courbe (cintrés) », par défaut, ou « Facettes droites entre poteaux », le comportement d'avant. En verre, un panneau cintré n'est pas le même produit qu'un panneau plan : il se fabrique sur mesure. Un garde-corps déjà posé garde son aspect : il s'ouvre sur « Facettes droites ». Les tracés droits ne changent pas.
- **La norme dans le dessin.** Sous l'aperçu, un encadré dit si la hauteur, les vides et les appuis vont avec la NF P01-012 (novembre 2024) et, sinon, quoi corriger et pourquoi. La hauteur et l'écart des barreaux sont calculés d'après l'usage du bâtiment, un muret ou une marche proche ; un chiffre tapé à la main est toujours gardé. Le type « À lisses » est maintenant conforme par défaut : neuf lisses, serrées jusqu'à 60 cm. Un garde-corps déjà posé garde ses réglages. Détail : `docs/normes-garde-corps.md`.
- **Retirer un élément.** Poteaux, barreaux, panneaux, main courante et lisses ont chacun « Aucun » dans leur liste (onglet Éléments). Sans poteaux, un barreau prend la place de chacun. Sans main courante, barreaux et panneaux montent jusqu'en haut. La phrase sur la norme tient compte de ce qui manque ; tout retirer est refusé.
- **Pièces plus légères** : les ronds sont de vrais cylindres et non plus des polygones à 36 côtés, et les faces planes ne sont plus recoupées. Sur 4 m, la fonte ornée devrait passer de 1 278 000 à environ 46 000 faces, les barreaux de 56 000 à 3 000 (calculé).
- **Pose plus rapide sur une courbe** : 0,1 à 0,9 s au lieu de 1 à 11,5 s à la première pose sur 20 m, et deux à dix-neuf fois moins de faces selon le type.
- **Changer la hauteur va plus vite, surtout sur une courbe en facettes** : la main courante et les lisses ne sont plus refaites, seulement montées. Une main courante ronde y est faite de vrais cylindres coupés d'onglet : 25 faces au lieu de 900 sur un arc de 4 m (calculé, pas encore mesuré dans Rhino).
- Corrigé : sur une courbe, les barreaux s'alignaient sur la corde entre deux poteaux et sortaient de l'aplomb de la main courante.

### Mur-rideau et boiseries

- **Le mur-rideau suit une surface ondulée**, dans un sens ou dans les deux. Montants, traverses et cadres de bord sont balayés le long de la trame ; les panneaux sont découpés dans la surface et épaissis. Deux réglages en tête de l'onglet Trame : « Surface courbe : cadres » (suivent la surface, ou droits d'un nœud à l'autre) et « Surface courbe : panneaux » (cintrés, facettes triangulées si besoin, ou une facette plane par maille).
- Avec des facettes, la fenêtre affiche l'écart de planéité maximal, le nombre de panneaux concernés, la distance entre les panneaux et la surface, et conseille la triangulation quand un vitrage plan ne passe pas par ses quatre coins.
- Le pas de la trame se règle en longueur réelle, le long des lignes de la surface.
- La surface peut être la face d'un volume, cliquée ou prise avant par Ctrl+Maj+clic.
- Un bloc du dessin reste possible comme panneau ou montant : il est posé droit dans chaque maille, tourné selon la surface.
- Un mur-rideau déjà posé garde sa pose, et une surface plane donne le même mur qu'avant.
- **Retirer un élément.** « Aucun » pour le panneau, les montants, les traverses et les cadres de bord. Les cadres qui restent ne s'interrompent plus à la place du cadre retiré, et les panneaux s'y rejoignent, à 1 cm.
- **Allège des fenêtres.** Les options donnent la hauteur des fenêtres au-dessus du bas du mur et disent quand une protection à 1,00 m est demandée.
- Corrigé — facettes planes sur une surface gauche : chaque panneau est centré entre ses quatre coins ; avant, il partait de son premier coin et sortait du mur de plus du double de l'écart annoncé.
- Corrigé : l'aperçu du panneau par défaut, resté vide, s'affiche dans les options ; plus de message « vignette : … Point3d » ni « vignette : 'list' value cannot be converted… » dans la ligne de commande.

### Escalier

- **Neuf constructions**, pour toutes les formes : paillasse béton, béton sur crémaillères, limons, marches massives en pierre (dessous délardé, à ressauts, ou en porte-à-faux), massif plein, voûtes sarrasine, algérienne et catalane en brique, vis sur voûte rampante. Quand une forme ne permet pas la construction choisie, la fenêtre dit pourquoi. Source de méthode : *La maçonnerie et la taille de pierre*, tome 8 (Compagnons du Devoir).
- Limon en pierre ou en béton, rampe d'appui maçonnée avec chaperon et pilier de départ, mur d'échiffre.
- **Perron** : une forme de plus dans la fenêtre de l'escalier, avec six dispositions de montées.
- **Escaliers sur voûte en brique** : sous-face, rives et bout de l'arrivée enduits au plâtre par défaut (1,5 cm, réglable, compté dans l'échappée) ; « Brique apparente » est au choix. Calcul de l'aperçu quatre à six fois plus court pour la voûte algérienne et la vis sur voûte (hors Rhino).
- **Mains courantes et garde-corps.** De chaque côté, au choix : sur un garde-corps à barreaux, fixée au mur avec ses supports, ou aucune. Hauteur, prolongement d'un giron en bas et en haut, vides entre barreaux et passage entre mains courantes suivent l'usage choisi et sont contrôlés dans l'onglet « Règlement ». Un escalier déjà posé garde son aspect.
- **Onglet « Règlement »**, point par point pour l'usage choisi : ce qui n'est pas respecté, ce qui l'est, et ce qui reste à prévoir (mains courantes, garde-corps, bande d'éveil, unités de passage), avec la référence du texte. Un usage de plus : ERP existant. Rien n'empêche de poser un escalier hors norme.
- Une hauteur de marche hors règle, voulue, est gardée et signalée. Elle était ramenée au maximum dès qu'on touchait un autre réglage.
- Choisir un usage tient compte de la rampe et du limon dans la largeur, remet les contremarches exigées et une rampe d'au moins 90 cm.
- Le quart tournant balancé est vraiment balancé, avec des collets de 10 cm quand la place le permet. L'ancien tracé reste au choix, et les escaliers déjà posés le gardent.
- Les réglages sans effet sur la construction ou la forme choisie ne sont plus montrés.
- Corrigé — escalier dans une trémie : un volume plein remplissait le jour sur toute la hauteur. Le jour est vide ; un mur d'échiffre de 15 cm est au choix. Un escalier déjà posé se corrige quand on rouvre ses réglages.
- Corrigé — escalier sur une ligne à angle vif : le tournant avait un giron trop court (« À revoir »). Les marches sont balancées sur toute la ligne, et le résultat dit quoi changer quand la ligne est trop courte. Les escaliers déjà posés gardent leur tracé.
- Corrigé — escalier tournant en ERP et au travail : une marche dépassait 42 cm au mur dans l'angle. Les marches sont mieux réparties côté mur.
- Corrigé — escalier béton : la sous-face est lisse sous les marches tournantes (elle était en gradins), et celle des volées rejoint celle des paliers sans rétrécissement.
- Corrigé — « Changer de type… » d'un perron vers un escalier : l'escalier reprend une hauteur d'étage au lieu de garder celle du perron.

### Banquette

- **Coussins réguliers.** L'assise et le dossier d'une banquette neuve sont découpés en coussins rectangulaires, tous de la même longueur sur une portion droite et séparés par un joint ; un coussin d'angle aux angles vifs, des coussins à joints rayonnants sur un arc ample. Réglage « Coussins d'assise et de dossier » (onglet Garnissage), avec la longueur visée d'un coussin et le joint ; « Garnissage continu le long de la courbe » redonne l'ancien dessin. Une banquette déjà posée garde son garnissage continu. Détail : `docs/generateur-banquette.md`.

### Pieds de meuble

- **Cadre sous le plateau.** Une ceinture relie les pieds sous le contour, en retrait du bord : « Cadre sous le plateau : aucun / ceinture », en tête des options. Elle est coupée d'onglet aux angles, s'arrête sur la face des pieds carrés, et suit la courbe sous un plateau rond ou ovale. Hauteur, épaisseur et retrait sont dans les réglages avancés ; la ceinture est de la matière du pied. Elle est proposée d'office pour les pieds fuseau, compas, sabre, tourné, gaine, rond et bloc, pas pour l'épingle, les gradins et la boule.
- **Pieds intermédiaires au choix** : automatiques (un pied de plus quand l'écart entre deux pieds dépasse la portée, 1,60 m avec une ceinture), aucun, ou un nombre imposé par grand côté. Pour une grande table, une **traverse centrale** relie les deux longs côtés au droit des pieds intermédiaires (automatique, aucune ou toujours).
- Un jeu de pieds déjà posé garde son aspect ; rouvrir ses options permet d'y ajouter le cadre.
- Corrigé : une courbe introuvable et une courbe ouverte donnent deux messages différents.
- Corrigé — « Changer de type… » d'un jeu de pieds : la ceinture reste dans l'axe des pieds du nouveau modèle, et un jeu posé avant l'arrivée du cadre prend celui du nouveau modèle.

### Cuisine

- Les meubles déjà calculés sont gardés d'une commande à l'autre ; rouvrir les options ou changer un module ne les recalcule plus (pas encore mesuré dans Rhino).

### Dispositions

- **L'emprise peut être la face d'un volume ou d'une polysurface** (cadres au mur, bibliothèques, luminaires, végétation, tables, salons, mobilier le long des murs), par exemple le dessus d'une dalle ou la face d'un mur. On clique la face quand Curiosity demande l'emprise, ou on la sélectionne avant par Ctrl+Maj+clic. Avant, tout volume était refusé. Sur la face d'un mur, les cadres regardent vers l'extérieur du volume.
- L'objet posé retient la face désignée : après une modification du volume, rouvrir ses options relit la face ; si elle a disparu, le contour d'origine est gardé.
- Corrigé — **tables, salons : la pièce est remplie.** Dans une pièce de 8 × 6 m, « Tables et chaises » ne posait qu'une table et « Salons » un seul salon, dans un coin. Les passages par défaut étaient trop larges pour des groupes qui comptent déjà leurs chaises : recul au bord 0,5 m (au lieu de 0,9 et 0,6), passage entre groupes 0,9 m (au lieu de 1,0 et 1,2). Attendu maintenant, d'après le calcul : quatre tables, deux ou trois groupes de salon. L'ensemble est centré dans la pièce.
- Corrigé — pièce en L ou de biais : la grille de tables se replie sur des rangées quand ses cases tombent sur le bord (avant : aucune table dans un L).
- Corrigé — surface plane découpée : rien n'est posé dans ses trous ni à cheval sur leur bord, et Curiosity dit combien d'éléments il a retirés.
- Corrigé — « Changer de type… » d'une disposition posée sur la face d'un volume : la face est gardée. Elle était perdue, et l'outil disait que la géométrie d'origine n'existait plus.
- Messages : quand rien ne tient dans l'emprise, Curiosity le dit, avec les passages en cause. Sur une surface non plane, le message dit que l'emprise doit être une courbe fermée plane ou une surface plane ; tous les refus de l'emprise parlent maintenant de « courbe fermée ou surface plane ». Si l'emprise est vraiment introuvable, le message dit quoi faire (la retracer, ou cliquer dans la fenêtre du bon document).

### Végétation

- **Planter sur une seule face d'un volume.** Quand Curiosity demande où planter, un clic sur un volume fermé prend la face cliquée (le dessus d'une dalle, d'un socle, d'une jardinière) au lieu du volume entier. Un volume sélectionné avant de lancer la commande est toujours pris en entier, vu de dessus. La plantation retient la face : après une modification du volume, rouvrir ses réglages la relit. Par script : `face=n`.
- Corrigé — **massif dans une courbe fermée** : le bord du massif est garni. Un rang de plants suit le contour, avec un plant dans chaque angle, et l'intérieur est rempli régulièrement ; avant, les plants étaient tirés au hasard et laissaient des plages nues, parfois tout un côté. Le nombre de plants ne change pas.
- Corrigé — **sur une surface** : plus rien ne dépasse de la surface. Une touffe (pelouse, graminées, vivaces, buis, hortensia) reste à son rayon du bord et des trous ; avant, la pelouse débordait de 20 à 40 cm. Un arbre ou un arbuste a son pied dans l'emprise, sa couronne peut la dépasser. Dans une emprise plus étroite que la touffe, les plants sont réduits et la ligne de commande le dit.
- Corrigé : le contour d'une surface découpée ou arrondie est suivi exactement, au lieu d'une grille qui laissait une bande vide le long des bords en biais. Le réglage avancé « retrait depuis le bord » s'applique aussi aux surfaces.
- Corrigé : un support introuvable dans le document est signalé au lieu d'être ignoré sans un mot.
- Une plantation déjà posée garde son dessin ; rouvrir ses réglages la replante avec la nouvelle répartition.

### Mobilier

- **Lampes Rivage de retour** : Rivage 29, Rivage 22 et Rivage 20x50 (plaque orientable), en tête des luminaires de la sélection. Elles étaient sorties du sélecteur en 0.5.0 avec la bibliothèque d'Archicad ; elles sont maintenant dessinées en code, aux cotes de fabrication, sans téléchargement. Leur terrazzo de coquillages est refait d'après les photos : les fragments sont serrés autour de l'ampoule et se raréfient en s'en éloignant. Le globe a son col et avance de 10 cm devant l'abat-jour (saillie 16 cm). L'adresse de prescription est dans chaque objet.
- **170 pièces de plus** dans la sélection de Boîte à Part, dessinées d'après des plans cotés : 48 tables, bureaux, tablettes et bancs, 67 sièges, canapés et meubles d'extérieur, 36 luminaires, 19 rangements, miroirs et accessoires. Le catalogue compte 211 pièces de mobilier. Les tailles d'un même meuble sont un réglage « Format » (une table bistrot en 60, 70 ou 80 cm, une lanterne de papier en onze versions), avec le bois, le métal, la pierre ou le tissu. La hauteur des suspensions se règle, câble compris. Vérifié par calcul (cotes, maillages fermés) et sur images ; pas encore posé dans Rhino.

## Plugin 0.5.1 (2026-12-29)

### Corrigé
- **Rhino se fermait à la pose d'un meuble**, au clic sur OK dans la fenêtre d'options, pour les 38 pièces. L'aperçu de ces fenêtres était vide pour la même raison.
- Une erreur dans une fenêtre de Curiosity ne ferme plus Rhino : elle s'affiche en un message court, dans la ligne de commande et dans `erreurs.log` (dossier de données de Curiosity).
- Palmier : le bout des palmes était fait de faces de surface nulle, et Rhino refusait de copier le maillage.
- Végétation : la pose des arbres est plus rapide dans Rhino 9. Le remplissage rapide des maillages y échouait sans le dire et passait par la voie lente, neuf fois plus longue.
- Une phrase d'aide n'élargit plus la fenêtre d'options (celle du garde-corps faisait 1 660 points de large).

### Modifié
- **Nouveau sélecteur** : catégories avec leur nombre d'objets à gauche, vignettes au centre, fiche de l'objet à droite (grande image, façon de poser, dimensions). Plus de sous-menus ni de variantes cachées dans une liste : chaque variante a sa vignette. La recherche porte sur toutes les catégories. Double-clic ou Entrée pose. La dernière catégorie et le dernier objet sont retenus.
- **Vignettes** : une par entrée (128), toutes tirées de la géométrie que l'outil pose vraiment, en axonométrie, verticales droites.
- **Aperçu en volume** dans les fenêtres d'options, à la place du filaire. On tourne autour avec la souris.
- **Couleurs** : cuisine, garde-corps, mur-rideau et fenêtre prennent des teintes sobres (métal, façades claires, vitrage) au lieu de couleurs arbitraires. Un objet déjà posé change de teinte quand on le modifie.
- **Mobilier rangé par catégories** : chaises et tabourets, fauteuils, canapés, tables, rangements, lits, luminaires, extérieur. Les 35 pièces modelées d'après photo sont signalées comme une sélection de Boîte à Part (manon@boiteapart.com).

Vérifié dans Rhino 9 sur Mac : une commode posée à la main par le sélecteur, puis les 38 meubles par les vraies fenêtres, boutons actionnés par script, en Python 3 et en IronPython. Non essayé dans Rhino 7 et 8, ni sous Windows.

### Escalier, ajouté
- **Escalier dans une trémie** : désigner un rectangle, donner la hauteur et l'usage. Curiosity propose parmi dix types ceux qui tiennent et, pour les autres, dit quelle règle bloque et la cage qu'il faudrait. L'escalier suit son rectangle.
- **Escalier, trémie à prévoir** : pour les autres poses, la taille du trou à laisser dans le plancher pour garder 2,00 m sous plafond.

### Escalier, modifié
- **Escalier, règles revues** sur les arrêtés, le code du travail et le règlement ERP. Le résultat nomme la règle en cause et sa source, et sépare ce qui est exigé de ce qui est conseillé. Jamais moins de 3 marches de suite, paliers compris, dans tous les usages. Choisir un programme (logement, parties communes, travail, ERP) met les réglages en accord avec lui. Dans les parties communes, le giron d'un tournant se mesure à 50 cm du mur. Nouveaux contrôles : paliers, volées trop longues, giron contre le mur, échappée. Le plancher d'arrivée ne compte plus comme une marche dans une volée. Détail : `docs/generateur-escalier.md`.

### Escalier, corrigé
- **Escalier à limons qui tourne** : le limon des volées suivantes se plaçait à l'extérieur des marches.

Escalier : vérifié par script dans Rhino 9 sur Mac, fenêtre non essayée à la main.

## Plugin 0.5.0 (2026-12-28)

Version légère : Curiosity n'est plus une copie de la bibliothèque d'Archicad, mais ses outils de dessin et son propre mobilier.

### Ajouté
- **Mobilier** : 38 pièces modélisées (sièges, canapés, tables, rangements, lit, luminaires, extérieur), réglables après la pose. Elles servent aussi aux dispositions.
- **Pilotage par script** : outil `mobilier` (`"mobilier:commode"`).

### Modifié
- **Plus de téléchargement au premier lancement** (52 Mo, 175 Mo une fois dépliés). La cuisine, le garde-corps et le mur-rideau assemblent encore 46 pièces d'Archicad : une archive de 2,5 Mo, téléchargée à la première utilisation de l'un d'eux. Si elle manque, l'outil le dit ; le reste fonctionne sans.
- **Dispositions** (tables, salons, chambre, bureaux) : elles placent le mobilier de Curiosity au lieu de celui d'Archicad. Le poste PMR, les écrans et les cloisons de bureau n'ont pas d'équivalent et disparaissent.
- Un poste où la bibliothèque complète est déjà installée continue de s'en servir, sans rien télécharger. Les versions 0.3 et 0.4 continuent de trouver leur archive : la nouvelle porte un autre nom.

### Retiré du sélecteur
- Tous les objets de la bibliothèque Archicad, **portes et fenêtres comprises** (« Fenêtre dans un mur » reste), les modèles Poly Haven, les lampes Rivage et le fauteuil porté à la main. Le code reste : `CURIOSITY_ARCHICAD=1` les remontre sur un poste qui a la bibliothèque. Un objet déjà posé garde sa géométrie ; pour rouvrir ses réglages, il faut cette bibliothèque.

### Corrigé
- Sur Mac, les outils lancés par IronPython (Rhino 7) rangeaient leurs données dans `~/.curiosity` au lieu de `~/Library/Application Support/Curiosity`.

Vérifié par script dans Rhino 9 sur Mac (Python 3 et IronPython), avec les fichiers rangés comme dans le paquet. Non essayé à la main, ni dans Rhino 7 et 8, ni sous Windows.

## Plugin 0.4.1 (2026-12-28, serveur de test)

- **Pilotage par script** : le module `curiosity` permet de lister les outils et leurs réglages, de poser, lire et modifier un objet sans fenêtre ni clic, depuis un script Python ou un agent. Voir `docs/piloter-curiosity.md`.
- Chaque réglage indique son unité ; une valeur manifestement hors d'échelle (un garde-corps de 110 m) est refusée avec la valeur à écrire.
- Essai de tous les outils par script dans Rhino 9 (Python 3 et IronPython) et Rhino 7.38 ; l'import IFC reste réservé à Rhino 8 et 9. Rhino 8 non essayé.

## Plugin 0.4.0 (2026-12-28, serveur de test)

Version d'essai : publiée sur le serveur de test du Gestionnaire de paquets, pas encore pour tous. Presque tout ce qui suit est vérifié par script dans Rhino 9 sur Mac, pas encore à la main.

### Ajouté
- **N'importe quel bloc comme élément** : mur-rideau (panneau, montant, traverse), garde-corps (poteau, barreau, panneau, main courante, lisse) et banquette acceptent un bloc du fichier ou des objets désignés, à la place du composant par défaut. Onglet « Éléments ».
- **Banquette en pinceau de motif** : motif courant, d'angle, de début et de fin, chacun prédéfini ou pris dans le dessin ; angle arrondi, biseauté ou vif ; bout net ou en quart de tour.
- **Fenêtre dans un mur** : commande `CuriosityFenetre` (ou Fenêtres dans le sélecteur). Trois formes (rectangulaire, anse de panier, tête en pente), largeur, hauteur, allège, vantaux, ouverture. Le trou suit la fenêtre quand on la déplace, la modifie, la copie ou la supprime. Demande la bibliothèque FRA-SUI d'Archicad, non distribuée avec Curiosity.
- **Import IFC** : commande `CuriosityIFC` (Rhino 8 et 9). Un maillage par élément, calques par classe ou par étage, propriétés dans le texte utilisateur. Télécharge IfcOpenShell au premier usage, après accord. Voir `docs/ifc.md`.
- **Cuisine, dispositions de mobilier, végétation, cadres** : nouveaux outils du sélecteur (voir leurs notes dans `docs/`).
- **Moulure** (branche `pieds-corniches`) : corniche, plinthe et cimaise réunies en un seul outil qui fonctionne comme un pinceau de motif le long d'une courbe ouverte ou fermée. Motif courant : profil balayé (12 formes prédéfinies ou profil dessiné) ou élément 3D répété et déformé le long de la courbe ; motif d'angle et motifs de bout facultatifs, coupe d'onglet sinon ; pas et ajustement (étirer, espacer, couper le dernier). Vérifié par script dans Rhino 9 (IronPython et Python 3), pas encore essayé à la main. Voir `docs/moulure.md`.
- **Pieds et corniches** (nouvelle catégorie du sélecteur, branche `pieds-corniches`). **Pieds** : on sélectionne un contour fermé tracé à plat (le dessous du meuble) et un jeu de pieds est posé dessous, aux angles, en retrait, avec des pieds intermédiaires au-delà d'une portée ; 14 modèles (fuseau à sabot, compas, sabre, tourné à bagues, gaine, gradins, épingle, rond, boule, bloc, tulipe, X, patin, plinthe en retrait). **Corniche** : un profil de moulure suit une courbe sélectionnée, ouverte ou fermée, avec des angles en onglet et des retours en bout ; 12 profils (doucine, talon, quart-de-rond, cavet, gorge, gradins, paquebot, bandeau, biseau, tore, joncs, corniche composée), en corniche, couronnement de meuble, plinthe ou cimaise. Inclinaison et sections des pieds, hauteur et saillie du profil peuvent être modulées.
- **Escaliers sur une ligne de foulée** : commande `CuriosityEscalier` (ou Escaliers › « Sur une ligne de foulée » dans le sélecteur). On choisit une courbe en plan, dessinée du bas vers le haut ; les marches y sont réparties selon Blondel, balancées dans les tournants, et l'escalier se recalcule quand on modifie la courbe (Historique de Rhino).
- **Escaliers** (nouvelle catégorie du sélecteur) : escalier calculé à partir de la hauteur à monter, de la largeur et du giron, posé par un point de départ et une direction. Formes : droit, droit avec palier, quart tournant avec palier ou balancé, demi-tournant. Structure : paillasse béton, ou limons avec marches et contremarches. Le nombre de marches suit la hauteur de marche (et l'inverse), le giron peut suivre Blondel, et la fenêtre contrôle le règlement choisi (habitation individuelle ou collective, lieux de travail, ERP). Ligne de foulée sur le calque « GDL Encombrement ».
- **Poignées (prototype, branche `poignees`)** : `CuriosityPoignees` montre sur l'objet sélectionné les poignées que son script GDL déclare pour Archicad (les points roses : longueur, largeur, hauteur…). Tirer une poignée change le paramètre et reconstruit l'objet ; un coin règle deux dimensions à la fois. Les objets sans poignée de hauteur en reçoivent une au centre du dessus.
- **Tri par provenance** dans le sélecteur : un menu à côté de la recherche ne montre que les objets Archicad, ceux d'un éditeur (Boîte à Part) ou les modèles Poly Haven. Le choix est gardé pendant la session Rhino.

### Modifié
- **Nouveaux objets toutes les heures** au lieu d'une fois par jour : le plugin regarde s'il existe une nouvelle version des objets au plus une fois par heure. `CuriosityMiseAJour` vérifie tout de suite.
- **20 objets retirés** des objets publiés : suppléments de mur (conduits de cheminée, niche), trois têtes de mur, deux cadres profilés de mur-rideau et les gabarits vides « Modèles LPM ». Ils n'ont aucune forme sans un mur ou un projet Archicad ; ils n'étaient de toute façon jamais proposés.

### Corrigé
- **Portes dans un mur** : un trou de porte qui s'arrêtait au pied du mur laissait le mur ouvert ; il est maintenant percé proprement.
- **Objets disproportionnés** : 25 objets retrouvent leur taille réelle (Vitrine, Lave-linge, Sèche-linge, Hotte, Berceau, Transat, Chaise de bureau 1…), grâce à une meilleure lecture des arcs.
- **Table de cuisson à gaz** : elle ne s'étire plus sur 91 m.
- **Environ 100 objets à la bonne taille** : fenêtres historiques et cintrées, oriels, colonnes, lampadaires, poutres préfabriquées, Cloison bureau, Modèle maison. Les lampes Rivage ont leur diamètre exact.
- **Panneau angle MR**, **Poutre à treillis** et **Terrain de football** se construisent entièrement.
- **Chaise design 5** : l'assise et le piètement apparaissent. La commande `BINARY` lit le maillage enregistré dans l'objet.
- **Éléments de mur-rideau** (panneaux, cadres, couronnement) : en volume au lieu d'un simple plan, au niveau de détail « détaillé ».
- **Tapis** : 1 cm d'épaisseur. Un objet fait seulement de contours à plat reçoit cette épaisseur probable.
- **Coupes à trois valeurs** (`CUTPLANE 1,0,1`…) : le Chevron courbe RM apparaît (il était vide), le receveur de la Cabine de douche est entier, et la Persienne perd une pièce qui flottait au-dessus du cadre.
- **Chaise design 1** : l'assise apparaît.
- **Table ronde** : le cadre sous le plateau est évidé, comme dans Archicad. **Tôle profilée** : elle a son épaisseur. Les décalages de contours de l'extension Archicad `PolyOperations` sont refaits en Python.
- **Panneau de garde-corps** : il se construit de nouveau, grâce à la prise en charge des boucles `DO … WHILE`.
- **Texte 3D** : le texte apparaît en volume.
- Après une mise à jour, les objets déjà posés sont reconstruits à leur prochaine modification au lieu de garder l'ancienne géométrie.

## Plugin 0.3.0 (2026-12-04)

### Modifié
- **Rhinothèque devient Curiosity**, nom définitif. Nouveau paquet `curiosity` ; le paquet `rhinotheque` est retiré. Dépôt : [github.com/hubbokobza-lab/curiosity](https://github.com/hubbokobza-lab/curiosity) (les anciennes adresses redirigent).
- Commandes `Curiosity` et `CuriosityMiseAJour` ; `GDL` reste un raccourci. Dossier des objets `Curiosity`, qui reprend celui de Rhinothèque ou de GDL-Rhino.

Avant d'installer `curiosity`, désinstaller `rhinotheque` : les deux déclarent la commande `GDL`.

### Ajouté
- **189 modèles 3D de Poly Haven** (CC0) dans le catalogue : 43 objets de décoration, 26 tables, 25 sièges, 23 luminaires, 19 rangements, 14 plantes, 13 objets de parc et rue, 18 équipements, 6 canapés, 2 lits. Noms en français, rangés dans les catégories existantes et une nouvelle catégorie « Végétation ». Chaque modèle est téléchargé la première fois qu'on le pose, puis gardé.
- **Changer de type entre les deux sortes d'objets** : un modèle figé peut être remplacé par un objet paramétrique, et l'inverse, à la même position.
- Auteur, licence et page d'origine inscrits dans les attributs de chaque modèle posé.

## Plugin 0.2.0 (2026-12-04)

### Modifié
- **GDL-Rhino devient Rhinothèque**, pour accueillir d'autres bibliothèques que celle d'Archicad. Nouveau paquet `rhinotheque` dans le Gestionnaire de paquets ; l'ancien paquet `gdl-rhino` est retiré. Dépôt : [github.com/hubbokobza-lab/rhinotheque](https://github.com/hubbokobza-lab/rhinotheque) (l'ancienne adresse redirige).
- Commandes `Rhinotheque` et `RhinothequeMiseAJour`. `GDL` reste disponible comme raccourci.
- Les objets sont rangés dans un dossier `Rhinotheque`. Le dossier `GDL-Rhino` des versions 0.1 est repris tel quel, sans nouveau téléchargement.
- Les objets déjà posés dans un modèle restent modifiables.

Avant d'installer `rhinotheque`, désinstaller `gdl-rhino` : les deux déclarent la commande `GDL`.

## Plugin 0.1.1 (2026-12-04)

### Ajouté
- **Changer le type d'un objet posé.** Dans la fenêtre d'options d'un objet sélectionné, le bouton « Changer de type… » ouvre le catalogue, déjà filtré sur la famille de l'objet. Le nouvel objet prend la place de l'ancien, à la même position et avec la même orientation. Dans une même famille (Rivage 29 → Rivage 22), les réglages modifiés sont repris. Pour une autre famille, le nouvel objet part de ses valeurs par défaut.

### Corrigé
- **Rhino 7** : erreur « Unable to translate bytes » à l'ouverture du catalogue, due aux accents dans le cache des objets (IronPython).
- **Rhino 7** : erreur « Non-ASCII character » au chargement, due à une déclaration d'encodage manquante. Un contrôle avant chaque construction du paquet empêche que cela se reproduise.

## Plugin 0.1.0 (2026-12-04)

Première version publiée, pour Rhino 7, 8 et 9.

### Ajouté
- Commande **`GDL`** : catalogue des objets (catégories, familles, variantes, vignette, recherche, case « Avancé »), fenêtre d'options à onglets, pose en bloc, modification d'un objet sélectionné.
- Commande **`GDLMiseAJour`** : vérifie tout de suite s'il existe une nouvelle version des objets.
- **Mise à jour automatique des objets** : au plus une fois par jour, le plugin télécharge la dernière version des objets depuis GitHub. Hors ligne, la version déjà téléchargée reste utilisée.
- Compatibilité **Rhino 7** (IronPython 2.7) et Rhino 8 et 9 (Python 3), par un lanceur C# commun.

## Modèles 3D, lot 1 (2026-12-04)

Release `maillages-1` : 189 modèles Poly Haven au format Rhino 7 (1,2 Go), textures comprises. Écartés : 11 arbres et plantes trop lourds pour un modèle Rhino (65 à 900 Mo chacun) et un lot de livres publié seulement au format Blender.

## Objets 2026.12.04

Première version des objets : 684 objets, dont 401 essentiels et 233 avancés (50 écartés du catalogue).

### Ajouté
- **Bibliothèque Archicad 27** (GRAPHISOFT), sans portes, fenêtres, escaliers ni garde-corps. Ces éléments dépendent d'un mur ou d'un niveau qui n'existent pas dans Rhino.
- **Lampes Rivage** : Rivage 29, Rivage 22 et Rivage 20x50 (oblong), édition Boîte à Part, design Bouchaud Architectes. Cotes relevées sur les modèles de fabrication, contact de prescription (manon@boiteapart.com) dans chaque objet. Les versions Archicad (.gsm) sont jointes à la version.
