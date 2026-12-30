Note historique du 05/12/2026.

# Revue qualité : escaliers (05/12/2026)

Branche `escaliers`. Générateur maison (`rhino/escalier.py`, `rhino/escalier_plan.py`) et commande
`CuriosityEscalier` (plugin C#), sans les composants Archicad.

**Ce qui a été vu dans Rhino 9 :** une seule séance, de 23 h 13 à 23 h 16, par Almond (script
Python posé sans fenêtre). 24 escaliers ont été posés et contrôlés par programme (solides, doublons,
niveaux), et j'en ai regardé 4 captures sur 42. Les corrections qui ont suivi (`1c02df9`) n'ont **pas** été
revérifiées dans Rhino : Rhino est resté bloqué ensuite par une alerte « fichier d'une version précédente »
qu'aucune session escaliers n'a ouverte. La fenêtre, la commande C# et l'Historique n'ont pas été vus : voir (c).
Captures : `travail/revue/escaliers/` (un fichier par cas, `_a` et `_b` = deux angles, `ensemble_*`).

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Commit |
|---|---|---|
| (Rhino) U, béton et limons : la marche balancée qui finit en pointe au pivot sortait en **solide ouvert** (sommets confondus) | Sommets confondus retirés avant l'extrusion — non revérifié dans Rhino | `1c02df9` |
| (Rhino) Courbe libre en limons : **759 pièces**, 4 s de calcul, limons striés de joints | Segments regroupés tant que la direction tourne de moins de 6° (une à deux pièces par marche) — non revérifié dans Rhino | `1c02df9` |
| (Rhino) U sans jour (retour de 1,20 m pour 1,20 m de large) bloqué à tort « trop serré » | Segment réduit à un point admis | `1c02df9` |
| (Rhino) 2 hauteurs pour 2,80 m : escalier de marches de 1,40 m posé avec un simple « À revoir » | Bloqué : « hauteur de marche 140 cm : infranchissable (25 cm au plus) » | `1c02df9` |
| (Rhino) Foulée à 3,90 m du bord pour 1,20 m de large : corrigée en silence | Valeur ramenée dans l'escalier et affichée | `1c02df9` |
| Branche en retard de 27 commits sur `main` ; conflits sur `plugin/Curiosity.cs` et `tools/diag_template.html` | Fusion : `CuriosityDev` (de main) et `CuriosityEscalier` réunis, comme sur la branche recette ; diag de main gardé. Le plugin compile. | `e7fcbd4` |
| Fenêtre de l'escalier sur courbe : « Forme », « Sens », « Giron », « Giron selon Blondel » et l'onglet Forme n'avaient aucun effet (tout vient de la courbe) | Fenêtre propre à l'escalier sur courbe : hauteur à franchir, largeur, nombre et hauteur de marches, règlement, onglets Ligne de foulée / Structure / Représentation / Description | `ded20cc` |
| Champs « calculés » (2h + g, longueur en plan, longueur de foulée) éditables mais sans effet | Remplacés par une ligne **Résultat** : « 17 hauteurs de 16,5 cm, giron 28,0 cm, 2h + g = 60,9 cm, foulée 4,48 m. Conforme : habitation collective. Échappée non vérifiée. » | `ded20cc` |
| Paliers aux angles et hauteur d'échappée non traités, sans que la fenêtre le dise | Ligne d'avertissement dans l'onglet Ligne de foulée, et « Échappée non vérifiée » dans le Résultat | `ded20cc` |
| Faux écart « giron 28,0 cm < 28,0 cm » sur une courbe libre (arrondi) | Tolérance de 0,5 mm dans le contrôle | `ded20cc` |
| (Demande d'Hubert) On ne pouvait pas choisir clairement une courbe existante ; pas d'option pour dessiner | `CuriosityEscalier` prend la courbe présélectionnée, sinon la demande, avec `DessinerPolyligne` / `DessinerCourbe` | `5a768d5` |
| Courbes de degré 2, arcs, polycourbes, courbes gauches | Toute courbe ouverte acceptée (approchée en polyligne à 3°) ; une courbe gauche est mise à plat sur le plan de son départ, avec message | `5a768d5` |
| Un escalier impossible pouvait sortir faux en silence | Blocages expliqués (voir ci-dessous) : la fenêtre affiche « IMPOSSIBLE : cause », l'aperçu se réduit à la ligne de foulée, rien n'est posé ; à l'Historique, l'escalier garde sa forme précédente avec un message | `5a768d5` |
| Sans règlement choisi, aucune alerte de pente | « pente hors de la règle de Blondel (2h + g = …, 60 à 64 cm) » | `5a768d5` |

Blocages (messages vérifiés hors Rhino, puis dans Rhino 9 sur courbe fermée, trop serrée, trop courte) :
- courbe fermée : « une ligne de foulée va du départ (bas) à l'arrivée (haut) » ;
- courbe qui se recoupe en plan ;
- trop courte : « longueur disponible 1,50 m, il en faut 4,48 m au moins (16 girons de 28 cm) » (blocage si giron < 15 cm ; entre 15 cm et le minimum du règlement : escalier posé, « À revoir ») ;
- trop serrée : « rayon de courbure mini 40 cm, alors que la foulée est à 60 cm du bord gauche (largeur 120 cm) ; les marches se recoupent de ce côté » (pour une polyligne : « segment de 50 cm entre deux angles »).

Contrôle du calcul hors Rhino (droite, L, U, courbe libre ; 2,80 m et 3,50 m) : niveaux 1 à n-1
consécutifs, arrivée exactement à la hauteur, aucun trou ni recouvrement entre marches voisines,
aucune marche d'aire nulle. Règle de Blondel affichée :
- 2,80 m sur 4,48 m de foulée : 17 hauteurs de 16,5 cm, giron 28,0 cm, 2h + g = 60,9 cm ;
- 3,50 m sur 5,60 m : 21 hauteurs de 16,7 cm, giron 28,0 cm, 2h + g = 61,3 cm ;
- 3,50 m sur la courbe de 4,48 m : 21 × 16,7 cm, giron 22,4 cm, 2h + g = 55,7 cm → « À revoir » (correct : la courbe est trop courte pour cette hauteur).

## (b) Défauts trouvés et non corrigés

| Défaut | Gravité |
|---|---|
| L et U à angle vif, largeur 1,20 m : giron extérieur des balancées 46 à 52 cm (> 42 cm admis). Signalé « À revoir », mais le balancement ne répartit que le côté jour. | Moyenne |
| Pas de palier aux angles de la ligne de foulée (tournant toujours balancé) ; pas de contrôle d'échappée. Annoncé dans la fenêtre. | Moyenne (fonction manquante) |
| Modifier un escalier sur courbe par la commande `Curiosity` et valider un réglage « IMPOSSIBLE » : l'escalier est remplacé par sa seule ligne de foulée (le Résultat le dit avant OK, mais pas de refus). | Faible |
| « Changer de type » d'un escalier sur courbe vers une forme toute faite : le lien d'Historique reste sur l'objet ; comportement non défini. | Faible |
| Après une modification de courbe devenue impossible, le bloc est déplacé au départ de la courbe (C#) mais garde son ancienne géométrie. | Faible |

## (c) Ce que je n'ai PAS pu vérifier

Vu dans Rhino 9 (séance de 23 h 13), contrôlé par programme sur 24 escaliers :
- droite, L, U, courbe libre ; 2,80 et 3,50 m ; béton et limons : aucune pièce invalide ni en double,
  aucune pièce enterrée (z mini = 0), dernière marche à H − h, limon à H + 5 cm ; seuls défauts : les solides
  ouverts du U et les 759 pièces de la courbe libre (corrigés ensuite, voir (a)) ;
- arc, S de degré 2, polycourbe ligne + arc, courbe gauche (mise à plat, message affiché) : posés, solides fermés ;
- courbe fermée, trop serrée (arc de 45 cm), trop courte (1,60 m) : refusées avec les messages ci-dessus ;
- regardé à l'œil : vue d'ensemble, U béton, courbe libre en limons, L en limons vu de dessous.

Non vérifiés :
- les corrections de `1c02df9` dans Rhino (U fermé, limons regroupés) ;
- 38 captures sur 42 non regardées une à une ; continuité des limons dans les tournants seulement vue sur le L
  (les limons d'angle forment une pointe sous le palier, à regarder) ;
- la fenêtre d'options réduite (disposition, unités du modèle à l'écran, aperçu) ;
- `CuriosityEscalier` lui-même : présélection, `DessinerPolyligne` / `DessinerCourbe` — compilé, jamais exécuté.
  La version du plugin chargée dans Rhino 9 n'a pas pu être identifiée ;
- l'Historique avec le plugin : modifier la courbe, Ctrl+Z, refaire (script de test prêt, Rhino bloqué) ;
- Rhino 7 (IronPython) : seule la vérification syntaxique `tools/verif_py27.py` est passée.

## (d) Tests pour Hubert

Prérequis : `CuriosityDev` → `Branche` → `escaliers` (ou le .rhp construit par
`~/.dotnet/dotnet build plugin/Curiosity.csproj -c Release -o plugin/bin`). Mise à jour de l'Historique active.

1. **Escalier droit** — `_Line` de 4,48 m en plan, du bas vers le haut. La sélectionner, `CuriosityEscalier`.
   On doit voir la fenêtre sans onglet Forme, et le Résultat « 17 hauteurs de 16,5 cm, giron 28,0 cm,
   2h + g = 60,9 cm … Conforme ». OK : 16 marches, première contremarche au départ de la ligne, dernière
   marche à 2,64 m, arrivée à 2,80 m. Passer la hauteur à 3,50 m : Résultat « À revoir : giron 22,4 cm < 28,0 cm ».
2. **Arc de cercle** — `_Arc` de rayon 1,80 m sur un demi-tour, `CuriosityEscalier`, sans présélection : la ligne de
   commande propose `DessinerPolyligne` / `DessinerCourbe` ; cliquer l'arc. Escalier hélicoïdal, marches
   balancées, Résultat chiffré. Puis `_PointsOn` sur l'arc, tirer un point : l'escalier suit ; Ctrl+Z : il revient ;
   `_Redo` : il repart.
3. **Courbe de degré 2 en S** — `_Curve` avec `Degree=2`, cinq points en S sur environ 5 m. `CuriosityEscalier` :
   escalier en S, marches balancées des deux côtés selon le tournant.
4. **Courbe trop serrée** — `_Arc` de rayon 0,45 m sur trois quarts de tour. `CuriosityEscalier` : la fenêtre
   affiche « IMPOSSIBLE : … rayon de courbure mini 45 cm, alors que la foulée est à 60 cm du bord … », l'aperçu
   ne montre que la courbe, OK ne pose rien (message sur la ligne de commande). Réduire la largeur à 0,80 m :
   le blocage disparaît si le rayon suffit.
5. **Courbe trop courte** — `_Line` de 1,60 m. `CuriosityEscalier` : « IMPOSSIBLE : ligne de foulée trop courte
   pour monter 2,80 m en 17 hauteurs : longueur disponible 1,60 m, il en faut 4,48 m au moins (16 girons de 28 cm) ».
6. **Courbe fermée** — `_Circle`, `CuriosityEscalier` : refus immédiat, « la courbe est fermée … ».
