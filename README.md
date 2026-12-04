# Rhinothèque

<a href="https://www.bouchaudarchitectes.com/"><img src="docs/logo-bouchaud-architectes.svg" alt="Bouchaud Architectes" width="320"></a>

**Rhinothèque est un outil conçu, développé et édité par [Bouchaud Architectes](https://www.bouchaudarchitectes.com/), agence d'architecture parisienne, dans le cadre de son pôle de recherche Hors-Piste.**

C'est une bibliothèque d'objets paramétriques pour Rhino : chaises, tables, rangements, sanitaires, éclairage. On les choisit dans un catalogue, on règle leurs options, et on peut les modifier après les avoir posés, comme dans un logiciel BIM. Elle réunit aujourd'hui la bibliothèque d'Archicad et des objets d'éditeurs, et a vocation à en accueillir d'autres.

- Paquet Rhino : `rhinotheque`, dans le Gestionnaire de paquets de Rhino 7, 8 et 9
- Objets : [versions du dépôt](https://github.com/hubbokobza-lab/rhinotheque/releases), téléchargées automatiquement par le plugin
- Journal des modifications : [CHANGELOG.md](CHANGELOG.md)

Rhinothèque s'appelait gdl-rhino jusqu'à la version 0.1.1.

**Contact** pour toute anomalie, question ou demande d'objet : [h.bokobza@bouchaudarchitectes.com](mailto:h.bokobza@bouchaudarchitectes.com)

## Ce que fait Rhinothèque

Un objet Archicad (GDL) n'est pas une géométrie figée : c'est un petit programme qui dessine l'objet selon ses paramètres. Rhinothèque lit ces programmes avec son propre interpréteur, écrit en Python, et en tire la géométrie dans Rhino : un bloc par jeu de réglages, avec les paramètres rangés dans l'objet.

- **634 objets** de la bibliothèque Archicad 27 : 401 essentiels (mobilier, sanitaires, éclairage, équipements courants), affichés d'emblée, et 233 avancés (éléments de construction, équipements techniques), derrière la case « Avancé » du catalogue. Portes, fenêtres, escaliers et garde-corps sont hors du périmètre : ils dépendent d'un mur ou d'un niveau qui n'existent pas dans Rhino.
- **Les lampes Rivage** (Rivage 29, Rivage 22, Rivage 20x50), édition Boîte à Part, design Bouchaud Architectes ([gamme design](https://www.bouchaudarchitectes.com/design-menu)). Prescription et devis : [manon@boiteapart.com](mailto:manon@boiteapart.com). Les versions Archicad (.gsm) sont jointes à chaque [version des objets](https://github.com/hubbokobza-lab/rhinotheque/releases).

## Installation

1. Dans Rhino 7, 8 ou 9 : commande `PackageManager`, rechercher **rhinotheque**, installer, puis redémarrer Rhino.
2. Lancer la commande `Rhinotheque` (ou son raccourci `GDL`). Au premier lancement, le plugin télécharge les objets (41 Mo) depuis ce dépôt.

Rhino 7 doit être à jour (Service Release 38 ou plus). Le plugin a été essayé sur macOS dans Rhino 7 et Rhino 9.

## Utilisation

- **`Rhinotheque`, sans sélection** : ouvre le catalogue (catégories, familles, variantes, vignette, recherche). Choisir un objet, régler ses options, le placer.
- **`Rhinotheque`, avec un objet de la bibliothèque sélectionné** : rouvre ses options et le met à jour sur place. Le bouton **Changer de type…** remplace l'objet par un autre en gardant sa position. Dans une même famille (Rivage 29 → Rivage 22), les réglages modifiés sont repris.
- **`RhinothequeMiseAJour`** : vérifie tout de suite s'il existe une version plus récente des objets (le plugin le fait seul, une fois par jour au plus).

Les objets sont rangés dans `~/Library/Application Support/Rhinotheque/` (macOS) ou `%APPDATA%\Rhinotheque\` (Windows). Hors ligne, la dernière version téléchargée reste utilisée.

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

L'état de chaque objet (sain, défaut connu, hors périmètre) est suivi dans [diag.html](diag.html), produit par `tools/diag.py`. Un objet faux peut être signalé par courriel ou dans les [tickets](https://github.com/hubbokobza-lab/rhinotheque/issues).

## Contenu du dépôt

- `gdl/` : l'interpréteur GDL en Python pur (lexer, expressions, transformations, primitives 3D, bibliothèque, classement des objets). Il produit une scène neutre et n'importe rien de Rhino.
- `rhino/` : la couche Rhino (catalogue, fenêtre d'options à onglets, blocs, synchronisation des objets `gdl_sync.py`). Compatible Python 3 (Rhino 8 et 9) et IronPython 2.7 (Rhino 7).
- `plugin/` : le lanceur C# (.NET Framework 4.8) qui déclare les commandes `Rhinotheque`, `GDL` et `RhinothequeMiseAJour`, et le manifeste du paquet.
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

## Droits

© 2026 Bouchaud Architectes. Tous droits réservés sur le code, la conception et la mise en forme de Rhinothèque. Les objets de la bibliothèque Archicad restent la propriété de GRAPHISOFT et sont réutilisés sous licence CC BY 4.0. Les lampes Rivage sont la propriété de Boîte à Part et de Bouchaud Architectes. Le détail est dans [LICENCE.md](LICENCE.md). Pour toute demande de réutilisation : [h.bokobza@bouchaudarchitectes.com](mailto:h.bokobza@bouchaudarchitectes.com)
