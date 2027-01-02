# Curiosity — guide pour un agent (IA ou nouveau venu)

Ce fichier dit où sont les choses, comment elles tiennent ensemble et quelles règles respecter. Il complète le [README](README.md) (présentation et usage) et [PUBLIER.md](PUBLIER.md) (publication). On travaille et on documente en français.

## 1. Le projet en trois phrases

**Le principe : l'outil de l'architecte doit exemplifier le savoir-faire.** Un nouvel outil part du métier (ses règles, ses pièces, leurs noms, avec leurs sources), pas seulement de la forme à obtenir.

Curiosity est un plug-in Rhino (8 et 9) édité par Bouchaud Architectes. Il apporte des **générateurs** qui remplacent les outils d'Archicad absents de Rhino (garde-corps et ferronnerie, mur-rideau, escalier, fenêtre, moulures, pièces tournées, banquette, coussins, rideaux, tapis, céramiques, cuisine, dispositions, végétation), du **mobilier modélisé en code** (211 pièces) et un **import IFC**. Tout se lance par la commande `Curiosity` ou par une **palette** ancrable, un bouton par outil. Depuis la 0.5, la bibliothèque d'Archicad n'est plus proposée : son interpréteur ne sert plus qu'à quelques pièces de la cuisine, du garde-corps et du mur-rideau. Un objet posé garde ses réglages et se régénère quand on le modifie.

## 2. Où est quoi : les branches

Le dépôt a quatre étages, et le travail monte dans cet ordre : branche d'outil → `integration` → `main` (→ `recette`). **Regarder la bonne branche avant de conclure qu'une chose n'existe pas.**

| Branche | Contenu | Règle |
|---|---|---|
| `main` | Ce qui est publié ou en cours de publication : interpréteur, sélecteur, plugin, tous les générateurs et le mobilier (plugin 0.5.9 au 02/01/2027). | On n'y fusionne rien sans l'accord de l'éditeur. La documentation et le diagnostic y sont poussés directement. |
| `recette` | La version à l'essai : `main`, plus ce qui attend d'être publié. | Avancée par la session qui coordonne ; ne pas y développer directement. |
| `integration` | Branche de passage : **elle reçoit les branches d'outil avant `main`**. C'est là qu'on les réunit, qu'on règle les conflits et qu'on lance tous les essais ; `main` ne reçoit que `integration`, d'un bloc. | Tenue par la session qui coordonne ; ne pas y développer. Une branche d'outil y fusionne `origin/integration` avant d'être reprise. |
| une branche par sujet | `garde-corps`, `mur-rideau`, `escaliers`, `fenetres-portes`, `pieds-corniches` (moulure), `banquette`, `cuisine`, `dispositions`, `vegetation`, `cadres`, `catalogue` (mobilier), `interface` (sélecteur, fenêtres, vignettes), `pilotage`, `ifc`, `light`, `modulation`, `poignees`, `perf` (vitesse), `tables`, `armoire` ; des branches de session `claude/…` (palette, mobilier) | Chaque sujet se développe sur sa branche. Avant de reprendre une branche, y fusionner `origin/integration` (à défaut `origin/main`) : plusieurs sont en retard. |

État au 02/01/2027 : `main`, `integration` et `recette` portent la 0.5.9 (étiquette `plugin-0.5.9`) : la 0.5.8, les ouvrants et le calepinage du mur-rideau (`mur_rideau_ouvrant.py`, `mur_rideau_calepin.py`, départ « Façade »), les petits bois et la guillotine de la fenêtre (`fenetre_petits_bois.py`, `fenetre_guillotine.py`). L'outil Porte est sur la branche `portes`, pas encore réuni. La 0.5.8 (étiquette `plugin-0.5.8`) contient la 0.5.7 et les corrections de `panneau-058` (panneau en maillage du mur-rideau, affiné par `gdl_mur_rideau._affiner_maillage` avant d'être déformé ; pieds en bloc réunis par `pieds_plan.reunir`, et `gdl_pieds.emplacements`, seule source des pieds dessinés dans la fenêtre). La 0.5.7 contient la 0.5.6 (`vitesse-056`, calculs passés en C#), restée à l'essai, les corrections de `defauts-057` et les couleurs de `couleurs-057` (pastilles, teinte libre, image : `gdl_teintes.py`, [docs/teintes.md](docs/teintes.md)). La 0.5.5, du 31/12/2026, contenait la 0.5.4 (`fin-054`), restée à l'essai, et y ajoute l'outil Profil, les céramiques et la ferronnerie (`claude/tour-eada36`). L'éditeur l'a essayée à la main sans relever de défaut, mais chaque réglage n'a pas été passé en revue, et rien n'a été essayé dans Rhino 8 ni sous Windows (voir l'« État » du `README.md`).

## 3. Architecture

```
gdl/      interpréteur GDL, Python pur, aucun import de Rhino
rhino/    couche Rhino : sélecteur, fenêtres d'options, blocs, générateurs
plugin/   lanceur C# : commandes, palette, poignées, copie locale du code (CuriosityDev)
tools/    essais, diagnostic, publication
docs/     une note par générateur et par interface commune
editeurs/ objets d'éditeurs hors bibliothèque Archicad
modeles/  modèle d'objet à copier, hors du plugin publié (docs/creer-un-objet.md)
data/     liste des images libres de droits des cadres (les images elles-mêmes sont téléchargées)
```

### 3.1 L'interpréteur (`gdl/`)

Un objet Archicad est un programme GDL. `gdl/library.py` indexe les sources converties en texte (dossier `hsf/`, non versionné, produit par `convert.sh`), `gdl/params.py` lit les paramètres, `gdl/lexer.py` découpe le script, `gdl/interp.py` l'exécute et remplit une **scène neutre** (`gdl/scene.py` : formes et matrices). Rien ici ne dépend de Rhino : tout se teste en ligne de commande.

- `gdl/polyline.py` : contours à codes d'état (segments, arcs).
- `gdl/polyops.py` : l'extension PolyOperations d'Archicad, refaite en Python.
- `gdl/hote.py` : les globales qu'Archicad passe aux composants d'un garde-corps ou d'un mur-rideau.
- `gdl/niveau.py` : classement Essentiel, Avancé, Écarté ; exceptions dans `tri_manuel.csv`.

### 3.2 La couche Rhino (`rhino/`)

- `gdl.py` : la commande `Curiosity`. Sans sélection, elle ouvre le sélecteur. Avec un objet Curiosity sélectionné, elle rouvre ses options. Avec une courbe, une surface ou des points sélectionnés, elle ouvre le sélecteur et le générateur choisi reprend la sélection.
- `gdl_document.py` : `actif()`, appelé en tête de tout script lancé par une commande du plugin. Sur Mac, plusieurs documents sont ouverts à la fois ; sans cet appel, on désigne dans l'un et on pose dans l'autre. Contrôle : `tools/test_document.py`.
- `gdl_core.py` : le moteur commun. **Un bloc par jeu de réglages** ; les réglages sont rangés en JSON dans le texte utilisateur de l'instance ; modifier un objet, c'est régénérer la définition et remplacer l'instance à la même place.
- `gdl_scene.py` : convertit la scène neutre en géométrie Rhino.
- `gdl_lib.py`, `gdl_maillage.py`, `gdl_sync.py` : bibliothèque, modèles figés, téléchargement des objets.
- `gdl_picker.py` et `gdl_catalogue.py` : la fenêtre du sélecteur, et son contenu (catégories, noms, phrases, façon de poser), sans Rhino. **Une entrée = une vignette** dans `rhino/vignettes/` (420 entrées, 420 vignettes), produite par `tools/rhino_vignettes.py`, ou par `tools/vignettes_mobilier.py` pour le mobilier (sans Rhino, rendu par Blender) ; jamais de niveau à un seul enfant ni de variante cachée.
- `gdl_palette.py`, `palette_macro.py`, `palette/` : la palette (22 boutons, clic droit, 18 macros livrées ; un bouton par famille, `gdl_palette.FAMILLES`, jamais de bouton « Dispositions »). Le panneau est en C# (`plugin/Palette.cs`, données lues par `plugin/PaletteDonnees.cs`, icône d'onglet `plugin/palette.ico` refaite par `tools/palette_icone.py`) ; boutons, icônes et macros sont des fichiers de `rhino/palette/` (`boutons.txt`, `macros.txt`, `icones/*.svg`), contrôlés par `tools/test_palette.py`. En changer ne demande pas de recompiler. Au survol, une carte animée (`plugin/PaletteDemo.cs`, fichiers de `rhino/palette/demos/` faits par `tools/demos_palette.py`, vus sans Rhino par `tools/voir_demos.py`). Un bouton dépose une demande que `gdl.py` lit en tête de `main()`. Voir `docs/palette.md`.
- Le plugin est chargé avec Rhino : dans `OnLoad` et à la fabrication du panneau, ni Python, ni réseau, ni `ScriptPath` (il lit le serveur avec `CuriosityDev`). `_-CuriosityPalette _Mesures` donne les durées.
- `gdl_garde.py` : `protege(f)`, à mettre autour de **tout** gestionnaire d'événement (`bouton.Click += protege(self._ok)`). Sans lui, sur Mac, une exception ferme Rhino.
- `gdl_apercu.py` : aperçu en volume des fenêtres d'options, dessiné par Rhino en axonométrie ; l'ancien filaire (`gdl_core.PreviewView`) reste en secours.
- `gdl_fil.py` : le fil du bois, règle commune et sans Rhino. `poser(S, F)` rend les coordonnées d'image d'un morceau, le long de son plus grand côté, ou dans le sens qu'on impose ; à appeler avant de réunir les morceaux, puis `gdl_matieres.coordonner(m, UV)`. La cuisine s'en sert ; ne pas en écrire une autre.
- `gdl_quads.py` : la passe de quadrilatères. `reunir(m)`, à appeler à la fin de tout maillage écrit par le code : les triangles voisins deviennent des quadrilatères, sans déplacer un sommet ni franchir une arête vive ; `reunir_faces(S, F)` fait de même sur des listes, sans Rhino. Y passent : les objets interprétés (`gdl_scene.py`), la banquette, les cadres, et le mobilier par `gdl_matieres.plaquer_tout`. Contrôle : `tools/test_quads.py`.
- `gdl_maillage_leger.py` : le maillage de rendu des solides (Brep). `finir(doc, geoms, attrs)` le fait faire par Rhino, le passe en quadrilatères et le donne au solide par `BrepFace.SetMesh` ; à appeler juste avant `InstanceDefinitions.Add` ou `Objects.Add` (`gdl_core.geometries` et `gdl_repartition.definition` le font déjà). Rhino garde ce maillage, enregistrement compris ; `CreateMeshes` l'efface, et l'ajout d'un solide à faces pliées aussi : d'où `SplitKinkyFaces` avant. `gdl_quads.VERSION` entre dans le nom des blocs : la changer quand le maillage change, un objet posé n'en profite qu'à sa réouverture. Les blocs et les murs dessinés par l'utilisateur ne sont pas touchés.
- `gdl_fenetre.py` : composants Eto communs des fenêtres d'options.
- La fenêtre d'options est la même pour tous les outils (`gdl_core.OptionsDialog`) : aperçu fixe à gauche, toujours visible, contrôle (norme, règlement) dessous ; à droite, onglets à icônes et champs avec leur unité ; en haut, le type en vignettes. `gdl_habillage.py` (ce qu'elle montre, sans Rhino) et `gdl_options.py` (ses contrôles dessinés) y ajoutent, pour un outil habillé, un schéma coté par onglet (même lettre sur la cote et sur le champ) et la pièce qu'on règle en bleu dans l'aperçu (clé `volume`). `garde_corps_habillage.py` et `escalier_habillage.py` sont les habillages de ces deux outils. `gdl_plan.py` (plan coté des dispositions et de la végétation) et `outils_habillage.py` (coupes et élévations des autres outils) font les dessins, sans Rhino. `gdl_blocs_fenetre.py` (sans Rhino ni Eto) met le bouton « Mettre à jour depuis le bloc » dans la fenêtre de tout générateur inscrit dans `gdl_bloc_source.GENERATEURS` ou `MARQUES` ; il refait l'objet tout de suite, « Annuler » ne le défait pas. Voir `docs/fenetre-options.md`.
- `gdl_teintes.py` (sans Rhino) et `gdl_teintes_fenetre.py` : pastille, teinte libre et image pour **tout** réglage de couleur, de finition ou de tissu. Un réglage neuf passe par `gdl_teintes.marquer`, sa couleur par `gdl_teintes.rgb` ou `Table` ; `tools/test_teintes.py` échoue s'il est oublié. Voir `docs/teintes.md`.
- `gdl_propositions.py` (règles, sans Rhino), `gdl_selection.py` (lecture) : lancée avec une sélection, la commande ouvre le sélecteur sur « Avec cette courbe », huit cartes au plus, une par outil, ce qui peut vraiment s'y poser. Un outil nouveau y entre par une ligne de `REGLES`. Voir `docs/propositions.md`.
- `gdl_type.py` : « Changer de type… », ce qui peut remplacer un objet posé et le remplacement (voir §5).
- `gdl_repartition.py` : répartition d'éléments le long d'une courbe ou sur une trame, cœur commun des générateurs.
- `gdl_bloc_source.py` : le lien « l'objet suit ses blocs » : empreinte de chaque bloc du dessin employé (sa géométrie, pas seulement sa boîte), mise à jour par `CuriosityRegenerer`, par le bouton de la fenêtre ou par script. Branchés : banquette, garde-corps, moulure (`GENERATEURS`) et mur-rideau (`MARQUES`, objet en plusieurs pièces). Un générateur s'y branche par `blocs_sources` (ou `ROLES_BLOCS`) et `refaire_blocs` (mode d'emploi en tête du module) ; essais : `tools/test_bloc_source.py`, `tools/test_blocs_generateurs.py`.
- `gdl_lien.py` : le lien « l'objet suit sa courbe », tenu par Curiosity et non par l'Historique de Rhino ; l'escalier (ligne de foulée, rectangle de trémie), le garde-corps, la cuisine (contre un mur ou en îlot), la banquette, la fenêtre et le rideau (une surface et son sol) s'en servent ; le tapis suit aussi une surface ou une face (`lier(…, face=…)`). `relire_courbe` peut rendre une transformation au lieu d'un point (objet orienté), et `apres_lien(doc)` est appelé une fois tout refait. Le pas d'annulation est tenu par le socle (`gdl_menuiserie.suivre_courbes`) : un générateur n'en ouvre pas. Poser un objet lié par `lier` puis `gdl_lien.poser` : une copie faite avec sa courbe suit la sienne, une copie seule ne suit plus rien. Voir `docs/socle-courbe.md`.
- `gdl_suivi.py` et `gdl_constance.py` (Python pur) : la végétation, la disposition dans une emprise et le parterre suivent tous leurs supports ; un semis garde les éléments encore dedans. Le résultat ne dépend que du contour et des réglages, jamais de l'état précédent : c'est ce qui rend Ctrl+Z exact. Essai : `tools/test_suivi.py`.
- `gdl_suivi_courbe.py` : moulure, corniche, pieds et cadre suivent leur courbe, au-dessus de `gdl_lien.py`. Essai : `tools/test_suivi_courbe.py`. Voir `docs/socle-courbe.md`.
- `gdl_finitions.py` : matières du mur-rideau et verre du garde-corps (listes de choix, pastilles de la fenêtre, calque « Curiosity vitrage », fil du bois d'une pièce droite ou cintrée). Verres et matériaux viennent de `gdl_matieres.py`, qui reste la seule définition.

**Pièces d'Archicad.** `gdl_sync.py` prend d'abord la bibliothèque complète si le poste l'a déjà, sinon l'archive réduite `pieces-` (2,5 Mo), téléchargée à la première utilisation ; une version nouvelle est cherchée au plus une fois par heure. `tools/pieces.py` en fait l'inventaire par générateur (46 objets et 87 macros : cuisine 16, garde-corps 8, mur-rideau et boiseries 22) : le relancer quand un générateur emploie un objet de plus. Rien, à l'ouverture du sélecteur, ne doit appeler `gdl_lib.library()` (elle peut télécharger) ; pour une vignette, `gdl_lib.dossier_piece()`. `CURIOSITY_ARCHICAD=1` remontre les objets d'Archicad.

### 3.3 Les générateurs

| Générateur | Module | Entrée | Note |
|---|---|---|---|
| Garde-corps (suit la courbe : panneaux, lisses et blocs cintrés) | `gdl_garde_corps.py`, `gdl_garde_corps_courbe.py`, `garde_corps_plan.py`, `garde_corps_pieces.py` (pièces allégées), `garde_corps_normes.py` (hauteur exigée, vides, appuis et constat affiché sous l'aperçu, d'après la NF P01-012 ; Python pur), `garde_corps_habillage.py` | courbe | `docs/revue-garde-corps.md`, `docs/normes-garde-corps.md` |
| Ferronnerie (types « fer_… » du garde-corps : un module répété par travée, frises, courbes de l'utilisateur ; vides mesurés sur les fers) | `gdl_ferronnerie.py` ; Python pur : `ferronnerie_plan.py` (motifs, travée, vides), `ferronnerie_edit.py` | courbe | `docs/generateur-ferronnerie.md` |
| Mur-rideau, boiseries (suit une surface courbe : cadres balayés, panneaux cintrés) | `gdl_mur_rideau.py`, `mur_rideau_surface.py` (calcul), `mur_rideau_trame.py` (rythme, décalages en u et en v, alternance, étoiles des suites ; Python pur), `mur_rideau_calepin.py` (calage sur les baies, recouvrement, coupe exacte ; Python pur), `mur_rideau_ouvrant.py` (ouvrant d'une case étoilée : châssis, jeu, axe, poignée ; Python pur), `gdl_finitions.py` (matières), `mur_rideau.py` (commande) | surface ou face d'un volume | `docs/revue-mur-rideau.md` |
| Escalier (construction : béton, pierre, voûtes, perron) | `escalier.py`, `escalier_plan.py` (formes, `REGLES` et leurs sources), `escalier_tremie.py`, `escalier_construction.py`, `escalier_ligne.py` (ligne tendue du garde-corps et de la main courante dans sa fourchette de hauteur ; Python pur), `escalier_retour.py` (retournement côté jour : à plat, en hélice, noyau ; Python pur), `escalier_arret.py` (arrêt avant la fin de la courbe, reste libre ou palier ; Python pur), `escalier_mains.py` (mains courantes, garde-corps, passage entre elles ; Python pur), `escalier_fiche.py` (onglet « Règlement » : le règlement choisi, point par point ; Python pur), `escalier_habillage.py`, `escalier_cmd.py` (commande) | point, ligne de foulée ou rectangle (trémie) | `docs/generateur-escalier.md`, `docs/revue-escaliers.md` |
| Fenêtres, portes de la bibliothèque | `gdl_mur.py` | mur, puis un point | `docs/revue-fenetres-portes.md` |
| Fenêtre d'après une courbe (le trou suit l'objet, l'objet suit la courbe) | `fenetre.py` (commande), `gdl_fenetre_courbe.py`, `gdl_fenetre_options.py` ; calcul en Python pur : `fenetre_contour.py`, `fenetre_formes.py`, `fenetre_plan.py` (ouvrants), `fenetre_petits_bois.py` (carreaux), `fenetre_guillotine.py`, `fenetre_mur.py` (mur courbe, baie), `fenetre_baie.py` (imposte, allège, embrasure, encadrement, parois, débit des bois) | courbe fermée posée sur un mur, ou mur puis point (forme prête) | `docs/generateur-fenetre.md` |
| Fenêtre FRA-SUI (posée avant la 0.5.3 ; on n'y ajoute plus rien) | `fenetre.py`, `gdl_menuiserie.py`, `gdl_menuiserie_plan.py`, `gdl_menuiserie_lib.py`, `gdl_mur_hote.py`, `gdl_mur_plan.py` (volumes du trou ; Python pur) | mur en volume fermé, puis un point par fenêtre | `docs/etude-fra-sui.md` |
| Moulure (corniche, plinthe, cimaise) | `gdl_moulure.py`, `gdl_corniches.py` | courbe | `docs/moulure.md` |
| Profil : pièces tournées et moulures à composer (modules `tour` : le nom de travail ; éléments empilés ; le bloc enregistré est refait à la hauteur demandée par le garde-corps, les pieds, la moulure) | `gdl_tour.py`, `gdl_tour_bloc.py` (blocs), `gdl_tour_options.py` (dessin de la fenêtre) ; Python pur : `tour_plan.py`, `tour_edit.py` | point, ou demi-profil et point de l'axe | `docs/generateur-profil.md` |
| Céramiques et verres (pièces creuses tournées, coulure découpée dans la forme) | `gdl_terre.py`, `gdl_terre_options.py` (dessin de la fenêtre) ; Python pur : `terre_plan.py`, `terre_edit.py` | point ; ou disposition | `docs/generateur-ceramiques.md` |
| Pieds de meuble | `gdl_pieds.py`, `pieds_plan.py` (calcul) | contour | `docs/pieds-corniches-interface.md`, `docs/generateur-pieds-corniches.md` |
| Banquette (pinceau de motif : courant, angle, début, fin ; coussins réguliers pour une banquette neuve, `coussins_decoupe` ; une banquette déjà posée garde son garnissage continu) | `gdl_banquette.py`, `banquette_plan.py` | courbe | `docs/generateur-banquette.md` |
| Coussins (forme à plat doublée, cousue, gonflée, posée ou adossée ; un calcul à la fois, figé dans un bloc) | `gdl_coussin.py`, `coussin_plan.py` (calcul), `tissu.py` (moteur de tissu commun, `docs/tissu.md`) ; Python pur pour les deux derniers | courbes fermées planes ou surfaces planes, puis le support | `docs/generateur-coussins.md` |
| Cuisine (meubles, façades et prises de main dessinés en code ; évier, plaques et hotte de la bibliothèque) | `gdl_cuisine.py`, `gdl_cuisine_plan.py`, `cuisine_facades.py` (façades, îlot droit, contour du plan ; sans Rhino), `cuisine_ilot.py` (îlot d'après une courbe quelconque ; sans Rhino), `cuisine_suivi.py` (contre un mur : ce que deviennent les meubles quand la courbe change ; sans Rhino), `gdl_cuisine_dalle.py` (plan coupé d'onglet) | courbe | `docs/generateur-cuisine.md`, `docs/cuisine.md` |
| Disposition dans une emprise, le long d'une courbe ou sur un mur | `gdl_disposer.py`, `gdl_emprise.py`, `gdl_coches.py` | courbe fermée, surface ou face ; courbe ouverte pour un alignement | `docs/disposition-interface.md` |
| Dispositions de mobilier (table et chaises, rangs, salon, lit, bureaux) ; ce sont aussi les ensembles que `gdl_disposer` répète dans une salle, réglés dans sa fenêtre sous `<type>__<réglage>` | `gdl_dispositions.py` | point | `docs/generateur-dispositions.md` |
| Parterre de sièges face à une scène (rangs, allées, places PMR, compteur ; règles lues seulement, le reste dans `A_VERIFIER`) | `gdl_parterre.py`, `parterre_plan.py` (calcul et règles), `parterre_habillage.py` (plan coté) | salle fermée et ligne de scène | `docs/generateur-parterre.md` |
| Rideau de tissu (rien à voir avec le mur-rideau ; suit sa surface, son sol et ses embrasses) | `gdl_rideau_tissu.py`, `rideau_tissu.py` (plis, découpe, tringle ; Python pur), `rideau_chute.py` (bas qui traîne, simulé avec `tissu.py` ; Python pur), `rideau_embrasse.py` (corde, point fixe, tête fixe ou qui coulisse ; Python pur), `rideau_tissu_habillage.py` | surface verticale ou face, puis le sol ; avec embrasse, un rectangle horizontal et un point fixe | `docs/generateur-rideau.md` |
| Végétation | `gdl_vegetation.py`, `_formes`, `_pose` | points, courbes, surfaces | `docs/generateur-vegetation.md` |
| Mobilier (211 pièces, rangées par catégories) | `gdl_mobilier.py`, `gdl_mobilier_pieces.py` ; d'après plans cotés : `gdl_mobilier_tables.py`, `_assises`, `_canapes`, `_fauteuils`, `_luminaires`, `_rangements`, sur l'établi `gdl_mobilier_outils.py` ; matières et images dans `gdl_matieres.py` et `rhino/textures_mobilier/` | point | 208 pièces sont la sélection de Boîte à Part (3 lampes Rivage, 170 d'après plans cotés, 35 d'après photo dans `gdl_mobilier_pieces.py`) : mention et adresse affichées par le sélecteur. Les 3 autres sont dans `gdl_mobilier.py`. Pièce nouvelle : une fonction `f(e)` et une ligne `fiche(...)` dans `PIECES`, les tailles d'un même meuble étant un réglage « Format » |
| Luminaires (rangés par usage ; une entrée par autre usage d'une pièce, `MOBILIER2:<pièce>\|<format>`, même objet posé) | `gdl_luminaires.py` (`USAGE`, `AUTRES`), pièces dans `gdl_mobilier_luminaires.py` | point ; ou disposition | `docs/generateur-dispositions.md` |
| Cadres | `gdl_cadre.py`, `gdl_cadres.py` | rectangle ou point | `docs/generateur-cadres.md` |
| Tapis (motifs réglables sur la trame du mur-rideau, modèles en code, image de l'utilisateur, vrais poils, pile dont les épaisseurs s'additionnent) et tapis superposés | `gdl_tapis.py`, `gdl_tapis_ensemble.py` ; en Python pur : `tapis_plan.py`, `tapis_laine.py`, `tapis_motifs.py`, `tapis_trame.py` (motifs réglables, sur `mur_rideau_trame.py`), `tapis_ensemble.py`, `tapis_habillage.py` | courbe fermée, surface ou face, ou point du sol | `docs/generateur-tapis.md` |
| Import IFC (Rhino 8 et 9) | `gdl_ifc.py`, `ifc_lecture.py` | fichier `.ifc` | `docs/ifc.md` |

**« Aucun » pour retirer un élément.** Chaque élément du garde-corps (poteaux, barreaux, panneaux, main courante, lisses) et du mur-rideau (panneau, montants, traverses, cadres de bord) a « Aucun » dans sa liste (`gdl_repartition.SANS`, réglages `<rôle>_src`). Le constat de norme tient compte de ce qui manque ; tout retirer d'un garde-corps est refusé.

**Grand mur.** Au-delà de 3 000 pièces, une sur 50 porte le texte des réglages, les autres une clé vers les textes du document (`MR_CLE`) : lire ceux d'un mur par `gdl_mur_rideau.reglages_blocs(obj)` ou `texte_reglages(obj)`, jamais par le texte de la pièce.

**Panneau plein.** Curiosity dessine lui-même le panneau plein du mur-rideau et des boiseries (`gdl_mur_rideau.PLEIN`). Ne pas employer « Panneau Boîte MR 27 » pour cela : c'est une vitrine saillante de 60 cm.

**N'importe quel bloc du dessin comme élément.** Mur-rideau (panneau, montant, traverse), garde-corps (poteau, barreau, panneau, main courante, lisse) et banquette (motif courant, angle, bouts) acceptent un bloc du fichier, ou des objets désignés convertis en bloc, à la place du composant par défaut. `gdl_ajuste_bloc.py` fait l'ajustement commun : `boite(idef)`, `case(bb, largeur, hauteur, mode)` pour remplir une case, `barre(bb, longueur)` pour une pièce longue ; la phrase à montrer à l'utilisateur est `CONVENTION`. Le long d'une courbe, l'ajustement (étirer, espacer, couper) vient de `gdl_moulure.py`. Un bloc n'est jamais obligatoire : sans bloc désigné, l'outil se replie sur le composant par défaut et le dit.

**Fenêtre dans un mur.** Deux moteurs partagent la même tenue du mur (`gdl_mur_hote.py`, aiguillage dans `gdl_menuiserie._Moi`) : `gdl_fenetre_courbe`, pour toute fenêtre neuve, sans bibliothèque, et `gdl_menuiserie`, pour celles posées avant la 0.5.3. Ce dernier lit la bibliothèque FRA-SUI d'Archicad là où elle est installée (dossier `hsf/` du poste de développement ou dossier de données de Curiosity) ; ses sources ne sont **jamais** dans git ni dans une publication (macros en CC BY-ND). Si elle manque, un message dit quoi faire. Une copie du mur d'origine est rangée dans l'objet mur (`gdl_mur_hote.py`) ; le mur visible est l'origine moins les trous des fenêtres présentes, recalculé quand une fenêtre est modifiée, déplacée, copiée ou supprimée.

Convention de découpage : le **calcul** est dans un module en Python pur (`*_plan.py`, `gdl_emprise.py`, `gdl_vegetation_formes.py`, `mur_rideau_surface.py`, `cuisine_facades.py`, `garde_corps_normes.py`, `escalier_fiche.py`, `*_habillage.py`, `gdl_quads.py`), testable sans Rhino ; la **pose** est dans le module `gdl_*.py` correspondant.

### 3.4 Les commandes du plugin

| Commande | Fichier | Ce qu'elle lance |
|---|---|---|
| `Curiosity` (et `GDL`, raccourci gardé) | `Curiosity.cs` | `gdl.py` : sélecteur, ou options de l'objet sélectionné |
| `CuriosityMurRideau`, `CuriosityFenetre`, `CuriosityIFC` | `Curiosity.cs` | `mur_rideau.py`, `fenetre.py`, `gdl_ifc.py` |
| `CuriosityEscalier` | `Curiosity.cs` | escalier sur une ligne de foulée, lié à sa courbe (`escalier_cmd.py`) |
| `CuriosityRegenerer` | `Curiosity.cs` | `gdl_lien_maj.py` : refait les objets dont la courbe ou un bloc a changé |
| `CuriosityAide` | `Palette.cs` | liens de `rhino/palette/aide.txt` : guide, vidéos, questions |
| `CuriosityMiseAJour` | `Curiosity.cs` | `gdl_maj.py` : cherche tout de suite la dernière version des pièces |
| `CuriosityDev` | `Curiosity.cs`, `Miroir.cs` | choisit le dossier dont le plugin lit le code (paquet, ou une branche) |
| `CuriosityPalette` | `Palette.cs` | montre ou cache la palette ; `_-CuriosityPalette` : `AuDemarrage`, `Mesures` |
| `CuriosityGardeCorps`, `CuriosityPoserEscalier`, `CuriosityMoulure`, `CuriosityProfil`, `CuriosityCeramiques`, `CuriosityCuisine`, `CuriosityBanquette`, `CuriosityCoussins`, `CuriosityRideau`, `CuriosityCadres`, `CuriosityTapis`, `CuriosityMobilier`, `CuriosityLuminaires`, `CuriosityPieds`, `CuriosityVegetation`, et `CuriosityDispositions` (alias, sans bouton) | `Palette.cs` | un outil posé sur la sélection, sans passer par le sélecteur (boutons de la palette) |
| `CuriosityModifier` | `Palette.cs` | rouvre les options de l'objet sélectionné ou désigné |
| `CuriosityMacro`, `CuriosityMacroEnregistrer` | `Palette.cs` | `palette_macro.py` : pose un outil avec des réglages enregistrés ; enregistre ceux de l'objet sélectionné |
| `CuriosityPoignees` | `Poignees.cs` | prototype : poignées des objets de la bibliothèque (`gdl_poignees*.py`) |

## 4. Les principes de conception

1. **La géométrie du dessin est le point d'entrée.** L'utilisateur trace une courbe ou une surface, la sélectionne, puis génère l'objet. On ne dessine pas dans la commande.
2. **Peu de réglages visibles.** Deux ou trois par outil en tête, le reste dans un groupe « Réglages avancés », déplié par défaut (décision du 29/12/2026) et repliable. Pas de liste de composants façon BIM. Dans une fenêtre habillée (garde-corps, escalier), pas de repli : des groupes titrés, et les réglages sans effet disparaissent.
3. **Un résultat immédiat.** L'outil pose sa meilleure proposition avec des réglages par défaut ; on ajuste ensuite.
4. **Rien n'est figé.** Resélectionner un objet rouvre ses réglages.
5. **Un outil par besoin, un moteur commun.** Corniche, plinthe et cimaise sont le même pinceau (`gdl_moulure`) ; mur-rideau et boiseries le même générateur.
6. **Des variations simples plutôt que des modulateurs.** Une alternance ou un décalage est un réglage ordinaire de l'outil.

## 5. Ajouter ou modifier un générateur

Pour créer un objet de zéro, suivre [docs/creer-un-objet.md](docs/creer-un-objet.md) : modèle à copier, contrôle hors de Rhino, essai chez soi, puis branchement au dépôt.

Un générateur est un module `rhino/gdl_<nom>.py` qui expose :

- `ID` : l'identifiant écrit dans le texte utilisateur des objets posés ;
- `PREFIX` : le préfixe de ses choix dans le sélecteur ;
- `familles()` : ses entrées de sélecteur, `{catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}` ;
- `spec(nom)` : la fiche de l'objet. Si elle contient `"creer"`, le sélecteur appelle `spec["creer"](spec)` au lieu de poser en un point ;
- au besoin, dans la fiche, `"habillage"` : onglets, images, schéma coté et contrôle de sa fenêtre (`docs/fenetre-options.md`) ;
- une ligne dans `gdl_propositions.REGLES`, pour être proposé d'après la sélection (`docs/propositions.md`) ;
- au besoin `modifier(oid)` pour rouvrir un objet posé, et `DISPOSABLES` pour que ses éléments soient proposés par la disposition dans une emprise (champs décrits dans `docs/disposition-interface.md`).

Une nouvelle entrée demande aussi sa ligne dans `gdl_catalogue.OUTILS` (catégorie, façon de poser, phrase), sa scène dans `tools/rhino_vignettes.py` et sa vignette ; `tools/test_vignettes.py` le rappelle. Un outil nouveau a aussi son bouton dans la palette : une ligne dans `rhino/palette/boutons.txt`, une icône, une ligne dans `gdl_palette.OUTILS` et une commande dans `plugin/Palette.cs` ; `tools/test_palette.py` dit ce qui manque.

**Rangement.** Une entrée va dans la catégorie de l'objet qu'on cherche, pas dans celle de l'outil qui la fabrique. Une disposition est rangée avec ce qu'elle pose (`gdl_catalogue.DISPOSITIONS`), après les objets seuls, sous le titre « Dispositions, pour en poser plusieurs d'un coup » ; jamais dans une catégorie à elle, ni sous un bouton de palette à elle (`gdl_palette.FAMILLES`). Un luminaire nouveau reçoit son usage dans `gdl_luminaires.USAGE`.

**Changer de type.** « Changer de type… » est dans les options de tout objet posé (`gdl_type.py`), et le sélecteur n'y montre que ce qui est possible. Règle : un objet se change en tout ce qui se pose sur la même géométrie d'entrée (courbe, rectangle, surface, point) ; s'il a perdu la sienne, ou s'il a été tourné à part d'elle, seulement en un autre type du même outil. Pour un générateur nouveau :

- `creer(spec, cid=None, values=None)` accepte l'entrée et des réglages déjà connus, au lieu de les demander ;
- `gdl_type.OUTILS` reçoit son identifiant et son préfixe, `essai` la question « cette entrée te convient-elle ? » (une fonction de refus du module, sans boîte de message), `Changeur._origine` le point où il pose son objet ;
- au besoin, la fiche porte `"changer_type"` : `f(réglages d'avant, réglages d'après)` remet d'accord ceux qui dépendent les uns des autres (pieds : ceinture dans l'axe ; escalier : perron quitté) ;
- s'il a son propre `modifier(oid, choisir_type=None)`, il ouvre ses options par `gdl_core.options_ou_type`.

Il se branche dans `rhino/gdl.py` à **quatre endroits** : l'import, `_spec_du_choix`, la boucle de `_familles`, et la branche « objet sélectionné » de `main()`. Ce fichier est commun à toutes les branches : y regrouper ses lignes et n'y toucher qu'au minimum, c'est la première source de conflits à la fusion.

## 6. Règles de code

- **Rhino 8 et 9 ; Rhino 7 est abandonné** (31/12/2026) : ne plus l'essayer ni l'annoncer. Les scripts lancés par le plugin commencent par `#! python 3`. **La syntaxe reste pourtant lisible par IronPython 2.7**, qui exécute encore, dans Rhino 8 et 9, tout script sans cette ligne (pilotage par `curiosity.py`, essais). Donc : pas de f-string, pas d'annotation de type, pas de `pathlib`, pas de module `csv` sur du texte accentué. Tout fichier contenant un caractère non ASCII déclare son encodage en tête. Contrôle : `python3 tools/verif_py27.py`.
- **Pas de Rhino dans un module de calcul** : ni `Rhino`, ni `rhinoscriptsyntax`, ni `scriptcontext`, ni Eto. C'est ce qui permet les essais en ligne de commande (§3.3).
- **Tout gestionnaire d'événement est enveloppé par `gdl_garde.protege()`** ; `tools/test_gestionnaires.py` refuse les autres.
- **Un bloc ne s'efface que par `gdl_core.effacer_bloc`** ; `tools/test_blocs.py` refuse tout autre appel.
- **Des quadrilatères à la source** : un maillage écrit par le code est construit en quadrilatères ou passe par `gdl_quads.reunir` avant d'être rendu, un solide passe par `gdl_maillage_leger.finir` ; `tools/test_quads.py` fixe un seuil de triangles par entrée.
- **Tout script lancé par une commande du plugin commence par `gdl_document.actif()`** (`tools/test_document.py`).
- **Rien de lent au chargement du plugin** : ni Python, ni réseau, ni lecture du dossier de code dans `OnLoad` (§3.2).
- **Mètres en interne**, conversion vers l'unité du document à la pose (`gdl_core.unit_factor`).
- **Noms de paramètres GDL conservés** quand on porte un objet Archicad.
- **Aucun nom de marque, d'éditeur ni de créateur** dans le code et les libellés du mobilier. Exceptions, voulues par l'éditeur : la mention « Une sélection de Boîte à Part » et son adresse ; les lampes Rivage, éditées par Boîte à Part et dessinées par Bouchaud Architectes, en tête des luminaires (cotes : `editeurs/Boîte à Part/build_rivage.py` ; terrazzo : `tools/textures_rivage.py` ; adresse de prescription dans chaque objet ; `tools/test_vignettes.py` échoue si l'une d'elles manque). La source « Modelé d'après photo » reste affichée.
- **Escalier** : chaque valeur réglementaire porte sa source (arrêté, code du travail, règlement ERP) en commentaire ; ce qui est exigé par un texte et ce qui est un usage professionnel ne sortent pas au même niveau. Aucune donnée de catalogue de fabricant dans le dépôt.
- **Ne jamais versionner** `hsf/`, `gsm/` (bibliothèques Graphisoft), `travail/`, `cache/`, `maillages/` : voir `.gitignore`.
- Lancer Python avec `-B` pour ne pas créer de `__pycache__`.
- Messages de commit en français, à l'impératif descriptif (« Moulure : motif d'angle facultatif »).

## 7. Vérifier son travail

```bash
python3 -B tools/run_part.py "<nom d'objet>"   # un objet de la bibliothèque dans l'interpréteur
python3 -B tools/batch.py                        # toute la bibliothèque
python3 -B tools/diag.py                         # régénère diag.html (--cache pour réutiliser le dernier passage)
python3 -m py_compile rhino/*.py gdl/*.py        # tout compile
python3 tools/verif_py27.py                      # encodage déclaré (IronPython)
python3 -B tools/test_gestionnaires.py           # aucun gestionnaire d'événement sans protege()
python3 -B tools/test_fenetres.py                # toutes les fenêtres d'options, ouvertes et manipulées sans Rhino (--page dossier : à regarder)
python3 -B tools/test_reglages.py                # « Réglages avancés » : groupe déplié à l'ouverture, aucun réglage perdu
python3 -B tools/test_teintes.py                 # chaque réglage de couleur a pastille, teinte libre et image, puis posé avec le vrai RhinoCommon (2 min ; --calcul ; rend 2 sans Rhino 9)
python3 -B tools/test_propositions.py            # « Avec cette courbe » : règles, page, puis chaque proposition posée avec le vrai RhinoCommon, formes types et au hasard (2 min ; --calcul : sans pose) ; rend 2 si la pose n'est pas essayée
python3 -B tools/test_type.py                    # « Changer de type… » : types reconnus, réglages repris
python3 -B tools/test_blocs.py                   # aucun bloc de l'utilisateur effacé
python3 -B tools/test_bloc_source.py             # empreinte des blocs sources : inchangé, modifié, disparu
python3 -B tools/test_blocs_generateurs.py       # mise à jour depuis les blocs : garde-corps, moulure, mur-rideau
python3 -B tools/test_document.py                # gdl_document.actif() en tête de chaque script du plugin
python3 -B tools/test_mobilier.py                # chaque pièce relevée sur plan coté : emprise, hauteur, maillages fermés, 8 000 faces au plus ; puis, avec le vrai RhinoCommon, maillages acceptés par Rhino et 8 % de triangles au plus à tous les réglages (45 s)
python3 -B tools/test_vignettes.py               # chaque entrée du sélecteur a sa vignette et sa fiche
python3 -B tools/test_quads.py                   # part de triangles des entrées posées hors de Rhino, et solides passés par gdl_maillage_leger.finir (45 s, Mac avec Rhino 9) ; --avant <commit> compare les formes
python3 -B tools/test_tapis.py                   # tapis : formes, plafonds de faces, modèles, surfaces à trous, motifs réglables, piles sans traversée (1 min)
python3 -B tools/test_tapis_pose.py              # tapis avec le vrai RhinoCommon : maillages, pile, courbe et surface suivies, un seul Ctrl+Z (1 min ; rend 2 sans Rhino 9)
python3 -B tools/test_coches.py                  # éléments d'une disposition : familles repliées, filtre, coches
python3 -B tools/test_palette.py                 # palette : boutons, commandes, icônes, macros, démonstrations
python3 -B tools/demos_palette.py garde-corps     # refait la démonstration animée d'un bouton (1 min par outil, Mac avec Rhino 9 et Blender ; à relancer quand l'aspect d'un outil change) ; tools/voir_demos.py planche les montre toutes
python3 -B tools/test_demos.py                   # chaque démonstration comparée à l'outil : l'objet suit sa courbe, types et réglages de la fin obtenus par le vrai chemin (5 min, Mac avec Rhino 9 ; accepte des noms ; --exiger : « ne suit pas encore » est un défaut ; rend 2 sans Rhino 9)
python3 -B tools/test_fenetre_courbe.py          # outil Fenêtre d'après une courbe : cadre, ouvrants tournés pas à pas, mur courbe, imposte, embrasure, encadrement et bois croisés avec toutes les courbes, volumes avec RhinoCommon (1 min) ; rend 2 si une partie n'a pas pu être vérifiée
python3 -B tools/test_fenetre_carreaux.py        # outil Fenêtre : 540 fenêtres de la 0.5.8 inchangées, petits bois sans débord ni éclat, guillotine sans choc ni jour, volumes avec RhinoCommon (1 min) ; rend 2 sans Rhino 9
python3 -B tools/test_fenetre_script.py          # outil Fenêtre par curiosity.py : tout en un seul appel, guillotine comprise ; appels d'avant inchangés (30 s ; rend 2 sans Rhino 9)
python3 -B tools/test_lien_annuler.py            # objets liés à leur courbe : un geste, un seul Ctrl+Z, jusqu'avant la pose, deux objets, refus, Échap ; coussin déplacé avec ou sans sa forme (2 min ; rend 2 sans Rhino 9)
python3 -B tools/test_lien_copies.py             # copies d'objets liés : l'original suit, la copie suit la courbe copiée avec elle ou plus rien (1 min ; rend 2 sans Rhino 9)
python3 -B tools/test_fenetre_annuler.py         # outil Fenêtre : un geste, un seul Ctrl+Z, un seul Ctrl+Y (10 s ; rend 2 sans Rhino 9)
python3 -B tools/planche_fenetres.py <dossier>    # sa planche d'images (Rhino 9 et Blender, 2 min, en arrière-plan)
python3 -B tools/test_apercu_fenetre.py          # outil Fenêtre : l'aperçu de chaque forme de baie est l'objet posé (bibliothèque FRA-SUI ; Rhino 9 pour les traits)
python3 -B tools/test_baie.py                    # outil Fenêtre : volumes du trou nets (plans, arcs vrais, toute l'épaisseur), mur droit et courbe
python3 -B tools/test_matieres_fenetre.py        # outil Fenêtre : matière de chaque pièce, vitrage fermé, transparent et sur son calque
python3 -B tools/test_modele_objet.py            # modèle d'objet, contrôle des objets et tutoriel (10 s) ; tools/controle_objet.py <dossier> contrôle un objet
python3 -B tools/test_emprise.py                 # disposition dans une emprise : ni chevauchement ni débord, refus expliqués (30 s)
python3 -B tools/test_suivi.py                   # végétation, dispositions et parterre suivent leur contour ; annulation, refus, copies (15 s, Mac avec Rhino 9)
python3 -B tools/test_rideau_chute.py            # rideau qui traîne : sol, mur, longueur du tissu, traversées, répétabilité (1 min)
python3 -B tools/test_rideau_embrasse.py         # rideau retenu : corde, refus, tour obtenu, anneaux, longueur du tissu, traversées, répétabilité (2 min)
python3 -B tools/test_parterre.py               # parterre : ni chevauchement ni siège hors de la salle ou dans une allée, compteur, règles (1 min)
python3 -B tools/test_rideau_tissu.py            # rideau : découpe retrouvée, longueur du tissu, plis sans croisement, puis pose et lien avec le vrai RhinoCommon (30 s) ; rend 2 sans Rhino 9
python3 -B tools/test_garde_corps.py             # répartition le long d'une courbe, pièces allégées (vrais composants si la bibliothèque est là)
python3 -B tools/test_courbes_ouvertes.py        # aucune pièce ne relie les deux bouts d'une courbe ouverte, une courbe fermée fait le tour (4 min, Mac avec Rhino 9)
python3 -B tools/test_garde_corps_hauteur.py     # ce qui est refait quand la hauteur change
python3 -B tools/test_garde_corps_normes.py      # chaque type par défaut conforme, cas hors norme signalés avec leur raison
python3 -B tools/test_ferronnerie.py             # ferronnerie : fers fermés, volutes, vides recomptés, puis pose avec le vrai RhinoCommon (30 s ; --calcul ; rend 2 sans Rhino 9)
python3 -B tools/test_mur_rideau_surface.py      # cadres balayés et panneaux sur des surfaces d'équation connue
python3 -B tools/test_mur_rideau_pieces.py       # ce que chaque réglage du vrai générateur pose sur une surface ondulée
python3 -B tools/test_mur_rideau_trame.py        # rythmes, décalages, alternance, matières, panneaux pleins, boiseries ; pose avec le vrai RhinoCommon (2 min ou plus, Mac avec Rhino 9 ; --calcul : sans pose ; --garde dossier : pièces en JSON pour un rendu) ; rend 2 si la pose n'est pas essayée
python3 -B tools/test_mur_rideau_calepin.py      # recouvrement, calage sur les baies, blocs coupés, grands murs, départ Façade ; pose avec le vrai RhinoCommon (1 min ; --calcul ; rend 2 sans Rhino 9) ; les coupes de blocs se vérifient dans Rhino : tools/rhino_essai_blocs_coupes.py
python3 -B tools/test_mur_rideau_ouvrants.py     # étoiles et ouvrants : lecture, répétition, sens d'ouverture, jeu, bloc intact, refus ; pose avec le vrai RhinoCommon (30 s ; --calcul ; rend 2 sans Rhino 9)
python3 -B tools/test_escalier.py                # calcul : règles, trémies au hasard, cages minimales (1 à 2 min ; se lance par morceaux)
python3 -B tools/test_escalier_regles.py         # un usage choisi donne un escalier conforme ; un écart est signalé, pas empêché (1 min)
python3 -B tools/test_escalier_courts.py         # escaliers de 1 à 6 hauteurs : rien ne plante, la forme impossible est remplacée et dite (1 min)
python3 -B tools/test_escalier_schema.py         # schéma de l'onglet « Marches » : contour de l'élévation fermé, sans croisement, sur les nez du moteur (10 s)
python3 -B tools/test_escalier_ligne.py          # ligne tendue du garde-corps : jamais sous le minimum, dans la fourchette, plus calme que l'ancien tracé (20 s)
python3 -B tools/test_escalier_retour.py         # retournement de la rampe : dessus horizontal, sans éventail, main courante parallèle au mur (1 min)
python3 -B tools/test_escalier_arret.py          # arrêt avant la fin de la courbe : longueur, contremarches perpendiculaires, volumes, règles, escalier posé inchangé (1 min)
python3 -B tools/test_escalier_mains.py          # mains courantes et garde-corps remesurés par usage : hauteur, prolongements, vides, passage (15 s)
python3 -B tools/test_escalier_palier.py         # paliers : largeur et profondeur égales à celle de l'escalier, bords alignés, sur toutes les formes et en trémie (30 s)
python3 -B tools/test_escalier_rampe.py          # le bas des rampes maçonnées et des limons prolonge la sous-face, ou descend plus bas du débord demandé (5 min, six calculs à la fois ; accepte un nom de construction)
python3 -B tools/test_escalier_construction.py   # volumes fermés de chaque construction et de chaque forme (13 min, en arrière-plan)
python3 -B tools/test_banquette.py               # chaque pièce balayée est un volume fermé (3 min)
python3 -B tools/test_banquette_coussins.py      # coussins réguliers : rectangulaires, égaux par portion droite, séparés par un joint
python3 -B tools/test_banquette_suit.py          # la banquette suit sa courbe : côté du mur, réglages gardés, refus, copie, annulation, avec le vrai RhinoCommon (30 s ; rend 2 sans Rhino 9)
python3 -B tools/test_tissu.py                   # moteur de tissu : longueurs, volume, contact, répétition (5 s)
python3 -B tools/test_natif.py                   # calculs du plugin (tissu, rideaux, tapis empilés, quadrilatères, plus grand vide, cintrage) égaux à ceux de Python, chiffre pour chiffre ; compile le plugin (30 s) ; rend 2 sans Rhino 9
python3 -B tools/test_coussins.py                # coussins : couture fermée, volume, aucune traversée, répétition ; puis pose, reprise, annulation avec le vrai RhinoCommon (1 min ; --court)
python3 -B tools/test_tour.py                    # Profil : éléments, modèles, puis blocs dans le garde-corps et les pieds avec le vrai RhinoCommon (1 min ; --calcul)
python3 -B tools/test_tour_fenetre.py            # Profil : la fenêtre manipulée sans Rhino, points tirés compris (5 s)
python3 -B tools/test_terre.py                   # céramiques et verres : parois, volumes, fenêtre, puis pose et disposition avec le vrai RhinoCommon (30 s ; rend 2 sans Rhino 9)
python3 -B tools/test_pieds.py                   # piètements : positions, pieds intermédiaires, ceinture, traverse
python3 -B tools/test_assises.py                 # sièges autour d'une table : ni contact ni pied gêné (--pose : par le vrai RhinoCommon)
python3 -B tools/test_cuisine.py                 # linéaire, puis construction avec un Rhino simulé (sautée sans bibliothèque)
python3 -B tools/test_cuisine_facades.py         # façades de cuisine : morceaux fermés en quadrilatères à tous les réglages, puis avec le vrai RhinoCommon (30 s)
python3 -B tools/rendu_cuisine.py                # rendus de contrôle d'une cuisine sans Rhino, par Blender, dans travail/rendus/ (--apercu : rapide)
python3 -B tools/test_cuisine_suivi.py           # cuisine contre un mur qui suit sa courbe : choix gardés, refus, copies, annulation (30 s ; rend 2 sans Rhino 9)
python3 -B tools/test_cuisine_ilot.py            # îlot d'après une courbe : quinze formes, volumes fermés, rien hors du plan, puis pose avec le vrai RhinoCommon (1 min)
python3 -B tools/test_vegetation.py              # plafonds de faces, temps de génération, semis (1 min)
python3 -B tools/test_modulation.py              # modulateurs (code caché, §8)
python3 -B tools/test_poignees.py                # poignées de la bibliothèque : demande le dossier hsf/ du dépôt
python3 -B tools/test_ifc.py                     # lecture IFC : demande IfcOpenShell (docs/ifc.md)
~/.dotnet/dotnet build plugin/Curiosity.csproj -c Release -o plugin/bin   # seulement si plugin/ change
```

`tools/hors_rhino.py` lance un script avec le vrai RhinoCommon et IronPython sans ouvrir Rhino (Mac, Rhino 9 installé, `~/.dotnet` ; géométrie et pose par `curiosity.poser`, mais ni fenêtres, ni booléens, ni balayages, ni maillage des solides ; `banc.py` remplace les balayages). Son lanceur et ses bancs sont dans `tools/hors_rhino/` : `Program.cs`, `banc.py` (lancé par `test_quads.py`), `mobilier.py` (lancé par `test_mobilier.py`), `mur_rideau.py` (lancé par `test_mur_rideau_trame.py`), `ouvertes.py` (lancé par `test_courbes_ouvertes.py`), `propositions.py` (lancé par `test_propositions.py`), `demos.py` (lancé par `demos_palette.py`), `coherence.py` (lancé par `test_demos.py`), `teintes.py` (lancé par `test_teintes.py`). Les coupes d'onglet n'y sont pas faites non plus : deux cadres se recouvrent aux angles, et un rendu tiré du banc y montre des taches noires. Les doublures des autres essais sont `tools/faux_rhino.py` (géométrie du mobilier) et `tools/faux_eto.py` (fenêtres) : elles ne disent rien de ce que Rhino fera.

Trois fichiers nommés `test_` se lancent **dans Rhino** : `tools/test_cuisine_rhino.py`, `test_cuisine_fenetre.py`, `test_cuisine_module.py`.

Dans Rhino, document vide : `tools/rhino_pose_selecteur.py` pose tous les meubles (211) par les vraies fenêtres (`curiosity_pose_combien` pour en limiter le nombre), `tools/rhino_vignettes.py` produit les vignettes manquantes. `tools/rhino_type.py` change des objets de type par les vraies fenêtres ; il accepte un document non vide. `tools/rhino_bouton_blocs.py` essaie « Mettre à jour depuis le bloc » de la même façon. Un script d'essai qui charge `gdl.py` pour un autre document que l'actif remplace d'abord `gdl_document.actif`, sinon il écrit dans le document actif. Un essai par `spec()` ou `curiosity.poser` ne passe pas par les fenêtres : il n'aurait pas vu le plantage de la 0.5.0.

**Vitesse** : `tools/rhino_mesure_garde_corps_poids.py` pour le garde-corps (faces de rendu, fenêtre, aperçu) ; `tools/rhino_chrono.py` (Python 3) et `tools/rhino_chrono_ipy.py` (IronPython, moteur de Rhino 7) mesurent la commande et la génération étape par étape, dans un document sans fenêtre, et donnent une signature de la géométrie posée ; même signature avant et après = même géométrie. Mesurer sur du code local : lu sur un serveur, tout est dix fois plus lent. `CuriosityDev` remédie à cela de deux façons : le plugin lance une copie locale du code, remise à jour quand le serveur change (`plugin/Miroir.cs`, au plus une vérification toutes les 30 s) ; et quand `hsf/` est sur un partage réseau, `gdl_lib.mode_dev()` lui préfère les pièces installées sur le poste (`CURIOSITY_MODE=dev` pour forcer `hsf/`). Depuis la 0.5.6, les calculs lourds sont aussi dans le plugin (`plugin/Calcul.cs`, `plugin/Tissu.cs`, `plugin/Formes.cs`), atteints par `rhino/natif.py`, avec le Python en secours : une formule changée d'un côté l'est de l'autre (`docs/tissu.md`). `natif.chacun` répartit sur plusieurs cœurs des opérations RhinoCommon indépendantes (déformation, maillage) ; ne pas y toucher au document. `gdl_moulure._repeter` garde ses quatre derniers résultats dans `scriptcontext.sticky` : ne jamais les modifier sur place.

Les autres scripts `tools/rhino_*.py` se lancent dans Rhino par `_-RunPythonScript` : `rhino_fumee.py` (tous les outils par `curiosity.py`, Rhino 8 ou 9 ; `_py3` pour Python 3), `rhino_revue_*.py` (cas d'essai d'un outil et rapport ; `rhino_revue_reglages.py` et `rhino_revue_plans.py` pour les fenêtres), `rhino_essai_*.py` (un point précis : lien courbe, deux documents, IFC, garde-corps courbe), `rhino_mesure_*.py` et `rhino_quads_solides.py` (poids des maillages), `rhino_diag_document.py`. Un suffixe `_py3` ou `_ipy` dit le moteur. La commande `CuriosityDev` charge le code d'une branche choisie sans réinstaller le paquet.

**Dire ce qui a réellement été vu.** Un rapport distingue toujours : vérifié par script, vu dans Rhino (quelle version), manipulé à la main, non essayé. Une géométrie valide par script n'est pas une fenêtre d'options qui marche.

## 8. Pièges connus

- **`rhino/gdl.py` en conflit à chaque fusion** : garder les deux côtés, puis vérifier que chaque générateur reste branché aux quatre endroits du §5.
- **Sélection d'une surface** : elle doit ouvrir le sélecteur normal (végétation, cadres et mur-rideau s'y posent tous). Ne pas l'attribuer d'office à un générateur.
- **Modulateurs** : `gdl_modulation.py` et sa fenêtre existent toujours, cachés par `MODULATION_VISIBLE` dans `gdl_modulation_fenetre.py` (variable d'environnement `CURIOSITY_MODULATION=1` pour les revoir). Les objets posés avec une modulation la gardent. Ne pas s'en servir dans du code nouveau.
- **`Brep.SolidOrientation` peut se tromper** sur une pièce mince et courbe ; Rhino la retourne alors en l'ajoutant au dessin et elle s'affiche en noir. Parade : `gdl_fenetre_courbe.cintrer`.
- **Booléens** : calculés par Rhino ; quand l'un échoue, la pièce est gardée entière. Un solide ouvert vient souvent de là.
- **Portes et fenêtres** : leur repère GDL a x le long du mur, y vers le haut, z dans l'épaisseur ; `gdl_mur.py` fait la pose et le perçage. Pour une porte ou une fenêtre de la bibliothèque, le trou n'est pas recalculé quand on change la largeur d'un objet posé ; l'outil « Fenêtre dans un mur » (§3.3), lui, le refait.
- **Luminaires suspendus** : leur origine est au plafond (`gdl_plafond.py`).
- **Vue d'un `ViewportControl`** : ne jamais la fermer par `Viewport.ParentView.Close()`. Rhino la détruit une seconde fois en libérant la fenêtre et se ferme (29/12/2026, Rhino 9, Mac). Un seul aperçu en volume par fenêtre, dans une zone toujours visible ; ailleurs, `PreviewView`.
- **Effacer un bloc** : uniquement par `gdl_core.effacer_bloc`, qui refuse un bloc dessiné par l'utilisateur et un bloc encore employé ailleurs. `tools/test_blocs.py` signale tout autre appel.
- **Essai « réussi » sans rien essayer** : `test_cuisine.py` et `test_garde_corps.py` sautent leur partie construction quand la bibliothèque d'Archicad n'est pas sur le poste ; lire la sortie, pas seulement le code de retour.
- **Annulation** : ne jamais lancer `_Undo` par script dans le document d'un utilisateur.

## 9. Essais dans le Rhino de quelqu'un d'autre

Quand un agent pilote un Rhino ouvert par un utilisateur : travailler loin de l'origine sur un calque à son nom, tout effacer en partant, ne rien supprimer qui ne soit à soi, ne pas changer les vues, ne pas ouvrir de fichier ni laisser de fenêtre modale ouverte, ne jamais tuer le processus. Si plusieurs agents partagent le même Rhino, un seul à la fois.

Règles tirées d'un incident du 28/12/2026 :

- **Nettoyer par identifiants.** Un script d'essai note l'identifiant de chaque objet, bloc, calque et matériau qu'il crée, et ne supprime que ceux-là. Jamais « tout ce qui est apparu depuis le début ».
- **Aucune question en ligne de commande** dans un script d'essai : une question restée ouverte bloque Rhino et avale la commande suivante.
- **Passages courts** (dix minutes au plus), et vérifier que la commande est finie avant de rendre la main à un autre agent.
- **Compter les objets vivants** : `doc.Objects.Count` inclut les objets supprimés ; utiliser `GetObjectList` avec des réglages explicites.
- Relever le document, la vue active et le cadrage avant, et les comparer après.

## 10. Ce qui revient à l'éditeur

La fusion dans `main`, la publication du paquet Rhino et des objets ([PUBLIER.md](PUBLIER.md)), et toute décision sur les droits (objets d'éditeurs, mobilier inspiré de modèles existants). Un agent prépare et signale ; il ne publie que sur demande explicite de l'éditeur, et d'abord sur le serveur de test (`tools/paquet.sh --test`).

## 11. Où lire ensuite

- [README.md](README.md) : ce que voit l'utilisateur.
- `diag.html` : l'état de chaque objet et le journal daté des décisions.
- [docs/piloter-curiosity.md](docs/piloter-curiosity.md) : poser, lire et modifier tout objet par script, sans fenêtre (`rhino/curiosity.py`), et l'essai de tous les outils (`tools/rhino_fumee.py`).
- `docs/` : une note par générateur (`generateur-*.md`), les revues (`revue-*.md`) et les interfaces communes (`fenetre-options.md`, `teintes.md`, `propositions.md`, `palette.md`, `socle-courbe.md`, `disposition-interface.md`, `pieds-corniches-interface.md`, `moulure.md`, `normes-garde-corps.md`).
- [CHANGELOG.md](CHANGELOG.md) : ce qui a changé d'une version à l'autre.
