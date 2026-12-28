# Curiosity — guide pour un agent (IA ou nouveau venu)

Ce fichier dit où sont les choses, comment elles tiennent ensemble et quelles règles respecter. Il complète le [README](README.md) (présentation et usage) et [PUBLIER.md](PUBLIER.md) (publication). On travaille et on documente en français.

## 1. Le projet en trois phrases

Curiosity est un plug-in Rhino (7, 8 et 9) édité par Bouchaud Architectes. Il apporte deux choses : une **bibliothèque d'objets paramétriques** (les objets GDL d'Archicad, lus par un interpréteur écrit en Python) et des **générateurs** qui remplacent les outils d'Archicad absents de Rhino (garde-corps, mur-rideau, escalier, fenêtres et portes, moulures, cuisine, dispositions, végétation). Un objet posé garde ses réglages et se régénère quand on le modifie.

## 2. Où est quoi : les branches

Le dépôt a trois étages. **Regarder la bonne branche avant de conclure qu'une chose n'existe pas.**

| Branche | Contenu | Règle |
|---|---|---|
| `main` | Ce qui est publié : interpréteur, bibliothèque, sélecteur, plugin. Peu de générateurs. | On n'y fusionne rien sans l'accord de l'éditeur. La documentation et le diagnostic y sont poussés directement. |
| `recette` | `main` plus les branches de travail réunies, pour tout essayer d'un coup. C'est là que vit l'essentiel du code des générateurs. | Reconstruite par fusion des branches ; ne pas y développer directement. |
| une branche par sujet | `garde-corps`, `mur-rideau`, `escaliers`, `fenetres-portes`, `pieds-corniches` (moulure), `banquette`, `cuisine`, `dispositions`, `vegetation`, `cadres`, `catalogue` (mobilier), `modulation`, `poignees`, `tables`, `armoire` | Chaque sujet se développe sur sa branche, puis est fusionné dans `recette`. |

État au 28/12/2026 : les modulateurs sont retirés de l'interface (le code reste, voir §8) ; le lien « l'objet suit sa courbe » n'existe que sur `escaliers` ; `tables` et `armoire` ne sont pas commencées ; le mobilier de `catalogue` n'est pas dans `recette`.

## 3. Architecture

```
gdl/      interpréteur GDL, Python pur, aucun import de Rhino
rhino/    couche Rhino : sélecteur, fenêtres d'options, blocs, générateurs
plugin/   lanceur C# qui déclare les commandes et lance les scripts Python
tools/    essais, diagnostic, publication
docs/     une note par générateur et par interface commune
editeurs/ objets d'éditeurs hors bibliothèque Archicad
```

### 3.1 L'interpréteur (`gdl/`)

Un objet Archicad est un programme GDL. `gdl/library.py` indexe les sources converties en texte (dossier `hsf/`, non versionné, produit par `convert.sh`), `gdl/params.py` lit les paramètres, `gdl/lexer.py` découpe le script, `gdl/interp.py` l'exécute et remplit une **scène neutre** (`gdl/scene.py` : formes et matrices). Rien ici ne dépend de Rhino : tout se teste en ligne de commande.

- `gdl/polyline.py` : contours à codes d'état (segments, arcs).
- `gdl/polyops.py` : l'extension PolyOperations d'Archicad, refaite en Python.
- `gdl/hote.py` : les globales qu'Archicad passe aux composants d'un garde-corps ou d'un mur-rideau.
- `gdl/niveau.py` : classement Essentiel, Avancé, Écarté ; exceptions dans `tri_manuel.csv`.

### 3.2 La couche Rhino (`rhino/`)

- `gdl.py` : la commande `Curiosity`. Sans sélection, elle ouvre le sélecteur. Avec un objet Curiosity sélectionné, elle rouvre ses options. Avec une courbe, une surface ou des points sélectionnés, elle ouvre le sélecteur et le générateur choisi reprend la sélection.
- `gdl_core.py` : le moteur commun. **Un bloc par jeu de réglages** ; les réglages sont rangés en JSON dans le texte utilisateur de l'instance ; modifier un objet, c'est régénérer la définition et remplacer l'instance à la même place.
- `gdl_scene.py` : convertit la scène neutre en géométrie Rhino.
- `gdl_lib.py`, `gdl_picker.py`, `gdl_maillage.py`, `gdl_sync.py` : bibliothèque, sélecteur, modèles figés, téléchargement des objets.
- `gdl_fenetre.py` : composants Eto communs des fenêtres d'options.
- `gdl_repartition.py` : répartition d'éléments le long d'une courbe ou sur une trame, cœur commun des générateurs.

### 3.3 Les générateurs (branche `recette`)

| Générateur | Module | Entrée | Note |
|---|---|---|---|
| Garde-corps | `gdl_garde_corps.py` | courbe | `docs/revue-garde-corps.md` |
| Mur-rideau, boiseries | `gdl_mur_rideau.py` | surface ou mur | `docs/revue-mur-rideau.md` |
| Escalier | `escalier.py`, `escalier_plan.py` | ligne de foulée | `docs/revue-escaliers.md` |
| Fenêtres, portes | `gdl_mur.py` | mur, puis un point | `docs/revue-fenetres-portes.md` |
| Moulure (corniche, plinthe, cimaise) | `gdl_moulure.py`, `gdl_corniches.py` | courbe | `docs/moulure.md` |
| Pieds de meuble | `gdl_pieds.py` | contour | `docs/pieds-corniches-interface.md` |
| Banquette | `gdl_banquette.py`, `banquette_plan.py` | courbe | `docs/generateur-banquette.md` |
| Cuisine | `gdl_cuisine.py`, `gdl_cuisine_plan.py` | courbe | `docs/generateur-cuisine.md` |
| Disposition dans une emprise | `gdl_disposer.py`, `gdl_emprise.py`, `gdl_coches.py` | courbe fermée | `docs/disposition-interface.md` |
| Dispositions de mobilier | `gdl_dispositions.py` | point | `docs/generateur-dispositions.md` |
| Végétation | `gdl_vegetation.py`, `_formes`, `_pose` | points, courbes, surfaces | `docs/generateur-vegetation.md` |
| Cadres | `gdl_cadre.py`, `gdl_cadres.py` | rectangle ou point | `docs/generateur-cadres.md` |

Convention de découpage : le **calcul** est dans un module en Python pur (`*_plan.py`, `gdl_emprise.py`, `gdl_vegetation_formes.py`), testable sans Rhino ; la **pose** est dans le module `gdl_*.py` correspondant.

## 4. Les principes de conception

1. **La géométrie du dessin est le point d'entrée.** L'utilisateur trace une courbe ou une surface, la sélectionne, puis génère l'objet. On ne dessine pas dans la commande.
2. **Peu de réglages visibles.** Deux ou trois par outil, le reste derrière « Réglages avancés ». Pas de liste de composants façon BIM.
3. **Un résultat immédiat.** L'outil pose sa meilleure proposition avec des réglages par défaut ; on ajuste ensuite.
4. **Rien n'est figé.** Resélectionner un objet rouvre ses réglages.
5. **Un outil par besoin, un moteur commun.** Corniche, plinthe et cimaise sont le même pinceau (`gdl_moulure`) ; mur-rideau et boiseries le même générateur.
6. **Des variations simples plutôt que des modulateurs.** Une alternance ou un décalage est un réglage ordinaire de l'outil.

## 5. Ajouter ou modifier un générateur

Un générateur est un module `rhino/gdl_<nom>.py` qui expose :

- `ID` : l'identifiant écrit dans le texte utilisateur des objets posés ;
- `PREFIX` : le préfixe de ses choix dans le sélecteur ;
- `familles()` : ses entrées de sélecteur, `{catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}` ;
- `spec(nom)` : la fiche de l'objet. Si elle contient `"creer"`, le sélecteur appelle `spec["creer"](spec)` au lieu de poser en un point ;
- au besoin `modifier(oid)` pour rouvrir un objet posé, et `DISPOSABLES` pour que ses éléments soient proposés par la disposition dans une emprise (champs décrits dans `docs/disposition-interface.md`).

Il se branche dans `rhino/gdl.py` à **quatre endroits** : l'import, `_spec_du_choix`, la boucle de `_familles`, et la branche « objet sélectionné » de `main()`. Ce fichier est commun à toutes les branches : y regrouper ses lignes et n'y toucher qu'au minimum, c'est la première source de conflits à la fusion.

## 6. Règles de code

- **Python 3 et IronPython 2.7 à la fois** (Rhino 7 exécute IronPython). Donc : pas de f-string, pas d'annotation de type, pas de `pathlib`, pas de module `csv` sur du texte accentué. Tout fichier contenant un caractère non ASCII déclare son encodage en tête. Contrôle : `python3 tools/verif_py27.py`.
- **Mètres en interne**, conversion vers l'unité du document à la pose (`gdl_core.unit_factor`).
- **Noms de paramètres GDL conservés** quand on porte un objet Archicad.
- **Aucun nom de marque, d'éditeur ni de créateur** dans le code et les libellés du mobilier.
- **Ne jamais versionner** `hsf/`, `gsm/` (bibliothèques Graphisoft), `travail/`, `cache/`, `maillages/` : voir `.gitignore`.
- Lancer Python avec `-B` pour ne pas créer de `__pycache__`.
- Messages de commit en français, à l'impératif descriptif (« Moulure : motif d'angle facultatif »).

## 7. Vérifier son travail

```bash
python3 -B tools/run_part.py "<nom d'objet>"   # un objet de la bibliothèque dans l'interpréteur
python3 -B tools/batch.py                        # toute la bibliothèque
python3 -B tools/diag.py                         # régénère diag.html (--cache pour réutiliser le dernier passage)
python3 -m py_compile rhino/*.py gdl/*.py        # tout compile
python3 tools/verif_py27.py                      # compatibilité Rhino 7
python3 tools/test_emprise.py                    # et test_vegetation, test_modulation, test_cuisine, test_banquette (branche recette)
~/.dotnet/dotnet build plugin/Curiosity.csproj -c Release -o plugin/bin   # seulement si plugin/ change
```

Dans Rhino, les scripts `tools/rhino_revue_*.py` posent des cas d'essai et écrivent un rapport. La commande `CuriosityDev` charge le code d'une branche choisie sans réinstaller le paquet.

**Dire ce qui a réellement été vu.** Un rapport distingue toujours : vérifié par script, vu dans Rhino (quelle version), manipulé à la main, non essayé. Une géométrie valide par script n'est pas une fenêtre d'options qui marche.

## 8. Pièges connus

- **`rhino/gdl.py` en conflit à chaque fusion** : garder les deux côtés, puis vérifier que chaque générateur reste branché aux quatre endroits du §5.
- **Sélection d'une surface** : elle doit ouvrir le sélecteur normal (végétation, cadres et mur-rideau s'y posent tous). Ne pas l'attribuer d'office à un générateur.
- **Modulateurs** : `gdl_modulation.py` et sa fenêtre existent toujours, cachés par `MODULATION_VISIBLE` dans `gdl_modulation_fenetre.py` (variable d'environnement `CURIOSITY_MODULATION=1` pour les revoir). Les objets posés avec une modulation la gardent. Ne pas s'en servir dans du code nouveau.
- **Booléens** : calculés par Rhino ; quand l'un échoue, la pièce est gardée entière. Un solide ouvert vient souvent de là.
- **Portes et fenêtres** : leur repère GDL a x le long du mur, y vers le haut, z dans l'épaisseur ; `gdl_mur.py` fait la pose et le perçage. Le trou n'est pas recalculé quand on change la largeur d'un objet posé.
- **Luminaires suspendus** : leur origine est au plafond (`gdl_plafond.py`).
- **Annulation** : ne jamais lancer `_Undo` par script dans le document d'un utilisateur.

## 9. Essais dans le Rhino de quelqu'un d'autre

Quand un agent pilote un Rhino ouvert par un utilisateur : travailler loin de l'origine sur un calque à son nom, tout effacer en partant, ne rien supprimer qui ne soit à soi, ne pas changer les vues, ne pas ouvrir de fichier ni laisser de fenêtre modale ouverte, ne jamais tuer le processus. Si plusieurs agents partagent le même Rhino, un seul à la fois.

## 10. Ce qui revient à l'éditeur

La fusion dans `main`, la publication du paquet Rhino et des objets ([PUBLIER.md](PUBLIER.md)), et toute décision sur les droits (objets d'éditeurs, mobilier inspiré de modèles existants). Un agent prépare et signale ; il ne publie pas.

## 11. Où lire ensuite

- [README.md](README.md) : ce que voit l'utilisateur.
- `diag.html` : l'état de chaque objet et le journal daté des décisions.
- `docs/` sur la branche `recette` : une note par générateur (`generateur-*.md`), les revues (`revue-*.md`) et les interfaces communes (`disposition-interface.md`, `pieds-corniches-interface.md`, `moulure.md`).
- [CHANGELOG.md](CHANGELOG.md) : ce qui a changé d'une version à l'autre.
