# Curiosity

<a href="https://www.bouchaudarchitectes.com/"><img src="docs/logo-bouchaud-architectes.svg" alt="Bouchaud Architectes" width="320"></a>

**Curiosity est un outil conçu, développé et édité par [Bouchaud Architectes](https://www.bouchaudarchitectes.com/), agence d'architecture parisienne, dans le cadre de son pôle de recherche Hors-Piste.**

Ce sont des outils de dessin et du mobilier pour Rhino : garde-corps, mur-rideau, escalier, fenêtre, moulure, banquette, cuisine, végétation, chaises, tables, rangements. On les choisit dans un catalogue, on règle leurs options, et on peut les modifier après les avoir posés, comme dans un logiciel BIM.

- Paquet Rhino : `curiosity`, dans le Gestionnaire de paquets de Rhino 7, 8 et 9
- Journal des modifications : [CHANGELOG.md](CHANGELOG.md)

Curiosity s'est appelée gdl-rhino (0.1), puis Curiosity (0.2).

**Contact** pour toute anomalie, question ou demande d'objet : [h.bokobza@bouchaudarchitectes.com](mailto:h.bokobza@bouchaudarchitectes.com)

## Ce que fait Curiosity

- **Des outils de dessin** : on trace une courbe, une surface ou un volume, et l'outil pose l'objet dessus (voir plus bas).
- **206 pièces de mobilier** modélisées en code : sièges, canapés, tables, rangements, lit, luminaires, extérieur. Leurs dimensions se règlent après la pose.
- **Quelques pièces d'Archicad** (46) pour la cuisine, le garde-corps et le mur-rideau. Un objet Archicad (GDL) est un petit programme qui dessine l'objet selon ses paramètres ; Curiosity le lit avec son propre interpréteur, écrit en Python.

Jusqu'à la version 0.4, Curiosity proposait toute la bibliothèque d'Archicad. Elle n'est plus ni téléchargée ni montrée ; le code reste, et la variable d'environnement `CURIOSITY_ARCHICAD=1` la remontre sur un poste où elle est installée.

## Installation

1. Dans Rhino 7, 8 ou 9 : commande `PackageManager`, rechercher **curiosity**, installer, puis redémarrer Rhino.
2. Lancer la commande `Curiosity` (ou son raccourci `GDL`). La cuisine, le garde-corps et le mur-rideau téléchargent quelques pièces (2,5 Mo) depuis ce dépôt à leur première utilisation ; le reste fonctionne sans connexion.

Rhino 7 doit être à jour (Service Release 38 ou plus). Le plugin a été essayé sur macOS dans Rhino 7 et Rhino 9.

## Utilisation

- **`Curiosity`, sans sélection** : ouvre le catalogue : catégories à gauche, vignettes, fiche de l'objet à droite, recherche dans tout le catalogue. Choisir un objet, régler ses options, le placer.
- **`Curiosity`, avec un objet posé sélectionné** : rouvre ses options et le met à jour sur place. Le bouton **Changer de type…** remplace l'objet par un autre en gardant sa position.
- **`CuriosityMiseAJour`** : vérifie tout de suite s'il existe une version plus récente des pièces d'Archicad (le plugin le fait seul, une fois par heure au plus).

Ces pièces sont rangées dans `~/Library/Application Support/Curiosity/` (macOS) ou `%APPDATA%\Curiosity\` (Windows). Hors ligne, la dernière version téléchargée reste utilisée.

## Outils de dessin (en essai)

Ces outils remplacent ceux d'Archicad absents de Rhino. Le principe est toujours le même : on dessine une courbe, une surface ou un volume, on le sélectionne, on lance `Curiosity` et on choisit l'outil ; l'objet posé garde ses réglages et se modifie en le resélectionnant.

| Outil | On part de | Ce qu'il pose |
|---|---|---|
| Garde-corps | une courbe | poteaux, barreaux ou panneaux, main courante, lisses ; suit les pentes |
| Mur-rideau, boiseries | une surface, plane ou ondulée, ou la face d'un volume | montants, traverses, panneaux ; décalages en quinconce, suites de tailles ; panneaux cintrés ou en facettes |
| Escalier | une ligne de foulée (`CuriosityEscalier`) ou un point | marches selon Blondel, balancées dans les tournants |
| Fenêtre dans un mur | un mur en volume fermé (`CuriosityFenetre`) | fenêtre rectangulaire, en anse de panier ou à tête en pente ; le trou suit quand on la déplace, la modifie ou la supprime |
| Moulure | une courbe | corniche, plinthe ou cimaise, comme un pinceau de motif |
| Banquette | une courbe | banquette continue : motif courant, angle arrondi, biseauté ou vif, bouts nets ou en quart de tour |
| Pieds de meuble | un contour fermé | un jeu de pieds sous le meuble |
| Cuisine | une courbe | linéaire de meubles bas et hauts |
| Dispositions, rangées avec ce qu'elles posent | une courbe fermée ou une surface plane | tables et chaises, salons, bibliothèques, luminaires, cadres, plantes |
| Végétation | des points, des courbes ou une surface | arbres, arbustes, haies, massifs |
| Cadres | un rectangle ou un point | cadres et accrochages |
| Import IFC | un fichier `.ifc` (`CuriosityIFC`, Rhino 8 et 9) | un maillage par élément, rangé par classe, avec ses propriétés |

**N'importe quel bloc du dessin** peut servir d'élément dans le mur-rideau, le garde-corps et la banquette : onglet « Éléments », choisir un bloc du fichier ou « Bloc du dessin… » pour désigner des objets. Rien n'est obligatoire : sans bloc, l'outil utilise son composant par défaut.

**Fenêtres** : l'outil lit la bibliothèque FRA-SUI d'Archicad, qui n'est pas distribuée avec Curiosity (ses macros sont sous licence CC BY-ND). Sans elle, l'outil l'indique et dit où l'installer.

**État** : ces outils ont été vérifiés par des scripts dans Rhino 9 sur Mac ; la plupart n'ont pas encore été essayés à la main, ni dans Rhino 7 ou sous Windows. Le détail, outil par outil, est dans [diag.html](diag.html).

## Mise à jour

Le code et les pièces d'Archicad se mettent à jour séparément :

- **Le plugin** (interpréteur, fenêtres, commandes) passe par le Gestionnaire de paquets de Rhino, qui signale les nouvelles versions.
- **Les pièces d'Archicad** passent par les versions de ce dépôt (`pieces-AAAA.MM.JJ`). Les versions `objets-AAAA.MM.JJ` servent au plugin 0.4 et aux précédents.

La procédure de publication est décrite dans [PUBLIER.md](PUBLIER.md).

## Limites

L'interpréteur couvre l'essentiel du langage GDL utilisé par la bibliothèque, mais pas tout :

- seule la géométrie 3D est produite : pas de symbole 2D, de quantités ni de listes ;
- quelques commandes rares ne sont pas encore lues (`MASS`, `BINARY`) ;
- les booléens (découpes, groupes) sont calculés par Rhino. Quand l'un d'eux échoue, la pièce est gardée entière.

L'état de chaque objet (sain, défaut connu, hors périmètre) est suivi dans [diag.html](diag.html), produit par `tools/diag.py`. Un objet faux peut être signalé par courriel ou dans les [tickets](https://github.com/hubbokobza-lab/curiosity/issues).

## Contenu du dépôt

- `gdl/` : l'interpréteur GDL en Python pur (lexer, expressions, transformations, primitives 3D, bibliothèque, classement des objets). Il produit une scène neutre et n'importe rien de Rhino.
- `rhino/` : la couche Rhino (catalogue, fenêtre d'options à onglets, blocs, synchronisation des objets `gdl_sync.py`). Compatible Python 3 (Rhino 8 et 9) et IronPython 2.7 (Rhino 7).
- `plugin/` : le lanceur C# (.NET Framework 4.8) qui déclare les commandes (`Curiosity`, `GDL`, `CuriosityMiseAJour`, `CuriosityEscalier`, `CuriosityMurRideau`, `CuriosityFenetre`, `CuriosityIFC`, `CuriosityDev`), et le manifeste du paquet.
- `rhino/gdl_maillage.py` : les modèles figés (fiche, téléchargement, pose, remplacement).
- `sources/Poly Haven/selection.json` : les modèles Poly Haven retenus, avec leur nom français et leur catégorie. `tools/polyhaven.py` les télécharge et produit les fiches, `tools/rhino_maillages.py` (dans Rhino 8 ou 9) les convertit au format Rhino 7.
- `editeurs/` : les objets d'éditeurs, hors bibliothèque Archicad. `editeurs/Boîte à Part/build_rivage.py` produit les lampes Rivage (sources HSF et .gsm).
- `tools/` :
  - `run_part.py "<objet>"` : essai d'un objet ;
  - `batch.py` : passe toute la bibliothèque ;
  - `diag.py` : produit `diag.html` ;
  - `pieces.py` : inventaire des pièces d'Archicad par outil et archive réduite (ne publie rien) ;
  - `release.py --publier` : publie une version de la bibliothèque complète (plugin 0.4) ;
  - `paquet.sh` : construit le paquet Rhino (`--test`, `--public` pour le publier) ;
  - `verif_py27.py` : contrôle la compatibilité avec Rhino 7 ;
  - `stats.py` : nombre de téléchargements.
- `convert.sh` : convertit la bibliothèque Archicad en sources HSF avec `LP_XMLConverter` (dossiers `gsm/` et `hsf/`, non versionnés).
- `tri_manuel.csv` : classement manuel des objets (essentiel, avancé, écarté).

Lancer Python avec `-B` pour ne pas créer de `__pycache__`.

Pour poser et modifier les objets par script, sans fenêtre : [docs/piloter-curiosity.md](docs/piloter-curiosity.md).

Pour contribuer, ou pour qu'un agent (IA) s'y retrouve : [AGENTS.md](AGENTS.md) décrit les branches, l'architecture, les règles de code et les vérifications.

## Droits

© 2026 Bouchaud Architectes. Tous droits réservés sur le code, la conception et la mise en forme de Curiosity. Les objets de la bibliothèque Archicad restent la propriété de GRAPHISOFT et sont réutilisés sous licence CC BY 4.0. Les lampes Rivage sont la propriété de Boîte à Part et de Bouchaud Architectes. Le détail est dans [LICENCE.md](LICENCE.md). Pour toute demande de réutilisation : [h.bokobza@bouchaudarchitectes.com](mailto:h.bokobza@bouchaudarchitectes.com)
