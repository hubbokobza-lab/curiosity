Note historique du 06/12/2026.

# Revue du catalogue principal (mobilier, sanitaire, équipement, éclairage) — branche `catalogue`

Revue du 05/12. Elle porte sur les 309 objets « Essentiel » du catalogue (gdl_lib.catalogue() × gdl.niveau).

- **Tableau objet par objet** : [revue-catalogue-controle.csv](revue-catalogue-controle.csv). Il a été produit dans Rhino 9 (piloté par Almond) avec `tools/controle_rhino.py`, après toutes les corrections ci-dessous. Chaque objet est construit avec ses valeurs par défaut, en mémoire, sans rien ajouter au document. Colonnes :
  - pièces ;
  - solides ouverts ;
  - invalides ;
  - doublons (même boîte au mm) ;
  - pièces sous z = 0 ;
  - pièces isolées (> 5 cm) ;
  - formes non converties ;
  - erreurs GDL ;
  - temps.
- **Captures** : `travail/revue/catalogue/` (dossier partagé de l'agence). Deux vues par planche (g0…g6, h0, h1, k0).

## Bilan chiffré (Rhino 9, 309 objets, avant → après)

| Relevé | Avant | Après |
|---|---|---|
| Pièces en double (même boîte) | 194 pièces, 22 objets | 14 pièces, 7 objets |
| Pièces invalides | 283 pièces, 25 objets | 159 pièces, 24 objets |
| Objets avec des formes non converties | 33 | 24, toutes ou presque dégénérées (voir plus bas) |
| Erreurs GDL avalées par `_run` | 0 | 0 |
| Objets vides | 0 | 0 |
| Temps total | 117 s | 122 s |

Les « solides ouverts » passent de 32 à 49 objets, et ce n'est pas une régression. Les bandes de coussin (RULED) sont maintenant soudées à leurs couvercles en une seule pièce, mais une bande reste un anneau ouvert. Avant, chacune faisait 3 pièces : la bande et deux couvercles confondus avec ceux des voisines.

Les formes non converties qui restent sont dégénérées : prisme de hauteur 0, bloc ou cylindre de cote 0. Archicad ne les dessine pas non plus. Une seule exception : Evier Belfast (CSG), voir (b).

## (a) Défauts trouvés et corrigés

| # | Défaut | Famille / cause | Correction | Commit | Vu à l'écran |
|---|---|---|---|---|---|
| 1 | Fenêtre d'options : 49 réglages par objet (médiane), dont stylos, hachures, types de ligne, symbole 2D, encombrement minimum, listes et métrés, sans effet sur le volume | `gdl_lib.spec_for` | Ces réglages et onglets sont masqués : la médiane passe à **14** réglages | a513624 | non, voir (c) |
| 2 | A, B, ZZYZX sans libellé (110 objets) | `ui_layout` | Libellés « Largeur / Profondeur / Hauteur » par défaut | a513624 | non |
| 3 | Listes de choix affichées « 1.0 / 2.0 » (195 champs ; Cône et Cylindre : « Niveau de détail 1.0 / 2.0 / 3.0 ») | `gdl_lib._P` | Affichées « 1 / 2 » | a513624 | non |
| 4 | Sélecteur : « eclairage » ne trouvait pas « Éclairage » ; la recherche ignorait les variantes | `gdl_picker._fill` | Recherche sans accents, qui porte aussi sur les variantes et les noms d'objets | a513624 | non |
| 5 | Pièces absentes quand le chemin d'un TUBE a deux points confondus (Bureau ordinateur, Douche rectangulaire, Chaise de bistrot métal, Evier Belfast, Traceur, Lustre…) | `gdl_scene._sweep` | Points confondus retirés avant le balayage | 4b6f67d | oui (contrôle) |
| 6 | **Rembourrés en double** : Canapé-lit 02 (116 pièces), Fauteuil 05, Transat 03, Fauteuil, Canapé-lit d'angle, Canapé-lit futon, Chaise de salon 03, Pouf 03/04, Matelas, Table basse 07 | macro **FurnitureCushionMacro** : coussin = pile de bandes RULED fermées haut et bas (masque 7), donc le couvercle d'une bande et le fond de la suivante sont deux pièces confondues | Bande et couvercles soudés (JoinBreps) : Canapé-lit 02 passe à 52 pièces, 0 doublon | 43ffbb1 | oui (captures g0, g1, h1) |
| 7 | **Solides invalides** des cônes et révolutions : Lit baldaquin 01 (52), Chaise longue design (72), sièges de bureau | CONE / ELLIPS / REVOLVE : le contour passe par l'axe, d'où une face dégénérée ; BODY à facettes nulles (fa_barcelonaCushion) | Contour ouvert sur l'axe (pôles), facettes nulles retirées. Lit baldaquin 01 et Chaise longue design : 0 invalide | 43ffbb1 | oui (g1) |
| 8 | **Coupes CUTPOLYA sous symétrie** : Table de chevet 03 sans ses 9 panneaux de tiroir, Table de billard sans son plateau, Pupitre d'école, Balançoire | Placée par MUL -1, la coupe retourne le solide coupant : la « différence » rend alors l'intersection (un coin de 15 mm), qui remplaçait la pièce | Solides réorientés après chaque transformation à déterminant négatif | b72dcc0 | oui (h0, k0) |
| 9 | **Coupes des surfaces ouvertes** : Table de bistrot métallique, bloc plein au lieu de 4 pieds évidés | Les pieds sont des PLANE : le booléen de Rhino ne soustrait pas un volume d'une surface, la coupe était ignorée | Découpage (Split) et tri des morceaux hors du volume | b72dcc0 | oui (k0, conforme à la vignette) |

**Fichier moteur partagé** : `rhino/gdl_scene.py`. Les commits 4b6f67d, 43ffbb1 et b72dcc0 sont à reprendre par les autres branches. Aucun des fichiers communs listés dans la consigne n'a été modifié (gdl_core, gdl_fenetre, gdl_repartition, interp).

**Passés en Avancé** (`tri_manuel.csv`, motif écrit, commit b72dcc0) :
- **Photocopieur compact** : 72 s de construction (sphère coupée par CUTPOLYA et deux CUTPLANE) ; la sphère reste perdue.
- **Fauteuil de dentiste** : pièces en éventail autour du siège, forme méconnaissable (capture g3).
- ~~Evier Belfast~~ : remis en Essentiel le 06/12, la vasque sort de nouveau (correction `_csg`, ca33282, vue dans Rhino 9).

## (b) Défauts trouvés et non corrigés

| Objet / famille | Défaut | Gravité |
|---|---|---|
| ~~Evier Belfast~~ (corrigé le 06/12, ca33282, vu dans Rhino 9) | Vasque absente : le groupe CSG (prisme − prisme + révolution de la bonde) échoue, la révolution est invalide. **Régression** : la vasque sortait au premier contrôle, avant les corrections 7 à 9. Isolée à cet objet sur les 309. | Grave, passé en Avancé |
| Luminaires de plafond (Lustre, Spot 04, Ventilateur de plafond, Lampes fluorescentes, Plafonnier 01, Suspension, Applique, Spot encastré) | Ils pendent sous leur origine (convention Archicad : origine au plafond). Posés au sol dans Rhino, ils s'enfoncent sous le plancher. | Gênant |
| Chaise design 2 | Deux petites pièces flottent au-dessus de la chaise (capture g4) | Mineur |
| Lave linge | Trois prismes strictement identiques | Mineur, invisible |
| Mobilier de bureau (Bureaux linéaires, Îlot de bureaux, Chaise de bureau 1/2/5) | Encore 8 à 40 pièces invalides par objet (révolutions de `officeChair_m`). À l'écran, l'ensemble est juste (capture g2). | Mineur |
| ~~Stores californiens~~ (corrigé, ca33282, vu dans Rhino 9 : 18 lames) | Seul le rail sort : les 18 lames sont des blocs de cote 0 avec les valeurs par défaut | À vérifier : réglage par défaut ou défaut ? |

**Luminaires de plafond : pose « au plafond » codée** (accord d'Hubert, 05/12 au soir ; `rhino/gdl_plafond.py`, appelé par `rhino/gdl.py`).

Règle vérifiable, appliquée à la pose sur les valeurs choisies, sans liste de noms. Un objet est posé au plafond s'il remplit les quatre conditions :
1. il vient d'Archicad (les objets d'éditeurs, comme Rivage, gardent leur convention) ;
2. il est rangé dans la catégorie Lampes Intérieures ou Éclairage ;
3. son nom ne contient pas « mural » : Applique murale et Lampe fluorescente murale se posent au mur, pas au plafond ;
4. sa géométrie est tout entière à la cote de l'origine ou dessous : point haut à 1 cm près de z = 0, point bas sous z = 0.

Les trois premières conditions retiennent 17 objets :
- Halogène 01 à 04 et Halogène encastré ;
- Lampe de bureau 01 à 05 ;
- Lampe fluorescente, Lustre, Plafonnier 01, Spot 04, Spot encastré, Suspension, Ventilateur de plafond.

La 4ᵉ condition doit écarter les lampes de bureau et les halogènes posés sur un meuble. Liste attendue : Lampe fluorescente, Lustre, Plafonnier 01, Spot 04, Spot encastré, Suspension, Ventilateur de plafond. **Confirmé dans Rhino 9 le 06/12** : Lampe fluorescente, Lustre, Plafonnier 01, Spot 04, Spot encastré, Suspension, Ventilateur de plafond retenus ; les 10 lampes de bureau et halogènes écartés (point haut au-dessus de l'origine).

À la pose, Curiosity demande la hauteur sous plafond en mètres (2,50 m par défaut, retenue pendant la session). On clique le point au sol sous le luminaire, puis la direction. Le point haut de l'objet est placé à cette hauteur au-dessus du point cliqué. La géométrie n'est pas modifiée. La reprise par `Curiosity` (Options) garde la position, donc la cote. `gdl_core.py` et `plugin/Curiosity.cs` ne sont pas modifiés.

## Classement des objets regardés à l'écran

| Juste | Défaut mineur | Faux, passé en Avancé |
|---|---|---|
| Canapé-lit 02, Canapé-lit d'angle, Fauteuil 05, Fauteuil, Transat 03, Matelas, Pouf 04, Lit baldaquin 01, Chaise longue design, Bureaux linéaires, Îlot de bureaux, Chaise de bureau 1, Chaise de bureau 5, Lit d'hôpital, Baignoire ilot sur pieds, Table de chevet 03, Table de billard, Table de bistrot métallique, Chaise 1, Chaise 2, Balançoire, Ventilateur de plafond, Lampe fluorescente murale, Fontaine 1, Horloge | Chaise design 2 (pièces flottantes), Lustre / Spot 04 (sous le sol), Stores californiens (lames absentes ?) | Fauteuil de dentiste, Photocopieur compact, Evier Belfast |

## (c) Pas vérifié

- **La plupart des 309 objets n'ont pas été regardés à l'écran.** Seuls les ~35 du tableau ci-dessus l'ont été. Les autres ne sont jugés que par les relevés du CSV : aucun n'est vide, aucune erreur, pas de doublon ni d'invalide en dehors de ceux listés. La comparaison systématique avec les vignettes Archicad, catégorie par catégorie, reste à faire.
- Table ronde 03 passe de 12 à 17 pièces avec la correction 9 (coupe d'une surface ouverte), sans capture.
- Fenêtre d'options et sélecteur (corrections 1 à 4) : vérifiés seulement hors Rhino, en comptant les champs produits. Je n'ai pas ouvert la fenêtre à l'écran, ni testé l'aperçu ou l'annulation (Ctrl+Z).
- Variantes réalistes (autres valeurs que celles par défaut) : non essayées.
- Pose au plafond : règle et cote vérifiées dans Rhino 9 le 06/12 (sonde : les 7 luminaires attendus retenus, point haut à 2,50 m ; lampes de bureau et halogènes écartés). Pas vus : la question posée à la pose, la reprise par Options et Ctrl+Z, qui demandent des clics (test 7).
- Captures : un document partagé contenait des garde-corps d'une autre branche, visibles en arrière-plan sur les captures.

## (d) Tests pour Hubert

Prérequis : `CuriosityDev` → `Branche` → `catalogue`.

1. **Canapé sans pièces doublées.**
   - Gestes : `Curiosity` → rechercher « canape-lit » → Canapé-lit 02 → Créer, poser. Sélectionner l'objet, `ExplodeBlock` (ou entrer dans le bloc), puis `SelDup`.
   - On doit voir : la ligne de commande dit « Aucun objet en double ». Avec `main`, `SelDup` sélectionne les couvercles des coussins.
2. **Tiroir de la table de chevet.**
   - Gestes : `Curiosity` → rechercher « chevet » → Table de chevet 03 → Créer. Vue ombrée.
   - On doit voir : un tiroir complet sous le plateau, avec sa façade et son bouton. Avec `main`, il ne reste que le plateau et les tablettes.
3. **Table de bistrot métallique.**
   - Gestes : `Curiosity` → rechercher « bistrot » → Table de bistrot métallique → Créer.
   - On doit voir : 4 pieds en tôle effilés, évidés en arc sous le plateau, comme la vignette. Avec `main`, c'est un bloc trapézoïdal plein.
4. **Fenêtre d'options plus courte.**
   - Gestes : `Curiosity` → rechercher « chaise » → Chaise 2 → Créer.
   - On doit voir : Largeur / Profondeur / Hauteur en tête, puis seulement les onglets Paramètres, Représentation 3D et Surfaces. Les onglets Représentation 2D, Encombrement minimum et Description ont disparu. Changer la hauteur du siège met l'aperçu à jour. Après la pose, Ctrl+Z retire l'objet en une fois.
5. **Recherche sans accents.**
   - Gestes : `Curiosity`, taper « eclairage », puis « canape ».
   - On doit voir : les catégories et familles dont le nom porte un accent (Éclairage, Canapé…) apparaissent quand même. Avec `main`, la liste reste vide.
6. **Objets déclassés.**
   - Gestes : `Curiosity`, rechercher « dentiste ». Cocher « Avancé ».
   - On doit voir : rien sans la case cochée, puis le Fauteuil de dentiste une fois « Avancé » coché. Pareil pour « photocopieur » et « Belfast ».
7. **Lustre posé au plafond.**
   - Gestes : dans un document en mètres, vue Perspective. `Curiosity` → rechercher « lustre » → Lustre → Créer → OK. À la question « Hauteur sous plafond », taper `2.7` puis Entrée. Cliquer un point sur le plan XY (z = 0), puis Entrée pour la direction.
   - On doit voir : le lustre suspendu, son point haut (la rosace) à 2,70 m et son point bas vers 1,83 m ; rien sous le plan XY.
   - Ensuite : `Curiosity` → Lustre → Créer. La question propose 2.7 : la valeur est retenue.
   - Ensuite : sélectionner le premier lustre, `Curiosity`, changer une option, OK. Le lustre reste à la même hauteur. Ctrl+Z annule la modification en une fois ; un second Ctrl+Z retire le second lustre en une fois.
   - Contre-épreuve : Applique murale et Lampe de bureau 01 se posent comme avant, sans question de hauteur.
