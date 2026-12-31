# Moteur de tissu (`rhino/tissu.py`)

Python pur, sans Rhino, sans numpy, sans hasard. Employé par les coussins et les rideaux. Mètres, kilogrammes, secondes ; z vers le haut.
Principe : les points avancent (gravité, pression, élan), puis on corrige leur place pour rendre aux liens leur longueur et sortir de l'obstacle.

**Interface stable** : on y ajoute, on n'y change ni un nom ni le sens d'un argument.

## Exemple : une nappe pendue

```python
import tissu
t = tissu.Tissu(points, faces, masse=0.4, epaisseur=0.004, frottement=0.5)   # faces : triangles
t.tisser(raideur=1.0, flexion=0.05, repos=points_a_plat)     # longueurs prises à plat : la forme de départ peut être froncée
for i in tete:
    t.glisser(i, a, b)                                      # coulisse sur la tringle a b ; ou t.tenir(i, point)
t.suspendre(tete, repos=points_a_plat)                      # sans cela, un grand tissu s'allonge sous son poids
t.contact = tissu.contacts(tissu.contact_plan((0, 0, 0), (0, 0, 1)), tissu.ContactMaillage([(sommets, faces)]))
for etat in t.calculer(600):                                # rend la main toutes les 0,04 s
    afficher(etat["part"])                                  # et lire Échap ici ; sortir de la boucle suffit pour arrêter
resultat = t.points()
```

## `Tissu(points, faces, masse, epaisseur, frottement, amorti, pas, gravite, vitesse_max)`

| Méthode | Effet |
|---|---|
| `tisser(raideur, flexion, repos)` | liens des arêtes et résistance au pli ; rend les deux numéros de groupe |
| `lier(paires, longueurs, raideur, sens)` | liens au choix. `sens` : 0 longueur gardée, 1 empêche de s'allonger, -1 empêche de se rapprocher. Rend un numéro de groupe |
| `raideur(groupe, valeur)`, `longueurs(groupe, valeurs)` | les changer pendant le calcul (froncer, resserrer) |
| `suspendre(appuis, repos, jeu)` | retient chaque point à son appui le plus proche, à sa distance à plat |
| `tenir(i, point)`, `glisser(i, a, b)`, `lacher(i)` | point fixe, point coulissant sur un segment, point libre. Rappeler `tenir` déplace le point |
| `calculer(pas_max, tranche)` | générateur ; s'arrête au repos. `etat` : `pas`, `part`, `vitesse`, `volume`, `repos` |
| `finir(pas_max)`, `avancer(n)` | d'une traite ; n pas exactement |
| `points()`, `placer(points)`, `deplacer(dx, dy, dz)`, `arreter()` | lire, imposer une place sans élan, supprimer l'élan |

| Attribut | Sens |
|---|---|
| `pression`, `volume_vise`, `fermete` | Pa vers l'extérieur d'un tissu **fermé** ; la pression s'annule au volume visé et remonte quand on l'écrase, d'autant plus que `fermete` est grande |
| `contact` | `f(i, x, y, z)` rend `None`, un plan `(px, py, pz, nx, ny, nz)` (tuple) ou une liste de plans : point de l'obstacle, normale vers le dehors |
| `cadence` | l'obstacle est interrogé tous les n pas (4) ; entre deux, ses plans tangents servent |
| `contact_soi` | écart entre deux points du même tissu, au moins 0,75 maille ; approché (points contre points, pas faces) |
| `iterations` | 2 : tissu moins extensible, calcul presque deux fois plus long |
| `seuil` | vitesse (m/s) sous laquelle on se dit au repos |

Autour : `ContactMaillage(maillages, portee, zone)` (obstacle en triangles, morceaux fermés ou feuilles, sans Rhino ; `enfoncement(x, y, z)` pour vérifier),
`contact_plan`, `contacts` (réunion), `Obstacles(liste)` (plusieurs obstacles, dont des feuilles ouvertes : retient de quel côté se trouve chaque point ; après `affiner`, appeler `heriter(milieux, n)`), `affiner` et `milieux` (chaque triangle en quatre), `aretes`, `bords`, `volume`, `morceaux`.

## À savoir

- **Répétable** : les mêmes nombres, chiffre pour chiffre, en Python 3.9, en IronPython hors de Rhino, et dans Rhino 9 (IronPython et Python 3.13). La tranche ne change que le rythme.
- **Grossier puis fin** : calculer avec peu de points, `affiner`, reprendre quelques dizaines de pas. C'est le meilleur gain de temps.
- **Pression bridée** : une poussée de plus d'un dixième de maille par pas ferait éclater le tissu ; au-delà, augmenter la pression ne change rien. Réduire `pas` pour aller plus haut.
- **Vitesse et portée** : `vitesse_max * pas * cadence` doit rester sous la portée du contact (1,5 m/s, 1/240 s, 4 pas : 2,5 cm), sinon un point peut traverser.
- **Ce sont les points qui touchent l'obstacle**, pas les triangles : un angle vif peut dépasser entre deux points. Garder `epaisseur` en rapport avec la maille.
- Une feuille ouverte repousse chaque point du côté où il s'est présenté.

## Temps mesuré

Sac gonflé posé sur un maillage, 400 pas. Rhino 9 (Mac), 31/12/2026, Python 3.13 : le moteur des scripts du plugin (`#! python 3`).

| Points | Triangles | Par pas | 400 pas |
|---|---|---|---|
| 514 | 1 024 | 2,4 ms | 0,9 s |
| 1 460 | 2 916 | 7,0 ms | 2,8 s |
| 4 052 | 8 100 | 20,6 ms | 8,2 s |

Ces temps sont ceux du calcul en Python. Depuis la 0.5.6, le plugin fait le même calcul en C# quand il est installé : voir ci-dessous.

Sous IronPython (script sans cette ligne), le même calcul prend 10 à 35 % de plus. Rhino 8 et Windows : non mesurés.

Essai : `python3 -B tools/test_tissu.py` (5 s) ; `--temps` pour la mesure.

## Le même calcul dans le plugin

`plugin/Tissu.cs` (`MoteurTissu`, `CordeTissu`, `ObstacleTissu`), avec `MurTissu` de `plugin/Formes.cs` pour le sol et le mur d'un rideau courbe, refait le pas de `tissu.py` dans le même ordre d'opérations : les deux donnent les mêmes nombres, à l'égalité exacte. `rhino/natif.py` va le chercher ; sans plugin, ou avec un plugin plus ancien, le Python calcule, plus lentement. `CURIOSITY_SANS_NATIF=1` force le Python.

- **Changer une formule, c'est la changer des deux côtés**, dans le même ordre, puis lancer `python3 -B tools/test_natif.py` (30 s), qui compare les deux à l'égalité exacte. Si le C# change de façon incompatible, augmenter `Version` dans la classe et dans l'appel à `natif.moteur`.
- Un `contact` écrit en Python (une fonction quelconque) marche toujours, mais fait repasser chaque contact par Python.

Mesuré dans Rhino 9 (Mac), 31/12/2026, avec le même script avant et après : un coussin de 50 cm, 4,0 s puis 0,8 s ; un coussin capitonné, 3,2 s puis 0,8 s ; un rideau de velours avec 20 cm de traîne, 5,7 s puis 2,5 s ; un rideau à embrasse, calcul seul, 11,8 s puis 3,2 s.
