# Coussins : une forme à plat, gonflée et posée

Note du 31/12/2026 (plugin 0.5.4 en préparation).

## Ce que fait l'outil

1. Dessiner la forme de chaque coussin à plat : courbe fermée plane (carré, rond, haricot…) ou surface plane, à sa taille à plat, là où le coussin doit aller. **À l'horizontale** : il est posé. **Dressée contre un dossier** : il est adossé.
2. Lancer `CuriosityCoussins`, le bouton de la palette ou le catalogue (« Coussins »), puis désigner ce qui les reçoit : meuble, banquette, bloc, volume, maillage. Entrée : le sol.
3. Régler, valider. Chaque forme est doublée, cousue au bord, gonflée ; le coussin descend, s'appuie, s'écrase et se fige.

Les coussins sont calculés **un après l'autre**, dans l'ordre des formes, et affichés dès qu'ils sont prêts. La barre d'état donne l'avancement ; **Échap** arrête et garde ceux qui sont finis. Un coussin s'appuie aussi sur ceux déjà posés : pour une pile, dessiner les formes à des hauteurs croissantes.

Les formes de départ sont cachées, pas effacées (`_Show` les remontre ; réglage « Cacher les formes de départ »).

## Réglages

| Onglet | Réglages |
|---|---|
| Coussin | gonflage, épaisseur maximale, fermeté, boutons (aucun, un au centre, capiton), passepoil, finesse |
| Plis | fronces le long de la couture, plis dans les coins, tirage (autre dessin de plis, répétable) |
| Matières | dessus, dessous, passepoil et boutons : matières de Curiosity ou couleur unie |
| Pose | cacher les formes, refaire le calcul à la validation |

L'image du tissu suit le plus long côté droit de la forme, à l'échelle vraie. L'aperçu de la fenêtre montre le premier coussin seul, calculé gros, sans son support.

| Finesse | Faces | Temps par coussin (Rhino 9, Mac, Python 3) |
|---|---|---|
| Légère | 1 000 | 2 s |
| Moyenne | 2 700 (3 600 avec passepoil) | 5 à 6 s |
| Fine | 8 300 | 10 s |

## Après coup

- **Options** : sélectionner un ou plusieurs coussins et lancer Curiosity. Ce qui est changé s'applique à tous. Une matière seule ne relance pas le calcul.
- **Coussin déplacé à la main** : il reste où on le met ; recalculé, il retombe depuis sa nouvelle place. Il garde ensuite cet écart avec sa forme (le garde-corps, lui, revient sur sa courbe) : une copie du coussin ne revient donc pas sur l'original.
- **Forme de départ modifiée ou déplacée** : son coussin se refait, et lui seul.
- **Forme et coussin déplacés, tournés ou agrandis ensemble** : l'écart ne change pas. Si le coussin avait d'abord été déplacé seul, sans être recalculé, on retient le plus proche : l'endroit où sa forme l'aurait mené (déplacés ensemble), ou son ancienne place (chacun de son côté).
- **Meuble déplacé ou modifié** (depuis la 0.5.7) : déplacé ou tourné, il emporte ses coussins sans nouveau calcul ; changé de forme, le calcul est refait.
  Un coussin posé avant la 0.5.7 n'est suivi qu'après une première mise à jour (`CuriosityRegenerer`, ou rouvrir ses options).
- La simulation ne repart jamais à l'ouverture du fichier.

Par script : `curiosity.poser(u"coussin:Décor", [formes], supports=[meuble], gonflage=70)` ; `supports` vaut aussi `"sol"` ou `"sans"`.

## Comment c'est fait

`coussin_plan.py` (Python pur, sur `tissu.py`) : patron à plat en triangles, doublé et cousu ; gonflage sans poids jusqu'au volume visé ; pose avec poids et contact ; triangles divisés en quatre, fronces amorcées puis calculées à pas court ; fonds de plis adoucis, couture fixe pour garder les coins pointus ; dernier contrôle, qui sort du support chaque point, milieu d'arête et centre de face. `gdl_coussin.py` : lecture des formes et des supports (blocs imbriqués compris), file, bloc, reprise.

Les triangles sont réunis en quadrilatères d'après le patron à plat ; une paire pliée de plus de 27° reste en triangles (moins de 8 % des faces), sinon Rhino la coupe par l'autre diagonale et les coins se facettent.

## Limites

- Le tissu ne se touche pas lui-même : un coin très replié peut se recouvrir.
- Un coussin posé ne bouge plus : celui du dessus ne l'écrase pas.
- L'adossé suppose une forme dessinée près du dossier : le coussin ne va pas le chercher.
- Forme de 8 cm à 3 m de côté ; les trous d'une surface sont ignorés.
- Dans les plis serrés, l'ombrage du mode Rendu de Rhino trace parfois un filet sombre.

## Vérifié

- **Hors de Rhino** (`tools/test_coussins.py`, 1 min) : 14 cas (couture fermée, volume, aucune traversée), même résultat au chiffre près en Python 3 et IronPython ; puis pose, reprise, forme modifiée, matières, un Ctrl+Z par geste, Échap, refus, avec le vrai RhinoCommon.
- **Déplacements** (`tools/test_lien_annuler.py coussin-deplace`, hors de Rhino) : forme et coussin ensemble ou l'un sans l'autre, tournés, agrandis, trois empilés sur une banquette en bloc ; Ctrl+Z et Ctrl+Maj+Z à chaque fois.
- **Dans Rhino 9 (Mac), par script, en Python 3** (`tools/rhino_essai_coussins.py`) : un seul, un adossé sur un canapé, une pile de trois, dix sur une banquette capitonnée (60 s), haricot et ellipse en courbes libres, forme modifiée.
- **Pas essayé** : la fenêtre et la désignation à la souris, Échap et Ctrl+Z au clavier, le bouton de la palette ; Rhino 8 ; Windows.
