# Palette de Curiosity

Un panneau ancrable, un bouton par outil. Il s'installe et se désinstalle avec le paquet : rien à importer, rien à ranger.

État au 30/12/2026 : compilé pour Rhino 7 et contre les bibliothèques de Rhino 9, dessiné et capturé hors de Rhino (Eto, Mac). **Pas encore vu dans Rhino, quelle que soit la version.** La marche à suivre de la revue est en bas.

## Utiliser

- **Premier lancement** : la palette s'ouvre seule une fois après l'installation. Ensuite, elle reste comme on l'a laissée.
- **Montrer ou cacher** : commande `CuriosityPalette`. Le panneau s'appelle « Curiosity » dans la liste des panneaux de Rhino.
- **Ne pas l'ouvrir au démarrage** : clic droit sur un bouton, décocher « Ouvrir la palette avec Rhino » ; ou `_-CuriosityPalette _AuDemarrage=_Non _Enter`. Le plugin demande alors à Rhino de ne plus le charger au démarrage, seulement à sa première commande. `CuriosityPalette` ouvre toujours la palette à la demande.
- **Clic** : lance l'outil directement, sur la sélection s'il y en a une. Sans sélection, l'outil demande ce qu'il lui faut.
- **Clic sur un bouton quand un objet du même outil est sélectionné** : rouvre ses options.
- **Clic droit** (Ctrl+clic sur Mac) : le catalogue ouvert sur la catégorie de l'outil, ses macros, et « Enregistrer l'objet sélectionné comme macro… ».
- **Nom de l'outil** : laisser la souris une demi-seconde sur le bouton. Une carte s'ouvre à côté de la palette, avec le nom, ce sur quoi l'outil se pose et, quand elle existe, une démonstration animée. Clic droit, « Démonstrations au survol » décoché : l'infobulle du système revient. Voir « Démonstrations au survol ».

Le clic pose le dernier type choisi au catalogue pour cet outil ; au départ, un type par défaut. Trois cas à part :

- **Escalier** : la sélection décide. Rectangle ou courbe fermée, il va dans la trémie ; courbe ouverte, il suit la ligne de foulée ; rien, il se pose en un point.
- **Cadres, Mobilier, Luminaires et Végétation** : un bouton par famille. Le catalogue s'ouvre, réduit à cette famille : ses objets un à un, puis ses dispositions (accrochage de cadres ; tables, salons, assises et bibliothèques ; luminaires sur trame, alignés, en grappe ou en rangée ; semis de plantes). Le dernier type choisi est montré d'avance. Il n'y a pas de bouton « Dispositions ».
- **Disposition posée, sélectionnée** : ses options se rouvrent par le bouton de ce qu'elle pose. Si rien ne le dit (gabarits, blocs du dessin), chacun de ces quatre boutons les rouvre.
- **Fenêtre, porte, mur-rideau, import IFC** : ce sont les commandes directes qui existaient déjà.

- **Aide** : le dernier bouton propose le guide sur GitHub, la playlist des démonstrations sur YouTube et la page des questions. Le même bouton est en bas à gauche du catalogue. Les adresses sont dans `rhino/palette/aide.txt`.

### Les boutons

| Bouton | Commande | Se pose |
|---|---|---|
| Garde-corps | `CuriosityGardeCorps` | sur une courbe |
| Mur-rideau et boiseries | `CuriosityMurRideau` | sur une surface |
| Escalier | `CuriosityPoserEscalier` | dans un rectangle, sur une courbe ouverte, ou en un point |
| Fenêtre dans un mur | `CuriosityFenetre` | dans un mur en volume fermé |
| Porte dans un mur | `CuriosityPorte` | au pied d'un mur en volume fermé, ou sur une courbe fermée posée sur lui |
| Moulure (corniche, plinthe, cimaise) | `CuriosityMoulure` | sur une courbe |
| Cuisine | `CuriosityCuisine` | sur le pied du mur, une courbe |
| Banquette | `CuriosityBanquette` | sur une courbe, côté mur |
| Coussins | `CuriosityCoussins` | sur des formes fermées à plat, puis l'élément qui les reçoit |
| Cadres | `CuriosityCadres` | un à un (rectangle, ou point au mur), ou en accrochage sur un mur |
| Tapis | `CuriosityTapis` | dans une courbe fermée, sur une surface, ou en un point du sol ; seul ou superposés |
| Mobilier | `CuriosityMobilier` | un à un, ou en disposition dans une pièce |
| Luminaires | `CuriosityLuminaires` | un à un, alignés sur une courbe, en trame, en grappe, ou en rangée sur un mur |
| Pieds de meuble | `CuriosityPieds` | sous une courbe fermée |
| Végétation | `CuriosityVegetation` | une à une, en alignement, en massif ou en semis |
| Importer un fichier IFC | `CuriosityIFC` | Rhino 8 et 9 |
| Catalogue | `Curiosity` | |
| Modifier l'objet sélectionné | `CuriosityModifier` | |
| Régénérer | `CuriosityRegenerer` | |
| Mise à jour | `CuriosityMiseAJour` | |
| Aide | `CuriosityAide` | ouvre le guide, les vidéos ou les questions |

Chaque commande peut aussi servir d'alias ou de raccourci clavier dans Rhino. `CuriosityDispositions` n'a plus de bouton depuis la 0.5.3, mais marche toujours : elle montre toutes les dispositions. Une macro enregistrée sous l'ancienne clé `dispositions` est rangée au bouton de ce qu'elle pose, sans toucher au fichier.

## Macros

Une macro est un outil et ses réglages, posés sans fenêtre d'options sur la sélection. On la trouve au clic droit sur le bouton de l'outil.

Livrées : Garde-corps à barreaux ; Boiseries ; Escalier dans la trémie ; Corniche à doucine ; Plinthe droite ; Cuisine sans meubles hauts ; Banquette cannelée ; Cadre en chêne ; Berbère à losanges ; Berbères superposés ; Pieds de table ronds (hauteur 72 cm) ; Tables et chaises ; Salons ; Suspensions au pas de 1 m ; Rangée d'appliques ; Alignement de tilleuls ; Pelouse.

**En ajouter une, sans rien écrire** : poser l'objet, le régler, le sélectionner, puis clic droit sur un bouton, « Enregistrer l'objet sélectionné comme macro… », et donner un nom. Seuls les réglages qui diffèrent du défaut sont gardés.

**À la main** : clic droit, « Fichier de mes macros… ». Une ligne par macro, longueurs en mètres :

```
# clé du bouton | nom | outil:variante | {"réglage": valeur}
garde-corps | Garde-corps de balcon | garde-corps:Barreaux | {"hauteur_mode": "main", "hauteur": 1.1}
```

Les noms des outils et des réglages sont ceux du pilotage par script ([piloter-curiosity.md](piloter-curiosity.md)). Une macro du même nom qu'une macro livrée la remplace. Le menu relit le fichier à chaque clic droit.

**Dans un alias ou un bouton à soi** : `_CuriosityMacro Plinthe_droite` (accents et majuscules facultatifs, espaces remplacés par `_`).

Fenêtre et porte dans un mur, et import IFC, ne s'enregistrent pas : il leur faut un clic ou un fichier à chaque fois.

## Démonstrations au survol

Toujours la même histoire, en six secondes et en boucle : le curseur trace la courbe, l'objet apparaît dessus, le curseur tire un point, l'objet se refait, puis change plusieurs fois sur la même courbe : de type (« Changer de type… » dans ses options), ou d'un réglage qui se voit autant. Les dix-sept outils en ont une. Profil et céramiques se posent en un point, sans courbe : le curseur y trace le profil de la pièce et en tire un point. Importer, le catalogue, Modifier, Régénérer et la mise à jour ne tracent rien : leur carte n'a que le nom et la phrase.

| Outil | Ce que le curseur trace, puis tire | Ce qui change ensuite |
|---|---|---|
| Garde-corps | une courbe | panneaux, lisses, fonte |
| Mur-rideau | une surface libre, par sa grille de points de contrôle : il tire un point du milieu, puis un coin du haut | travées alternées, trame décalée, facettes planes |
| Escalier | le rectangle d'une trémie, qu'il agrandit | quart tournant balancé, demi-tour balancé, hélicoïdal |
| Fenêtre | une courbe fermée sur un mur | deux vantaux, trois vantaux, rectangle |
| Porte | une courbe fermée sur un mur | deux vantaux, coulissante, passage libre |
| Moulure | une courbe | corniche à gradins, plinthe, cimaise |
| Cuisine | une ligne, qu'il allonge | sans meubles hauts, façades à cadre et tiroirs, îlot ; pendant qu'il l'allonge, les appareils gardent leur place, comme dans l'outil |
| Banquette | une courbe | capitonnée, cannelée, dossier haut |
| Cadres | un rectangle sur un mur | accrochage en grille, en rangées, serré |
| Mobilier | le contour d'une pièce, qu'il agrandit | salons, le long des murs, bibliothèques |
| Luminaires | une courbe au plafond | disque, papier, verre opale |
| Pieds | le contour d'une table | sabre, croix, tulipe |
| Coussins | la forme à plat, qu'il allonge | à passepoil, à bouton, galette capitonnée |
| Rideau | une surface verticale, qu'il courbe (sans embrasse) | entrouvert, un seul vantail, tuyaux d'orgue |
| Tapis | un rectangle au sol, qu'il agrandit | kilim à bandes, berbère à poils, art déco à éventails |
| Végétation | un contour fermé au sol, que les plantes remplissent (semis dans l'emprise) | bouleau, palmier, cyprès, chacun avec ses arbustes ; pendant qu'il tire le point, les plantes restent en place et d'autres s'ajoutent, comme dans l'outil |
| Profil | le demi-profil d'un balustre trapu (70 cm de haut, 17 de section) ; il tire le ventre de la poire | torsade, colonnette cannelée, fuseaux et bagues |
| Céramiques | le demi-profil d'un vase ; il en tire la panse | pichet, cruche à deux anses, verre à pied |

**Un raccourci à connaître** : dans l'animation, l'objet suit le point pendant qu'on le tire. Dans Rhino, il se refait quand on relâche. Pour Profil et céramiques, le point se tire dans la fenêtre d'options, sur l'élévation, et non sur l'objet posé ; la courbe s'efface quand le modèle change, puisqu'elle n'est plus la sienne.

**L'animation dit-elle vrai ?** `python3 -B tools/test_demos.py` (sans ouvrir Rhino) relit `DEMOS` et vérifie, pour chaque outil : que l'objet posé, une fois sa courbe changée et `CuriosityRegenerer` passé, est le même que posé à neuf, à 1 mm près (pour un semis : aucune plante n'a bougé ; pour une cuisine : les mêmes appareils, dans le même ordre ; pour un outil posé en un point : sa fenêtre rouverte et le point tiré donnent l'objet de l'image) ; que chaque type de la fin est proposé par « Changer de type… », ou chaque réglage présent dans la fenêtre, et donne l'objet de l'image ; et quels réglages de la démonstration ne sont pas ceux d'une pose ordinaire. Avec `--exiger` et un nom d'outil, « pas encore » devient un défaut : c'est le critère pour une branche qui ajoute le lien.

**Fabrication** : `python3 -B tools/demos_palette.py garde-corps` (une minute par outil, sans ouvrir Rhino ; sans nom, tous ; `--rapide --sortie DOSSIER` pour régler). L'outil est posé par `curiosity.poser` (par `gdl_fenetre_courbe.poser_sur_courbe` pour la fenêtre) sur vingt étapes de la courbe, ou posé sur la première puis refait par son lien (végétation, cuisine), avec le vrai RhinoCommon ; le script projette et dessine les maillages obtenus. Pour un outil posé en un point, le profil et le geste viennent de `tour_edit.tirer` et `terre_edit.tirer`. Pour un autre outil : une entrée dans `DEMOS`.

Ce que RhinoCommon ne fait pas hors de Rhino est remplacé, par la même forme :
- le balayage de la main courante et de la lisse du garde-corps : la même section, coupée d'onglet de point en point ;
- le cintrage des panneaux : la même règle, appliquée aux maillages ;
- le percement du mur de la fenêtre : le mur est redessiné avec son trou ;
- l'assemblage des volumes de l'escalier : les maillages de son aperçu ;
- le dessin d'un tapis ras, qui est une image dans Rhino : la clarté de chaque laine, là où l'outil l'a nouée ;
- la moulure reste en morceaux mis bout à bout, dont les joints ne sont pas dessinés ; les angles du mur-rideau ne sont pas coupés d'onglet.

**Fichiers**, dans `rhino/palette/demos/` : `<clé>-clair.png` et `<clé>-sombre.png` (planches des vingt étapes de l'objet et des autres types, deux pixels par point), `<clé>.txt` (courbe et points à chaque étape, noms des types ; au besoin `titre`, la phrase qui les précède, `plein`, surface teintée, `dessus`, courbe par-dessus l'objet, `seul`, courbe effacée quand le type change, `decor`, case de ce qui est là avant l'objet, `cases`, case de chaque étape quand plusieurs partagent la même ; pour une surface libre, `grille`, taille de sa grille de points de contrôle, `isos`, ses lignes intérieures, et `puis`, second geste : le point et l'étape où il commence). Plafonds contrôlés par `tools/test_palette.py` : 300 Ko par outil, 5 Mo en tout.

**Format retenu** : l'objet en images, la courbe, les points et le curseur dessinés par la carte (`plugin/PaletteDemo.cs`), avec un `UITimer` à 30 images par seconde.

| | Garde-corps | Remarque |
|---|---|---|
| Planche et dessin direct (retenu) | 280 Ko, deux thèmes | n'emploie que `DrawImage` et des tracés, comme les icônes ; bords transparents ; mouvement du curseur continu |
| GIF animé | 984 Ko, deux thèmes | transparence sans demi-teinte ; lecture par Eto non essayée |
| Tout en vectoriel | non fait | un arbre ou un meuble compte des milliers de faces à redessiner à chaque image |

**Rien n'est lu avant l'arrêt de la souris** : le bouton arme un minuteur, les fichiers sont ouverts avec la carte et libérés à sa fermeture. La carte se ferme à la sortie du bouton, au clic, et d'elle-même si la souris n'est plus sur le bouton, si la palette disparaît ou si Rhino passe derrière une autre application.

**Voir sans Rhino** : `python3 -B tools/voir_demos.py planche rhino/palette/demos DOSSIER` (toutes, six instants chacune, clair et sombre), `… images garde-corps DOSSIER` (images, GIF et MP4), `… places` (placement), `… carte garde-corps DOSSIER` (la carte à l'écran).

## Désinstaller

Le Gestionnaire de paquets retire le dossier du paquet : le plugin, donc le panneau et ses commandes, les icônes, les macros livrées et le témoin de premier lancement (`palette-ouverte.txt`). La palette n'ajoute rien aux barres d'outils ni à l'espace de travail de Rhino.

Reste, comme avant la palette, le dossier de données de Curiosity : pièces téléchargées, et désormais `macros.txt` (les macros de l'utilisateur) `palette.json` (dernier type choisi par outil) et, si on a refusé l'ouverture au démarrage, `palette-pas-au-demarrage.txt`, ou les démonstrations, `palette-sans-demonstrations.txt`. Il est gardé exprès, pour retrouver ses macros en réinstallant. Pour tout effacer, supprimer ce dossier :

- Mac : `~/Library/Application Support/Curiosity`
- Windows : `%APPDATA%\Curiosity`

## Technique retenue, et pourquoi

Un panneau Eto enregistré par le plugin (`Panels.RegisterPanel`), et non un fichier de barre d'outils `.rui`.

| | Fichier `.rui` | Panneau du plugin (retenu) |
|---|---|---|
| Rhino 7 Mac | non pris en charge | oui |
| Rhino 8 et 9 Mac | comportement confus d'après le forum | oui |
| Windows | oui | oui |
| Désinstallation | Rhino recopie le fichier hors du paquet ; des barres sont restées après désinstallation | part avec le plugin |
| Mise à jour | copie pas toujours rafraîchie (corrigé dans Rhino 8 SR15) | immédiate |
| Icônes claires et sombres | deux jeux d'images | dessinées dans la couleur du texte |

Sources McNeel :

- [Creating and Deploying Plugin Toolbars](https://developer.rhino3d.com/guides/rhinocommon/create-deploy-plugin-toolbar/) (guide pour Windows) et [Rhino UI System](https://developer.rhino3d.com/guides/general/rhino-ui-system/) : le `.rui` et sa copie dans le dossier de l'utilisateur ;
- [Tabbed Panels](https://developer.rhino3d.com/guides/rhinocommon/tabbed-panels/) : les panneaux, en Eto sur Windows et Mac ;
- [Loading Tool Palettes (Mac)](https://developer.rhino3d.com/guides/rhinocommon/loading-tool-palettes-mac/) : les palettes de Rhino 5 à 7 sur Mac, à importer à la main ;
- forum McNeel : [99723](https://discourse.mcneel.com/t/99723) (pas de `.rui` sur Mac), [149422](https://discourse.mcneel.com/t/149422) (barres restées après désinstallation), [182847](https://discourse.mcneel.com/t/182847) (barres non mises à jour), [170373](https://discourse.mcneel.com/t/170373) (Rhino 8 Mac), [210796](https://discourse.mcneel.com/t/210796) (panneau vide à la réouverture).

### Limites par version

- **Rhino 7, Mac** : la palette est une fenêtre flottante, elle ne s'ancre pas à côté des calques.
- **Rhino 8 et 9, Mac** : `OpenPanelAsSibling` y vaut `OpenPanel` ; l'emplacement du premier affichage est choisi par Rhino. Un développeur a signalé un panneau resté vide à la réouverture dans Rhino 8 (McNeel ne l'a pas reproduit) : à regarder pendant la revue.
- **Windows, 7 à 9** : s'ouvre en onglet à côté des calques. Aucun essai sous Windows.
- **Rhino 7, toutes plateformes** : le bouton « Importer un fichier IFC » est là, la commande répond qu'il faut Rhino 8 ou 9.
- **Partout** : le plugin est maintenant chargé au démarrage de Rhino, sans quoi la palette ne pourrait pas revenir d'une séance à l'autre. Voir « Coût au démarrage ».

## Coût au démarrage

Au chargement avec Rhino, le plugin s'abonne à des événements de Rhino, enregistre le panneau avec son icône d'onglet, et regarde si deux petits fichiers du poste existent. Ni Python, ni catalogue, ni réseau, ni recherche de mise à jour. Le panneau ne se construit que si Rhino l'affiche ; ses icônes sont lues au premier dessin.

Le panneau lit toujours ses fichiers à côté du `.rhp`, même quand `CuriosityDev` désigne un autre dossier : passer par le dossier de développement comparerait tout le code avec le serveur pendant le démarrage. Conséquence : boutons, icônes et macros livrées du menu sont ceux du paquet installé, pas ceux de la branche choisie.

| Étape | Mesuré hors Rhino (Mac, à froid, 3 passages) | À ne pas dépasser dans Rhino |
|---|---|---|
| Chargement : enregistrement du panneau seul | 0,8 ms | 50 ms, `OnLoad` entier |
| Fabrication du panneau, s'il est affiché | 15 à 17 ms | 100 ms |
| Lecture des 17 icônes, au premier dessin | 9 ms | 50 ms |

La première colonne est prise avec des doublures de Rhino : elle ne compte pas ce que Rhino fait lui-même pour charger un `.rhp` et ancrer un panneau. Seule la revue le dira. Les plafonds sont des objectifs, pas des mesures.

Un effet du chargement au démarrage : un objet lié à une courbe suit sa courbe dès l'ouverture du fichier, sans attendre une première commande Curiosity.

`tools/test_palette.py` refuse tout appel à Python, au dossier de développement ou au réseau dans le chargement et dans la fabrication du panneau.

## Pour modifier la palette

| Quoi | Où |
|---|---|
| Boutons, ordre, infobulles, catégorie du clic droit | `rhino/palette/boutons.txt` |
| Icônes | `rhino/palette/icones/<clé>.svg` |
| Démonstrations | `rhino/palette/demos/`, faites par `tools/demos_palette.py` ; carte dans `plugin/PaletteDemo.cs` |
| Macros livrées | `rhino/palette/macros.txt` |
| Panneau et commandes | `plugin/Palette.cs`, lecture des fichiers dans `plugin/PaletteDonnees.cs` |
| Type par défaut, reconnaissance des objets posés | `rhino/gdl_palette.py` |
| Pose et enregistrement d'une macro | `rhino/palette_macro.py` |
| Icône de l'onglet | `plugin/palette.ico`, produite par `tools/palette_icone.py` |

**Un outil nouveau** : une ligne dans `boutons.txt`, une icône, une ligne dans `gdl_palette.OUTILS`, une classe `OutilCommand` de trois lignes dans `Palette.cs`. `python3 -B tools/test_palette.py` dit ce qui manque ; `tools/paquet.sh` le lance.

**Style des icônes** : grille de 20 × 20, trait de 1,4, bouts ronds, sans fond ni couleur. Le trait à demi effacé (`opacity="0.45"`) est la géométrie de départ (la courbe, le mur), le trait plein est l'objet posé. Seulement des `<path>` avec les ordres `M L H V C Z` en coordonnées absolues : la palette les dessine elle-même.

**Du bouton au code Python** : le plugin dépose une demande datée dans le domaine d'application .NET (`Curiosity.palette`), lance `gdl.py`, qui la lit une fois par `gdl_palette.demande()`. Une demande de plus de 20 secondes est ignorée. Rien n'est écrit dans le document.

## Revue dans Rhino (à faire, au feu vert de l'éditeur)

Document neuf, en mètres. Construire le paquet par `tools/paquet.sh` sans option, puis l'installer depuis un dossier local ajouté aux sources du Gestionnaire de paquets. Noter la version de Rhino et la plateforme à chaque passage.

1. **Premier lancement.** Redémarrer Rhino : la palette s'ouvre seule, avec 24 boutons et un trait de séparation. Quitter et relancer : elle ne se rouvre pas d'elle-même si on l'a fermée, elle revient si on l'a laissée ouverte, et elle n'est pas vide.
2. **Aspect.** Icônes nettes en thème clair puis sombre ; survol et appui visibles ; infobulles ; panneau étroit (une colonne), large, puis trop court (ascenseur, pas de bouton coupé).
3. **Commande.** `CuriosityPalette` deux fois : cachée, puis montrée.
4. **Clic avec sélection.** Tracer une polyligne ; la sélectionner ; Garde-corps, Moulure, Banquette, Cuisine : chacun ouvre ses options sans passer par le catalogue. Rectangle : Escalier (trémie), Pieds, Cadre. Courbe ouverte : Escalier (ligne de foulée). Surface : Mur-rideau ; Végétation ouvre son catalogue réduit, puis l'essence choisie prend la surface.
5. **Clic sans sélection.** Chaque outil demande son entrée ; Échap annule sans message d'erreur. Cadres, Mobilier, Luminaires et Végétation ouvrent un catalogue réduit à leur famille, dispositions comprises ; aucun luminaire dans celui de Mobilier.
6. **Clic pendant une commande.** Lancer `_Line`, puis cliquer un bouton : la ligne est abandonnée, l'outil part.
7. **Objet sélectionné.** Garde-corps posé et sélectionné : le bouton Garde-corps rouvre ses options, le bouton Pieds non ; « Modifier l'objet sélectionné » les rouvre aussi.
8. **Clic droit.** Le catalogue s'ouvre sur la bonne catégorie. Y choisir un autre type, puis cliquer le bouton : c'est ce type qui est posé.
9. **Macros.** Poser les 18 macros livrées. Enregistrer un garde-corps modifié, le poser par le clic droit, puis par `_CuriosityMacro`. Ouvrir le fichier des macros.
10. **Deux documents ouverts (Mac).** L'outil pose dans le document au premier plan.
11. **Mise à jour.** Installer par-dessus un paquet de version supérieure : la palette ne se rouvre pas d'elle-même si elle était fermée, les macros de l'utilisateur sont gardées.
12. **Temps de démarrage.** Palette laissée ouverte, relancer Rhino, attendre l'affichage de la palette, puis `_-CuriosityPalette _Mesures _Enter` : la ligne de commande donne le chargement du plugin (`OnLoad`), la fabrication du panneau et la lecture des icônes. Noter trois lancements et comparer aux plafonds de « Coût au démarrage ». Pour ce que Rhino y ajoute, chronométrer du clic sur l'icône de Rhino à la fenêtre prête, cinq fois par cas, le premier lancement écarté : palette ouverte ; palette fermée mais réglage à Oui ; réglage à Non. Comparer les médianes. Recommencer un lancement avec `CuriosityDev` sur le serveur, serveur débranché : aucune attente.
13. **Réglage « au démarrage ».** Décocher « Ouvrir la palette avec Rhino », palette ouverte, relancer deux fois : la palette ne revient pas ; au second lancement, le Gestionnaire de plug-ins montre Curiosity non chargé. `CuriosityPalette` l'ouvre et elle reste ouverte. Recocher, relancer : noter s'il faut un ou deux lancements pour qu'elle revienne.
14. **Désinstallation.** Désinstaller, relancer : plus de panneau « Curiosity », plus de commandes, plus de dossier du paquet ; le dossier de données est toujours là.
15. **Démonstrations.** Laisser la souris sur Garde-corps, puis sur chacun des autres outils : la carte s'ouvre à côté de la palette, entière, sans prendre le clavier (taper une commande pendant qu'elle est là). Passer vite sur tous les boutons : rien ne s'ouvre. Cliquer, clic droit, quitter le bouton, fermer la palette : la carte disparaît. Palette flottante, ancrée à gauche, à droite, puis sur un second écran ; thème clair puis sombre. Décocher « Démonstrations au survol » : l'infobulle du système revient.

À faire dans Rhino 9 Mac d'abord, puis Rhino 7 et 8 Mac, puis sous Windows.
