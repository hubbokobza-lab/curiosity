# Garde-corps et mur-rideau : ce que la norme change dans le dessin

État au 30/12/2026 (plugin 0.5.2). Règles : `rhino/garde_corps_normes.py` (Python pur). Fenêtre : `rhino/garde_corps_habillage.py`. Essai : `tools/test_garde_corps_normes.py`. **Vérifié par calcul, hors Rhino ; cette note ne consigne aucun essai dans Rhino.**

## Sources

| Source | Ce qui en vient |
|---|---|
| NF P01-012, édition de novembre 2024, art. 5.1.2 à 5.1.4, 5.2, 6.1, 6.2 | hauteur selon l'épaisseur, appuis, marche proche, vides, escalier |
| Code de la construction et de l'habitation, R134-59 | étages d'habitation : 1,00 m (0,80 m au-delà de 50 cm d'épaisseur) ; fenêtre dont le bas est à moins de 0,90 m |
| Arrêté du 20/04/2017, art. 7-1 ; arrêté du 24/12/2015, art. 6-1 | main courante d'escalier (ERP neufs ; parties communes d'habitation) |
| Code du travail, R4227-10 et R4224-5 | escaliers munis de rampe ou de main courante ; protection contre les chutes, sans valeur chiffrée |

Le texte de l'AFNOR n'est pas dans le dépôt et n'a pas été consulté : les valeurs viennent d'un relevé interne de ses articles, recoupé avec deux présentations publiques de l'édition 2024 (le guide d'un fabricant de garde-corps et le webinaire d'un bureau de contrôle, novembre 2024). Trois règles ne viennent que du guide du fabricant :
- une lisse ne compte pas comme appui si le vide au-dessus d'elle fait moins de 5 cm ;
- une lisse basse à 10 cm ou plus devient un appui quand le vide entre barreaux atteint 10 cm ;
- marche de hauteur X à la distance Y : hauteur d'au moins 1,60 + X − Y.

**À relire dans la norme** : le résumé limite à 5 cm le « vide horizontal en pied », sans dire s'il s'agit du jour sous le garde-corps ou de l'écart en plan avec le bord de la dalle. Les départs respectent les deux lectures ; entre 5 et 11 cm, le constat demande de vérifier.

## Audit des types (droite de 4 m, habitation)

| Type | Avant | Après |
|---|---|---|
| À panneaux | conforme ; jour en pied de 10 cm, à vérifier | conforme, jour en pied de 5 cm |
| À lisses | **non conforme** : lisse à 0,47 m servant d'appui (il faudrait 1,47 m de haut), vides de 29 cm | conforme : 9 lisses, vides de moins de 5 cm jusqu'à 60 cm, puis de 9 cm |
| À barreaux | conforme, plus serré que nécessaire (vide de 6 cm) ; jour en pied de 10 cm | conforme, vide de 9 cm |
| En fonte ornée | **selon la longueur** : travée de 1,10 m, vide de 10 cm juste, la lisse basse devient un appui (il faudrait 1,14 m) | conforme, lisse basse sous 10 cm |
| Rampant (les quatre) | hauteur suffisante (1,00 m pour 0,90 m) ; « À lisses » : vides de 25 cm | conformes |
| Panneau de mur 27, pilastre | comme les panneaux et les barreaux | conformes |
| Poteau par révolution, bloc du dessin | non jugés | non jugés : le constat le dit |

Les bornes des réglages laissent sortir de la norme, et c'est voulu (existant, cas particuliers) : hauteur sous 1,00 m, écart de barreaux jusqu'à 1 m, garde au sol ou jour sous la main courante au-delà de 11 cm, moins de lisses. Chaque cas est signalé. Le générateur n'a pas de type « câbles » ni « tôle » : des câbles se font avec un bloc comme lisse, une tôle avec un bloc comme panneau ; ses perforations ne sont pas jugées.

## Dans l'outil

- **Constat** sous l'aperçu, toujours visible : ce qui est à corriger, la valeur exigée et l'article. La faute s'écrit aussi sous le champ qui la cause, et un point rouge signale son onglet. Après OK, la même phrase sort en ligne de commande s'il y a une faute. Rien n'est bloqué.
- **Schéma coté** (onglet « Cotes ») : une élévation où chaque cote porte la lettre de son champ ; la pièce qu'on règle passe en bleu dans l'aperçu.
- **Bâtiment** (placé dans le constat) : habitation, établissement recevant du public, bureaux et lieux de travail, sans contrôle.
- **Hauteur** : « Celle que la norme exige » ou « Réglée à la main ». Taper une hauteur passe à la main.
- **Barreaux et lisses** : « Espacés d'après les vides admis » ou « Réglés à la main », même principe. L'entraxe vient de la largeur du barreau : vide visé de 10,5 cm, ou 9,5 cm si la lisse basse est à 10 cm ou plus.
- Réglages avancés : muret ou seuil sous le tracé, marche ou estrade proche (hauteur, distance).
- Un tracé à plus de 30 % est lu comme un escalier : 0,90 m au-dessus du tracé, **à condition que la courbe passe par les nez de marche**. S'il a un palier, 1,00 m partout.
- Un garde-corps déjà posé garde ses réglages (tout « à la main »), avec le constat.
- **Élément retiré** (« Aucun », onglet « Éléments ») : poteaux, barreaux, panneaux, main courante et lisses ont chacun « Aucun » dans leur liste ; tout retirer est refusé. les vides se jugent sans lui et, sans main courante, la hauteur se prend en haut de ce qui reste. Poteaux retirés : un barreau à la place de chacun, l'écart reste conforme. Un remplissage retiré n'est pas remplacé : le vide est signalé.
- **Mur-rideau** : la hauteur des fenêtres au-dessus du bas du mur, et ce qu'elle demande.

## Ce qui reste au dessinateur

- Résistance et fixations (NF P01-013, charges d'exploitation, essais de choc) ; en toiture-terrasse, fixation hors des relevés (NF DTU 43.1, 8.7.2.2).
- Vitrages : type de verre et tenue aux chocs (CCH R134-60), y compris le vitrage fixe d'un mur-rideau devant un vide.
- Ce qui entoure le garde-corps : mobilier, seuil de porte-fenêtre, appuis latéraux, écart avec le mur ou le bord de dalle.
- Escaliers, quand on pose un garde-corps rampant avec cet outil (l'outil Escalier dessine et contrôle ses propres mains courantes et son garde-corps à barreaux, voir [generateur-escalier.md](generateur-escalier.md)) : jour entre la lisse basse et les marches ; main courante des deux côtés, prolongée d'un giron, préhensible ; seconde main courante entre 0,80 et 1,00 m quand un garde-corps d'ERP dépasse 1,00 m (signalée, pas dessinée).
- Grillages et mailles (5 cm jusqu'à 0,60 m) et perforations d'un bloc ; éléments modulés.
- Date du dossier : l'édition 2024 vaut pour les autorisations déposées depuis le 1er juin 2025 et, sans autorisation, pour les marchés passés depuis le 1er janvier 2026.
- Tribunes (règlement ERP, CO 61), chantiers et accès de maintenance : règles propres, non traitées.
