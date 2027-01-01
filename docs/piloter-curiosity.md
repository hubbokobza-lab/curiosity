# Piloter Curiosity par script

Pour poser, lire et modifier tout objet Curiosity sans fenêtre ni clic, depuis un agent ou un script Python. Une seule entrée : `rhino/curiosity.py`, six fonctions. Elle appelle le même code que les commandes ; un objet posé ainsi se rouvre normalement avec la commande `Curiosity`.

## À lire d'abord : les unités

**Les réglages sont en mètres, toujours. La géométrie et les points sont dans l'unité du document.** Dans un document en centimètres, un garde-corps de 1,10 m de haut sur une courbe de 4 m s'écrit :

```text
courbe = rg.LineCurve(rg.Point3d(0, 0, 0), rg.Point3d(400, 0, 0))   # 400 : des centimètres, comme le dessin
curiosity.poser("garde-corps", courbe, hauteur=1.10)                 # 1.10 : des mètres, comme tout réglage
```

`reglages(outil)` donne l'unité de chaque réglage (`"unite": "mètres"`). Une valeur hors d'échelle est refusée, sans rien poser :

> Réglage « hauteur » (Hauteur du garde-corps) : 110 m est hors d'échelle (possible : de 0.3 à 3 m), la valeur par défaut est 1 m. Les réglages sont en mètres, même si le document est en centimètres. Pour 110 centimètres, écrire 1.1.

De même pour une entrée de moins de 10 cm, tracée en mètres par erreur. Seule exception à la règle : `largeurs` et `hauteurs` du mur-rideau, des suites en texte dans l'unité du document. Le plus sûr est de convertir avec `m`, `pt` et `ligne`, définis ci-dessous.

## 1. Charger le module

Le script s'exécute **dans Rhino** (`_-RunPythonScript "<fichier.py>"`, ou un pont qui lance cette commande). Il commence ainsi :

```python
import glob, os, sys
import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc

DOSSIER = ""   # développement : "<dossier Curiosity>/rhino" ; vide : le paquet installé
if not DOSSIER:
    base = "~/Library/Application Support/McNeel/Rhinoceros" if sys.platform != "win32" and os.name != "nt" else "~/AppData/Roaming/McNeel/Rhinoceros"
    trouves = glob.glob(os.path.join(os.path.expanduser(base), "packages", "*", "curiosity", "*", "python", "rhino", "curiosity.py"))
    DOSSIER = os.path.dirname(max(trouves, key=os.path.getmtime))
sys.path.insert(0, DOSSIER)
import curiosity

sc.doc = Rhino.RhinoDoc.ActiveDoc
m = curiosity.core.unit_factor(sc.doc)   # un mètre, dans l'unité du document
def pt(x, y, z=0):
    return rg.Point3d(x * m, y * m, z * m)
def ligne(*pts):
    return rg.PolylineCurve([pt(*p) for p in pts])
```

Le paquet contient `curiosity.py` à partir de la première version publiée après la 0.4.0 ; avant, donner un dossier de développement.

## 2. Les six fonctions

| Fonction | Rôle |
|---|---|
| `outils(recherche="")` | Outils et mobilier : nom, entrée attendue, variantes. |
| `reglages(outil)` | Réglages : nom, libellé, type, unité, défaut, bornes, valeurs possibles. |
| `poser(outil, entree, **reglages)` | Pose et rend la liste des identifiants. |
| `lire(objet)` | Outil, variante, réglages et objets d'entrée d'un objet posé. |
| `modifier(objet, **reglages)` | Refait l'objet à la même place, rend les identifiants à jour. |
| `mettre_a_jour(objet=None)` | Refait les objets faits de blocs du dessin (banquette, garde-corps, moulure, mur-rideau) dont un bloc a été retouché ; `["phrase"]` dit ce qui a été fait, « rien n'a changé » compris. |

`aide()` et `aide(outil)` écrivent la même chose en clair. Un outil s'écrit `"garde-corps"` ou, avec sa variante, `"garde-corps:Barreaux"` ; une pièce de mobilier, `"mobilier:commode"`. `entree` est l'identifiant d'un objet du dessin, ou une géométrie Rhino que l'outil ajoute au dessin (rendue dans `ids.entree`). Une demande impossible lève `curiosity.Erreur`, dont le texte dit quoi corriger et propose les noms les plus proches.

## 3. Un exemple par outil

Les exemples s'exécutent à la suite, après le bloc de chargement.

```python
# Trouver un nom et ses réglages
print(curiosity.outils("chaise")[:3])
curiosity.aide("garde-corps")

# Mobilier : un point
ids = curiosity.poser("mobilier:commode", pt(0, 0), direction=90)
ids = curiosity.modifier(ids[0], A=0.9)
print(curiosity.lire(ids[0])["reglages"]["A"])

# Garde-corps : une courbe
ids = curiosity.poser("garde-corps:Barreaux", ligne((0, 5), (4, 5), (4, 8)), hauteur=1.1)
ids = curiosity.modifier(ids[0], espacement=0.12)          # un chiffre donné l'emporte sur celui calculé d'après la norme
ids = curiosity.modifier(ids[0], poteau_src="aucun")       # retirer un élément ; de même barreau_src, panneau_src, main_courante_src, lisse_src
# sur un arc ou une courbe libre : panneaux et blocs cintrés (sur_courbe="suivre", par défaut) ou droits ("facettes")
arc = rg.ArcCurve(rg.Arc(pt(8, 5), pt(10, 7), pt(12, 5)))
ids = curiosity.poser("garde-corps:Panneaux", arc, sur_courbe="suivre")

# Mur-rideau : une surface, ou (volume, numéro de face). Rend toutes les pièces
mur = rg.NurbsSurface.CreateFromCorners(pt(0, 10), pt(5, 10), pt(5, 10, 3), pt(0, 10, 3))
ids = curiosity.poser("mur-rideau", mur)
ids = curiosity.modifier(ids[0], decalage_u=0.5)      # decalage=2, d'avant la 0.5.3, est encore accepté
# sur une surface courbe, par défaut, cadres et panneaux la suivent (mode=2, forme=2) ; mode=0 : cadres droits ;
# forme=0 : facettes triangulées si besoin ; forme=1 : une facette plane par maille

# Moulure (corniche, plinthe, cimaise) : une courbe
ids = curiosity.poser("moulure:corniche_doucine", ligne((0, 15), (4, 15), (4, 18)))
ids = curiosity.modifier(ids[0], echelle=1.5)

# Banquette : une courbe horizontale, le fond contre le mur
ids = curiosity.poser("banquette:Art déco cannelée", ligne((0, 20), (4, 20), (4, 23)))
ids = curiosity.modifier(ids[0], largeur_motif=0.15)

# Escalier : un point et une direction, ou une ligne de foulée tracée du bas vers le haut
ids = curiosity.poser("escalier:quart", pt(0, 25), direction=0, hauteur=2.7)
ids = curiosity.poser("escalier:courbe", ligne((8, 25), (11, 25), (11, 28)))
# construction : beton, cremaillere, limons, pierre, massif, sarrasine, algerienne, catalane, berceau ; limon et rampe : aucun, jour, deux
ids = curiosity.poser("escalier:quart_balance", pt(0, 60), structure="sarrasine", rampe="jour")
ids = curiosity.poser("escalier:droit", pt(8, 60), forme="perron", montees="trois", hauteur=0.75, largeur=2.4)
# ou un rectangle : la trémie. type_tremie="auto" garde le type le plus simple qui tient
ids = curiosity.poser("escalier:tremie", ligne((14, 25), (16.6, 25), (16.6, 27), (14, 27), (14, 25)), hauteur=2.8, reglement="individuel")
ids = curiosity.modifier(ids[0], largeur=1.0)

# Fenêtre dans un mur : une courbe fermée posée sur le mur, ou (mur en volume fermé, point sur sa face extérieure) pour une forme prête. Le mur est percé
volume = rg.Box(rg.BoundingBox(pt(0, 30), pt(4, 30.3, 2.8)))
try:
    ids = curiosity.poser("fenetre", (volume.ToBrep(), pt(2, 30, 1.5)), l=1.2, h=1.35, allege=0.9)
    ids = curiosity.modifier(ids[0], l=1.0)
except curiosity.Erreur as ex:   # bibliothèque FRA-SUI absente
    print(ex)

# Porte : (mur en volume fermé, point au pied de la face d'où on la regarde), ou une courbe fermée posée sur le mur.
# Types : battante, double, applique, galandage, passage. Un bloc du dessin : decor="bloc", bloc_vantail="bloc:Nom"
volume = rg.Box(rg.BoundingBox(pt(6, 30), pt(10, 30.2, 2.8)))
ids = curiosity.poser("porte:battante", (volume.ToBrep(), pt(8, 30, 0)), vantail=0.93, main="droite", mouvement="tire", angle=60)
ids = curiosity.modifier(ids[0], decor="panneaux", rangs=3)

# Végétation : un point, une courbe (alignement), une surface (massif), ou une liste
ids = curiosity.poser("vegetation:olivier", ligne((0, 45), (20, 45)), entraxe=5)
ids = curiosity.modifier(ids[0], hauteur=4)
curiosity.poser("vegetation:pelouse", rg.Box(rg.Plane.WorldXY, rg.Interval(0, 600), rg.Interval(50, 450), rg.Interval(0, 50)),
                face=5)   # une seule face d'un volume (ici le dessus) ; sans face : tout l'objet vu de dessus

# Cadre : un rectangle, ou un point au mur (direction : le côté pièce)
ids = curiosity.poser("cadre:Baguette chêne", pt(0, 55, 1.5), direction=-90)
ids = curiosity.modifier(ids[0], pp_largeur=0.04)

# Tapis : une courbe fermée à plat, une surface (face=n sur un volume), ou un point du sol
ids = curiosity.poser("tapis:persan_medaillon", pt(0, 58))
ids = curiosity.modifier(ids[0], franges="tous")
ids = curiosity.poser("tapis:damier", pt(3, 58), rythme_u="progressif", decalage_u=0.5)
ids = curiosity.poser("tapis-superposes:berberes", pt(5, 58), disposition="eventail")

# Dispositions de mobilier : un point
ids = curiosity.poser("disposition:table_rect", pt(0, 60))
ids = curiosity.modifier(ids[0], longueur=2.4)

# Disposition dans une emprise : une courbe fermée
ids = curiosity.poser("emprise:salons", ligne((0, 65), (8, 65), (8, 71), (0, 71), (0, 65)))

# Parterre de sièges : la salle, puis la ligne de scène
ids = curiosity.poser("parterre", (ligne((0, 80), (14, 80), (14, 96), (0, 96), (0, 80)), ligne((4, 81.5), (10, 81.5))), centrales=2)
ids = curiosity.modifier(ids[0], graine=2)

# Cuisine : le pied du mur. Rend le plan de travail, puis les autres pièces
ids = curiosity.poser("cuisine", ligne((0, 75), (4, 75)))
ids = curiosity.modifier(ids[0], debord=0.03)

# Bloc du dessin à la place d'un composant
if sc.doc.InstanceDefinitions.Find("Mon poteau") is not None:
    curiosity.poser("garde-corps", ligne((0, 80), (4, 80)), poteau="bloc:Mon poteau")

# Import IFC (Rhino 8 et 9)
fichier = "/chemin/vers/projet.ifc"
if os.path.isfile(fichier):
    ids = curiosity.poser("ifc", fichier, par_etage=True)
```

Profil et céramiques (`axe` : un point de l'axe, avec « profil:courbe ») :

```python
ids = curiosity.poser("profil:poire", (0, 0, 0), hauteur=0.90)
ids = curiosity.poser("ceramique:pichet", (100, 0, 0), matiere="celadon", irregularites=0.5)
```

Pieds de meuble, avec le cadre sous le plateau et les pieds intermédiaires (longueurs en mètres) :

```python
table = ligne((0, 85), (3, 85), (3, 86), (0, 86), (0, 85))
ids = curiosity.poser("pieds:rond", table, pied_hauteur=0.72, pied_cadre="ceinture", pied_cadre_hauteur=0.08)
ids = curiosity.modifier(ids[0], pied_intermediaires="nombre", pied_nombre=2, pied_traverse="aucune")
```

`pied_cadre` : `aucun` ou `ceinture` ; `pied_intermediaires` : `auto`, `aucun` ou `nombre` (avec `pied_nombre`,
entier) ; `pied_traverse` : `auto`, `aucune` ou `une` ; `pied_cadre_hauteur`, `pied_cadre_epaisseur`,
`pied_cadre_retrait` et `pied_portee` en mètres. `curiosity.reglages("pieds")` les liste avec leur unité. Plateau (0.5.3) : `pied_plateau="aucun"` le retire ; `pied_plateau_epaisseur`, `pied_plateau_debord`, `pied_plateau_chant` (`droit`, `arrondi`, `quart`, `biseau`, `aminci`), `pied_plateau_matiere` ; `pied_hauteur` est alors la hauteur du dessus du plateau. Sièges (0.5.3) : `pied_assise="gdl:gen:Chaise bistrot"` ou `"bloc:<nom>"` ; `pied_assise_mode` (`auto`, `main`), `pied_assise_place`, `pied_assise_bouts`, `pied_assise_cote1` à `8` (-1 : automatique, 0 : aucun), `pied_assise_nombre` (plateau sans angle), `pied_assise_recul` (négatif : sous le plateau), `pied_assise_alterne`. Avec un siège, une table de moins de 30 cm est portée à 74 cm : donner `pied_hauteur` pour une autre hauteur.

Autre outil : `corniche` (courbe). Les objets de la bibliothèque Archicad (`"Chaise 1 27"`, portes…) ne sont plus proposés, sauf avec `CURIOSITY_ARCHICAD=1` sur un poste qui a la bibliothèque complète.

## 4. Pièges

- **L'identifiant peut changer** à chaque modification : toujours reprendre celui que rend `modifier`.
- **Valeur corrigée.** Un outil peut ajuster un réglage à ses contraintes. C'est écrit dans `ids.messages`, et `lire` donne la valeur retenue.
- **`modifier(objet)` sans réglage** relit la courbe ou la surface d'origine (escalier sur courbe, banquette, végétation, cadre, emprise, parterre, mur-rideau). Le garde-corps et la moulure ne la relisent pas : les reposer.
- **Garde-corps posé avant la 0.5.2** : il est lu avec `sur_courbe="facettes"` et garde son aspect ; `modifier(objet, sur_courbe="suivre")` le cintre.
- **Première pose lente.** Cuisine, garde-corps et mur-rideau téléchargent leurs pièces (2,5 Mo) la première fois. Fenêtre posée avant la 0.5.3 : jusqu'à deux minutes si FRA-SUI est sur un serveur. Un pont qui coupe à 60 secondes signale alors une erreur, mais le script continue dans Rhino : écrire le résultat dans un fichier et le relire.
- **Pièces d'Archicad ou FRA-SUI absentes.** L'erreur le dit. Relancer l'outil avec internet pour les pièces ; FRA-SUI vient d'une installation d'Archicad et n'est jamais livrée (variable `CURIOSITY_FRASUI` : dossier converti).
- **IFC.** Python 3 seulement, donc pas IronPython. IfcOpenShell s'installe en lançant une fois `CuriosityIFC`.
- **Moteur Python.** Sans `#! python 3` en première ligne, Rhino 8 et 9 lancent le script avec IronPython ; les deux marchent.
- **Exceptions.** Une exception qui sort du script peut ouvrir une alerte modale : l'entourer de `try`. Refermer aussi les fichiers écrits, sinon ils restent vides.
- **Cadre** : l'image par défaut est prise sur internet ; hors ligne, le cadre est posé sans image.
- **Porte ou fenêtre de la bibliothèque** : le trou ne suit pas une modification de taille. Préférer `fenetre` ou `porte`.
- **Rhino de quelqu'un d'autre** : lire `AGENTS.md`, §9.

## 5. Vérifier

`tools/rhino_fumee.py` essaie tous les outils dans le Rhino ouvert, efface ce qu'il a créé et écrit un rapport (`tools/rhino_fumee_py3.py` : la même chose en Python 3). Sur Mac, Rhino fermé :

```bash
open "/Applications/Rhino 9.app" --args -nosplash -runscript "-_RunPythonScript <dossier sans espace>/tools/rhino_fumee.py"
```

Réglages ajoutés en 0.5.2 (vérifiés hors Rhino, par les essais `tools/test_escalier_mains.py`, `tools/test_banquette.py`, `tools/test_garde_corps_normes.py`) :

```python
# Escalier : une main courante de chaque côté. "garde_corps" (barreaux), "mur" (fixée au mur) ou "aucune".
ids = curiosity.poser("escalier:droit", pt(0, 70), mc_jour="garde_corps", mc_mur="mur", h_mc=0.9)
# Banquette : coussins réguliers (défaut d'une banquette neuve) ou garnissage continu.
ids = curiosity.poser("banquette:Art déco cannelée", ligne((0, 80), (4, 80)), coussins_decoupe="continu")
# Garde-corps en ferronnerie, et d'après des courbes (un module, debout ou à plat).
curiosity.poser("garde-corps:fer_volutes_c", courbe, fer_rythme="repete")
curiosity.poser("garde-corps:fer_libre", courbe, motif=[c1, c2])

# Garde-corps : retirer un élément, ici la main courante (« <rôle>_src »).
ids = curiosity.poser("garde-corps:Barreaux", ligne((0, 90), (4, 90)), main_courante_src="aucun")
# Après avoir retouché un bloc du dessin : refaire ce qui en dépend.
print(curiosity.mettre_a_jour()["phrase"])
```

`reglages(outil)` donne les valeurs possibles de chacun. Le contrôle de norme du garde-corps et le règlement de l'escalier ne bloquent rien : ils s'écrivent en ligne de commande.

État au 28/12/2026 (dernier passage de `rhino_fumee.py` consigné ici ; pas relancé pour la 0.5.2) : tous les outils passent dans Rhino 9 (Python 3 et IronPython) et dans Rhino 7.38, sauf l'IFC, qui ne va pas sous IronPython. Les fenêtres d'options et le sélecteur se construisent sous Rhino 7 ; personne ne les y a encore utilisés à la main. Rhino 8 : syntaxe contrôlée avec Python 3.9, aucun essai.
