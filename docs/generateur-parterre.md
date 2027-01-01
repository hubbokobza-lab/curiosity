# Parterre de sièges face à une scène

Une salle, une ligne de scène : l'outil remplit la salle de rangs tournés vers la scène, garde les allées et les places PMR, et compte les places. Au catalogue, « Chaises et tabourets », sous les dispositions ; par script, `curiosity.poser("parterre", (salle, scène), poteaux=[…])`.

État au 30/12/2026 : calcul, fenêtre et pose vérifiés hors de Rhino (contrôles factices, et vrai RhinoCommon par `tools/hors_rhino.py`). Vu dans Rhino 9 (Mac) le 30/12/2026, posé par script, en Ombré et en Rendu : rangs droits dans une salle en L à deux poteaux, arcs en quinconce dans un trapèze, fauteuils fixes avec allée transversale et places PMR dans une salle à pans coupés ; relire et modifier aussi. **Pas encore vu : la fenêtre d'options, la désignation à la souris, Rhino 7 et 8, Windows.**

Vu aussi : en quinconce, un bloc étroit entre deux allées peut garder un rang de trois sièges devant un rang vide (le rang d'après n'en logeait que deux). « Sièges au moins par morceau de rang » à 4 le retire.

## Ce qu'on désigne

1. **La salle** : contour fermé quelconque, ou sol (surface, face d'un volume). Elle doit être de niveau. Les trous d'une surface sont évités.
2. **La ligne de scène** : une courbe ouverte, droite ou courbe. Le public est du côté où la salle est la plus grande ; « Public de l'autre côté » l'inverse.
3. **Les poteaux**, facultatifs : contours fermés, ou volumes (pris à leur encombrement en plan).

Salle et scène sélectionnées d'avance : rien n'est demandé ; les autres contours fermés de la sélection sont des poteaux. Les réglages rouverts relisent la salle, la scène et les poteaux à « OK ». L'objet ne suit pas encore ses courbes tout seul.

## Réglages

| Onglet | Réglages |
|---|---|
| Salle | vue sur la scène (voir plus bas) ; recul du premier rang ; rangs droits, en arc (centrés sur la scène) ou parallèles à la ligne de scène ; pour une scène droite, distance du centre des arcs |
| Rangs | entre-rangs, entraxe des sièges, quinconce, nombre de rangs et de places par rang (0 : autant que possible), sièges au moins par morceau de rang (3) |
| Allées | nombre et largeur des allées dans l'axe ; allées latérales ; passage derrière ; allées transversales |
| Sièges | chaise du mobilier, fauteuil fixe (assise baissée ou relevée), bloc du dessin, ou « Aucun » : seuls les emplacements sont tracés |
| Places PMR | nombre d'après les places ou choisi ; en bout de rang, devant, au fond ou le long de l'allée transversale ; dimensions de l'emplacement ; bloc facultatif |

- Une place est ôtée si elle sort de la salle, touche un poteau, mord sur une allée ou s'approche de la scène de moins que le recul.
- **Places sans vue** : « Retirer les places qui voient mal la scène », coché au départ, ôte les sièges qui voient moins de la moitié de la ligne de scène (part réglable), cachée par un poteau ou par un angle de mur. Aucune place PMR n'y est mise. C'est une vue en plan : ni la hauteur des yeux, ni les têtes des rangs de devant, ni un gradin ne comptent. Décoché, l'outil les compte et le signale. Un trou du sol ne cache rien. Un parterre posé avant la 0.5.7 garde toutes ses places tant qu'on ne coche pas la case.
- Un morceau de rang plus court que le minimum réglé (3 sièges) est ôté en entier, et le compteur suit : pas de chaise seule contre un mur ou à côté d'une place PMR. Avec 1, toutes les chaises sont gardées. Si « places par rang » est plus petit que ce minimum, c'est lui qui vaut.
- Changer de siège garde le jeu entre voisins et le passage entre rangs. En arc, les sièges s'écartent si leurs avants se touchent.
- Une allée dans l'axe reste droite et perpendiculaire aux rangs ; elle garde sa largeur. Un poteau dedans est signalé.
- Une place PMR remplace les sièges qu'elle recouvre et n'occupe jamais une allée. Elle compte dans le total.
- Les places PMR se mettent d'abord au bord d'une allée dans l'axe ou transversale, par deux ; « devant » et « au fond », elles sont côte à côte. L'outil suit le sol libre depuis les allées : une place où n'arrive aucun passage de 0,90 m est déplacée, et si aucune autre ne convient, elle est signalée « sans accès ».
- Au-delà de 250 sièges, l'aperçu en volume montre des sièges simplifiés ; la pose met les vrais.

## Le compteur

« 202 places, dont 6 PMR » : dans la fenêtre, à la pose, et dans le texte utilisateur de l'objet (`Places`, `Places PMR`). Il compte ce qui est posé. Dessous, des mesures sans jugement : rangs, sièges au plus entre deux allées, passage libre entre rangs (entre-rangs moins profondeur du siège).

## Règles

Une règle n'est dans l'outil que si son texte a été lu. Rien ne bloque : la faute s'écrit sous le réglage, avec son article.

| Texte | Article | Ce que l'outil signale |
|---|---|---|
| Arrêté du 8 décembre 2014, accessibilité des ERP **existants** | art. 16, II, 1° | moins de 2 places PMR jusqu'à 50 places, puis 1 de plus par tranche ou fraction de 50 ; au-delà de 1 000 places, moins de 20 (le nombre est fixé par arrêté municipal) |
| Le même | art. 16, II, 3°, qui renvoie à l'art. 6, puis à l'art. 2 | un passage de moins de 1,20 m le long d'une place PMR ; une place qu'aucun passage de 0,90 m ne relie à une allée |

Lecture faite le 30/12/2026 dans le guide illustré du ministère de la Transition écologique (« Accessibilité des ERP et IOP existants », juillet 2019), qui reproduit l'arrêté. Légifrance refuse la lecture automatique : la version en vigueur reste à y confirmer. Le rétrécissement ponctuel admis entre 0,90 et 1,20 m n'est pas distingué. Le trajet est suivi depuis l'allée jusqu'à la place, pas jusqu'à la sortie de la salle, que l'outil ne connaît pas ; il ne vérifie pas non plus la répartition par catégorie de places.

### À vérifier

Textes non lus à la source : aucune valeur n'est dans le code, l'outil ne signale rien.

| Texte | Sujet |
|---|---|
| Règlement de sécurité, art. L 28 et AM 18 | sièges d'un rang entre deux allées, ou entre une allée et un mur |
| Les mêmes | passage libre entre deux rangs ; assises relevables |
| Art. AM 18 | sièges fixés au sol ou rendus solidaires |
| Art. L 3 | effectif du public d'après les places |
| Dispositions sur les dégagements | nombre et largeur des allées et des sorties |
| Arrêté du 20 avril 2017 (ERP neufs), art. 6 et 16 | places PMR et cheminement en construction neuve |
| Annexe 2 des arrêtés de 2014 et 2017 | dimensions de l'emplacement ; 0,80 × 1,30 m est un départ réglable, cité par un commentaire du guide |

Pour ajouter une règle : la lire, l'inscrire dans `parterre_plan.REGLES` avec son article, la signaler dans `constat`, et la retirer de `A_VERIFIER`.

## Le parterre suit ses courbes

Salle, ligne de scène et poteaux sont tous suivis : en modifier un refait le parterre avec ses réglages. Les rangs sont recalculés, aucun siège n'est « gardé » : c'est le calcul qui décide des places. Une forme impossible (scène fermée, salle trop petite) ou une scène effacée laisse le parterre comme il est, et une ligne dit pourquoi. Le reste (annulation, copies, parterre posé avant) est commun avec la végétation : voir « La plantation suit son contour » dans `generateur-vegetation.md`. Essai : `tools/test_suivi.py`.

## Fichiers et essais

`rhino/parterre_plan.py` (calcul, règles ; Python pur), `rhino/parterre_habillage.py` (plan coté, compteur ; Python pur), `rhino/gdl_parterre.py` (désignation, sièges, pose).

```bash
python3 -B tools/test_parterre.py                    # salles, scènes et réglages, puis tirages au hasard (1 min)
python3 -B tools/planche_parterre.py planche.svg     # huit salles en plan, avec leur nombre de places
```
