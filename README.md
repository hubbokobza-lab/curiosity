# Curiosity

<a href="https://www.bouchaudarchitectes.com/"><img src="docs/logo-bouchaud-architectes.svg" alt="Bouchaud Architectes" width="320"></a>

**Curiosity est un outil conçu, développé et édité par [Bouchaud Architectes](https://www.bouchaudarchitectes.com/), agence d'architecture parisienne, dans le cadre de son pôle de recherche Hors-Piste.**

> **L'outil de l'architecte doit exemplifier le savoir-faire.**
>
> Un logiciel de dessin sait tracer un escalier sans rien savoir des escaliers. Curiosity part de l'idée inverse : chaque outil porte en lui une part du métier qu'il dessine. L'escalier connaît la règle de Blondel, le garde-corps sa norme, la ferronnerie ses volutes et ses colliers, la pièce de bois le sens de son fil, le rideau la façon dont il tombe.
>
> Dessiner avec l'outil, c'est donc aussi rencontrer ce savoir, le régler, le discuter, et avoir envie d'aller voir plus loin. D'où le nom : Curiosity.

Ce sont des outils de dessin et du mobilier pour Rhino : garde-corps, mur-rideau, escalier, fenêtre, moulure, banquette, cuisine, végétation, chaises, tables, rangements. On les choisit dans un catalogue, on règle leurs options, et on peut les modifier après les avoir posés, comme dans un logiciel BIM.

<a href="https://youtu.be/sPed8khqblY"><img src="docs/film-youtube.jpg" alt="Voir le film de Curiosity sur YouTube : une ligne traverse une maison et fait apparaître banquette, garde-corps, mur-rideau, mobilier et végétation" width="100%"></a>

**[Voir le film avec le son](https://youtu.be/sPed8khqblY)** (38 s). **[Voir les démonstrations, outil par outil](https://www.youtube.com/playlist?list=PLAPsph-TYqpE)**. Musique : « Touch of Funk », JMHBM / Beat Mekanik, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr), morceau adapté au montage.

- Paquet Rhino : `curiosity`, dans le Gestionnaire de paquets de Rhino 8 et 9
- Journal des modifications : [CHANGELOG.md](CHANGELOG.md)
- Fabriquer son propre objet, seul ou avec une IA : [docs/creer-un-objet.md](docs/creer-un-objet.md), avec un modèle à copier
- Version publique, version de test et ce qui a été vérifié : voir [État](#état)

Curiosity s'est appelée gdl-rhino (0.1), puis Rhinothèque (0.2), et porte son nom actuel depuis la 0.3.

**Contact** pour toute anomalie, question ou demande d'objet : [h.bokobza@bouchaudarchitectes.com](mailto:h.bokobza@bouchaudarchitectes.com)

## Ce que fait Curiosity

- **Des outils de dessin** : on trace une courbe, une surface ou un volume, et l'outil pose l'objet dessus. Ils remplacent les outils d'Archicad absents de Rhino.
- **211 pièces de mobilier** modélisées en code : sièges, canapés, tables, rangements, lit, luminaires, extérieur, avec les trois lampes Rivage en tête des luminaires. Leurs dimensions se règlent après la pose.
- **Quelques pièces d'Archicad** (46) pour la cuisine, le garde-corps et le mur-rideau. Un objet Archicad (GDL) est un petit programme qui dessine l'objet selon ses paramètres ; Curiosity le lit avec son propre interpréteur, écrit en Python.
- **Un import IFC** et un **pilotage par script**, sans fenêtre.

Jusqu'à la version 0.4, Curiosity proposait toute la bibliothèque d'Archicad. Elle n'est plus ni téléchargée ni montrée ; le code reste, et la variable d'environnement `CURIOSITY_ARCHICAD=1` la remontre sur un poste où elle est installée.

## Installation

1. Dans Rhino 8 ou 9 : commande `PackageManager`, rechercher **curiosity**, installer, puis redémarrer Rhino.
2. Lancer la commande `Curiosity` (ou son raccourci `GDL`). La cuisine, le garde-corps et le mur-rideau téléchargent quelques pièces (2,5 Mo) depuis ce dépôt à leur première utilisation ; le reste fonctionne sans connexion.

**Rhino 7 n'est pas pris en charge** : Curiosity n'y fonctionne pas, même si le Gestionnaire de paquets de Rhino 7 propose encore la 0.5.3 et les précédentes. Les outils décrits ici sont ceux de la version publique, la 0.5.9 ; ce qui en a été essayé, et dans quelle version de Rhino, est dit dans [État](#état).

## Utilisation

- **`Curiosity`, sans sélection** : ouvre le catalogue. Catégories à gauche, vignettes au centre, fiche de l'objet à droite, recherche dans tout le catalogue. Choisir un objet, régler ses options, le placer.
- **`Curiosity`, avec une courbe, une surface ou des points sélectionnés** : ouvre le catalogue sur « Avec cette courbe » : huit propositions au plus, celles qui peuvent se poser sur ce qu'on a dessiné. Un clic pose l'outil. « Tout le catalogue » reste à un clic, et la recherche cherche partout.
- **`Curiosity`, avec un objet posé sélectionné** : rouvre ses options et le met à jour sur place. Le bouton **Changer de type…** remplace l'objet par un autre qui se pose sur la même géométrie (un garde-corps en moulure ou en banquette sur sa courbe, un escalier droit en quart tournant), en gardant sa place et son calque.
- **La palette** (`CuriosityPalette` pour la montrer ou la cacher) : un panneau avec un bouton par outil, ouvert une fois après l'installation. Clic : l'outil, sur la sélection. Clic droit : le catalogue sur la bonne catégorie, et des macros (l'outil avec ses réglages), auxquelles on ajoute les siennes. Chaque outil a aussi sa commande (`CuriosityGardeCorps`, `CuriosityMoulure`…), utilisable en alias. Voir [docs/palette.md](docs/palette.md). Pas encore vue dans Rhino.
- **La fenêtre d'options** est la même pour tous les outils : l'aperçu en volume reste fixe à gauche, avec le contrôle (norme, règlement) dessous quand l'outil en a un ; les réglages sont à droite, en onglets à icônes, l'unité à côté du champ ; le type se choisit en vignettes. La plupart des outils ont un schéma coté, où chaque cote porte la lettre de son champ, et la pièce qu'on règle passe en bleu dans l'aperçu. Chaque couleur a sa pastille, et se remplace par une teinte libre ou par une image à l'échelle ([docs/teintes.md](docs/teintes.md)). Voir [docs/fenetre-options.md](docs/fenetre-options.md).
- **`CuriosityRegenerer`** : vérifie tout le document et refait les objets dont la courbe a changé (escalier, garde-corps) ou dont un bloc du dessin employé comme élément a été modifié (banquette, garde-corps, moulure, mur-rideau).
- **`CuriosityMiseAJour`** : vérifie tout de suite s'il existe une version plus récente des pièces d'Archicad (le plugin le fait seul, une fois par heure au plus).

Ces pièces sont rangées dans `~/Library/Application Support/Curiosity/` (macOS) ou `%APPDATA%\Curiosity\` (Windows). Hors ligne, la dernière version téléchargée reste utilisée.

## Les outils

Le principe est toujours le même : on dessine une courbe, une surface ou un volume, on le sélectionne, on lance `Curiosity` et on choisit l'outil. L'outil pose sa proposition avec des réglages par défaut ; l'objet garde ses réglages et se modifie en le resélectionnant.

<table>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/garde-corps-sombre.webp"><img src="docs/demos/garde-corps-clair.webp" alt="Démonstration animée : Garde-corps" width="400"></picture></td>
<td><strong><a href="#garde-corps">Garde-corps</a></strong><br><br>On part de : une courbe.<br><br>Il pose : poteaux, barreaux ou panneaux, main courante, lisses, contrôlés contre la norme.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/mur-rideau-sombre.webp"><img src="docs/demos/mur-rideau-clair.webp" alt="Démonstration animée : Mur-rideau et boiseries" width="400"></picture></td>
<td><strong><a href="#mur-rideau-et-boiseries">Mur-rideau et boiseries</a></strong><br><br>On part de : une surface, plane ou ondulée, ou la face d'un volume.<br><br>Il pose : montants, traverses, panneaux.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/escalier-sombre.webp"><img src="docs/demos/escalier-clair.webp" alt="Démonstration animée : Escalier" width="400"></picture></td>
<td><strong><a href="#escalier">Escalier</a></strong><br><br>On part de : un point, une ligne de foulée ou un rectangle (trémie).<br><br>Il pose : marches, paliers, ce qui les porte, mains courantes.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/fenetre-sombre.webp"><img src="docs/demos/fenetre-clair.webp" alt="Démonstration animée : Fenêtre dans un mur" width="400"></picture></td>
<td><strong><a href="#fenêtre-dans-un-mur">Fenêtre dans un mur</a></strong><br><br>On part de : une courbe fermée posée sur un mur.<br><br>Il pose : une fenêtre et son trou.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/moulure-sombre.webp"><img src="docs/demos/moulure-clair.webp" alt="Démonstration animée : Moulure" width="400"></picture></td>
<td><strong><a href="#moulure">Moulure</a></strong><br><br>On part de : une courbe.<br><br>Il pose : corniche, plinthe ou cimaise.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/tour-sombre.webp"><img src="docs/demos/tour-clair.webp" alt="Démonstration animée : Profil" width="400"></picture></td>
<td><strong><a href="#profil">Profil</a></strong><br><br>On part de : un modèle prêt et un point, ou une courbe et son axe.<br><br>Il pose : une pièce tournée (balustre, poteau, pied) ou une moulure, composée d'éléments.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/banquette-sombre.webp"><img src="docs/demos/banquette-clair.webp" alt="Démonstration animée : Banquette" width="400"></picture></td>
<td><strong><a href="#banquette">Banquette</a></strong><br><br>On part de : une courbe.<br><br>Il pose : une banquette continue.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/pieds-sombre.webp"><img src="docs/demos/pieds-clair.webp" alt="Démonstration animée : Pieds de meuble" width="400"></picture></td>
<td><strong><a href="#pieds-de-meuble">Pieds de meuble</a></strong><br><br>On part de : un contour fermé.<br><br>Il pose : un jeu de pieds, avec ou sans cadre.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/cuisine-sombre.webp"><img src="docs/demos/cuisine-clair.webp" alt="Démonstration animée : Cuisine" width="400"></picture></td>
<td><strong><a href="#cuisine">Cuisine</a></strong><br><br>On part de : une ligne ou une polyligne.<br><br>Il pose : un linéaire de meubles bas et hauts.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/mobilier-sombre.webp"><img src="docs/demos/mobilier-clair.webp" alt="Démonstration animée : Dispositions" width="400"></picture></td>
<td><strong><a href="#dispositions">Dispositions</a></strong><br><br>On part de : une courbe fermée, une surface plane ou la face d'un volume ; une courbe ouverte pour un alignement.<br><br>Il pose : des objets répartis dans l'emprise ou le long de la courbe.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/vegetation-sombre.webp"><img src="docs/demos/vegetation-clair.webp" alt="Démonstration animée : Végétation" width="400"></picture></td>
<td><strong><a href="#végétation">Végétation</a></strong><br><br>On part de : des points, des courbes ou des surfaces.<br><br>Il pose : arbres, arbustes, touffes.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/cadres-sombre.webp"><img src="docs/demos/cadres-clair.webp" alt="Démonstration animée : Cadres" width="400"></picture></td>
<td><strong><a href="#cadres">Cadres</a></strong><br><br>On part de : un rectangle ou un point au mur.<br><br>Il pose : un cadre, un sous-verre, une toile ou un miroir.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/luminaires-sombre.webp"><img src="docs/demos/luminaires-clair.webp" alt="Démonstration animée : Luminaires" width="400"></picture></td>
<td><strong><a href="#luminaires">Luminaires</a></strong><br><br>On part de : un point, une courbe, un plafond ou un mur.<br><br>Il pose : un luminaire, ou plusieurs alignés, en trame, en grappe ou en rangée.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/tapis-sombre.webp"><img src="docs/demos/tapis-clair.webp" alt="Démonstration animée : Tapis" width="400"></picture></td>
<td><strong><a href="#tapis">Tapis</a></strong><br><br>On part de : une courbe fermée, une surface ou un point du sol.<br><br>Il pose : un tapis uni ou à motif réglable.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/coussins-sombre.webp"><img src="docs/demos/coussins-clair.webp" alt="Démonstration animée : Coussins" width="400"></picture></td>
<td><strong><a href="docs/generateur-coussins.md">Coussins</a></strong><br><br>On part de : des formes fermées à plat, et ce qui les reçoit.<br><br>Il pose : des coussins gonflés, posés ou adossés.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/rideau-sombre.webp"><img src="docs/demos/rideau-clair.webp" alt="Démonstration animée : Rideau" width="400"></picture></td>
<td><strong><a href="docs/generateur-rideau.md">Rideau</a></strong><br><br>On part de : une surface verticale, même courbe.<br><br>Il pose : un rideau plissé, pendu à sa tringle.</td>
</tr>
<tr>
<td width="48%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/demos/ceramiques-sombre.webp"><img src="docs/demos/ceramiques-clair.webp" alt="Démonstration animée : Céramiques et verres" width="400"></picture></td>
<td><strong><a href="#céramiques-et-verres">Céramiques et verres</a></strong><br><br>On part de : un point.<br><br>Il pose : un vase, un bol, un pichet, un verre… 22 modèles réglables.</td>
</tr>
</table>

| Sans animation | On part de | Ce qu'il pose |
|---|---|---|
| [Mobilier](#mobilier) | un point | une pièce de mobilier réglable |
| [Import IFC](#import-ifc) | un fichier `.ifc` | un maillage par élément |
| [Pilotage par script](#pilotage-par-script) | un script Python | les mêmes objets, sans fenêtre |

Les animations : on trace, l'objet se pose, on tire un point, il se refait, puis on change de type. Elles sont dessinées avec le code des outils (`tools/demos_github.py`), pas filmées dans Rhino.

**N'importe quel bloc du dessin** peut servir d'élément dans le mur-rideau, le garde-corps, la banquette et la moulure : onglet « Éléments », choisir un bloc du fichier ou « Bloc du dessin… » pour désigner des objets. Rien n'est obligatoire : sans bloc, l'outil utilise son composant par défaut. Quand le bloc est modifié ensuite, le bouton « Mettre à jour depuis le bloc » des options, ou la commande `CuriosityRegenerer`, refait l'objet avec ses réglages.

**« Aucun » pour retirer un élément** : chaque élément du garde-corps (poteaux, barreaux, panneaux, main courante, lisses) et du mur-rideau (panneau, montants, traverses, cadres de bord) a « Aucun » dans sa liste.

**Des quadrilatères plutôt que des triangles** : les maillages que Curiosity écrit (mobilier, cadres, banquette, végétation) et le maillage de rendu des volumes (garde-corps, escalier, cuisine, moulure, pieds, mur-rideau, cadres) sont en quadrilatères. L'aspect ne change pas ; les objets sont plus légers à afficher.

### Garde-corps

- **On part d'** une courbe : droite, polyligne, arc ou courbe libre, à plat ou en pente.
- **Il pose** des poteaux, puis selon le type des panneaux, des lisses ou des barreaux, et une main courante. Quatre types au catalogue : à panneaux, à lisses, à barreaux, en fonte ornée.
- **Ferronnerie** : quatorze motifs, ou un module dessiné par vous, répétés dans chaque travée, avec frises haute et basse. Ils suivent la courbe et la pente ; leurs vides sont mesurés et comparés à la norme. Note : [docs/generateur-ferronnerie.md](docs/generateur-ferronnerie.md).
- **Réglages principaux** : bâtiment (habitation, établissement recevant du public, lieux de travail, ou sans contrôle), hauteur, écart maximal entre poteaux, un poteau à chaque angle, nombre de lisses, écart entre barreaux, garde au sol des panneaux.
- **Contrôle contre la norme** : la hauteur et l'écart des barreaux et des lisses sont calculés d'après l'usage du bâtiment, un muret ou une marche proche ; un chiffre tapé à la main est toujours gardé. Sous l'aperçu, un encadré dit si la hauteur, les vides et les appuis vont avec la NF P01-012 (édition de novembre 2024) et, sinon, quoi corriger et pourquoi. Rien n'est bloqué. Les quatre types sont conformes par défaut.
- **Retirer un élément** : « Aucun » pour les poteaux, les barreaux, les panneaux, la main courante ou les lisses ; le contrôle tient compte de ce qui manque.
- **Sur une courbe** : panneaux, main courante et lisses suivent la courbe (cintrés), ou restent en facettes droites entre poteaux. Poteaux et barreaux restent verticaux. Sur une pente, les panneaux suivent la pente de leur travée.
- **Après coup** : tous les réglages ; le garde-corps suit sa courbe quand on la modifie.
- Le contrôle aide à dessiner ; il ne remplace pas la vérification du projet. Résistance, fixations et vitrages restent au dessinateur.
- Notes : ce que la norme change dans le dessin, [docs/normes-garde-corps.md](docs/normes-garde-corps.md) ; la revue de départ, [docs/revue-garde-corps.md](docs/revue-garde-corps.md) ; le lien avec la courbe, [docs/socle-courbe.md](docs/socle-courbe.md).

### Mur-rideau et boiseries

- **On part d'** une surface, plane ou ondulée dans un sens ou dans les deux, ou de la face d'un volume (cliquée, ou prise avant par Ctrl+Maj+clic). Commande directe : `CuriosityMurRideau`.
- **Il pose** une trame de montants, de traverses, de cadres de bord et de panneaux. Les boiseries sont le même outil, réglé pour un lambris de panneaux pleins à joint creux ; « Façade » l'est pour des tuiles, des plaques ou de la pierre agrafée, sans cadre.
- **Trame** : largeurs des travées et hauteurs des rangs, données comme des suites qui se répètent (par exemple 120, 60, 60) ; décalage d'un rang à l'autre (quinconce, un tiers…) ; montants verticaux ou horizontaux ; marge au bord.
- **Ouvrants** : une étoile après une taille. Avec `10, 50*, 10` en largeur et `10, 100*, 10` en hauteur, seule la case du milieu des neuf s'ouvre : il faut une étoile dans les deux sens. La case reçoit un châssis et une poignée autour de son panneau, vitré, plein ou en bloc ; un panneau plein ou un bloc peut aussi être l'ouvrant à lui seul. Type (à la française, à soufflet, à l'italienne, fixe) et angle d'ouverture sont communs au mur.
- **Recouvrement** : une longueur, et chaque panneau couvre celui du dessous et s'incline pour reposer dessus. La taille saisie est la partie vue ; la pièce réelle est plus longue. Mur plan, panneau plein ou bloc du dessin, sans traverses.
- **Calage sur les baies** : les rangs et les travées sont ajustés pour tomber juste en haut, en bas et sur les côtés des baies. L'écart admis se règle (5 % d'origine) ; la fenêtre donne l'écart obtenu et dit quels bords ne tombent pas juste quand les baies sont décalées.
- **Blocs au bord et autour des baies** : étirés dans la partie qui reste, ou coupés au contour. Un bloc qui ne se coupe pas proprement est étiré, et le nombre est annoncé.
- **Sur une surface courbe** : les cadres suivent la surface ou vont droit d'un nœud à l'autre ; les panneaux sont cintrés, en facettes planes triangulées si besoin, ou en une facette plane par maille. Le pas se règle en longueur réelle le long de la surface.
- **Écart de planéité** : avec des facettes, la fenêtre donne l'écart maximal et le nombre de panneaux concernés, compare à un écart admis réglable (5 mm par défaut) et peut colorer les panneaux selon leur écart.
- **Retirer un élément** : « Aucun » pour le panneau, les montants, les traverses ou les cadres de bord.
- **Allège des fenêtres** : les options donnent la hauteur des fenêtres au-dessus du bas du mur et disent quand une protection à 1,00 m est demandée.
- **Après coup** : tous les réglages, la largeur et la profondeur des cadres, l'épaisseur des panneaux ; une porte au rang du bas et un rang de fenêtres sont en réglages avancés.
- Note : [docs/revue-mur-rideau.md](docs/revue-mur-rideau.md).

### Escalier

- **Trois façons de poser** : en un point, par sa forme (droit, droit à palier, quart tournant à palier ou balancé, demi-tournant à palier) ; sur une ligne de foulée tracée du bas vers le haut (`CuriosityEscalier`) ; dans une trémie, un rectangle à plat.
- **Calcul** : le nombre de marches suit la hauteur à monter ; le giron peut suivre la règle de Blondel (2 h + g entre 60 et 64 cm). Dans les tournants et aux angles vifs d'une ligne de foulée, les marches sont balancées.
- **Dans une trémie** : on donne la hauteur et l'usage. L'outil pose le type le plus simple qui tient, parmi dix (droits, tournants à paliers, balancés, hélicoïdaux) ; pour les autres, il dit quelle règle bloque et la cage qu'il faudrait.
- **Contrôle** : choisir un programme (habitation individuelle, parties communes, lieux de travail, ERP, neufs ou existants) met les réglages en accord avec lui. Le résultat nomme la règle en cause et sa source, et sépare ce qu'un texte exige (« À revoir ») de ce qui est un usage (« Conseil »). Sont contrôlés : hauteur, giron, passage entre mains courantes, longueur des volées, paliers, giron contre le mur, échappée, mains courantes et garde-corps.
- **Onglet « Règlement »** : l'usage choisi, point par point, avec la référence de chaque texte : ce qui n'est pas respecté, ce qui l'est, et ce qui reste à prévoir parce que l'outil ne le dessine pas (bande d'éveil, unités de passage…). Rien n'empêche de poser un escalier hors norme.
- **Construction**, pour toutes les formes : paillasse béton, béton sur crémaillères, limons, marches massives en pierre, massif plein, voûtes en brique (sarrasine, algérienne, catalane), vis sur voûte rampante. La sous-face des voûtes en brique est enduite au plâtre par défaut (1,5 cm, compté dans l'échappée) ; la brique apparente est au choix. S'y ajoutent un limon en pierre ou en béton, une rampe d'appui maçonnée, un mur d'échiffre, et le perron (six dispositions de montées).
- **Mains courantes** : dessinées, de chaque côté au choix : sur un garde-corps à barreaux, fixée au mur avec ses supports, ou aucune. Hauteur, prolongement d'un giron en bas et en haut et vides entre barreaux suivent l'usage choisi. Un escalier déjà posé reste sans main courante tant qu'on n'en choisit pas.
- **Après coup** : tous les réglages ; l'escalier suit sa ligne de foulée ou son rectangle.
- Le contrôle aide à dessiner ; il ne remplace pas la vérification du projet. Pas de calcul de structure.
- Note, avec le tableau des règles et leurs sources : [docs/generateur-escalier.md](docs/generateur-escalier.md).

### Fenêtre dans un mur

- **On part d'** une courbe fermée posée sur un mur en volume fermé, droit ou courbe (`CuriosityFenetre`, ou « Fenêtre dans un mur » au catalogue). Sans courbe, une forme prête : rectangle, cintre, anse, rond, carré arrondi, goutte, feuille.
- **Il pose** une fenêtre de cette forme et perce le mur. Il cherche ce qui peut s'ouvrir (battant, soufflet, pivotant, basculant, guillotine si on la choisit, ou un rectangle ouvrant inscrit) et met des panneaux fixes ailleurs, en disant pourquoi.
- **Réglages** : ouverture de chaque compartiment, meneaux et traverses, petits bois, dimensions, pose dans un mur courbe ; matière du châssis (bois avec son fil, laques, métaux), différente côté rue au besoin ; matière des parois du trou ; angle d'embrasure ; encadrement dedans, dehors ou des deux côtés, logé dans la baie ou posé autour ; imposte et allège vitrées, en plus de la dimension de la fenêtre.
- **Après coup** : le trou suit la fenêtre quand on la déplace, la modifie, la copie ou la supprime ; la fenêtre suit sa courbe (`CuriosityRegenerer`). Une copie du mur d'origine est gardée dans l'objet ; le mur visible est recalculé.
- Une fenêtre posée avant la 0.5.3 garde son moteur, qui lit la bibliothèque FRA-SUI d'Archicad ; celle-ci n'est pas distribuée avec Curiosity (ses macros sont sous licence CC BY-ND).
- Notes : [docs/generateur-fenetre.md](docs/generateur-fenetre.md), et [docs/etude-fra-sui.md](docs/etude-fra-sui.md) pour l'ancien moteur.

### Moulure

- **On part d'** une courbe, ouverte ou fermée.
- **Il pose** une corniche, une plinthe ou une cimaise : c'est le même outil, qui fonctionne comme un pinceau de motif.
- **Motif courant** : un profil balayé en continu, ou un élément 3D répété et déformé le long de la courbe. Trois sources : 12 formes prédéfinies (6 corniches, 3 plinthes, 3 cimaises), un profil dessiné dans Rhino, un élément 3D désigné.
- **Angles et bouts** : coupe d'onglet aux angles pour un profil ; motif d'angle et motifs de bout facultatifs.
- **Réglages** : forme, échelle, pas et ajustement de l'élément répété (étirer pour tomber juste, espacer, couper le dernier) ; retours aux bouts et inversion du côté en réglages avancés.
- **Après coup** : tous les réglages.
- Note : [docs/moulure.md](docs/moulure.md).

### Banquette

- **On part d'** une courbe horizontale : le fond de la banquette, côté mur.
- **Il pose** une banquette continue, faite de quatre motifs : courant, angle, début, fin. Chacun est prédéfini ou pris dans un bloc du dessin. Sept modèles au catalogue.
- **Angle** : arrondi, biseauté (pan coupé) ou vif (coupe d'onglet). **Bouts** : nets, ou en quart de tour qui revient contre le mur.
- **Coussins réguliers** : l'assise et le dossier d'une banquette neuve sont découpés en coussins rectangulaires de même longueur, séparés par un joint, avec un coussin d'angle aux angles vifs ; le garnissage continu reste au choix, et une banquette déjà posée le garde.
- **Réglages** : longueur du motif, ajustement du bloc ; rayon, largeur du pan coupé, joues, accoudoirs et coussins posés en réglages avancés ; cotes et garnissage dans leurs onglets.
- **Refus expliqués** : courbe non plane, en pente, trop courte, qui se recoupe, ou rayon plus serré que la profondeur.
- **Après coup** : tous les réglages ; rouvrir la banquette relit sa courbe.
- Note : [docs/generateur-banquette.md](docs/generateur-banquette.md).

### Profil

- **On part d'** un modèle prêt, ou d'une courbe et d'un point de l'axe.
- **Il pose** une pièce tournée (balustre, poteau, pied) ou une moulure, composée d'éléments empilés.
- **Il enregistre** la pièce comme bloc, aussitôt proposé au garde-corps, aux pieds de meuble et à la moulure.
- Note : [docs/generateur-profil.md](docs/generateur-profil.md).

### Céramiques et verres

- **On part d'** un point, ou d'une disposition.
- **Il pose** un vase, un bol, un pichet, un verre… 22 modèles réglables, en terre, en émail ou en verre.
- Note : [docs/generateur-ceramiques.md](docs/generateur-ceramiques.md).

### Pieds de meuble

- **On part d'** un contour fermé tracé à plat : le dessous du meuble.
- **Il pose** un jeu de pieds sous le contour, aux angles, en retrait du bord. 14 modèles.
- **Cadre sous le plateau** : une ceinture relie les pieds, coupée d'onglet aux angles ; elle suit la courbe sous un plateau rond ou ovale. Hauteur, épaisseur et retrait en réglages avancés.
- **Pieds intermédiaires** : automatiques quand l'écart entre deux pieds dépasse la portée, aucun, ou un nombre imposé par grand côté. Une traverse centrale peut relier les deux longs côtés d'une grande table.
- **Après coup** : tous les réglages ; un jeu déjà posé garde son aspect tant qu'on ne les rouvre pas.
- Note : [docs/generateur-pieds-corniches.md](docs/generateur-pieds-corniches.md).

### Cuisine

- **On part d'** une ligne ou une polyligne tracée au pied des murs, la pièce à droite du sens de tracé. Une cuisine suit des murs droits : un arc est refusé, avec l'explication.
- **Il pose**, sans question, un linéaire composé : colonne frigo en bout, évier, lave-vaisselle contre l'évier, plaques avec leur hotte, meubles bas et hauts, meubles d'angle, plan de travail d'un seul tenant avec la crédence, fileuse pour boucher le jeu. Trois entrées au catalogue : cuisine complète, cuisine sans meubles hauts, îlot.
- **Îlot** : il part de n'importe quelle courbe plane. Fermée (rectangle, L, cercle, haricot), elle est le bord du plan de travail ; ouverte (droite, arc, S), elle est l'axe de l'îlot. Meubles, façades et plinthe suivent la courbe, et l'îlot est refait quand elle change.
- **La cuisine suit sa courbe** : on tire un point, les meubles bas s'ajoutent ou se retirent, l'évier, les plaques et les modules choisis restent.
- **Après coup** : on sélectionne un module et on relance `Curiosity` ; une liste propose les remplaçants de même largeur, deux meubles qui tiennent dans la même place, ou ce qu'il y a au-dessus. Les voisins, le plan de travail et la crédence sont recalculés. « Réglages de toute la cuisine… » rouvre la fenêtre d'ensemble.
- Les meubles et leurs façades sont dessinés par Curiosity ; l'évier posé, la hotte encastrée et le réfrigérateur posé viennent des pièces d'Archicad. Une cuisine posée avant la 0.5.3 garde ses meubles d'origine.
- Notes : [docs/generateur-cuisine.md](docs/generateur-cuisine.md), et l'étude de départ [docs/cuisine.md](docs/cuisine.md).

### Dispositions

- **On part d'** une emprise : une courbe fermée plane, une surface plane, ou la face d'un volume (le dessus d'une dalle, la face d'un mur). Le plan peut être un sol, un plafond ou un mur.
- **Il pose** plusieurs objets d'un coup, en un seul objet Curiosity. Dix dispositions, chacune rangée avec ce qu'elle pose, au catalogue comme dans la palette : accrochage de cadres ; tables et chaises dans une salle, salons, assises le long des murs, bibliothèques en rangées ; semis de plantes ; luminaires sur trame, alignés le long d'une courbe, en grappe, ou en rangée sur un mur.
- **Le long d'une courbe** : à pas régulier, sur une courbe ouverte ou fermée. **En rangée sur un mur** : à la même hauteur et à pas régulier, hors des ouvertures.
- **Dans une emprise, deux modes** : serré (rangées, grille, accrochage centré sur un axe, aléatoire tassé), ou semis (aléatoire, trame droite ou en quinconce, avec variation de taille et de rotation). Un numéro de tirage donne une autre variante.
- **Réglages** : écart, marge au bord, passages entre groupes, nombre maximal d'éléments.
- Chaque refus est expliqué (courbe ouverte, non plane, qui se recoupe). Rien n'est posé dans les trous d'une surface découpée. Quand rien ne tient, l'outil le dit, avec les passages en cause.
- **Après coup** : tous les réglages ; l'objet retient son emprise et la relit quand on rouvre ses options.
- **Tables et chaises** : le premier onglet choisit la chaise, la table (rectangulaire ou ronde), leur nombre et les dimensions ; la fenêtre annonce le nombre de places.
- **En un point** : table et ses chaises, rangs de chaises, salon, lit et chevets, bureaux, chaque pièce au choix, sont rangés avec le mobilier.
- **Parterre de sièges face à une scène** : on désigne la salle et la ligne de scène ; l'outil pose les rangs, les allées et les places PMR, et compte les places. Note : [docs/generateur-parterre.md](docs/generateur-parterre.md).
- **Rideau** : une surface verticale, même courbe ou découpée, devient un rideau plissé pendu à sa tringle. Note : [docs/generateur-rideau.md](docs/generateur-rideau.md).
- Note : [docs/generateur-dispositions.md](docs/generateur-dispositions.md).

### Végétation

- **On part de** points (un sujet par point), d'une courbe ouverte (alignement), d'une courbe fermée ou d'une surface (massif), ou d'une seule face d'un volume.
- **Il pose** des arbres, des arbustes et des touffes générés, tous un peu différents : 21 essences, du chêne à la pelouse.
- **Poids** : des maillages légers. Chaque essence est générée en quelques variantes, et chaque sujet est une instance de l'une d'elles ; la plantation entière est un seul objet. Trois niveaux de détail, de la silhouette au feuillage complet.
- **Réglages** : essence, hauteur, entraxe d'un alignement, retrait depuis le bord.
- Dans une courbe fermée, un rang de plants suit le contour et l'intérieur est rempli régulièrement. Sur une surface, les touffes ne dépassent pas du bord.
- **Après coup** : tous les réglages ; rouvrir une plantation la replante.
- Note : [docs/generateur-vegetation.md](docs/generateur-vegetation.md).

### Cadres

- **On part d'** un rectangle déjà tracé, debout sur un mur ou à plat, qui donne le format et la position ; ou d'un point au mur, puis d'un point côté pièce.
- **Il pose** un cadre à baguette avec passe-partout et image, un sous-verre à pinces, une toile sans cadre ou un miroir. 11 modèles au catalogue.
- **Réglages** : 13 formats courants ou sur mesure, portrait ou paysage ; forme rectangulaire, ronde ou ovale ; largeur, profondeur et profil de la baguette (six profils).
- **Après coup** : tous les réglages ; un cadre posé sur un rectangle peut être remis sur son rectangle modifié.
- Pour un mur entier, voir la disposition « Accrochage de cadres ».
- Note : [docs/generateur-cadres.md](docs/generateur-cadres.md).

### Tapis

- **On part d'** une courbe fermée à plat (rectangle, cercle, contour libre), d'une surface, même trouée ou qui ondule doucement, ou d'un point du sol.
- **Il pose** un tapis uni ou à motif réglable (damier, rayures, losanges, chevrons, cercles, filets), d'après un des 16 modèles dessinés en code (berbères, persans, kilims, art déco, années 70…), ou d'après n'importe quelle image ; ou plusieurs tapis superposés, dont les épaisseurs s'additionnent.
- **Réglages** : trame du motif, comme celle du mur-rideau (tailles, rythme, décalages, alternance) ; poil ras, tissé, bouclé ou vrais brins ; nombre de laines et finesse du nouage ; bord et franges.
- **Après coup** : tous les réglages ; le tapis suit sa courbe ou sa surface. Le dessin d'un tapis ras ne se voit qu'en mode Rendu.
- Note : [docs/generateur-tapis.md](docs/generateur-tapis.md).

### Mobilier

- **On part d'** un point.
- **Il pose** l'une des 211 pièces modélisées en code, rangées par catégories : tables et bureaux (43), luminaires (43), chaises et tabourets (37), rangements (23), fauteuils (22), canapés (22), extérieur (18), lits et chevets (3).
- **Les lampes Rivage** (Rivage 29, Rivage 22 et Rivage 20x50, à plaque orientable) sont en tête des luminaires : trois appliques éditées par Boîte à Part et dessinées par Bouchaud Architectes, modélisées à leurs cotes de fabrication, avec leur terrazzo de coquillages, serré autour de l'ampoule. Contact de prescription : Boîte à Part, [manon@boiteapart.com](mailto:manon@boiteapart.com) ; l'adresse est aussi dans chaque objet.
- 208 de ces pièces sont signalées au catalogue comme « Une sélection de Boîte à Part » : les 3 lampes Rivage ; 170 pièces dessinées d'après plans cotés ; 35 modelées d'après photo. Les 3 autres sont dessinées par Curiosity.
- Les tailles d'un même meuble sont un réglage « Format », pas des entrées séparées. Les maillages sont en quadrilatères.
- **Après coup** : les dimensions se règlent en rouvrant l'objet. « Changer de type… » remplace un meuble par un autre à la même place.
- Ces pièces servent aussi aux dispositions (tables, salons, assises le long des murs).
- Note : [docs/liste-mobilier.md](docs/liste-mobilier.md), la liste des pièces par catégorie.

### Luminaires

- **Un à un** : les 43 luminaires du mobilier, rangés par usage (appliques, suspensions, lampes à poser, lampadaires, plafonniers), les trois lampes Rivage en tête. Une pièce qui existe en plusieurs usages a une entrée dans chacun : la lanterne de papier est aussi une suspension, une applique, une lampe et un plafonnier. C'est la même pièce, ouverte sur un autre « Format ».
- **À plusieurs** : alignement le long d'une courbe, trame sur un plafond, grappe de suspensions à câbles de longueurs variées, rangée d'appliques sur un mur.
- Pour des suspensions, la courbe ou le contour se trace au plafond.

### Import IFC

- **On part d'** un fichier `.ifc` (`CuriosityIFC`, Rhino 8 et 9 seulement).
- **Il pose** un maillage par élément IFC, à sa place et à l'échelle du document, baies percées. Les calques sont rangés par classe (`IfcWall`, `IfcSlab`…), ou par étage puis par classe.
- **Propriétés** : identifiant, classe, étage, type et jeux de propriétés sont écrits dans le texte utilisateur de chaque objet.
- **Deux réglages** dans la ligne de commande : `ParEtage` et `Ignorer` (classes laissées de côté).
- **Ce qu'il ne fait pas** : pas d'export, pas d'objets paramétriques (un mur importé est un maillage), pas de plans, pas de lien avec le fichier.
- La lecture passe par IfcOpenShell, téléchargé au premier usage après accord de l'utilisateur.
- Note : [docs/ifc.md](docs/ifc.md).

### Pilotage par script

- Le module `rhino/curiosity.py` permet de poser, lire et modifier tout objet Curiosity sans fenêtre ni clic, depuis un script Python lancé dans Rhino ou depuis un agent.
- **Six fonctions** : `outils()` (les outils et leurs variantes), `reglages(outil)`, `poser(outil, entree, **reglages)`, `lire(objet)`, `modifier(objet, **reglages)`, `mettre_a_jour(objet)` (refait les objets dont un bloc du dessin a été modifié).
- Un outil s'écrit `"garde-corps"` ou, avec sa variante, `"garde-corps:Barreaux"` ; une pièce de mobilier, `"mobilier:commode"`.
- Les réglages sont toujours en mètres ; la géométrie est dans l'unité du document. Une valeur hors d'échelle est refusée, avec la valeur à écrire.
- Un objet posé par script se rouvre normalement avec la commande `Curiosity`.
- Note, avec un exemple par outil : [docs/piloter-curiosity.md](docs/piloter-curiosity.md).

## Le travail réalisé

Le détail, version par version, est dans le [CHANGELOG.md](CHANGELOG.md).

1. **Un interpréteur GDL en Python pur** (0.1, 4 décembre 2026). Les objets d'Archicad sont des programmes GDL. Curiosity les exécute avec son propre interpréteur, qui produit une scène neutre et n'importe rien de Rhino : il se teste en ligne de commande. Première bibliothèque publiée : 684 objets d'Archicad 27, dont 401 classés essentiels et 233 avancés.
2. **Des objets modifiables après la pose.** Chaque objet est un bloc ; ses réglages sont rangés dans son texte utilisateur. Le resélectionner rouvre ses options et le refait à la même place. « Changer de type… » arrive en 0.1.1.
3. **Un seul code pour Rhino 8 et 9.** Un lanceur C# commun déclare les commandes et lance le code Python. Rhino 7, visé au départ, est abandonné le 31 décembre 2026 : Curiosity n'y fonctionne pas.
4. **D'autres sources que la bibliothèque d'Archicad.** Les lampes Rivage sont là dès la première version ; la 0.2 change de nom pour accueillir d'autres bibliothèques, et la 0.3 ajoute 189 modèles 3D de Poly Haven.
5. **Les outils de dessin** (0.4, 28 décembre 2026) : garde-corps, mur-rideau, escalier, fenêtre dans un mur, moulure, banquette, pieds de meuble, cuisine, dispositions, végétation, cadres, import IFC. Chaque outil sépare le calcul, en Python pur et testable sans Rhino, de la pose dans Rhino. Le pilotage par script suit en 0.4.1.
6. **La version légère** (0.5.0). Curiosity n'est plus une copie de la bibliothèque d'Archicad : elle garde ses outils de dessin et reçoit son propre mobilier, 38 pièces modélisées en code à cette date (211 aujourd'hui). Le téléchargement du premier lancement (52 Mo) disparaît ; il reste une archive de 2,5 Mo pour les 46 pièces d'Archicad qu'emploient la cuisine, le garde-corps et le mur-rideau.
7. **Un nouveau catalogue** (0.5.1) : une vignette par entrée (128), tirée de la géométrie que l'outil pose vraiment, un aperçu en volume dans les fenêtres d'options, et une protection qui empêche une erreur de fenêtre de fermer Rhino. Les règles de l'escalier sont revues sur les textes, et l'escalier se pose dans une trémie.
8. **La 0.5.2** (30 décembre 2026) : une palette, un bouton par outil ; des fenêtres d'options refaites, avec schéma coté ; 170 pièces de mobilier de plus, d'après plans cotés, et le retour des lampes Rivage (211 pièces en tout) ; le garde-corps qui suit sa courbe, avec des pièces plus légères, et son contrôle contre la norme ; le mur-rideau sur une surface ondulée ; neuf constructions d'escalier, ses mains courantes et son onglet « Règlement » ; les coussins réguliers de la banquette ; le cadre sous le plateau des pieds de meuble ; « Aucun » pour retirer un élément ; la mise à jour des objets depuis leurs blocs ; « Changer de type… » pour tous les objets posés ; les dispositions sur la face d'un volume ; des maillages en quadrilatères.
9. **La 0.5.3** (30 décembre 2026) : une fenêtre d'après n'importe quelle courbe posée sur un mur ; des façades, des hottes et des angles de cuisine dessinés par Curiosity, et un îlot d'après une courbe ; un escalier qui s'arrête quand il est arrivé, au garde-corps tendu et au retournement net ; des trames décalées en u et en v, des matières et du verre pour le mur-rideau ; le plateau et les sièges d'une table ; un parterre de sièges face à une scène ; et un [modèle d'objet](docs/creer-un-objet.md) pour fabriquer le sien.
10. **La 0.5.4** (31 décembre 2026, restée à l'essai) : tous les outils posés sur une courbe la suivent, avec une annulation en un seul geste et des copies indépendantes ; trois outils nouveaux, tapis, coussins et rideaux, ces deux derniers simulés comme du tissu ; l'encadrement de la fenêtre pris dans la baie ; des propositions d'après ce qui est sélectionné ; une démonstration animée par bouton de la palette ; et l'abandon de Rhino 7.
11. **La 0.5.5** (31 décembre 2026) : l'outil Profil, qui compose balustres, poteaux, pieds de table et moulures et les range en blocs pour les autres outils ; 22 céramiques et verres réglables ; quatorze motifs de ferronnerie pour le garde-corps, ou le vôtre.
12. **La 0.5.7** (1er janvier 2027) : une pastille par couleur, une teinte libre et votre propre image dans les fenêtres d'options ; des tableaux tous différents, ou les vôtres ; un parterre sans places aveugles ; un plateau de table d'un seul tenant ; le panneau en bloc qui épouse les murs-rideaux courbes ; un bouton d'aide ; et les calculs plus courts de la 0.5.6.
13. **La 0.5.8** (1er janvier 2027) : deux corrections, le panneau en maillage d'un mur-rideau très courbé et les pieds de table pris dans un bloc du dessin.
14. **La 0.5.9** (2 janvier 2027) : des ouvrants dans le mur-rideau, d'une étoile après la taille ; un départ « Façade » pour les tuiles à recouvrement, les plaques et la pierre agrafée, calé sur les baies ; des petits bois et l'ouvrant à guillotine pour la fenêtre.

## État

- **Versions.** La version publique du paquet est la 0.5.9 (2 janvier 2027). La 0.5.8 est du 1er janvier et corrige la 0.5.7 du même jour. La 0.5.7 contient la 0.5.6, restée à l'essai. La 0.5.5 est du 31 décembre 2026. Les 0.5.3 et 0.5.2 sont du 30 décembre. Avant elles, la version publique était la 0.3.0, qui proposait la bibliothèque d'Archicad et les modèles Poly Haven ; les versions 0.4.0 à 0.5.1 n'ont été mises que sur le serveur de test du Gestionnaire de paquets.
- **Vérifié par script, hors Rhino.** Le calcul de chaque outil a ses essais dans `tools/test_*.py` : escalier, ses constructions, ses règles et ses mains courantes ; garde-corps, sa répartition et son contrôle contre la norme ; mur-rideau sur surface ; banquette et coussins réguliers ; cuisine ; emprise des dispositions ; végétation ; pieds ; import IFC ; « Changer de type… » ; mise à jour depuis les blocs ; palette ; toutes les fenêtres d'options, ouvertes et manipulées avec des doublures de Rhino ; cotes et maillages des 170 pièces de mobilier d'après plans et des lampes Rivage ; part de quadrilatères des maillages ; présence d'une vignette par entrée (420). Une partie de ces essais emploie la vraie bibliothèque de géométrie de Rhino 9 sans ouvrir Rhino : elle ne dit rien des fenêtres.
- **Vu dans Rhino 9 sur Mac, en 0.5.9**, posé par script et regardé sur captures : ouvrants du mur-rideau par étoiles, posés et saisis dans sa vraie fenêtre, actionnée par un script ; façade à six baies en tuiles à recouvrement, en plaques et en blocs coupés ; mur de 10 050 pièces, enregistré, rouvert et modifié ; fenêtres à petits bois et à guillotine, droites et cintrées, avec leur percement, leur modification et leur annulation. Pas essayés à la souris, ni dans Rhino 8, ni sous Windows.
- **Vu dans Rhino 9 sur Mac, en 0.5.8** : panneau en maillage sur une façade très courbée ; trois tables ovales à pieds pris dans un bloc (colonne ronde, pile plate), sans chevauchement, et les dessins de leur fenêtre d'options, tracés à part et non dans la fenêtre ouverte.
- **Vu dans Rhino 9 sur Mac, en 0.5.7** : table à plateau arrondi d'un seul tenant ; dans sa fenêtre d'options, pastilles de couleur, teinte libre et image, puis réouverture avec les mêmes réglages ; images d'un dossier personnel sur un mur de 15 cadres ; panneau en bloc du mur-rideau ; bouton et commande d'aide, palette ancrée en haut ; fenêtres de la cuisine et d'un de ses modules. Pas encore vu : une table posée avec une version précédente puis rouverte.
- **Vu dans Rhino 9 sur Mac, en 0.5.5**, posé par script et regardé sur captures : balustres, poteaux et pieds de table de l'outil Profil employés par le garde-corps et la table, corniche composée dans un angle, les 22 céramiques et verres, garde-corps en ferronnerie droit, courbe, en pente, en hélice et d'après deux courbes dessinées, courbe tirée par script. L'éditeur l'a ensuite essayée à la main le 31/12/2026, sans relever de défaut ; chaque réglage n'a pas été passé en revue.
- **Vu dans Rhino 9 sur Mac, en 0.5.4**, posé par script et regardé sur captures : tapis, coussins, rideaux, encadrement dans la baie, propositions d'après la sélection ; et, courbe tirée par script, garde-corps, escalier, cuisine et îlot, banquette, moulure, table, cadre, mur-rideau, végétation, dispositions et parterre. Tirer à la souris ou au Gumball et annuler au clavier n'ont pas été essayés dans cette version.
- **Vu dans Rhino 9 sur Mac, en 0.5.3**, posé par script et regardé sur captures : fenêtres d'après une courbe sur murs droits et courbes, bois, parois du trou, embrasure, encadrement, imposte et allège vitrées, bavette, trou et courbe qui suivent la fenêtre ; façades, angles, hottes et îlots de cuisine ; mur-rideau et boiseries, à plat et sur une surface ondulée ; garde-corps en facettes et en verre ; paliers, retournements, lignes tendues et arrêts de l'escalier ; tables, assises et moulures ; parterre de sièges ; végétation en mode Rendu ; modèle d'objet.
- **Vu dans Rhino 9 sur Mac, en 0.5.2** : le maillage en quadrilatères des volumes (garde-corps, escalier, cuisine, moulure, pieds, mur-rideau, cadres).
- **Vérifié par script dans Rhino 9 sur Mac, en 0.5.1**, en Python 3 et en IronPython : la pose des outils et des 38 premiers meubles, ceux-ci par les vraies fenêtres, boutons actionnés par script.
- **Essayé à la main**, en 0.5.3 : la fenêtre d'après une courbe et ses options, le mur-rideau, l'annulation par Ctrl+Z. La plupart des autres fenêtres d'options ne l'ont pas été.
- **Pas encore vu dans Rhino** : le maniement à la main des fenêtres d'options et de la palette, les dispositions de luminaires et de mobilier en un point, le contrôle du garde-corps contre la norme, « Aucun » pour retirer un élément, l'onglet « Règlement » de l'escalier, plusieurs de ses constructions, les coussins réguliers de la banquette, la mise à jour depuis les blocs, les 170 pièces de mobilier ajoutées et les lampes Rivage, plusieurs corrections des dispositions et de la végétation. Le journal le dit entrée par entrée.
- **Rhino 7** : abandonné le 31 décembre 2026, Curiosity n'y fonctionne pas.
- **Rhino 8 et Windows** : non essayés.

Le détail, outil par outil, est dans [diag.html](diag.html).

## Mise à jour

Le code et les pièces d'Archicad se mettent à jour séparément :

- **Le plugin** (interpréteur, fenêtres, commandes) passe par le Gestionnaire de paquets de Rhino, qui signale les nouvelles versions.
- **Les pièces d'Archicad** passent par les versions de ce dépôt (`pieces-AAAA.MM.JJ`). Les versions `objets-AAAA.MM.JJ` servent au plugin 0.4 et aux précédents.

La procédure de publication est décrite dans [PUBLIER.md](PUBLIER.md).

## Limites

Les outils de dessin aident à dessiner : aucun ne fait de calcul de structure, et les contrôles de l'escalier et du garde-corps ne remplacent pas la vérification du projet. Les limites propres à chaque outil sont dans sa note.

L'interpréteur couvre l'essentiel du langage GDL utilisé par la bibliothèque, mais pas tout :

- seule la géométrie 3D est produite : pas de symbole 2D, de quantités ni de listes ;
- quelques commandes rares ne sont lues qu'en partie (`BINARY` : seulement le maillage enregistré dans l'objet, mode 0) ;
- les booléens (découpes, groupes) sont calculés par Rhino. Quand l'un d'eux échoue, la pièce est gardée entière.

L'état de chaque objet (sain, défaut connu, hors périmètre) est suivi dans [diag.html](diag.html), produit par `tools/diag.py`. Un objet faux peut être signalé par courriel ou dans les [tickets](https://github.com/hubbokobza-lab/curiosity/issues).

## Contenu du dépôt

- `gdl/` : l'interpréteur GDL en Python pur (lexer, expressions, transformations, primitives 3D, bibliothèque, classement des objets). Il produit une scène neutre et n'importe rien de Rhino.
- `rhino/` : la couche Rhino (catalogue, fenêtres d'options à onglets, blocs, outils de dessin, mobilier, synchronisation des pièces `gdl_sync.py`). Exécuté en Python 3 ; la syntaxe reste lisible par IronPython 2.7. Le calcul de chaque outil est dans un module sans Rhino (`*_plan.py`, `gdl_emprise.py`, `mur_rideau_surface.py`), sa pose dans le module `gdl_*.py` correspondant.
- `rhino/vignettes/` : une vignette par entrée du catalogue.
- `rhino/palette/` : les boutons, les icônes et les macros de la palette.
- `plugin/` : le lanceur C# (.NET Framework 4.8) qui déclare les commandes (`Curiosity`, `GDL`, `CuriosityMiseAJour`, `CuriosityRegenerer`, `CuriosityEscalier`, `CuriosityMurRideau`, `CuriosityFenetre`, `CuriosityIFC`, `CuriosityDev`, et celles de la palette), la palette elle-même (`Palette.cs`), et le manifeste du paquet.
- `docs/` : une note par outil et par interface commune ; les notes de revue et d'étude sont datées en tête (« Note historique »).
- `rhino/gdl_maillage.py` : les modèles figés (fiche, téléchargement, pose, remplacement).
- `sources/Poly Haven/selection.json` : les modèles Poly Haven retenus, avec leur nom français et leur catégorie. `tools/polyhaven.py` les télécharge et produit les fiches, `tools/rhino_maillages.py` (dans Rhino 8 ou 9) les convertit en .3dm (format Rhino 7, lu par les suivants).
- `editeurs/` : les objets d'éditeurs, hors bibliothèque Archicad. `editeurs/Boîte à Part/build_rivage.py` produit les lampes Rivage (sources HSF et .gsm).
- `tools/` :
  - `run_part.py "<objet>"` : essai d'un objet ;
  - `batch.py` : passe toute la bibliothèque ;
  - `diag.py` : produit `diag.html` ;
  - `test_*.py` : les essais des outils, hors Rhino ; `hors_rhino.py` lance un script avec la bibliothèque de géométrie de Rhino 9, sans ouvrir Rhino ;
  - `rhino_*.py` : les essais et les revues à lancer dans Rhino ;
  - `pieces.py` : inventaire des pièces d'Archicad par outil et archive réduite (ne publie rien) ;
  - `release.py --publier` : publie une version de la bibliothèque complète (plugin 0.4) ;
  - `paquet.sh` : construit le paquet Rhino (`--test`, `--public` pour le publier) ;
  - `verif_py27.py` : contrôle les déclarations d'encodage (IronPython) ;
  - `stats.py` : nombre de téléchargements.
- `convert.sh` : convertit la bibliothèque Archicad en sources HSF avec `LP_XMLConverter` (dossiers `gsm/` et `hsf/`, non versionnés).
- `tri_manuel.csv` : classement manuel des objets (essentiel, avancé, écarté).

Lancer Python avec `-B` pour ne pas créer de `__pycache__`.

Pour contribuer, ou pour qu'un agent (IA) s'y retrouve : [AGENTS.md](AGENTS.md) décrit les branches, l'architecture, les règles de code et les vérifications.

## Droits

© 2026 Bouchaud Architectes. Tous droits réservés sur le code, la conception et la mise en forme de Curiosity. Les objets de la bibliothèque Archicad restent la propriété de GRAPHISOFT et sont réutilisés sous licence CC BY 4.0. Les lampes Rivage sont la propriété de Boîte à Part et de Bouchaud Architectes. Seuls les fichiers de `modeles/` peuvent être copiés et adaptés, pour fabriquer ses propres objets, que leur auteur peut publier et partager, sans les vendre et en citant Bouchaud Architectes. Le détail est dans [LICENCE.md](LICENCE.md). Pour toute demande de réutilisation : [h.bokobza@bouchaudarchitectes.com](mailto:h.bokobza@bouchaudarchitectes.com)
