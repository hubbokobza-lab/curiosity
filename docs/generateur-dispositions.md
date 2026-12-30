# Générateur : disposition dans une emprise

Rapport du 06/12/2026, complété les 08 et 29/12, mis à jour le 30/12/2026 (plugin 0.5.2).

Demande de départ : ne plus placer les objets un par un (cadres au mur, vitrines, luminaires, végétation), avec **un seul outil commun**.

## État au 30/12/2026 (plugin 0.5.2)

- **Face d'un volume** : l'emprise peut être la face cliquée d'un volume (un mur, une dalle), en plus d'une courbe fermée ou d'une surface plane. Sur la face d'un mur, les éléments regardent vers l'extérieur du volume. La ligne « Polysurface ou volume » du tableau des refus ne vaut plus que pour un volume sélectionné en entier.
- **Schéma coté** dans la fenêtre : un plan (la marge au bord, le passage entre deux éléments), comme pour les autres outils ([fenetre-options.md](fenetre-options.md)).
- **Commande directe** `CuriosityDispositions` et bouton de la palette.
- L'onglet Modulation est retiré de l'interface : les sections « Modulation » décrivent un code toujours présent mais caché.
- Régénération quand la courbe change : toujours pas automatique ; rouvrir les options ou `curiosity.modifier(objet)` relit l'emprise.
- Les nouveautés de la 0.5.2 sont vérifiées hors Rhino. Les passages dans Rhino consignés ici sont ceux des 06 et 08/12, par script.

On trace une courbe fermée, ou on prend une surface plane : c'est l'**emprise**. On lance Curiosity ; chaque disposition est rangée avec ce qu'elle pose (cadres, tables, canapés, rangements, luminaires, végétation), en bas de la catégorie. On choisit, puis on désigne l'emprise. Curiosity la remplit.

Le résultat est un seul objet Curiosity, fait d'instances de blocs.

| Fichier | Rôle |
|---|---|
| `rhino/gdl_emprise.py` | Calcul en Python pur : plan de l'emprise, refus, modes serré, semis, ligne et rangée. Contrôlé par `tools/test_emprise.py`. |
| `rhino/gdl_disposer.py` | Partie Rhino : sélection de l'emprise, fenêtre, éléments, blocs, modulation, interface de branchement. |
| `rhino/gdl.py` | Entrée dans le sélecteur ; réouverture des options d'un objet posé. |
| `docs/disposition-interface.md` | Comment une autre branche (cadres, végétation, armoire) fournit ses éléments. |

Base : `origin/recette` intégrée (avance rapide jusqu'à `7cc0078`).

## Ce que fait l'outil

### Entrée

Une courbe fermée plane, ou une surface plane d'une seule face. Le plan peut être :

- **horizontal** (sol, plafond) : la normale est vers le haut ;
- **vertical** (mur) : x le long du mur, y vers le haut, l'avant des éléments du côté où la courbe tourne. « Poser de l'autre côté » inverse ce côté.

Les courbes lisses sont découpées en segments (5 mm, 5°). **Chaque refus est expliqué** dans une boîte de message :

| Cas | Message |
|---|---|
| Courbe ouverte | « La courbe n'est pas fermée : fermez-la (commande Fermer ou JoindreCourbes)… » |
| Courbe gauche | « La courbe n'est pas plane (écart au plan : 99 mm). Tracez-la dans un plan : le sol, un mur, un plafond. » |
| Courbe qui se recoupe | position du croisement |
| Emprise minuscule | taille de l'emprise |
| Points alignés | « n'entoure aucune surface » |
| Polysurface ouverte, ou volume sélectionné en entier | à refaire avec une surface d'une seule face, ou en cliquant la face du volume |

### Mode serré (« nesting »)

Rectangles de tailles variées. La liste des tailles est saisie dans la fenêtre, par exemple `0.3x0.4 0.5x0.7…` (largeur × hauteur sur un mur, largeur × profondeur au sol). L'écart et la marge au bord sont réglables, sans chevauchement ni débord.

Quatre stratégies :

- **Rangées alignées** (en bas, au centre ou en haut) : bandes de la hauteur du plus grand élément, remplies de gauche à droite.
- **Grille** : cellules à la taille du plus grand élément, centrées dans l'emprise.
- **Accrochage « salon »** : colonnes d'un ou deux éléments centrées sur un axe horizontal (hauteur réglable), posées du milieu vers les bords. C'est l'accrochage d'une galerie autour de 1,50 m.
- **Aléatoire tassé** : chaque élément tiré au hasard va au point libre le plus bas, puis le plus à gauche, puis se tasse.

Le **tirage n°** (graine) donne une autre variante en un clic. Un nombre maximal d'éléments est réglable.

### Mode semis

Points répartis :

- **aléatoire** : distance minimale entre deux points (Poisson), densité en éléments par m² ;
- **trame droite** ou **en quinconce** : avec un désordre de 0 à 1.

On peut **mélanger** jusqu'à trois éléments (A, B, C) selon leurs parts, et faire varier leur **taille** (± %) et leur **rotation** (± °). Les éléments restent dans l'emprise : leur centre est tenu à une demi-diagonale du bord. Avec « **Éléments sans contact** » (coché par défaut), la distance minimale est relevée à leur taille, quelle que soit leur rotation.

« **Plafond : suspendre** » accroche le dessus de l'élément au plan, pour les suspensions. « **Câbles de longueurs variées (±)** »
fait varier la hauteur totale de chaque suspension, au pas de 5 cm, sans descendre sous la longueur minimale de sa fiche ;
l'abat-jour garde sa taille. Sans effet sur un élément dont le câble ne se règle pas : l'outil le dit.

### Trame en U et en V (0.5.3)

En trame ou en quinconce, chaque sens se règle par un nombre de rangs ou par un pas. Nombre seul : les rangs sont répartis
d'une marge à l'autre ; pas seul : autant qu'il en tient, centrés ; les deux : ce nombre à ce pas ; aucun : d'après la
densité, comme avant. U et V suivent les axes du plan de l'emprise. L'emprise doit être plane.

### Grille en U et en V, et réglages de l'ensemble (0.5.3)

- En mode serré, les mêmes réglages (`nb_u`, `pas_u`, `nb_v`, `pas_v`) font une grille : le pas est l'entraxe. Deux cases ne se chevauchent jamais, et les rangs de trop sont ôtés. Sans réglage, chaque stratégie reste ce qu'elle était.
- Une disposition qui répète un ensemble (table et chaises, salon) a un premier onglet par ensemble. `spec(None, réglages)` rend la fenêtre d'un objet posé avec les onglets de ses ensembles. Un ensemble coché dans « Éléments » n'a ses réglages qu'à la réouverture de l'objet.

### Mode « le long d'une courbe » (`ligne`, 0.5.3)

Une ou plusieurs files parallèles (entraxe réglé, une sur deux décalée au choix), à pas régulier mesuré sur la courbe vue de dessus, ouverte ou fermée. Ouverte : une marge à chaque bout, le reste réparti ;
fermée : le pas est ajusté pour tomber juste. Chaque élément reste vertical, à la hauteur de la courbe à cet endroit. Il est
centré sur la courbe, ou dos à elle d'un côté, avec un retrait. C'est le seul mode qui accepte une courbe ouverte ; les autres
la refusent en le disant.

### Mode « rangée sur un mur » (`rangee`, 0.5.3)

Le contour doit être vertical. Les éléments ont leur centre à la même hauteur depuis le bas du mur, au même pas, centrés sur la
largeur. Une place qui déborde ou qui touche une ouverture reste vide, sans décaler les autres.

### Éléments

Chaque élément vient du bouton « Choisir un bloc… » commun. Ce peut être :

- un objet de la bibliothèque, mis à la taille de sa place (A, B, ZZYZX) ;
- un bloc Rhino, à sa taille, ou ajusté aux tailles demandées en réglage avancé ;
- une géométrie désignée après OK ;
- le **gabarit** (une simple boîte, par défaut pour essayer) ;
- un élément fourni par une autre branche (`gen:<nom>`).

Les objets proposés par défaut sont les objets d'Archicad 27 qui font l'usage : `Tableau 27`, `Vitrine 27`, `Suspension 27`. Pour la végétation, c'est le gabarit, en attendant la branche végétation.

### Modulation

L'onglet Modulation commun, rôle « Disposition », fait varier selon la position (u, v dans la boîte de l'emprise, p en mètres) :

| Mode | Réglages modulables |
|---|---|
| Serré | écart, taille |
| Semis | densité, distance minimale, taille, rotation |

S'y ajoute la **couleur** de chaque élément. Les **bornes et les pas** sont déclarés par `M.cible` (interface de `origin/recette`, 59a5e21) : ils deviennent les champs Minimum, Maximum et Pas du branchement (écart ÷ 2 à × 2 par pas de 1 cm, taille 0,7 à 1,3 par 0,05, densité ÷ 2 à × 2, rotation ± 180° par 15°). Les modules euclidien et séquenceur s'y branchent comme les autres : un E(3, 8) sur l'écart donne des cadres groupés par trois.

### Léger

Une définition de bloc par élément et par taille, posée en instances : 35 cadres de six tailles donnent 5 blocs ; un semis de 40 plantes donne 1 bloc.

### Régénération

L'objet garde :

- l'id de sa courbe (texte utilisateur « Curiosity Emprise » et réglage `courbe_id`) ;
- son contour ;
- tous ses réglages.

En rouvrant ses options (objet sélectionné, commande Curiosity), on relit la courbe si elle a changé ; si elle a été effacée, on garde le contour mémorisé.

## Mobilier de la bibliothèque (08/12)

> **Depuis la 0.5**, les groupes et les préréglages placent le mobilier de Curiosity (`gdl_mobilier`, `gdl_mobilier_pieces`), mis à la taille de la place. Ce qui suit sur les objets d'Archicad ne vaut plus que sur un poste qui a la bibliothèque complète, avec `CURIOSITY_ARCHICAD=1`.

Demande de l'éditeur : « est-ce que tu peux avancer sur la disposition de mobilier ? ». Commit `f12047b`.

- **Tout objet de la bibliothèque est disposable.** Dans « Choisir un bloc… », on prend n'importe lequel des objets gardés au tri et on laisse « Tailles » vide : l'objet est exécuté à ses réglages par défaut et sa boîte donne son encombrement. Il est posé à sa taille (une seule définition, mise à l'échelle si la taille est modulée). Avec des tailles saisies, il est mis à la taille de sa place, comme avant.
- **Cinq éléments, de A à E** (B à E en réglages avancés). Chacun a sa part dans le mélange ; une part nulle n'est jamais tirée au hasard, mais elle peut être choisie par la modulation.
- **Mode « le long du contour »** (`gdl_emprise.contour`) :
  - chaque élément est adossé au bord, face (−Y) vers l'intérieur ;
  - réglages : pas (0 : largeur + écart), écart, retrait du mur, marge aux angles, **passage libre** devant chaque élément ;
  - la bande de passage doit rester dans l'emprise et ne toucher aucun autre élément. Un élément qui ne tient pas (angle, côté trop court) est essayé plus loin, tous les 5 cm ;
  - sens du tracé indifférent. Refusé sur un mur, avec un message.
- **Groupes** : les dispositions existantes (`gdl_dispositions` : table et chaises autour, table ronde, canapé et fauteuils face à face avec table basse, lit et chevets, postes de travail…) sont proposées comme éléments (« Groupe : … »), à leurs réglages de départ. Posés en mode serré, ils ne se chevauchent pas, et l'écart entre éléments devient le passage libre entre groupes. L'orientation est celle du groupe : avant vers −Y.
- **Modulation** (`M.cible`, portée de `docs/modulation-interface.md` §3) :

  | Mode | Réglages modulables |
  |---|---|
  | Contour | pas, écart, retrait, rotation (±15° par 5°), choix de l'objet |
  | Serré | écart, taille, choix |
  | Semis | densité, distance, taille, rotation, choix |

  - **Choix de l'objet** : un entier, 1 = A, 2 = B… Hors de la portée d'un branchement, le tirage du mélange reprend.
  - **u** : le long du contour, c'est l'abscisse sur le périmètre (de 0 à 1) ; l'étendue « de u … à … » de la portée y prend donc son sens.
  - En mode serré, la place n'est pas connue au moment du choix : le choix y suit le numéro de l'élément (séquenceurs, euclidien, « un sur n »), pas la position.
- **Nouvelles variantes** : « Tables et chaises en groupes », « Salons », « Mobilier le long des murs ».

### Les trois besoins des cadres

| Besoin | Couvert ? |
|---|---|
| Un objet différent par élément | **Oui** : mélange A à E avec parts, et choix modulé (motif A B A B, euclidien, rampe par zone). |
| Des réglages modulés par élément | **En partie** : taille, rotation, écart et couleur, oui. Les réglages propres d'un élément de générateur (baguette, passe-partout) ne le sont pas : `objet(dims, reglages)` reçoit des réglages fixes. Il faudrait passer les valeurs modulées dans `reglages`. |
| Le mode salon | **En partie** : il existe, mais tient le plus souvent sur une seule rangée. La composition sur plusieurs rangées autour d'une pièce maîtresse n'est pas faite. |

### Vérifié hors Rhino

`tools/test_emprise.py` vérifie :

- **Contour**, sur une pièce rectangulaire (sens direct), une pièce en L (sens horaire) et un triangle, avec un passage de 0,6 et de 1,2 m :
  - de 4 à 8 éléments ;
  - aucun chevauchement, passage compris ;
  - aucun débord ;
  - le milieu du dos est sur le mur à 1 mm près.
- **Choix modulé** : un séquenceur « 0 1 » donne bien A B A B…
- **Pas modulé** : une rampe de 0,8 à 2 m donne 0,8 → 1,1 m le long du premier côté.

### Vu dans Rhino 9 (08/12, 13 h 24)

pilotage par script, sans fenêtre (réglages passés par script). Le document ouvert était vide et sans nom (0 objet).

Conditions :

- courbes dans le calque `dispositions-mobilier`, à x < −50 m ;
- tout a été retiré ensuite : calque, 18 objets, 21 définitions ;
- script d'essai jetable, non gardé dans le dépôt ;
- captures : `travail/revue/dispositions/emprise_mobilier_contour.png`, `emprise_mobilier_groupes.png`, `emprise_mobilier_choix.png`.

| Essai | Éléments | Blocs | Temps | Chevauchements / débords |
|---|---|---|---|---|
| Contour, pièce en L 8 × 7 m, Canapé 27 + Fauteuil 1 27 à leur taille | 15 | 2 | 0,8 s (1re exécution GDL) | 0 / 0 |
| Contour, passage 1,5 m, retrait 0,1 m | 13 | 2 | < 0,1 s | 0 / 0 |
| Groupes : table rectangulaire et chaises, en grille, 12 × 8 m | 6 | 1 | 0,3 s | 0 / 0 |
| Groupes : salons (canapé, fauteuils, table basse) et tables rondes, tassés | 6 | 2 | 0,5 s | 0 / 0 |
| Serré : Vitrine 27 à sa taille (tailles vides) | 9 | 1 | 0,6 s | 0 / 0 |
| Contour, choix A/B modulé (séquenceur « 0 1 ») | 17 | 2 | < 0,1 s | 0 / 0 |
| Contour, même choix avec une portée de u = 0 à 0,5 | 18 | 2 | < 0,1 s | 0 / 0 |
| Surface plane 10 × 6 m comme emprise (groupes de tables) | 2 | 1 | < 0,1 s | 0 / 0 |
| Végétation, « sans contact » (gabarits tournés) | 9 | 1 | < 0,1 s | — / 0 |

Vu sur les captures :

- **Contour** : canapés et fauteuils dos aux murs, tournés vers la pièce, y compris dans l'angle intérieur du L ; avec un passage de 1,5 m, il en reste moins.
- **Groupes** : chaque table est entourée de ses chaises ; les salons sont posés face à face avec leur table basse ; les groupes ne se chevauchent pas.
- **Choix modulé** : canapé et fauteuil alternent sur tout le tour. Avec la portée, l'alternance s'arrête à mi-périmètre et le tirage du mélange reprend.
- **Sans contact** : les gabarits ne se touchent plus.

Le temps de pose d'un groupe va de 0,3 à 0,5 s pour six groupes. Les objets de la bibliothèque sont alors déjà chargés par les essais précédents.

**Défauts** : aucun vu dans ces essais.
- Dans une pièce de 10 × 6 m, la grille ne pose que 2 groupes de tables : les groupes sont larges (table et chaises des quatre côtés), avec une marge de 0,9 m et un passage de 1 m. C'est conforme aux réglages, mais peu rempli ; la stratégie « tassé » en poserait davantage.

## Cases à cocher, variantes, rayon par élément (08/12 au soir)

Demande de l'éditeur : « pour les dispositions, j'aimerais pouvoir choisir plusieurs types de végétation en les cochant dans une même emprise » ; « on se perd, il y a bcp bcp d'éléments ». Commits : `8949957` et le suivant (correctif des cochés de la variante Végétation).

**Le geste par défaut est « je coche ».** L'onglet Éléments commence par une liste à cocher (`rhino/gdl_coches.py`) :

- rangée par famille, dans cet ordre :
  - les éléments des générateurs (Cadres, Arbres, Arbustes, Herbe, Graminées, Vivaces, Buissons) ;
  - les groupes de mobilier ;
  - le mobilier de la bibliothèque (Assises, Fauteuils et canapés, Tables, Bureaux, Chambre, Luminaires) ;
- un champ « Filtrer » et un lien « tout / rien » par famille ;
- une part par élément coché, 1 par défaut ;
- autant d'éléments cochés qu'on veut, sans la limite A à E.

Les emplacements A à E passent en réglages avancés. Ils servent pour un objet hors liste (autre objet de la bibliothèque, bloc du fichier) ou des tailles imposées, et s'ajoutent aux cochés. Le réglage modulé « choix » numérote les éléments dans cet ordre : cochés d'abord, puis A à E.

Défauts relevés par la végétation :

1. **Sans contact** : décoché par défaut dans la variante Végétation. Coché, chaque élément est maintenant tenu à son propre rayon (somme des deux rayons), et non plus à deux fois le rayon du plus grand. Un réglage « recouvrement admis » laisse les houppiers se chevaucher (0,3 : 30 %).
2. **Rayon par élément** : il vient de l'`encombrement` déclaré.
   - Chaque élément reste à son rayon du bord.
   - Le semis aléatoire se fait par passes, du plus grand au plus petit ; sinon, les petits, plus nombreux, prenaient toute la place avant les arbres (1 arbre posé au lieu de 4 dans l'essai hors Rhino).
3. **Variantes** :
   - `"variantes": n` dans `DISPOSABLES`, ou le réglage « Variantes par élément » (4 dans la variante Végétation) ;
   - chaque place tire une variante (graine × numéro, reproductible) ;
   - la fonction la reçoit dans `reglages["variante"]` (la végétation la lit déjà) ;
   - une définition de bloc par variante.
4. **Vignettes des groupes** : la définition du groupe, la même que celle posée.

### Vu dans Rhino 9 (08/12, 18 h 55 – 18 h 58)

Le document contenait une planche de végétation (3 061 objets), laissée intacte. Essais à x < −200 m dans le calque `dispositions-coches`, tout retiré ensuite (calque, 8 objets, 59 définitions créées par l'essai).

| Essai | Éléments | Blocs | Temps | Dépassement de la boîte |
|---|---|---|---|---|
| Végétation cochée par défaut (chêne, érable du Japon, pelouse, parts 1 / 2 / 4), sans contact décoché, 4 variantes, 12 × 8 m | 89 | 7 | 0,2 s | 0,11 m |
| Même chose, sans contact, recouvrement 0,3 | 62 | 5 | < 0,1 s | 0 |
| Deux sujets de chaque famille cochés | 107 | 44 | 0,5 s | **0,49 m** (14 sujets) |
| Mobilier coché : chaise (part 3), table, groupe table et chaises, tassé | 33 | 3 | 1,3 s | 0 chevauchement |

- **Vignettes** des groupes table et canapé : rendues.
- **Liste à cocher** : ouverte dans une fenêtre non modale, puis fermée. Capture : `travail/revue/dispositions/coches_fenetre.png`. Elle rend `[[source, part], …]` des cochés.
- **Disposition** : capture `emprise_coches_vegetation.png`. Les érables varient bien (4 variantes, plusieurs blocs). Aucun chêne ne tient dans 12 × 8 m : son encombrement est plus grand que la place laissée par la marge.

Défauts :

- **Débordement** : certains sujets dépassent l'emprise de 0,49 m. Leur géométrie est plus large que l'`encombrement` qu'ils déclarent, sans doute selon la variante. À corriger côté végétation (`_boite`), ou en mesurant la définition posée.
- **Ordre des familles** : les Cadres viennent en tête de la liste, avant la végétation. Le premier essai a donc coché un cadre dans la variante Végétation ; c'est corrigé, ce sont maintenant les sujets de la branche végétation.
- **Fenêtre d'options complète** : non vue. La liste a été vue seule, dans une fenêtre d'essai ; ni l'onglet Éléments ni le geste à la souris n'ont été vus.

## (a) Ce qui marche

### Vu dans Rhino 9

Le 06/12 à 21h09, piloté par script, sans fenêtre (réglages passés par script). Les courbes étaient dans le calque `dispositions-emprise`, loin du modèle (x ≥ 300 m) ; tout a été retiré ensuite (calque, 20 objets, 23 définitions). Captures : `travail/revue/dispositions/emprise_*.png`.

| Essai | Éléments | Blocs | Temps | Contrôle en plan |
|---|---|---|---|---|
| Cadres, accrochage salon, `Tableau 27`, mur 4 × 2,5 m | 8 | 4 | 4,8 s (1re exécution GDL) | 0 chevauchement, 0 débord |
| Cadres en rangées centrées, gabarit | 22 | 5 | < 0,1 s | 0 / 0 |
| Cadres aléatoire tassé, graine 2 | 35 | 5 | 0,9 s | 0 / 0 |
| Vitrines tassées, `Vitrine 27` + un bloc du modèle, pièce en L 6 × 5 m, circulation 0,9 m | 5 | 4 | 9,3 s (GDL) | 0 / 0 |
| Vitrines en grille | 2 | 1 | < 0,1 s | 0 / 0 |
| Luminaires, trame, `Suspension 27` suspendue sous un plafond de 8 × 6 m | 6 | 1 | 4,4 s (GDL) | 0 débord |
| Luminaires en quinconce, désordre 0,3 | 7 | 1 | < 0,1 s | 0 débord |
| Végétation, semis aléatoire, cercle de 2 m | 17 | 1 | 0,3 s | 1 débord (voir b) |
| Végétation, densité modulée par une rampe (dense à gauche) | 40 | 1 | 0,2 s | 0 débord |
| Courbe ouverte, courbe gauche | — | — | — | refus avec le bon message |

À l'écran (captures) :

- les tableaux sont alignés sur l'axe du mur, dos au mur ;
- les rangées et le tassé remplissent le mur sans se toucher ;
- les vitrines laissent la circulation ;
- les suspensions pendent sous le plafond.

Au premier essai, des éléments du semis débordaient de l'emprise (4 et 9). C'est corrigé : la marge vaut au moins la demi-diagonale de l'élément. Revu dans Rhino : 1 et 0.

### Hors Rhino

`python3 tools/test_emprise.py` : 4 formes (mur, pièce en L, triangle, cercle) × 4 stratégies × 3 graines, plus le semis aléatoire, en trame et en quinconce, la densité modulée et 4 refus. Aucun chevauchement, aucun débord ; la graine change bien la disposition.

Remplissage du mur 4 × 2,5 m :

| Stratégie | Remplissage |
|---|---|
| Tassé | 66 % |
| Rangées | 45 % |
| Grille | 25 % |
| Salon | 17 % |

## (b) Ce qui reste

| Point | Gravité |
|---|---|
| **Accrochage salon sur une seule rangée** le plus souvent : la colonne de deux n'apparaît que pour deux petits cadres. Un vrai mur de galerie demanderait des grappes sur 2 ou 3 rangs autour de l'axe. | moyenne |
| **Grille peu remplie** avec des tailles très différentes : les cellules sont à la taille du plus grand élément (25 %). C'est le comportement attendu d'une grille ; la stratégie Rangées ou Tassé remplit mieux. | faible |
| **Un débord sur le cercle** en semis : le contrôle porte sur la boîte de l'élément tourné, plus grande que l'élément ; probablement pas un vrai débord. | faible |
| **Régénération automatique** quand on modifie la courbe : non. Il faut rouvrir les options. Le lien tenu par Curiosity (`rhino/gdl_lien.py`) ne sert pour l'instant qu'à l'escalier et au garde-corps ; l'objet garde déjà l'id de sa courbe. | à brancher |
| **Bornes et pas déclarés par le générateur** : fait le 06/12 au soir avec `M.cible`. Au passage, une densité modulée au-dessus de la valeur réglée était plafonnée à celle-ci : corrigé (le semis vise la densité moyenne et éclaircit selon d / maximum). Vérifié hors Rhino (`tools/test_emprise.py`), pas dans Rhino. | fait |
| **Encombrement réel** d'un élément de générateur (`encombrement`) : déclaré dans l'interface, mais pas encore utilisé (la boîte est mesurée sur la géométrie). | faible |

## (c) Non vérifié

- **La fenêtre d'options n'a pas été vue** : l'essai par script ne l'affiche pas. Les onglets Emprise / Serré / Semis / Éléments, l'aperçu et les vignettes « Choisir un bloc… » restent à voir (essais 1 et 2 ci-dessous).
- **L'option « Éléments sans contact »**, ajoutée après l'essai (les gabarits de végétation tournés se touchaient avec une distance de 0,6 m pour 0,5 m de côté) : testée hors Rhino seulement, Rhino étant repris par la session végétation.
- **La pose par la commande Curiosity**, c'est-à-dire la sélection de la courbe et la boîte de refus : seule la fonction a été appelée par script.
- **Rhino 7 (IronPython)** : non essayé. Le code évite f-strings, annotations et `csv`, et passe `verif_py27`.
- **Une surface plane comme emprise** : non essayée (seulement des courbes).
- **Un élément de générateur branché** (`gen:`) : aucune branche n'en fournit encore. Le chemin est écrit, mais pas exercé.

- **Mobilier (08/12)** : vu dans Rhino 9 par script seulement. Restent à voir : la fenêtre (onglet Contour, choix « Groupe : … » dans « Choisir un bloc… », vignettes des groupes, qui sont vides), Rhino 7, et un document de l'éditeur chargé (objets du tri à leur taille, autres que Canapé 27, Fauteuil 1 27 et Vitrine 27).

## (d) Essais à la main (écrits les 06 et 08/12 : l'onglet Modulation n'est plus dans la fenêtre)

1. **Cadres au mur.**
   - Gestes : dans une vue de face, tracer un rectangle de 4 × 2,5 m sur un mur. Lancer Curiosity → Cadres et tableaux → « Accrochage de cadres ». Cliquer le rectangle.
   - On doit voir : la fenêtre, avec l'aperçu de 8 tableaux environ centrés sur l'axe du mur.
   - Ensuite : changer « Tirage n° » de 1 à 2, puis à 3. On doit voir une autre suite de tailles. OK : les tableaux sont posés dos au mur, sans se toucher, dans le rectangle.
2. **Stratégies.**
   - Gestes : objet sélectionné, relancer Curiosity. Onglet Serré → Stratégie « Aléatoire tassé », puis « Rangées alignées » et Alignement « En haut ».
   - On doit voir : un mur rempli aux deux tiers, sans chevauchement ; puis des rangées dont les cadres s'alignent par le haut.
3. **Vitrines.**
   - Gestes : tracer au sol le contour d'une pièce (une forme en L). Choisir la variante « Vitrines dans une pièce ».
   - On doit voir : des vitrines séparées de 90 cm, à 60 cm des murs. Changer « Écart entre éléments » à 0,6 m : il y en a davantage.
4. **Luminaires.**
   - Gestes : tracer un rectangle de 8 × 6 m à 3 m de haut. Choisir « Luminaires sur une trame ».
   - On doit voir : des suspensions sous le plan, tous les 2 m. Onglet Semis → Répartition « Trame en quinconce », puis désordre 0,3.
5. **Végétation et modulation.**
   - Gestes : tracer un cercle au sol, choisir « Végétation ». Onglet Éléments → Élément A → « Choisir un bloc… » : prendre un bloc du fichier. Onglet Modulation : ajouter un module Rampe et le brancher sur Disposition · Densité, profondeur −1.
   - On doit voir : des éléments plus serrés d'un côté que de l'autre, sans contact entre eux.
6. **Refus et retour en arrière.**
   - Gestes : lancer la disposition sur une courbe ouverte.
   - On doit voir : « La courbe n'est pas fermée… ». Puis, sur une disposition posée, Ctrl+Z (Cmd+Z) : elle doit disparaître en un pas.
7. **Mobilier le long des murs.**
   - Gestes : tracer au sol une pièce en L. Lancer Curiosity → Canapés → « Assises le long des murs ». Cliquer la courbe.
   - On doit voir : canapés et fauteuils dos aux murs, tournés vers la pièce, à leur taille, avec au moins 90 cm libres devant eux.
   - Ensuite : onglet Contour → Passage 1,5 m. Il y en a moins, surtout dans l'angle intérieur.
8. **Groupes de tables.**
   - Gestes : tracer un rectangle de 12 × 8 m. Choisir « Tables et chaises en groupes ».
   - On doit voir : des tables entourées de leurs chaises, en grille, à 1 m les unes des autres.
   - Ensuite : Éléments → Élément A → « Choisir un bloc… » → un autre « Groupe : … » ou un objet de la bibliothèque, tailles vides.
9. **Choix modulé.**
   - Gestes : sur la variante contour, onglet Modulation : un module « Pas » avec les valeurs « 0 1 », branché sur Disposition · Objet choisi.
   - On doit voir : canapé, fauteuil, canapé, fauteuil… le long des murs.
