# Import IFC

Première version, branche `ifc`, 28/12/2026. **Rhino 8 et 9 seulement.** Lecture vérifiée hors Rhino ; pose vérifiée par script dans Rhino 9.2 sur Mac, avec l'exemple de 4 éléments. Pas encore essayés : la commande à la main (choix du fichier, réglages, téléchargement), un vrai fichier dans Rhino, Rhino 8, Windows.

## Ce que fait l'import

- Un fichier `.ifc` devient des maillages Rhino, **un objet par élément IFC**, à sa place et à la bonne échelle : les unités du fichier sont converties vers celles du document. Les baies sont percées.
- Rangement : `IFC - <fichier>` puis un calque par classe (`IfcWall`, `IfcSlab`…). Réimporter le même fichier crée un second calque `(2)` ; rien n'est remplacé ni effacé.
- Nom de l'objet = nom IFC. Couleur = matière IFC. Un objet à plusieurs matières prend celle qui couvre le plus de surface : une fenêtre sera souvent couleur verre. Sans matière, couleur du calque.
- Propriétés dans le texte utilisateur de l'objet : `GlobalId`, `Classe`, `Étage`, `Type`, puis `Pset.Propriété` (par exemple `Pset_WallCommon.FireRating`), quantités comprises. Leurs valeurs restent dans les unités du fichier.
- Deux réglages, dans la ligne de commande : **ParEtage** (calques par étage, puis par classe) et **Ignorer** (classes laissées de côté ; par défaut `IfcSpace`, les pièces, et `IfcOpeningElement`, les volumes de percement).

## Ce que l'import ne fait pas

- **Pas d'export IFC.**
- **Pas d'objets paramétriques** : un mur importé est un maillage, pas un mur Curiosity. Il ne se règle pas, et les générateurs ne le reconnaissent pas comme un mur.
- **Pas de plans** : ni cotes, ni annotations, ni axes, ni représentations 2D.
- Pas de lien avec le fichier : si l'IFC change, il faut réimporter.
- Pas de transparence ni de textures.
- Un fichier géoréférencé (Lambert 93) arrive à des centaines de kilomètres de l'origine. L'import le signale mais ne le déplace pas.

## Les gestes

1. Dans Rhino 9 (ou 8), taper :

   ```
   _-RunPythonScript "/Volumes/PartageBouchaud/04-PRODUCTION/HORSPISTE/HORSPISTE-BOA/En-cours/BRAINSTORM/IA/261204 curiosity/branches/ifc/rhino/gdl_ifc.py"
   ```

   Pour s'en servir souvent, en faire un alias (`IFC`) dans les préférences de Rhino, précédé de `! `.
2. La première fois, accepter le téléchargement d'IfcOpenShell. Rhino ne répond pas pendant ce temps.
3. Choisir le fichier.
4. Régler au besoin **ParEtage** et **Ignorer**, puis Entrée. Échap arrête l'import ; ce qui est déjà posé reste.
5. L'historique de commande donne le nombre d'objets par classe et ce qui n'a pas été converti.

Les propriétés se lisent dans le panneau Propriétés, page « Texte utilisateur de l'attribut ». `_SelKeyValue` ou `_SelValue` sélectionne par valeur.

La commande est un script à part : `rhino/gdl.py`, commun à toutes les branches, n'est pas modifié.

## IfcOpenShell

| | |
|---|---|
| Rôle | lit l'IFC et calcule la géométrie |
| Poids | 44 Mo pour la bibliothèque, environ 55 Mo avec ses dépendances (numpy, shapely…), 211 Mo une fois installé |
| Rhino 9 | Python 3.13 : version 0.9.0.post1 |
| Rhino 8 | Python 3.9 : version 0.8.4.post1, la dernière qui accepte 3.9. Pas de nouveautés à attendre |
| Rhino 7 | impossible (IronPython 2.7) : l'import affiche un message et s'arrête |
| Emplacement | `~/Library/Application Support/Curiosity/ifc/py313` (ou `py39`). Supprimer ce dossier désinstalle tout |

L'installation passe par le `pip` de Rhino, dans ce dossier à part, après accord de l'utilisateur. La ligne `# r: ifcopenshell` en tête de script est l'autre voie ; elle est écartée ici : elle installe sans demander dans l'environnement commun des scripts de Rhino, et un utilisateur signale sur le forum McNeel qu'elle échoue avec ce paquet.

**Licence : LGPL 3 ou ultérieure.** Un plug-in propriétaire peut s'en servir si la bibliothèque reste séparée, non modifiée et remplaçable par l'utilisateur. C'est le cas : Curiosity ne la contient pas, elle vient de pypi.org. La mettre dans le paquet Rhino obligerait à joindre sa licence et à donner accès à ses sources. À confirmer par l'éditeur avant publication, avec une ligne dans `LICENCE.md`.

## Vérifier

```bash
PYTHONPATH=<dossier d'IfcOpenShell> python3 -B tools/test_ifc.py --grand 1000
```

- `rhino/ifc_lecture.py` : lecture, tri, propriétés, unités. Sans Rhino.
- `rhino/gdl_ifc.py` : dialogue et pose dans Rhino.
- `tools/test_ifc.py` : fabrique un IFC (murs, dalle, fenêtre, pièce) et contrôle volumes, position, étages, couleurs, propriétés. `--lire projet.ifc` donne les chiffres d'un vrai fichier.
- `tools/rhino_essai_ifc.py` : le même exemple posé dans Rhino à x = −300 m, mesuré, puis effacé.

Mesures du 28/12/2026, lecture seule, Mac Apple Silicon, Python de Rhino 9 (la pose dans Rhino s'ajoute) :

| Fichier | Éléments convertis | Triangles | Durée |
|---|---|---|---|
| Exemple fabriqué | 4 sur 4 | – | moins d'1 s |
| 1000 murs percés, fabriqués | 1000 sur 1000 | 32 000 | 0,8 s |
| Petit logement, 88 Ko | 34 sur 36 (les 2 autres sont de simples axes) | 700 | 1,9 s |
| Immeuble existant, 3 Mo | 2063 sur 2063 | 45 000 | 2,9 s |
| Immeuble existant, 83 Mo | 9417 sur 9417 | 1 424 000 | 50 s |
