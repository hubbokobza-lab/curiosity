# Licence

© 2026 Bouchaud Architectes. Tous droits réservés.

Le code source, la conception et la mise en forme de Curiosity (interpréteur `gdl/`, couche Rhino `rhino/`, lanceur `plugin/`, outils `tools/`) sont publiés ici pour être lus et vérifiés. Ils ne sont pas placés sous licence libre : toute réutilisation, copie ou adaptation demande l'accord écrit de Bouchaud Architectes (h.bokobza@bouchaudarchitectes.com). L'installation et l'usage du plugin dans Rhino, y compris pour des projets commerciaux, sont libres.

## Modèles d'objet (`modeles/`)

Par exception, les fichiers du dossier `modeles/` peuvent être copiés et adaptés par chacun, sans accord écrit, pour fabriquer ses propres objets. Les objets ainsi fabriqués, c'est-à-dire les fichiers adaptés, peuvent être publiés et partagés par leur auteur, à deux conditions :

- **Pas de vente.** Ni les fichiers du modèle, ni les fichiers des objets fabriqués à partir de lui ne peuvent être vendus. Cela vise les fichiers, pas les projets où l'objet est utilisé : l'usage dans des projets commerciaux reste libre, comme celui du plugin.
- **Mention obligatoire.** Toute publication cite Bouchaud Architectes, par exemple : « D'après le modèle d'objet Curiosity de Bouchaud Architectes ».

Cette exception ne porte que sur ce dossier. Tout le reste de Curiosity garde les conditions ci-dessus, y compris le moteur (`rhino/`, `gdl/`) : les objets l'utilisent, mais il n'est permis ni de le copier ni de le redistribuer. Elle ne donne aucun droit sur les noms et les marques.

## Objets Archicad (GRAPHISOFT)

Les objets de la bibliothèque Archicad sont © GRAPHISOFT, sous licence [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.fr). Les versions publiées par GDL-Rhino (sources HSF converties, classement, géométrie produite dans Rhino) en sont des œuvres dérivées : elles se réutilisent sous la même licence CC BY 4.0, avec mention de GRAPHISOFT. Les modifications faites ici sont la conversion au format HSF, le retrait des textures et des icônes d'interface, et l'interprétation dans Rhino. Les formes obtenues dans Rhino peuvent différer de celles d'Archicad.

## Modèles Poly Haven

Les modèles 3D de [Poly Haven](https://polyhaven.com) sont sous licence [CC0](https://creativecommons.org/publicdomain/zero/1.0/deed.fr) : domaine public, réutilisables sans condition. Leurs auteurs sont cités dans chaque fiche et dans les attributs de l'objet posé dans Rhino. Les versions publiées ici ont été converties au format Rhino 7, posées au sol et centrées sur l'origine.

## Lampes Rivage

Les objets Rivage 29, Rivage 22 et Rivage 20x50 (sources dans `editeurs/Boîte à Part/`, fichiers .gsm joints aux versions des objets) représentent des luminaires édités par Boîte à Part et dessinés par Bouchaud Architectes. Ils sont libres d'usage dans tout projet, pour les décrire, les représenter et les prescrire. Le dessin des luminaires, les marques et les visuels restent la propriété de Boîte à Part et de Bouchaud Architectes. Prescription et devis : manon@boiteapart.com

## Outils tiers

- [Rhino et RhinoCommon](https://www.rhino3d.com/) (Robert McNeel & Associates) : le plugin s'exécute dans Rhino et n'en redistribue aucune partie.
- `LP_XMLConverter` (GRAPHISOFT), fourni avec Archicad, sert à convertir la bibliothèque ; il n'est pas redistribué.
