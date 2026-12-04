# Journal des modifications

Les changements de Rhinothèque visibles par un utilisateur de Rhino : commandes, fenêtres, objets, corrections. Une entrée par version, la plus récente en premier.

Deux sortes de versions :
- **le plugin** (`0.2.0`…), installé et mis à jour par le Gestionnaire de paquets de Rhino ;
- **les objets** (`objets-AAAA.MM.JJ`), publiés dans les [versions du dépôt](https://github.com/hubbokobza-lab/rhinotheque/releases) et téléchargés seuls par le plugin.

Pour signaler une anomalie : h.bokobza@bouchaudarchitectes.com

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

## Objets 2026.12.04

Première version des objets : 684 objets, dont 401 essentiels et 233 avancés (50 écartés du catalogue).

### Ajouté
- **Bibliothèque Archicad 27** (GRAPHISOFT), sans portes, fenêtres, escaliers ni garde-corps. Ces éléments dépendent d'un mur ou d'un niveau qui n'existent pas dans Rhino.
- **Lampes Rivage** : Rivage 29, Rivage 22 et Rivage 20x50 (oblong), édition Boîte à Part, design Bouchaud Architectes. Cotes relevées sur les modèles de fabrication, contact de prescription (manon@boiteapart.com) dans chaque objet. Les versions Archicad (.gsm) sont jointes à la version.
