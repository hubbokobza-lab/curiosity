# L'outil Porte

Une porte posée dans un mur, qui perce le mur elle-même et se règle après coup. Commande `CuriosityPorte`, bouton « Porte » de la palette, ou « Porte dans un mur » au catalogue.

## Ce qu'on fait

- **Sans courbe** : on règle la porte, on désigne un mur en volume fermé (droit ou courbe), puis on clique au pied du mur, à l'axe de chaque porte. « La face » est le côté où l'on clique ; tous les sens se lisent debout devant elle.
- **Avec une courbe fermée posée sur le mur** : la porte en prend la forme. Son bas est prolongé jusqu'au pied du mur s'il en est à moins de 30 cm. La porte suit sa courbe.
- **Après coup** : relancer `Curiosity` sur la porte rend ses réglages. La modifier, la déplacer, la copier ou la supprimer refait le mur, en un seul Ctrl+Z.

Le trou va jusqu'au pied du mur, sans laisser de bande au sol, et le mur reste un volume fermé.

## Les types

| Type | Ce qui bouge |
|---|---|
| Battante | un vantail sur paumelles |
| Battante à deux vantaux | deux vantaux, égaux ou non |
| Coulissante en applique | un vantail suspendu à un rail, devant le mur ; il déborde du passage de 3,5 cm de chaque côté |
| Coulissante à galandage | un vantail qui entre dans l'épaisseur du mur ; une poche y est creusée. Un mur trop mince est refusé, avec la raison |
| Passage libre | rien : une baie habillée |

Une battante peut recevoir une imposte vitrée (au-dessus) et un ou deux jours latéraux. Le haut est droit, en plein cintre, en anse de panier ou pris sur une courbe ; une porte à galandage est toujours droite.

## Les mots

- **Huisserie, ou bâti** : le cadre fixe, deux montants et une traverse haute. Il ne passe pas au sol.
- **Feuillure** : le creux du bâti où le vantail se loge.
- **Chambranle** : l'encadrement qui cache le joint entre le bâti et le mur, sur une face ou sur les deux.
- **Ébrasement** : l'habillage de l'épaisseur du mur, quand le bâti ne la couvre pas.
- **Paumelles** : les charnières. Leur axe est en saillie, du côté où la porte s'ouvre.
- **Vantail** : la partie qui bouge.
- **Passage libre** : ce qui reste pour passer, porte ouverte.

**Le sens** se dit en deux réglages : de quel côté sont les paumelles (à gauche, à droite), et si, depuis la face, on pousse ou on tire. Curiosity n'écrit pas « porte droite » ou « porte gauche » seul : ces mots changent de sens selon les métiers, et je n'ai pas trouvé de définition officielle à citer. Un plan dans la fenêtre montre le côté où l'on est, le vantail et son débattement.

## Le passage libre

Il est calculé sur les pièces dessinées, et affiché en permanence sous l'aperçu, à côté de la hauteur libre et de la taille du trou. Ce n'est ni la largeur du vantail ni celle du trou : une battante de 83 cm laisse 77,2 cm avec les réglages de départ.

Pour une battante, il est pris vantail ouvert à 90°, entre le vantail et le bâti d'en face, poignée non comprise. C'est la façon de mesurer du guide ministériel sur l'accessibilité (2019, p. 39).

### Règles affichées

Aucune par défaut. Le menu sous l'aperçu compare le passage à une règle, et cite le texte :

| Local | Demandé | Texte |
|---|---|---|
| Logement neuf : entrée, parties communes | 0,83 m | arrêté du 24 décembre 2015, art. 8 et 11, version d'origine |
| Logement neuf : portes intérieures | 0,77 m | le même |
| Établissement recevant du public, neuf | 0,83 m ; à partir de 100 personnes, 1,40 m et un vantail de 0,83 m | arrêté du 20 avril 2017, art. 10 |
| Établissement recevant du public, existant | 0,77 m ; à partir de 100 personnes, 1,20 m et un vantail de 0,77 m | arrêté du 8 décembre 2014, art. 10 |

**À savoir avant de s'y fier.** Légifrance refusait la lecture automatique. Le premier texte a été lu dans le fac-similé du Journal officiel, donc dans sa version d'origine : une modification postérieure n'y figure pas. Les deux autres ont été lus sur des copies mises en ligne par des préfectures. Les exceptions de ces textes ne sont pas traitées.

**Ce qui n'est pas affiché**, faute d'avoir lu le texte officiel : le code du travail, le règlement de sécurité incendie (largeur des dégagements, sens d'ouverture), la hauteur des poignées. Aucune norme AFNOR n'est citée ni recopiée.

Les tailles courantes (63, 73, 83 et 93 sur 204 cm) et les cotes de menuiserie sont des usages, pas des règles.

## Les réglages

- **Dimensions** : taille courante ou sur mesure, forme du haut, usage (intérieure ou d'entrée : il change l'épaisseur, le bâti et le seuil), imposte, jours latéraux.
- **Ouverture** : côté, pousser ou tirer, angle ou pourcentage d'ouverture dans le dessin, débattement au sol (calque « Curiosity débattement des portes »).
- **Vantail** : plan, à panneaux moulurés, vitré avec petits bois, mi-vitré, persienné, ou un bloc du dessin mis à la taille. Poignée : béquille, bouton, barre de tirage, cuvette, ou un bloc du dessin, qui garde sa taille.
- **Bâti** : chambranle, feuillure, place dans l'épaisseur du mur, ébrasement, jeux, seuil, paumelles, bandeau du rail.
- **Matières** : vantail, bâti, chambranle, vitrage et quincaillerie.

Le jeu demandé autour du vantail est augmenté si le coin du vantail devait frotter en tournant.

## Par script

```python
ids = curiosity.poser("porte:battante", (mur, point), vantail=0.93, main="droite", mouvement="tire", angle=60)
ids = curiosity.modifier(ids[0], decor="panneaux", rangs=3)
```

`porte:double`, `porte:applique`, `porte:galandage`, `porte:passage` pour les autres types. Un bloc du dessin s'écrit `decor="bloc", bloc_vantail="bloc:Nom du bloc"`. Le point est au pied du mur, sur la face.

## Le code

| Fichier | Rôle |
|---|---|
| `rhino/porte_plan.py` | réglages, pièces, jeux, sens, passage libre ; Python pur |
| `rhino/porte_habillage.py` | schémas de la fenêtre, règles et leurs sources ; Python pur |
| `rhino/gdl_porte_options.py` | les onglets |
| `rhino/gdl_porte.py` | volumes, pose, suivi de la courbe, modification |
| `rhino/porte.py` | la commande |

Le contour, le mur courbe, les vitrages fixes, le percement et la tenue du mur sont ceux de la fenêtre (`gdl_fenetre_courbe.py`, `fenetre_*.py`, `gdl_mur_hote.py`) : portes et fenêtres cohabitent dans un même mur. La porte ne lit aucun objet de la bibliothèque d'Archicad.

## Essais

- `tools/test_porte.py` : géométrie, passage libre, jeux, sens, vantail tourné pas à pas sans rien traverser, règles (30 s).
- `tools/test_porte_pose.py` : volumes et gestes avec le vrai RhinoCommon, sans ouvrir Rhino ; rend 2 sans Rhino 9.
- `tools/rhino_essai_porte.py` : dans Rhino, document neuf en mètres. Il pose chaque type dans un mur droit, deux portes dans des murs courbes, une d'après une courbe, puis modifie, déplace et supprime, et contrôle le volume du mur. Il laisse tout en place.

**Vu dans Rhino 9 sur Mac, le 1er janvier 2027** : chaque type, les murs courbes, les gestes ci-dessus, un vantail et une poignée pris dans des blocs, les cinq onglets de la fenêtre pour une battante, une modification validée par OK, un Ctrl+Z et un Ctrl+Y. Tout était lancé par script.

**Pas essayé** : le maniement à la souris (le clic de pose, le bouton de la palette), la fenêtre des quatre autres types dans Rhino, Rhino 8, Windows.

## Limites

- Pas de porte à va-et-vient, pliante, pivotante ni basculante.
- Pas de serrure, de joint, ni de ferme-porte.
- L'import IFC de Curiosity ne crée pas de porte réglable, et Curiosity n'a pas d'export IFC : ni la fenêtre ni la porte n'y sont classées.
