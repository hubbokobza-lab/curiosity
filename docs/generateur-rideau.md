# Rideau de tissu

Une surface verticale devient un rideau plissé, pendu à sa tringle. La surface est le rideau en place, vu de face : si son bord est coupé en biais, arrondi ou échancré, le bas du rideau l'est aussi. On désigne ensuite le sol. Au catalogue, « Aménager », « Rideaux » ; bouton « Rideau » de la palette, commande `CuriosityRideau` ; par script, `curiosity.poser("rideau", surface, sol=objet ou hauteur)`.

Sans rapport avec le mur-rideau (`gdl_mur_rideau.py`), qui est une façade.

**Les plis sont calculés, la traîne est simulée.** Les plis pendus ont la bonne longueur de tissu et ne se traversent pas, mais la gravité n'y est pour rien. Quand le rideau est plus long que le sol, son bas est vraiment posé par simulation : il descend, se casse et s'étale vers la pièce. Un rideau retenu par une embrasse est simulé en entier, de la tête au sol.

## Ce qu'on désigne

1. **Une surface verticale**, plane ou courbe, découpée ou trouée, ou la face d'un volume. Refusées, avec la raison : surface horizontale, penchée de plus de 2°, faisant le tour complet, de moins de 20 cm, ou qui tourne trop court pour la profondeur des plis.
2. **Le sol** : un objet (surface, volume, maillage), un point, ou une hauteur tapée ; Entrée prend le bas de la surface. Le bas du rideau au-dessus du sol : il est suspendu. Plus bas : il traîne.

3. **Avec une embrasse**, après « OK » : un rectangle fermé et horizontal autour de chaque vantail à retenir, dessiné à la hauteur de la corde (toute courbe fermée horizontale convient), puis le **point fixe** de la corde au mur. Entrée au lieu du point : la corde s'accroche au bord du vantail.

La pièce est du côté où regarde la surface ; « Pièce de l'autre côté » l'inverse.

## Réglages

| Onglet | Réglages |
|---|---|
| Tissu et plis | tissu (voilage, lin, coton, velours, occultant), couleur, doublure ; tête (plis pincés, plats, tuyaux d'orgue, œillets, passe-tringle, vague), ampleur de 1 à 3, profondeur des plis, irrégularité, variante |
| Pose | un ou deux vantaux, côté où il se tire, ouverture de 0 (fermé) à 1 (tiré) ; tissu ajouté ou retiré en bas ; tissu au sol (simulé, ou simplement couché) ; pièce de l'autre côté ; finesse |
| Pose, groupe « Embrasse » | sans ou avec ; tour serré (0 : automatique) ; tête fixe ou qui coulisse, vantail par vantail |
| Tringle | ronde à embouts et anneaux, rail plat, rail encastré au plafond, aucune ; métal, diamètre, dépassement |

- **L'ampleur** est la largeur de tissu divisée par la largeur couverte. Elle est tenue exactement, à toutes les hauteurs.
- **Changer de tissu** apporte sa profondeur de plis et son irrégularité ; on peut les changer ensuite.
- **La variante** est la graine du hasard : même variante, même rideau, d'un poste à l'autre.
- Un rail n'est pas possible avec des œillets ou un passe-tringle : la tête passe à la vague.
- Sous l'aperçu : où arrive le bas, combien de plis, et la taille du tissu à plat, hors ourlets.
- Le voilage laisse voir au travers ; il garde sa couleur.

## L'objet posé

Un bloc de maillages en quadrilatères, avec les coordonnées du tissu en mètres : une image de tissu se déroule sans s'étirer. La surface d'origine reste dans le dessin ; l'objet la suit, ainsi que son sol (`gdl_lien.py`). Déplacer, redessiner ou découper la surface refait le rideau. Si le sol est effacé, son niveau est gardé ; si la surface devient impossible, le rideau reste tel quel et la raison est dite. L'ancien bloc est retiré du fichier.

| Rhino 9 (Mac), Python 3, 31/12/2026, finesse « Normal » | Faces | Pose | Aperçu | Poids |
|---|---|---|---|---|
| Plan droit, 1,80 m, lin, plis pincés | 8 154 | 0,8 s | 0,4 s | 0,9 Mo |
| Plan coupé en biais | 9 278 | 1,0 s | 0,6 s | 1,0 Mo |
| Surface courbe | 7 182 | 0,5 s | 0,2 s | 0,8 Mo |
| Deux vantaux entrouverts | 10 402 | 0,6 s | 0,3 s | 1,1 Mo |
| Voilage | 7 012 | 0,2 s | < 0,1 s | 0,8 Mo |
| Surface trouée | 12 472 | 0,6 s | 0,2 s | 1,3 Mo |
| Traîne de 15 cm, velours | 9 979 | 3,9 s | 0,1 s | 1,0 Mo |
| Traîne de 40 cm, lin doublé | 26 348 | 8,7 s | 0,6 s | 2,7 Mo |
| Traîne de 20 cm, vantaux ouverts, « Fin » | 30 276 | 12,8 s | 0,3 s | 3,1 Mo |
| Embrasse, un vantail, tête fixe | 15 528 | 17,2 s | 0,3 s | 1,6 Mo |
| Deux embrasses sur tringle, velours, traîne de 10 cm | 20 874 | 24,5 s | 0,4 s | 2,1 Mo |
| Deux embrasses sur rail, voilage | 31 644 | 38,0 s | 0,3 s | 3,2 Mo |
| Une embrasse, tringle courbe, deux vantaux | 24 002 | 25,8 s | 0,6 s | 2,5 Mo |

Python 3 est le moteur du plugin ; par un script lu en IronPython, compter deux à trois fois plus. Un rideau à embrasse est refait en entier, donc aussi lentement, quand sa surface ou son rectangle bouge.

« Léger » divise les faces par deux environ, « Fin » les multiplie par plus de deux.

## Comment c'est calculé

`rideau_tissu.py`, Python pur. À chaque hauteur, la coupe horizontale du tissu est une courbe de longueur constante, décrite par son angle : elle ne peut ni s'étirer ni se raccourcir. De la tête au bas, les plis passent de la forme cousue à des plis plus libres. Si deux plis se croisent, la coupe est refaite avec des flancs plus droits, jusqu'à ce qu'ils ne se croisent plus. La découpe est prise rideau fermé, fil par fil.

Le lecteur de surface et la pose sont dans `gdl_rideau_tissu.py`, la fenêtre dans `rideau_tissu_habillage.py`.

## Le rideau qui traîne

`rideau_chute.py`, avec le moteur commun `tissu.py` ([tissu.md](tissu.md)). Seule la bande du bas est simulée : le tissu en trop et une cinquantaine de centimètres au-dessus. Elle pend d'abord droit, puis le sol monte jusqu'à sa place, ce qui revient à descendre le rideau. Un calcul grossier donne la forme, un second, deux fois plus fin, la termine. Les vantaux sont calculés ensemble.

- Le tissu ne passe ni sous le sol, ni derrière un mur supposé à 2 cm derrière les plis. Il est retenu de se traverser lui-même : moins de 1 % des mailles le font encore dans le tissu entassé, 5 % sur un rideau tiré à fond.
- Chaque fil garde sa longueur à 4 % près en « Normal » et « Fin », 6 % en « Léger ».
- Pendant les réglages, l'aperçu couche simplement le tissu ; la simulation se fait à « OK », avec son avancement. Échap l'arrête et rien n'est posé. Elle se refait quand la surface ou le sol bouge.
- 10 à 45 cm de tissu au sol donnent les plus belles cassures.

## L'embrasse et la tête qui coulisse

`rideau_embrasse.py`, Python pur. Le rectangle est la corde ouverte. Elle se resserre jusqu'à une boucle reliée au point fixe, et le tissu glisse au travers ; ensuite le sol monte à sa place, si le rideau traîne. Une petite patère est dessinée au point fixe.

- **Tête fixe** : les anneaux restent répartis, le tissu part en éventail et l'ourlet remonte du côté tiré.
- **Tête qui coulisse** : les anneaux suivent la corde jusqu'à ce que le frottement les arrête. Des glisseurs de rail filent, des anneaux sur une tringle freinent, des œillets davantage, un passe-tringle froncé ne bouge presque pas. Sans tringle, la tête ne coulisse pas. Ces frottements sont réglés à l'œil, pas mesurés.
- La tête n'est pas simulée : sa nouvelle largeur est calculée, puis de vrais plis cousus y sont refaits. Les anneaux ne peuvent donc pas se croiser, et une tringle courbe convient.
- **L'objet suit** ses rectangles comme sa surface. Le point fixe est rangé par rapport à son rectangle et se déplace avec lui. Un rectangle effacé garde sa dernière place.
- Refusés, avec la raison : courbe ouverte ou penchée, rectangle qui n'entoure aucun vantail ou en entoure deux, corde trop haute ou trop basse, deux cordes pour un vantail, surface trouée.
- L'aperçu esquisse le tissu retenu ; le tour réellement obtenu est donné à la pose.

Par script : `curiosity.poser("rideau", surface, sol=0, embrasses=[rectangle, (rectangle, point)])`.

Précision, sur dix rideaux : les fils gardent leur longueur à 3 % près pour la moitié d'entre eux, 5 % pour le plus tiré. Près de la corde, jusqu'à 7 % des mailles se traversent encore, dans des plis presque cachés. En « Normal », la corde serre à moins d'un quart du tour voulu ; en « Léger », la maille est trop grosse pour un voilage, qui reste plus lâche (65 cm pour 41).

## Limites connues

- **Rideau ouvert, surface découpée** : le tissu garde la coupe faite rideau fermé, donc son bord ne suit plus la surface. C'est ce que ferait un vrai rideau ; la fenêtre le dit.
- **Tissu au sol** : les meubles et les murs du dessin ne sont pas des obstacles, seul le sol désigné compte. Une surface trouée n'est pas simulée : son bas est couché.
- **Trou dans la surface** : son bord suit la découpe à 2 mm près en finesse normale, 9 mm en « Léger ». Il n'a pas d'ourlet.
- Dans l'arête d'une pince, juste sous la tête, le tissu et sa doublure peuvent se toucher.
- Un sol en pente est suivi le long du rideau, pas dans la profondeur des plis.
- Les supports de la tringle au mur ne sont pas dessinés : l'outil ne sait pas où est le mur.

## Essais

`tools/test_rideau_tissu.py` (30 s) : 85 rideaux (découpe retrouvée, longueur du tissu, plis sans croisement, doublure, répétabilité), puis lecture, pose, lien et modification avec le vrai RhinoCommon (`tools/hors_rhino/rideau.py`). `tools/test_rideau_chute.py` (1 min) : onze rideaux qui traînent (sol, mur, longueur, traversées, répétabilité, arrêt). `tools/test_rideau_embrasse.py` (2 min) : la corde, les refus, dix rideaux retenus. `tools/rendu_rideau.py` : images par Blender. `tools/rhino_essai_rideau.py` : pose et captures dans Rhino.

État au 31/12/2026 :

- **vu dans Rhino 9.2 (Mac), par script** : pose, valeurs, images et suivi de la surface pour les treize rideaux du tableau ;
- **vérifié hors de Rhino** : la fenêtre d'options (avec des doublures), « Changer de type… », la palette, le sélecteur ;
- **pas essayé** : la fenêtre et la désignation à la souris (surface, sol, rectangle, point fixe), Échap pendant la simulation, Ctrl+Z à la main, Rhino 8, Windows.
