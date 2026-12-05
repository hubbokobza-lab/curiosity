# Générateur de cuisine : étude et proposition

Branche `cuisine`, 04/12/2026. La proposition a été acceptée par Hubert le 04/12/2026. Le générateur est développé : voir « 4. État » en fin de document.

## 1. Ce que font les planificateurs de cuisine

Sources consultées : le planificateur IKEA et son guide, la « Disposition cuisine » et les meubles d'Archicad 27 (scripts lus dans `hsf/`, forum Graphisoft), les extensions SketchUp (Cab Maker, SketchCuisine, Kitchen Cabinet Studio, ML Kitchens) et les logiciels de cuisinistes (Winner, 2020, KD Max). On reprend leur logique d'usage, pas leur code.

Ils fonctionnent tous de la même façon :

1. **La pièce ou le linéaire d'abord.** On donne la forme (I, L, U, îlot) et les longueurs de murs. Archicad appelle cela une ligne de référence et IKEA un mur. Tout le reste se cale sur ce tracé.
2. **Des modules de largeur standard** (30, 40, 45, 60, 80, 90, 120 cm), posés côte à côte le long du tracé. La profondeur et la hauteur sont fixées par famille :

   | Famille | Profondeur | Hauteur |
   |---|---|---|
   | Bas | 60 cm | 90 cm (plan compris), plinthe 10 cm |
   | Haut | 35 cm | 60 à 90 cm, à 60 cm au-dessus du plan |
   | Colonne | 60 cm | 2,10 à 2,30 m |
3. **Trois étages indépendants** : les bas, les hauts et les colonnes. Une colonne interrompt à la fois les bas, les hauts et le plan de travail.
4. **Les angles sont des modules à part** : angle en L, angle en C, angle à pan coupé, ou un simple bouchon d'angle. Le planificateur les propose de lui-même quand le tracé tourne.
5. **Le plan de travail, la plinthe et la crédence sont continus.** Ils sont calculés sur tout le linéaire, avec les découpes de l'évier et des plaques, et non module par module.
6. **L'électroménager tient la place d'un module** : lave-vaisselle 60, four sous plan ou en colonne, plaques sur un bas de 60, hotte sur un haut de 60, frigo intégré en colonne ou posé libre.
7. **Le remplissage se fait en deux temps.** On place d'abord les points fixes (évier, plaques, frigo), puis le logiciel comble le reste avec des modules standard et met une fileuse au bout pour rattraper le jeu.
8. **On échange un module en un clic.** On sélectionne un module et on choisit un autre type de même largeur : le voisinage ne bouge pas. Si on change la largeur, le reste du linéaire glisse.
9. **Les façades sont un réglage global** (style, poignées, couleurs), qu'on peut aussi changer module par module.

Limite connue d'Archicad, signalée sur le forum : la « Disposition cuisine » forme un seul objet, et ses éléments ne peuvent être ni pivotés ni remplacés à l'unité. Graphisoft renvoie vers les meubles séparés. Le générateur doit donc faire l'inverse : un tracé unique, mais des modules qu'on peut sélectionner et remplacer un par un.

## 2. Objets Archicad disponibles et sortie 3D

Les objets ont été exécutés par l'interpréteur de Curiosity. Il y a deux états, selon la version de l'interpréteur.

### Eléments de cuisine 27 (21 objets)

- Meuble bas, Colonne et Armoire murale, chacun en sept variantes : bloc, chanfrein, angle en C, angle en L, angle en S, d'angle 01 et d'angle 02.
- Ils n'ont pas de `3d.gdl` : leur script maître appelle `KitchenGeneralMacro`. Pour cette raison, `Library.objects()` et donc `tools/diag.py` les ignorent. Ils sont absents de `diag.html` et du sélecteur.
- **Avec l'interpréteur de `cuisine` (comme `main`)**, les 21 objets sont faux. Les CPRISM_{2} sortent vides et les TUBE{2} sont mal lus, ce qui donne des boîtes de 16 m ou aucune géométrie.
- **Avec l'interpréteur de `origin/garde-corps`**, qui ajoute TUBE{2} et CPRISM_{2/3/4}, les 21 objets sortent à la bonne taille et sans erreur :

  | Objet | Dimensions |
  |---|---|
  | Meuble bas bloc | 60 × 58 × 94 cm, plan compris |
  | Colonne bloc | 60 × 58 × 210 cm |
  | Armoire murale bloc | 60 × 38 × 60 cm |
  | Angles en L et en C | 80 à 100 cm de côté |

  La boîte de 1,81 m du meuble bas vient des points de direction du TUBE (chant du plan), pas de la géométrie.
- **Ces objets sont très paramétriques.** Un même « Meuble bas bloc » se règle avec :
  - `bCounter` : plan intégré, débords réglables ;
  - `bSink` : évier, type et position ;
  - `bTap` : robinet ;
  - `bCooktop` : plaques ;
  - `bBacksplash*` : crédence ;
  - `bFooting` et `bPlinth*` : pieds ou plinthe ;
  - `numSegment` et `iSegmentType1..8` : portes, tiroirs ou niches, avec leurs hauteurs ;
  - les panneaux latéraux et les poignées.

  Un module évier ou un module plaques n'est donc pas un autre objet : c'est le même objet avec d'autres réglages.

### Mobilier de cuisine 27 : Plan de travail 27

- Sort sain : 8 formes, plan de 120 × 60 cm avec évier et robinet.
- Il est droit, avec des coupes d'angle à gauche et à droite (45° par défaut), une plinthe de mur, une crédence et 1 ou 2 éviers.
- Il peut servir de plan par segment. Pour un plan continu dans les angles, une extrusion faite par le générateur est plus sûre (voir §3).

### Dispositions mobilier 27 : Disposition cuisine 27

- Sort : 50 formes, 8,4 × 3 × 2,7 m en U par défaut.
- C'est une cuisine entière dans un seul objet : formes en I, L, U, nombre et position des éviers, plaques, hotte, frigo, lave-vaisselle, four, lave-linge, colonnes et hauts.
- La géométrie est simplifiée (des prismes).
- Elle sert de référence pour les paramètres d'un générateur (hauteurs, profondeurs, dégagement de 60 cm sous les hauts), pas de module.

### Équipement ménager 27 (23 objets)

| État | Objets |
|---|---|
| Sains, à bonne taille | Cuisinière, Cuisinière gaz, Lave-vaisselle encastrable, Compacteur de déchets, Distributeur de glaçons, Réfrigérateur haut, Table de cuisson encastrable, Table de cuisson électrique, Micro-onde, Hotte encastrable, Barbecue, Bouilloire, Cafetière, Mixeur, Mug |
| À vérifier dans Rhino | Lave-linge, Sèche-linge, Réfrigérateur 2 portes, Four encastrable, Table cuisson + Four encastré, Hotte, Four barbecue |
| Défaut connu | Table de cuisson à gaz : un brûleur de 91 m, code d'état de polygone non géré (déjà dans `diag.html`) |

Les objets à vérifier ont une boîte gonflée par une seule pièce (hublot, grille, poignée) : prisme de 1,6 à 4,8 m. Le corps de l'appareil, lui, est à la bonne taille. Il s'agit probablement de points d'arc comptés dans la boîte.

**Prérequis : fusionner `origin/garde-corps`.** Sans cette fusion, aucun meuble de cuisine ne sort. La fusion apporte aussi `rhino/gdl_repartition.py`.

## 3. Comportement proposé

### Exemple

1. On lance la commande `Cuisine`, on dessine un tracé en L contre le mur (3,60 m puis 2,40 m) et on indique le côté de la pièce.
2. Le générateur pose :
   - **branche de 3,60 m** :
     - un angle en L de 100 cm ;
     - un bas 60 avec évier et robinet ;
     - un lave-vaisselle 60 ;
     - un bas 60 à tiroirs ;
     - une colonne frigo 60 au bout ;
     - le reste en bas 60 et une fileuse ;
   - **branche de 2,40 m** :
     - un bas 60 avec plaques ;
     - un bas 60 à tiroirs ;
     - un bas 60 et une fileuse ;
   - **hauts** : armoires murales 60 au-dessus de tous les bas, une hotte au-dessus des plaques, un haut d'angle en L dans l'angle, rien au-dessus de la colonne ;
   - **plan de travail** : continu sur tout le L, d'une seule pièce, coupé net au droit de la colonne, avec les découpes de l'évier et des plaques ;
   - **plinthe** et **crédence** : continues le long du mur.
3. On clique sur un module. La commande `Curiosity` affiche alors ses réglages : type, largeur, façade, réglages GDL de l'objet Archicad. On dispose de trois actions :
   - **Remplacer par…** un autre type de module (bas 60 → lave-vaisselle, colonne → bas + haut), un bloc Rhino du modèle, ou une géométrie sélectionnée, transformée en bloc et cadrée dans la case du module ;
   - **Largeur** : 60 → 80. Le linéaire se recalcule ; les modules épinglés (évier, plaques, frigo) gardent leur place et les modules de remplissage absorbent l'écart.
   - **Remplacer partout** : tous les bas 60 standard, ou toutes les façades, deviennent tel bloc.

### Règles

- **Le tracé est la donnée maîtresse.** Il est rangé dans les paramètres de l'objet, comme pour le garde-corps. Si on modifie le tracé, le générateur réutilise les mêmes modules et recalcule le remplissage.
- **Un module a un rôle et une source.** Le rôle vaut « bas », « haut », « colonne », « angle », « évier », « plaques », « lave-vaisselle », « frigo »… La source est l'une des trois de `gdl_repartition` :

  | Source | Contenu |
  |---|---|
  | `gdl:<objet Archicad>` | paramétrique, valeur par défaut, avec ses réglages, ex. `bSink=1` |
  | `bloc:<nom>` | un bloc Rhino |
  | sélection | une géométrie choisie, transformée en bloc |
- **Chaque module a sa case** : largeur × profondeur × hauteur de sa famille. Un bloc étranger y est posé centré, au sol, la face avant vers la pièce (`gdl_repartition.pose`). Il est ajusté à la case seulement si on le demande, sans déformation par défaut.
- **On remplace à deux niveaux.** Le réglage par rôle s'applique à tout le linéaire (« tous les hauts »). Un réglage par module le surcharge (« le 3e bas »). Les modules sont numérotés le long du tracé et rangés dans le paramètre `modules` (largeur, rôle, source, épinglé). `gdl_repartition` ne connaît aujourd'hui qu'une source par rôle : la surcharge par occurrence est à ajouter, dans le module commun si la session garde-corps est d'accord.
- **Les éléments continus sont calculés par le générateur**, pas module par module. Il s'agit du plan de travail (extrusion du tracé décalé, avec onglet dans les angles et découpes), de la plinthe et de la crédence. Le plan intégré des meubles Archicad est donc coupé (`bCounter=0`) ; leur évier et leurs plaques restent visibles, mais leur plan est désactivé. Variante : un « Plan de travail 27 » par segment, avec coupes à 45°.
- **Un seul objet Curiosity par cuisine**, comme le garde-corps : un bloc qui contient des références aux blocs des modules. On le déplace et on le copie d'un bloc. Si on modifie un bloc Rhino utilisé comme module (BlockEdit), toutes les cuisines qui l'utilisent changent.

### Fenêtres

Hubert demande que les fenêtres soient vraiment claires et qu'on s'y retrouve. Celles d'Archicad sont un peu brouillonnes. Les planificateurs de cuisinistes servent de référence d'ergonomie :
- **regroupement par intention** : on lit la fenêtre de haut en bas ;
- **aperçu** du module en cours ;
- **noms français** lisibles, jamais un nom de paramètre GDL ;
- **réglages avancés repliés** ;
- **présentation commune** : mêmes composants Eto que les autres générateurs (`rhino/gdl_fenetre.py` de la branche garde-corps : `choix_bloc` donne la vignette, le nom de la source et le bouton « Choisir un bloc… »).

**Fenêtre de la cuisine**, ouverte quand on sélectionne la cuisine entière :

```
┌─ Cuisine ───────────────────────────────────────────────────────────┐
│ ┌ Plan ──────────────────────────────────────────────────────────┐  │
│ │  [▢][▢][▣évier][▣LV][▢][▤angle]                                │  │
│ │                               [▢]                              │  │
│ │                               [▣plaques]                       │  │
│ │                               [▢]   ← clic = choisir un module │  │
│ └────────────────────────────────────────────────────────────────┘  │
│  Tracé    [Redessiner…]   Côté pièce (•) gauche ( ) droite          │
│                                                                     │
│ ▼ Meubles par défaut           (vignette + source + [Choisir…])     │
│     Bas          [🖼] Meuble bas bloc            [Choisir un bloc…] │
│     Hauts        [🖼] Armoire murale bloc        [Choisir un bloc…] │
│     Colonnes     [🖼] Colonne bloc               [Choisir un bloc…] │
│     Angles       [🖼] Meuble bas angle en L      [Choisir un bloc…] │
│ ▼ Points fixes                                                      │
│     Évier        branche 1, à 1,20 m      [▾ 60 ]                   │
│     Plaques      branche 2, à 0,60 m      [▾ 60 ]   Hotte [x]       │
│     Frigo        colonne en bout           [▾ 60 ]                  │
│     Lave-vaisselle  à droite de l'évier   [x]                       │
│ ▼ Plan de travail, plinthe, crédence                                │
│     Épaisseur [ 3 cm]  Débord avant [2 cm]  Crédence [x] h [60 cm]  │
│ ▶ Dimensions (hauteurs, profondeurs, dégagement des hauts)          │
│ ▶ Façades et poignées                                               │
│ ▶ Avancé (largeurs permises, fileuse, arrondi)                      │
│                                     [Annuler]  [Appliquer]  [OK]    │
└─────────────────────────────────────────────────────────────────────┘
```

**Fenêtre d'un module**, ouverte quand on clique sur un module dans le plan ou dans Rhino :

```
┌─ Module 3 : évier (bas) ────────────────────────────────────────────┐
│  ┌────────────┐   Type     [▾ Bas évier           ]                 │
│  │  aperçu 3D │   Largeur  [30][40][45][■60][80][90][120]           │
│  │  du module │   Source   Meuble bas bloc (Archicad)               │
│  └────────────┘            [Choisir un bloc…]  [Géométrie sélect.…] │
│                   [x] Épinglé (garde sa place si le linéaire change)│
│ ▼ Façade    Tiroirs + porte [▾]   Poignée [▾ barre]                 │
│ ▼ Évier     1 bac [▾]   Robinet [x]                                 │
│ ▶ Réglages de l'objet Archicad (tous les paramètres)                │
│        [Remplacer partout…]          [Annuler]  [Appliquer]  [OK]   │
└─────────────────────────────────────────────────────────────────────┘
```

- **Le plan en haut de la fenêtre** est l'outil principal, comme chez les cuisinistes. Il montre le linéaire en vue de dessus : chaque case est un module, avec son type écrit dedans et les points fixes en couleur. Un clic sur une case ouvre la fenêtre du module.
- **Échanger un module en un clic** : on change le type dans la liste, ou on clique sur « Choisir un bloc… ». L'aperçu et le plan se mettent à jour tout de suite.
- **Les réglages de l'objet Archicad** (tous les paramètres GDL, avec leurs noms français d'Archicad) sont repliés en bas. On ne les ouvre que pour un réglage fin.

### Hors du premier jet

- les îlots, qui ont un tracé à part et pourront venir dans un second temps ;
- les fileuses sur mesure au millimètre : on arrondit à 5 cm et on met une fileuse ;
- le métré et la liste de commande.

## 4. État (branche `cuisine`)

### Utilisation

1. Commande `Curiosity`, sans sélection, puis catégorie **Cuisine**, famille **Cuisine sur un tracé**, variante **Complète** ou **Sans hauts**.
2. Choisir une courbe : la ligne du mur, contre laquelle se posent les dos des meubles. Elle peut être une polyligne, un arc ou une courbe libre.
3. La fenêtre d'options s'ouvre.
   - En haut, le **plan du linéaire** : une case par module, avec son type et sa largeur. Un clic sur une case ouvre la fenêtre du module :
     - type ;
     - largeur, avec des boutons 30 à 120 ;
     - élément ;
     - élément au-dessus ;
     - épinglé ;
     - « Remplacer partout » ;
     - « Supprimer ».

     Un clic sur un coin ouvre la fenêtre du meuble d'angle.
   - En dessous, le **côté de la pièce** et les **meubles hauts**.
   - Les onglets :

     | Onglet | Contenu |
     |---|---|
     | Meubles | élément de chaque rôle, avec vignette et « Choisir un bloc… » |
     | Électroménager | évier, plaques, hotte, lave-vaisselle, réfrigérateur |
     | Plan de travail | épaisseur, débord, crédence |
     | Dimensions | hauteurs, profondeur, écart des hauts, longueur des angles (réglage avancé) |
4. La cuisine forme un seul bloc. On la modifie en la sélectionnant, puis commande `Curiosity`.

### Fichiers

| Fichier | Rôle |
|---|---|
| `rhino/gdl_cuisine_plan.py` | Calcul du linéaire, sans Rhino : coins (angle droit, biais, saillant), remplissage en modules standard, recalcul après un changement, bande du plan de travail |
| `rhino/gdl_cuisine.py` | Pose des éléments par `gdl_repartition`, plan de travail et crédence, fenêtres (plan cliquable, fenêtre d'un module), entrée du sélecteur |
| `gdl/library.py` | Les « Eléments de cuisine 27 » (script maître seul) entrent dans la bibliothèque, donc dans le sélecteur et dans le diag |
| `tools/test_cuisine.py` | Tests hors Rhino : calcul du linéaire et construction avec un Rhino simulé |

### Règles de pose

- Les meubles d'Archicad sont posés par leur propre repère : dos sur le mur, plan de travail intégré coupé (`bCounter=0`), largeur réglée par `corpusWidth`. Tous les autres éléments (électroménager, blocs, objets Curiosity) sont centrés dans leur case, face avant vers la pièce, sans déformation. L'option « Ajuster les blocs à la largeur de leur case » permet de les étirer.
- L'évier et les plaques affleurent le dessus du plan de travail. Le plan de travail est percé sous l'évier.
- Un module remplacé à la main est épinglé. Quand le tracé ou une largeur change, ce sont les meubles bas de remplissage et la fileuse qui absorbent l'écart.

### Essais

- **Hors Rhino** : `python3 -B tools/test_cuisine.py`. 27 vérifications : calcul du linéaire, et construction avec un Rhino simulé.
- **Rhino 9 (Python 3), le 04/12/2026** : `tools/test_cuisine_rhino.py`, lancé dans un document neuf.
  - Un L de 3,60 m + 2,40 m donne 19 éléments, une boîte de 360 × 240 × 214 cm, et toutes les définitions à la bonne taille.
  - Une seconde cuisine, avec un module remplacé par un bloc et des plaques passées à 90 cm, se recalcule.
  - Une cuisine en I avec la pièce à gauche se pose.
  - Le premier calcul prend 235 s, à cause du chargement de la bibliothèque.
- **Fenêtres, Rhino 9, le 04/12/2026** :
  - `tools/test_cuisine_fenetre.py` ouvre la fenêtre de la cuisine sur un L, puis pose le résultat.
    - Les quatre onglets s'affichent ; décocher les meubles hauts met l'aperçu à jour ; OK pose la cuisine.
    - Corrigé : « Réglages avancés » faisait planter toute fenêtre qui en a, car l'en-tête d'un `Expander` Eto est un contrôle et non un texte (`gdl_core`, commun aux générateurs).
  - `tools/test_cuisine_module.py` ouvre seule la fenêtre d'un module, puis celle d'un coin.
    - Corrigé : une largeur choisie sans cocher « Épinglé » était remise au standard par le recalcul. Changer la largeur épingle désormais le module.
    - Revérifié dans Rhino : 90 cm cochent « Épinglé », et le module garde sa largeur.
    - Si les modules épinglés ne tiennent plus (ici 2,70 m pour 2,60 m), le plan l'écrit en rouge : « Tronçon 1 : dépasse de 10 cm ». Rien n'est rogné en silence. Cet affichage n'a pas encore été vu dans Rhino.
  - Le clic dans le plan n'a pas pu être essayé : une zone de dessin Eto ne reçoit pas de clic à distance.
- **Façades des meubles** : l'interpréteur donnait 0 à `GLOB_SCRIPT_TYPE`. Archicad donne 3 pendant la 3D, et sans cette valeur les meubles de cuisine sortaient sans portes ni tiroirs. L'interpréteur donne maintenant 3, et 5 pour le script des paramètres.
  - Les portes et fenêtres d'Archicad lisent alors leur niveau de détail 3D par `LIBRARYGLOBAL`, qui leur répond comme Archicad par défaut : « détaillé » pour la bibliothèque 27, « complet » pour Doors and Windows. Sans cette réponse, 28 fenêtres sortaient vides.
  - Comparaison sur les 794 objets de la bibliothèque :
    - aucun nouveau plantage ;
    - 15 meubles de cuisine gagnent leurs façades ;
    - quelques portes et fenêtres gagnent de la géométrie : fenêtres en saillie, porte tambour, PorteModèle LPM, Tête de mur enveloppée ;
    - rien ne perd de géométrie ;
    - seule « Fenêtre polygonale MR 27 » signale 11 erreurs de plus, dans la macro `CWPolygonalCount` (calcul sur des tableaux), pour la même géométrie.
- **Reste à essayer** : le clic dans le plan, et Rhino 7 (IronPython 2.7).

### Limites

- Pas d'îlot, de plinthe générée ni de métré. Les meubles d'Archicad ont leur propre socle.
- On ne choisit pas encore un module en cliquant sur la cuisine dans la vue : on passe par le plan de la fenêtre.
- Le changement de côté de la pièce recalcule la disposition.

## Sources

- [How do the IKEA kitchen planners work?](https://www.ikea.com/ch/en/customer-service/knowledge/articles/f9212eab-5e1c-493a-aa38-a84dc0362c8a.html)
- [IKEA kitchen planner quick guide](https://www.ikea.com/be/en/planners/ikea-kitchen-planner-quick-guide-pub515d8bc0)
- [Graphisoft : sélectionner une partie de la Kitchen Layout](https://community.graphisoft.com/t5/Design-forum/How-to-select-a-part-of-the-Kitchen-Layout-21-once-placed-on-a/td-p/295009)
- [Graphisoft : AC25 Cabinet Objects](https://community.graphisoft.com/t5/Design-forum/AC25-Cabinet-Objects/m-p/283137)
- [Archicad 26 : Kitchen Cabinets Fine-tuning](https://help.graphisoft.com/AC/26/INT/_AC26_Help/005_NewFeatures/005_NewFeatures-16.htm)
- [SketchUp : Kitchen Cabinet Extensions](https://forums.sketchup.com/t/kitchen-cabinet-extensions/133090)
- [SketchCuisine](https://sketchucation.com/plugin/2514-sketchcuisine)
- [GKWare Cab Maker](https://sketchucation.com/plugin/1613-gkware_cabmaker)
