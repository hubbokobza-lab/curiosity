# « Avec cette courbe » : partir de ce qu'on a dessiné

Lancer `Curiosity` avec une sélection ouvre le catalogue sur une page qui ne montre que ce qui peut s'y poser : huit cartes au plus, une par outil. Un clic pose l'outil sur la sélection, ou ouvre ses options. « Tout le catalogue » est à un clic, et taper dans la recherche cherche partout.

Sans sélection, le catalogue est celui de toujours. Un objet Curiosity sélectionné rouvre ses options. Un bouton de la palette va droit à son outil.

## Qui fait quoi

| Fichier | Rôle |
|---|---|
| `rhino/gdl_propositions.py` | Les règles, sans Rhino : ce que chaque outil demande, l'ordre, les phrases, ce qu'on dit quand rien ne convient. |
| `rhino/gdl_selection.py` | Lit la sélection dans Rhino, la décrit en mètres, et demande à l'outil lui-même s'il l'accepte. |
| `rhino/gdl_picker.py` (`Propositions`) | La page. |
| `rhino/gdl.py` (`_propositions`) | Le branchement. Si la lecture échoue, le catalogue s'ouvre comme sans sélection. |

Une carte n'est montrée qu'après deux accords : la règle convient, puis l'outil ne refuse pas (`gdl_selection.essai`, par `gdl_type.essai` et les fonctions `refus_pose` de la banquette, de l'escalier et de la disposition, calculées avec les réglages de départ).

## Ajouter un outil : une ligne

Dans `REGLES` de `gdl_propositions.py` :

```python
R(u"TAPIS:rond", u"Tapis", u"Un tapis au contour de la courbe.", _avec(CONTOUR, petit=(0.5, 6.0)), 14),
```

Dans l'ordre : le choix du catalogue, le nom, une phrase sur le résultat (100 signes au plus), ce que l'outil demande, son rang (petit = devant). On peut ajouter `[({condition}, autre rang)]`, et `dernier=True` pour reprendre le dernier type posé.

- Les mots permis dans la demande sont ceux de `CRITERES` : `genre`, `fermee`, `a_plat`, `debout`, `longueur`, `petit`, `grand`, `haut`, `z`, `rectangle`, `sur_mur`… Les longueurs sont en mètres, sous la forme `(minimum, maximum)`.
- Deux lignes du même outil ne donnent qu'une carte, celle du plus petit rang.
- Un outil qui peut encore refuser (rayon trop serré, rien qui tienne) ajoute sa question à `gdl_type.essai` ou à `gdl_selection.essai`. Sa réponse est affichée telle quelle : une raison courte.

Puis lancer `python3 -B tools/test_propositions.py`.

## Ligne discrète, et rien du tout

- S'il ne manque qu'une chose à un outil et que le critère sait la dire, une ligne sous les cartes le dit : « Escalier : il faut 2,50 m de long en plan, la courbe fait 1,20 m. » Deux lignes au plus.
- Si rien ne convient, la page dit pourquoi et quoi dessiner (`vide`).

## Limites connues

- Volume (mur, dalle) : la face se clique ensuite. L'outil n'est donc pas interrogé avant, seules les règles décident.
- Escalier dans une trémie : seul le rectangle est vérifié. Le calcul complet prend de 0,4 à 3 s, trop long à l'ouverture.
- Plusieurs objets : seuls le parterre (salle et ligne de scène), les fenêtres et la végétation en prennent plusieurs. Au-delà de 40 objets, on ne regarde que leur genre.
- Textes, cotes et blocs pris avec la courbe sont laissés de côté, et désélectionnés avant la pose.
- Les vignettes sont celles du catalogue, pas l'objet sur la courbe dessinée. Dans Rhino 9, fabriquer un objet prend jusqu'à 1,1 s, et deux à trois secondes pour toute une page. Il faudrait ouvrir avec les vignettes actuelles, puis fabriquer et dessiner chaque objet pendant les temps morts, dans un document sans fenêtre.
