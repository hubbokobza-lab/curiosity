# Curiosity

<a href="https://www.bouchaudarchitectes.com/"><img src="docs/logo-bouchaud-architectes.svg" alt="Bouchaud Architectes" width="320"></a>

**Curiosity est un outil conçu, développé et édité par [Bouchaud Architectes](https://www.bouchaudarchitectes.com/), agence d'architecture parisienne, dans le cadre de son pôle de recherche Hors-Piste.**

C'est une bibliothèque d'objets pour Rhino : chaises, tables, rangements, sanitaires, éclairage, décoration, végétation. On les choisit dans un catalogue, on règle leurs options, et on peut les modifier ou en changer après les avoir posés, comme dans un logiciel BIM. Elle réunit la bibliothèque d'Archicad, des modèles 3D en licence libre et des objets d'éditeurs, comme un cabinet de curiosités.

- Paquet Rhino : `curiosity`, dans le Gestionnaire de paquets de Rhino 7, 8 et 9
- Objets : [versions du dépôt](https://github.com/hubbokobza-lab/curiosity/releases), téléchargées automatiquement par le plugin
- Journal des modifications : [CHANGELOG.md](CHANGELOG.md)

Curiosity s'est appelée gdl-rhino (0.1), puis Curiosity (0.2).

**Contact** pour toute anomalie, question ou demande d'objet : [h.bokobza@bouchaudarchitectes.com](mailto:h.bokobza@bouchaudarchitectes.com)

## Ce que fait Curiosity

Un objet Archicad (GDL) n'est pas une géométrie figée : c'est un petit programme qui dessine l'objet selon ses paramètres. Curiosity lit ces programmes avec son propre interpréteur, écrit en Python, et en tire la géométrie dans Rhino : un bloc par jeu de réglages, avec les paramètres rangés dans l'objet.

- **634 objets** de la bibliothèque Archicad 27 : 401 essentiels (mobilier, sanitaires, éclairage, équipements courants), affichés d'emblée, et 233 avancés (éléments de construction, équipements techniques), derrière la case « Avancé » du catalogue. Les portes, fenêtres, escaliers et garde-corps de cette bibliothèque dépendent d'un mur ou d'un niveau qui n'existent pas dans Rhino : ils sont remplacés par des outils de dessin (voir plus bas).
- **189 modèles 3D de [Poly Haven](https://polyhaven.com)** (licence CC0) : mobilier, luminaires, décoration, végétation, équipements. Ce sont des modèles figés, sans paramètres, mais à l'échelle et texturés pour le rendu. Le catalogue n'en garde que la fiche et la vignette : chaque modèle (2 à 25 Mo) n'est téléchargé que la première fois qu'on le pose.
- **Les lampes Rivage** (Rivage 29, Rivage 22, Rivage 20x50), édition Boîte à Part, design Bouchaud Architectes ([gamme design](https://www.bouchaudarchitectes.com/design-menu)). Prescription et devis : [manon@boiteapart.com](mailto:manon@boiteapart.com). Les versions Archicad (.gsm) sont jointes à chaque [version des objets](https://github.com/hubbokobza-lab/curiosity/releases).

## Installation

1. Dans Rhino 7, 8 ou 9 : commande `PackageManager`, rechercher **curiosity**, installer, puis redémarrer Rhino.
2. Lancer la commande `Curiosity` (ou son raccourci `GDL`). Au premier lancement, le plugin télécharge les objets (41 Mo) depuis ce dépôt.

Rhino 7 doit être à jour (Service Release 38 ou plus). Le plugin a été essayé sur macOS dans Rhino 7 et Rhino 9.

## Utilisation

- **`Curiosity`, sans sélection** : ouvre le catalogue (catégories, familles, variantes, vignette, recherche). Choisir un objet, régler ses options, le placer.
- **`Curiosity`, avec un objet de la bibliothèque sélectionné** : rouvre ses options et le met à jour sur place. Le bouton **Changer de type…** remplace l'objet par un autre en gardant sa position. Dans une même famille (Rivage 29 → Rivage 22), les réglages modifiés sont repris. Pour un modèle figé, qui n'a pas d'options, le catalogue s'ouvre directement.
- **`CuriosityMiseAJour`** : vérifie tout de suite s'il existe une version plus récente des objets (le plugin le fait seul, une fois par jour au plus).

Les objets sont rangés dans `~/Library/Application Support/Curiosity/` (macOS) ou `%APPDATA%\Curiosity\` (Windows). Les modèles 3D déjà posés une fois y sont gardés, dans `maillages/`. Hors ligne, la dernière version téléchargée reste utilisée.

## Outils de dessin (plugin 0.4.0, en essai)

En plus du catalogue, Curiosity apporte des outils qui remplacent ceux d'Archicad absents de Rhino. Le principe est toujours le même : on dessine une courbe, une surface ou un volume, on le sélectionne, on lance `Curiosity` et on choisit l'outil ; l'objet posé garde ses réglages et se modifie en le resélectionnant.

| Outil | On part de | Ce qu'il pose |
|---|---|---|
| Garde-corps | une courbe | poteaux, barreaux ou panneaux, main courante, lisses ; suit les pentes |
| Mur-rideau, boiseries | une surface | montants, traverses, panneaux ; décalages en quinconce, suites de tailles |
| Escalier | une ligne de foulée (`CuriosityEscalier`) ou un point | marches selon Blondel, balancées dans les tournants |
| Fenêtre dans un mur | un mur en volume fermé (`CuriosityFenetre`) | fenêtre rectangulaire, en anse de panier ou à tête en pente ; le trou suit quand on la déplace, la modifie ou la supprime |
| Moulure | une courbe | corniche, plinthe ou cimaise, comme un pinceau de motif |
| Banquette | une courbe | banquette continue : motif courant, angle arrondi, biseauté ou vif, bouts nets ou en quart de tour |
| Pieds de meuble | un contour fermé | un jeu de pieds sous le meuble |
| Cuisine | une courbe | linéaire de meubles bas et hauts |
| Dispositions | un point ou une emprise fermée | mobilier disposé (tables et chaises, salons) |
| Végétation | des points, des courbes ou une surface | arbres, arbustes, haies, massifs |
| Cadres | un rectangle ou un point | cadres et accrochages |
| Import IFC | un fichier `.ifc` (`CuriosityIFC`, Rhino 8 et 9) | un maillage par élément, rangé par classe, avec ses propriétés |

**N'importe quel bloc du dessin** peut servir d'élément dans le mur-rideau, le garde-corps et la banquette : onglet « Éléments », choisir un bloc du fichier ou « Bloc du dessin… » pour désigner des objets. Rien n'est obligatoire : sans bloc, l'outil utilise son composant par défaut.

**Fenêtres** : l'outil lit la bibliothèque FRA-SUI d'Archicad, qui n'est pas distribuée avec Curiosity (ses macros sont sous licence CC BY-ND). Sans elle, l'outil l'indique et dit où l'installer.

**État** : ces outils ont été vérifiés par des scripts dans Rhino 9 sur Mac ; la plupart n'ont pas encore été essayés à la main, ni dans Rhino 7 ou sous Windows. Le détail, outil par outil, est dans [diag.html](diag.html). La version 0.4.0 est d'abord publiée sur le serveur de test du Gestionnaire de paquets.

## Mise à jour

Le code et les objets se mettent à jour séparément :

- **Le plugin** (interpréteur, fenêtres, commandes) passe par le Gestionnaire de paquets de Rhino, qui signale les nouvelles versions.
- **Les objets** passent par les versions de ce dépôt (`objets-AAAA.MM.JJ`). Le plugin regarde une fois par jour s'il y en a une nouvelle et la télécharge seul. Ajouter ou corriger un objet ne demande donc pas de réinstaller le plugin.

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
  - `release.py --publier` : publie une version des objets ;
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
