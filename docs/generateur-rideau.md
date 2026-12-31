# Rideau de tissu

Une surface verticale devient un rideau plissé, pendu à sa tringle. La surface est le rideau en place, vu de face : si son bord est coupé en biais, arrondi ou échancré, le bas du rideau l'est aussi. On désigne ensuite le sol. Au catalogue, « Aménager », « Rideaux » ; bouton « Rideau » de la palette, commande `CuriosityRideau` ; par script, `curiosity.poser("rideau", surface, sol=objet ou hauteur)`.

Sans rapport avec le mur-rideau (`gdl_mur_rideau.py`), qui est une façade.

**Étape A : les plis sont calculés, pas simulés.** Ils ont la bonne longueur de tissu et ne se traversent pas, mais la gravité n'y est pour rien. Un rideau trop long est seulement couché vers la pièce : sa vraie forme au sol, les embrasses et les anneaux qui coulissent viendront avec la simulation (dernière partie).

## Ce qu'on désigne

1. **Une surface verticale**, plane ou courbe, découpée ou trouée, ou la face d'un volume. Refusées, avec la raison : surface horizontale, penchée de plus de 2°, faisant le tour complet, de moins de 20 cm, ou qui tourne trop court pour la profondeur des plis.
2. **Le sol** : un objet (surface, volume, maillage), un point, ou une hauteur tapée ; Entrée prend le bas de la surface. Le bas du rideau au-dessus du sol : il est suspendu. Plus bas : il traîne.

La pièce est du côté où regarde la surface ; « Pièce de l'autre côté » l'inverse.

## Réglages

| Onglet | Réglages |
|---|---|
| Tissu et plis | tissu (voilage, lin, coton, velours, occultant), couleur, doublure ; tête (plis pincés, plats, tuyaux d'orgue, œillets, passe-tringle, vague), ampleur de 1 à 3, profondeur des plis, irrégularité, variante |
| Pose | un ou deux vantaux, côté où il se tire, ouverture de 0 (fermé) à 1 (tiré) ; tissu ajouté ou retiré en bas ; pièce de l'autre côté ; finesse |
| Tringle | ronde à embouts et anneaux, rail plat, rail encastré au plafond, aucune ; métal, diamètre, dépassement |

- **L'ampleur** est la largeur de tissu divisée par la largeur couverte. Elle est tenue exactement, à toutes les hauteurs.
- **Changer de tissu** apporte sa profondeur de plis et son irrégularité ; on peut les changer ensuite.
- **La variante** est la graine du hasard : même variante, même rideau, d'un poste à l'autre.
- Un rail n'est pas possible avec des œillets ou un passe-tringle : la tête passe à la vague.
- Sous l'aperçu : où arrive le bas, combien de plis, et la taille du tissu à plat, hors ourlets.
- Le voilage laisse voir au travers ; il garde sa couleur.

## L'objet posé

Un bloc de maillages en quadrilatères, avec les coordonnées du tissu en mètres : une image de tissu se déroule sans s'étirer. La surface d'origine reste dans le dessin ; l'objet la suit, ainsi que son sol (`gdl_lien.py`). Déplacer, redessiner ou découper la surface refait le rideau. Si le sol est effacé, son niveau est gardé ; si la surface devient impossible, le rideau reste tel quel et la raison est dite. L'ancien bloc est retiré du fichier.

| Rhino 9 (Mac), 31/12/2026, finesse « Normal » | Faces | Pose | Aperçu | Poids |
|---|---|---|---|---|
@@TABLE@@

« Léger » divise les faces par deux environ, « Fin » les multiplie par plus de deux.

## Comment c'est calculé

`rideau_tissu.py`, Python pur. À chaque hauteur, la coupe horizontale du tissu est une courbe de longueur constante, décrite par son angle : elle ne peut ni s'étirer ni se raccourcir. De la tête au bas, les plis passent de la forme cousue à des plis plus libres. Si deux plis se croisent, la coupe est refaite avec des flancs plus droits, jusqu'à ce qu'ils ne se croisent plus. La découpe est prise rideau fermé, fil par fil.

Le lecteur de surface et la pose sont dans `gdl_rideau_tissu.py`, la fenêtre dans `rideau_tissu_habillage.py`.

## Limites connues

- **Rideau ouvert, surface découpée** : le tissu garde la coupe faite rideau fermé, donc son bord ne suit plus la surface. C'est ce que ferait un vrai rideau ; la fenêtre le dit.
- **Tissu au sol** : mis en place, sans prétendre à la bonne forme. Il ne traverse pas le sol.
- **Trou dans la surface** : son bord suit la découpe à 2 mm près en finesse normale, 9 mm en « Léger ». Il n'a pas d'ourlet.
- Dans l'arête d'une pince, juste sous la tête, le tissu et sa doublure peuvent se toucher.
- Un sol en pente est suivi le long du rideau, pas dans la profondeur des plis.
- Les supports de la tringle au mur ne sont pas dessinés : l'outil ne sait pas où est le mur.

## Essais

`tools/test_rideau_tissu.py` (30 s) : 85 rideaux (découpe retrouvée, longueur du tissu, plis sans croisement, doublure, répétabilité), puis lecture, pose, lien et modification avec le vrai RhinoCommon (`tools/hors_rhino/rideau.py`). `tools/rendu_rideau.py` : images par Blender. `tools/rhino_essai_rideau.py` : pose et captures dans Rhino.

@@ETAT@@

## Étape B : la simulation

Rien de ceci n'est fait. La place est gardée dans les réglages (`chute`, `embrasse_g`, `embrasse_d`, `rail_g`, `rail_d`), que rien ne lit encore :

- la chute et la traîne simulées à partir de la forme d'aujourd'hui, avec le moteur de tissu commun ;
- l'embrasse : un rectangle horizontal autour du rideau devient la corde, qui se resserre jusqu'à la longueur réglée ; son point fixe au mur se clique ;
- le rail fixe ou coulissant, vantail par vantail.
