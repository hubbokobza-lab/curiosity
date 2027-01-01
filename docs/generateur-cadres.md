# Générateur de cadres

Rapport du 07/12/2026, mis à jour le 30/12/2026 (plugin 0.5.2).

## État au 30/12/2026 (plugin 0.5.2)

- L'outil est dans le plugin depuis la 0.4 : catégorie « Cadres et tableaux », 11 modèles et la disposition « Accrochage de cadres » ; commande directe `CuriosityCadres`.
- **Fenêtre** : schéma coté (face et profil : baguette, passe-partout, dimensions hors tout ou de la feuille). L'onglet Modulation est retiré de l'interface : la section « Modulateurs » décrit un code toujours présent mais caché.
- **Accrochage sur la face d'un volume** : l'emprise de la disposition peut être la face d'un mur, les cadres regardent vers l'extérieur du volume ([generateur-dispositions.md](generateur-dispositions.md)).
- « Changer de type… » remplace un cadre par un autre sur son rectangle. Maillages en quadrilatères.
- **Banque d'images** : la décision ci-dessous est celle du 07/12. Cette note ne dit pas si la Release `images-1` a été publiée ; le paquet contient la liste `data/images/sources.csv`, pas les images.
- Les nouveautés de la 0.5.2 sont vérifiées hors Rhino ; la revue du 07/12 ci-dessous reste le dernier passage dans Rhino consigné ici.

## Images : une par tableau, et les vôtres (0.5.7)

- **Dans une disposition**, chaque tableau a son image : aucune ne revient sur un mur tant que le motif en a d'autres (`gdl_cadres.tirages`). Avant, tous les cadres de même taille montraient la même.
- **Cadres posés un à un** : chacun tire une autre image que le précédent.
- **« Mon dossier d'images… »**, dans l'onglet Image d'un cadre et dans « Tableaux » d'une disposition : tous les JPEG et PNG du dossier servent, à tour de rôle, sans ceux de ses sous-dossiers. Les images restent où elles sont : un dossier déplacé laisse les cadres sans image à la prochaine modification. L'orientation notée par un téléphone (EXIF) n'est pas lue.
- **La banque** est passée de 63 images à plus de 230, avec un motif « Estampe ». Liste : `data/images/sources.csv` ; pages regardées puis refusées : `data/images/ecartees.txt`. Compléter : `python3 tools/banque_images.py --ajouter`.
- Un cadre déjà posé garde son image, même rouvert : seuls le motif, le tirage, le dossier ou l'orientation la changent (`values["tirage"]`).
- Les images qui manquent sont téléchargées ensemble, quatre à la fois, à leur première apparition. Si un musée en refuse une, une autre la remplace : un mur ne montre pas de cadre vide. Essai : `tools/test_tableaux.py`.

## Banque d'images : décision à prendre (07/12)

La banque compte **63 images, 24 Mo**, rangées en 7 motifs (photographie 8, peinture 9, abstrait 12,
cinéma 8, architecture 10, botanique 8, affiche 8). Elles sont dans `travail/images/` (non versionné) ;
seule la liste est dans le dépôt : `data/images/sources.csv` (titre, auteur, date, source, licence,
page d'origine, adresse de téléchargement, taille en pixels). Une planche de contrôle se regarde dans
un navigateur : `travail/images/planche.html`.

À la pose d'un cadre, l'image tirée est cherchée dans cet ordre : `travail/images/` du poste de
développement, puis le dossier des objets de Curiosity (image déjà téléchargée), puis la Release GitHub
`images-1`, puis l'adresse d'origine notée dans la liste (musée de Cleveland, Wikimedia Commons).

**Aujourd'hui, sans Release, un poste qui n'a pas `travail/images/` télécharge donc chaque image à son
adresse d'origine**, la première fois qu'un cadre la montre. Cela marche sans rien publier, mais
dépend de deux sites tiers, et Wikimedia limite le débit (deux refus « 429 » pendant la constitution
de la banque).

La publication proposée, à décider par l'éditeur :

```bash
gh release create images-1 travail/images/*.jpg --repo hubbokobza-lab/curiosity --title "Banque d'images des cadres" --notes-file data/images/sources.csv
```

- Ce que cela publie : 63 fichiers JPEG (1 400 pixels au plus grand côté) sur le dépôt, visibles de
  tous si le dépôt est public.
- Licences : 38 images du Cleveland Museum of Art, programme Open Access, marquées **CC0** par le
  musée ; 25 images de Wikimedia Commons (24 marquées **domaine public**, 1 CC0), retenues seulement pour des
  auteurs morts avant 1956 (domaine public en France aussi : Méliès, Muybridge, Marey, af Klint,
  Kandinsky, Malevitch, Klee, Mondrian, Delaunay, Taeuber-Arp, Blossfeldt, Haeckel, Redouté).
- Points à regarder avant de publier : la mention « domaine public » de Commons est déclarative
  (je n'ai pas vérifié chaque notice une à une) ; l'image de *Caligari* a pour auteur indiqué le
  studio Decla-Bioscop (film de 1920, réalisateur mort en 1938, scénaristes morts en 1944 et 1954) ;
  les deux affiches du Cinématographe Lumière viennent de Gallica (Brispot mort en 1928, Auzolle en 1942).
- **Unsplash est écarté** : sa licence n'est plus CC0 depuis 2017 et interdit de rassembler ses
  photos pour constituer un service d'images. L'Art Institute of Chicago (CC0) est écarté pour une
  raison technique : son API est derrière un contrôle anti-robot.
- Pour refaire ou agrandir la banque : `python3 tools/banque_images.py` (les recherches par motif sont
  en tête du fichier), puis relire la planche.

## Ce qui est fait

| Fichier | Rôle |
|---|---|
| `rhino/gdl_cadre.py` | Le générateur : tracé, profils, pièces, matériaux, bloc, pose, modification, mise à jour sur rectangle. |
| `rhino/gdl_cadre_images.py` | La banque : liste, tirage par motif et graine, téléchargement, recadrage. Sans Rhino. |
| `rhino/gdl_cadres.py` | Branchement sur la disposition dans une emprise (`DISPOSABLES`) et cibles de modulation. |
| `rhino/cadre_maj.py` | Script qui remet tous les cadres sur leur rectangle modifié. |
| `rhino/gdl.py` | Entrée « Cadre » au sélecteur (11 modèles), catégorie « Cadres et tableaux ». |
| `tools/banque_images.py` | Constitution de la banque et de sa liste. |
| `tools/rhino_revue_cadres.py` | Revue dans Rhino : pose, contrôles, captures, ménage. |

### Le cadre

- **Entrée** : un rectangle déjà tracé donne le format hors tout et la position (rectangle debout sur
  un mur : la face regarde vers la caméra de la vue active ; rectangle à plat : cadre posé face en
  l'air). Sans rectangle (Entrée) : un point au mur, puis un point côté pièce. Tout refus est expliqué
  (courbe ouverte, parties courbes, pas 4 sommets, angles non droits).
- **Format** : 13 formats courants (10 × 15 à 70 × 100, A4, A3, deux carrés) ou sur mesure, portrait
  ou paysage ; les dimensions sont au choix hors tout ou celles de la feuille (le cadre s'ajoute autour).
- **Type** : cadre à baguette, sous-verre à pinces (carton de fond, verre, 4 pinces, 6 ou 8 au-delà
  de 60 cm), ou toile sans cadre (châssis épais, image retournée en miroir sur les chants).
- **Forme** : rectangulaire, ou ronde ou ovale (inscrite dans le format ; cadre à baguette seulement,
  en maillage). **Miroir** : choix « Miroir » à la place de l'image.
- **Baguette** : largeur 1 à 15 cm, profondeur 1,5 à 10 cm, six profils : plat, caisse américaine
  (toile flottante, sans verre ni passe-partout), doucine, dorée à gorge, jonc demi-rond, Art déco à
  gradins. Références : baguette plate des cadres d'atelier, caisse américaine des toiles sur châssis,
  doucine des encadrements classiques, cadre à gorge Louis XVI simplifié, jonc des années 50, cadres à
  ressauts des années 30.
- **Finitions** (matériaux Rhino) : chêne et noyer (veinage fabriqué par le code, dans le sens de la
  baguette), noir et blanc laqués, laiton et doré (métaux). Verre facultatif.
- **Passe-partout** facultatif : largeur 0 à 30 cm, supplément en bas (image décentrée vers le haut,
  comme le font les encadreurs), quatre couleurs de carton, biseau.
- **Image** : motif (ou « tous motifs »), tirage n° (la graine), ou « Mon fichier… » (JPEG, PNG), ou
  aucune. L'image remplit la vue **sans déformation** : l'excédent est rogné, centré. Le tirage préfère
  une image de même orientation que la vue. Titre, auteur, source, licence et page d'origine sont écrits
  sur l'objet (Propriétés > Texte utilisateur).
- **Mise à jour** : le cadre garde l'identifiant de son rectangle et ses réglages. Commande Curiosity,
  cadre sélectionné : il se remet sur son rectangle s'il a changé, puis rouvre ses réglages.
  `rhino/cadre_maj.py` le fait pour tous les cadres du modèle.
- **Légèreté** : un cadre à baguette = 3 à 5 pièces (baguette : un seul solide fermé ; dos ; image : un
  maillage d'un quadrilatère ; passe-partout ; verre : une surface). Un bloc par jeu de réglages,
  réutilisé. La baguette est faite de surfaces réglées entre les coupes d'onglet, sans opération
  booléenne.

### Disposition (outil commun de la branche `dispositions`)

Pas de répétition maison : le mur d'accrochage de démonstration a été retiré le 07/12. Les cadres sont
branchés sur la disposition dans une emprise par `rhino/gdl_cadres.py`, liste `DISPOSABLES`
(`docs/disposition-interface.md`) : onze éléments « Cadre : … », un par modèle. Le préréglage « Cadres
au mur » de `gdl_disposer` les utilise à la place du « Tableau 27 » provisoire (chêne, noir à grand
passe-partout, doré à gorge).

- `gdl_cadres.cadre(dims, reglages)` fabrique le cadre à `A × ZZYZX` hors tout ; l'épaisseur `B` donne
  la profondeur de la baguette. Il rend une seule géométrie, une référence au bloc du cadre : la
  disposition ne transporte que des couleurs, le bloc imbriqué garde matériaux et image.
- Fonctions directes, pour un autre appelant : `gdl_cadre.encombrement(l, h, reglages)`,
  `gdl_cadre.fabriquer(doc, l, h, reglages, rang)`, `gdl_cadre.poser(doc, plan, l, h, reglages, rang, courbe)`.

Ce qui manque à l'outil commun pour un bel accrochage :

1. **Une image par cadre** : fait en 0.5.7, voir plus haut.
2. **Des réglages modulés par élément.** Seuls l'écart et la taille sont modulables. Pour faire varier
   baguette, passe-partout, format et finition d'un cadre à l'autre, `objet` devrait recevoir les
   valeurs modulées des cibles que l'élément déclare.
3. **Un vrai accrochage « salon ».** Attendu : plusieurs rangées autour d'un axe horizontal commun
   (à 1,50 m du sol par défaut), les grands formats au centre et les petits autour, un écart constant
   dans les deux sens (5 à 8 cm), le tout centré dans l'emprise ; et une variante « grille » où les
   cadres d'une rangée sont alignés par le haut ou par l'axe.

### Modulateurs

Les quatre réglages modulables sont déclarés par `gdl_cadres.cibles()` avec `M.cible`
(`docs/modulation-interface.md`) ; `gdl_cadres.moduler(reglages, valeurs)` les applique dans leurs bornes.

| Cible | Minimum | Maximum | Pas |
|---|---|---|---|
| Largeur de la baguette | 0,01 m | 0,12 m | 0,005 m |
| Largeur du passe-partout | 0 m | 0,20 m | 0,005 m |
| Format (rang dans la liste des 13 formats) | 0 | 12 | 1 (entier) |
| Finition (rang : chêne, noyer, noir, blanc, laiton, doré) | 0 | 5 | 1 (entier) |

**Ces cibles ne sont branchées à aucun onglet aujourd'hui** : un cadre seul n'a rien de répété, et la
disposition commune ne sait pas encore les transmettre (point 2 ci-dessus).

## Revue dans Rhino 9 (07/12/2026, par script)

Un créneau, deux passages de `tools/rhino_revue_cadres.py` dans Rhino 9.1 (document « Sans titre », en
centimètres) : un en Python 3, un en IronPython 2.7 (le moteur de Rhino 7). Tout est posé à 120 m sous
le sol sur un calque « revue cadres », retiré à la fin : **0 objet restant**. Comptes rendus et
captures : `travail/revue/cadres/revue-python3.txt`, `revue-ironpython.txt`, et 8 images par moteur.

### (a) Ce qui marche, vu dans Rhino 9

| Contrôle | Résultat (passage IronPython) |
|---|---|
| Les 11 modèles, à 50 × 70 cm | 2 à 9 pièces chacun ; boîte 0,500 × 0,700 m exacte ; rien derrière le mur ; solides fermés |
| Temps de pose | 1,0 s pour le premier (matériaux et texture du bois créés), 0,02 à 0,03 s ensuite, 0,4 s pour la caisse américaine, 0,13 s pour les cadres ronds et ovales |
| Les 6 profils (baguette 6 cm, profondeur 4 cm) | baguette de 24 à 48 faces, solide fermé et valide pour chacun |
| Rectangle tracé 0,80 × 0,60 debout | cadre à 0,800 × 0,600, face vers la caméra |
| Rectangle agrandi à 1,00 × 0,90 | 1 cadre remis à jour ; un deuxième passage ne refait rien |
| Refus | courbe ouverte, losange, triangle, cercle : chacun refusé avec sa phrase |
| Rectangle à plat + fichier de l'utilisateur | cadre face en l'air, image du fichier |
| Disposition commune (préréglage « Cadres au mur ») | 11 éléments « Cadre : … » branchés ; 27 cadres, 8 blocs, 0,2 s ; devant le mur, sans chevauchement |
| Fenêtre de réglages | construite sans être montrée : 3 onglets, aperçu de 84 traits ; format, largeur libre et passe-partout trop large corrigés comme prévu |

Vu sur les captures (mode Rendu) : images recadrées sans déformation, passe-partout, profils lisibles,
caisse américaine avec sa toile flottante, toile sans cadre, miroir ovale doré, cadre rond laiton,
accrochage par la disposition commune.

Corrigé pendant le créneau, puis revu au second passage :

- cadre rond ou ovale : la baguette en maillage était ouverte (sommets non réunis) ; elle est fermée ;
- dorée à gorge : le boudin extérieur dépassait le format de 1 mm de chaque côté ; boîte exacte ;
- veinage du bois : grosses marbrures en biais ; veines plus fines et plus droites.

### (b) Ce qui reste

- Le verre voile un peu l'image en mode Rendu (reflet du fond clair). À régler sur le matériau du
  verre, ou décocher « Verre ».
- Le veinage du bois reste une texture fabriquée, discrète de près ; une vraie photo de chêne et de
  noyer serait plus juste.
- Sous-verre à pinces : la boîte fait 0,502 × 0,702 m, les pinces dépassent de 1 mm par côté (voulu,
  mais le format demandé est celui du verre).
- La banque d'images n'est pas publiée (décision en tête de ce rapport).

### (c) Non vérifié

- **Rhino 7 lui-même** : seul son moteur (IronPython 2.7) a été essayé, dans Rhino 9.
- La fenêtre de réglages **à la souris** (elle n'a pas été montrée) et le bouton « Mon fichier… ».
- Le point au mur sans rectangle (deux clics), et l'entrée par le sélecteur.
- Le téléchargement d'une image sur un poste sans `travail/images/` (ici toutes étaient sur place).
- Un document en millimètres ou en mètres (revue faite en centimètres).

### (d) Essais à la main

1. **Cadre sur un rectangle.** Vue de face : commande `Rectangle`, tracer 50 × 70 cm sur un mur.
   Sélectionner le rectangle, lancer Curiosity, catégorie « Cadres et tableaux », « Baguette chêne », OK.
   Attendu : un cadre exactement sur le rectangle, face vers vous, avec une image.
2. **Mise à jour.** Agrandir le rectangle (poignées ou `Echelle1D`). Sélectionner le cadre, lancer
   Curiosity. Attendu : le cadre se remet sur le rectangle, puis ses réglages s'ouvrent.
3. **Réglages.** Dans la fenêtre : changer le profil (doucine, gorge, gradins), la finition, la
   largeur de baguette, cocher le passe-partout et lui donner un supplément en bas. Attendu : l'aperçu
   suit ; l'image n'est jamais déformée.
4. **Image.** Onglet Image : changer le motif, puis le tirage n°. Puis « Mon fichier… » et choisir un
   JPEG. Attendu : l'image change ; Propriétés > Texte utilisateur donne titre, auteur, licence.
5. **Sans rectangle.** Rien de sélectionné, Curiosity, « Dorée à gorge », Entrée à la question de la
   courbe, cliquer un point sur un mur, puis un point côté pièce.
6. **Ronds et toile.** Poser « Miroir ovale doré », « Cadre rond laiton », « Toile sans cadre ».
7. **Accrochage.** Tracer un rectangle de 4 × 2,5 m debout, lancer la disposition dans une emprise,
   préréglage « Cadres au mur ». Attendu : une vingtaine de cadres, trois modèles, sans chevauchement.
8. **Refus.** Sélectionner un cercle, lancer un cadre. Attendu : une phrase qui explique le refus.
9. **Rhino 7** : refaire les tests 1 à 3.
