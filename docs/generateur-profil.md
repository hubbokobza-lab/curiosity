# Profil : pièces tournées et moulures à composer

On empile des éléments, du bas vers le haut, comme on les taillerait au tour. La pièce sert de balustre, de poteau, de pied de table, ou de profil de moulure. Au catalogue, « Construire », « Pièces tournées », et « Moulures et boiseries » pour les profils ; bouton « Profil » de la palette, commande `CuriosityProfil` ; par script, `curiosity.poser("profil:poire", (0, 0, 0))`.

## On choisit d'abord

En haut de la fenêtre : **Pièce tournée** (la pièce tourne autour d'un axe, on règle des diamètres) ou **Moulure** (le profil est collé au mur, on règle des saillies). La fenêtre s'adapte. Puis un modèle de départ : 14 pièces tournées, 5 moulures, ou votre courbe.

## La fenêtre

| Onglet | Contenu |
|---|---|
| Éléments | l'élévation, la liste des éléments du haut vers le bas, six petits boutons (ajouter, retirer, monter, descendre, répéter, retourner ; leur nom paraît au survol), puis les réglages de l'élément choisi |
| Pièce | hauteur totale, section brute (ou saillie), base et tête carrées, rondes ou absentes, symétrie, matière |
| Bloc | nom et bouton « Enregistrer comme bloc » |

- **Les points bleus se tirent à la souris** sur l'élévation : hauteur, diamètre, second diamètre. L'aperçu en volume se refait quand on lâche.
- **Quand la hauteur totale change**, seuls les fûts, poires et fuseaux s'allongent. Dés, tores, filets et gorges gardent leur forme.
- **Symétrie** : la moitié où l'on travaille est recopiée de l'autre côté du milieu.
- **Décors** : cannelures, godrons, torsade pleine ou ajourée (brins et pas), pans.

## Les éléments

Dé, socle rond, filet, bague, tore, demi-rond, quart-de-rond, congé, épaulement, gorge, scotie, doucine, talon, perle ou chapelet, olive, poire, fuseau, fût droit, effilé ou renflé, bouton, pointe. Les noms suivent la [Vitrine linguistique de l'OQLF](https://vitrinelinguistique.oqlf.gouv.qc.ca/fiche-gdt/fiche/17052852/balustre) (balustre, scotie, doucine, tore, baguette) et l'article [Modénature](https://www.universalis.fr/encyclopedie/modenature/) d'Universalis. **Sans source trouvée** : congé, épaulement et torsade ajourée, employés dans leur sens d'atelier.

## Enregistrer comme bloc

Le bloc est fait tout de suite ; « Annuler » ferme la fenêtre sans poser de pièce, le bloc reste. Il paraît aussitôt :

- dans le **garde-corps**, comme poteau ou barreau ;
- dans les **pieds de meuble**, « Bloc du dessin » ;
- dans la **moulure**, comme élément, s'il vient d'une moulure.

**Un balustre plus haut garde ses dés.** Curiosity range la recette dans le bloc et refait la pièce à la hauteur demandée au lieu de l'étirer. Un bloc retouché à la main n'est plus recalculé : il s'étire comme n'importe quel bloc. Enregistrer sous le même nom refait le bloc et tout ce qui l'emploie. Le nom d'un bloc que vous avez dessiné est refusé.

Le contrôle du garde-corps mesure le vide au plus étroit de la pièce, au col, et non au dé.

## D'après une courbe

Une courbe ouverte, debout ou dessinée à plat comme une élévation (y est la hauteur), puis un point de l'axe. Un clic à côté du plan de la courbe est ramené dedans. La pièce suit la courbe ; l'axe reste en place, sauf si la courbe est seulement déplacée. Refusées, avec la raison : courbe fermée, penchée, qui se croise, qui traverse l'axe, qui redescend sous son départ, à plus de 60 cm de l'axe, haute de plus de 4 m.

## Où est quoi

`tour_plan.py` (éléments, profils, maillages, modèles) et `tour_edit.py` (gestes et réglages) sont en Python pur. `gdl_tour_bloc.py` : blocs. `gdl_tour_options.py` : le dessin de la fenêtre. `gdl_tour.py` : pose et lien.

## Vérifié, et pas encore

| Quoi | Comment |
|---|---|
| Éléments, modèles, maillages fermés | script, `tools/test_tour.py` |
| Blocs dans le garde-corps et les pieds, mise à jour, dés intacts | script avec le vrai RhinoCommon, en cm et en m |
| Fenêtre : clics, points tirés, boutons, réglages | script avec des contrôles factices, `tools/test_tour_fenetre.py` |
| Courbe suivie, copies, un seul Ctrl+Z | `tools/test_lien_annuler.py tour`, `tools/test_lien_copies.py tour` |
| Rhino 9, Mac, 31/12/2026, par script (`tools/rhino_essai_tour_terre_fer.py`) : balustrade, table à quatre pieds tournés, corniche dans un angle | vu sur captures, aucune pièce non valide ni ouverte |
| **La fenêtre dans Rhino, la souris sur les points, le menu « ajouter »** | **non essayé à la main** |
