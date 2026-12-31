# Céramiques et verres

Des pièces creuses tournées : vases, vaisselle, bougeoir, pied de lampe, verres. 22 modèles prêts, tous réglables, dessinés pour Curiosity ; aucun ne reprend un modèle édité. Au catalogue, « Aménager », « Céramiques et verres » ; bouton du même nom dans la palette, commande `CuriosityCeramiques` ; par script, `curiosity.poser("ceramique:pichet", (0, 0, 0))`.

On pose la pièce en un point, comme un meuble. Elle est aussi proposée dans les **dispositions** : une étagère, une table, un rebord. « Variantes par élément » rend alors chaque exemplaire un peu différent.

## La fenêtre

| Onglet | Contenu |
|---|---|
| Forme | la pièce de face, sa moitié gauche coupée pour montrer la paroi ; quatre points bleus à tirer (pied, panse, col, lèvre) ; hauteurs, diamètres, talon, jambe d'un verre à pied, épaisseur |
| Ajouts | une ou deux anses, bec verseur, couvercle, bouton du couvercle |
| Matière | terres, grès, émaux mats et brillants, verres clair, vert, ambre, bleu, fumé, givré ; coulure ; irrégularités ; variante |

- **Anses** : une boucle souple ; ses deux bouts épousent la paroi et y entrent à mi-épaisseur, sans la traverser.
- **Irrégularités** : anneaux et léger faux-rond de la main, de 0 (pièce parfaitement ronde) à 1. L'écart reste sous 3 % du rayon. La même « variante » redonne toujours la même pièce.
- **Coulure** : un émail versé par le haut, qui descend en langues inégales et couvre aussi le dedans. C'est une vraie limite dans la forme, pas une image.
- **Un bec retire le couvercle**, et l'inverse : l'un ne ferme pas l'autre.
- L'épaisseur est mesurée perpendiculairement à la paroi, y compris sous une lèvre évasée.

## Les mots

Pied, talon, panse, épaule, col, lèvre, anse : voir les [céramiques antiques](https://www.culture.gouv.fr/thematiques/musees/Les-musees-en-France/les-collections-des-musees-de-france/decouvrir-les-collections/ceramiques-antiques) du ministère de la Culture et le réseau [ICERAMM](https://iceramm.univ-tours.fr). **Sans source trouvée** pour « coulure », employé dans son sens d'atelier.

## Ce que l'outil ne fait pas

- Le liquide, la bougie, l'abat-jour et la douille d'une lampe.
- Une pièce non ronde (plat ovale, vase carré).
- Une pièce d'après une courbe dessinée : pour cela, voir le [tour](generateur-profil.md), qui fait des pièces pleines.

## Où est quoi

`terre_plan.py` (profils, volumes, modèles, matières) et `terre_edit.py` (réglages, gestes) sont en Python pur. `gdl_terre_options.py` : le dessin de la fenêtre. `gdl_terre.py` : pose et dispositions. Les matières sont inscrites dans `gdl_matieres.py`.

## Vérifié, et pas encore

| Quoi | Comment |
|---|---|
| Volumes fermés, paroi, quadrilatères, 120 pièces au hasard | script, `tools/test_terre.py` |
| Fenêtre : points tirés, réglages | script avec des contrôles factices, même essai |
| Pose, matières, modification, disposition | script avec le vrai RhinoCommon, en cm et en m |
| Rhino 9, Mac, 31/12/2026, par script : les 22 pièces sur une étagère, matières et verres compris | vu sur captures ; un défaut trouvé et corrigé (la forme du modèle se perdait à la pose : panse, col et jambe) |
| **La fenêtre, la souris sur les points** | **non essayé à la main** |
