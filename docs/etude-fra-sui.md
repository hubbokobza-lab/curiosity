Note historique du 28/12/2026.

# Menuiseries FRA-SUI 27 : étude et premier résultat (28/12/2026)

Bibliothèque lue dans `hsf/Bibliothèque FRA-SUI 27/` (hors git, à ne pas commiter). Bibliothèques de
migration 25 et 26 ignorées. Essais : `python3 tools/essai_frasui.py` (sans Rhino) et
`tools/rhino_essai_frasui.py` (dans Rhino).

## 1. Inventaire de `Menuiseries 27`

| Objet | Ce qu'il fait | Macro principale | Réglages qui comptent |
|---|---|---|---|
| Fenêtre personnalisable 27 | Toute fenêtre rectangulaire : 1 à 3 colonnes, imposte, allège, 21 types d'ouvrant | `frasui_baie_generique_angle_2019` | `a`, `b`, `typdorm`, `ndivv0`, `ndivh0`, `typopngs[1..9]`, `opangvantail` |
| Vitrage 27 | Panneau vitré seul, sans dormant | la même | `a`, `b` |
| Fenêtre anse de panier 27 | Fenêtre à tête cintrée | `frasui_baie_generique_2019` | `a`, `b`, flèche |
| Fenêtre trapézoïdale 27 | Fenêtre à tête en pente | la même | `a`, `b`, hauteurs |
| Porte extérieure 27 | Porte d'entrée, 1 ou 2 vantaux, imposte | `frasui_porte_ext_generique_2019` | comme la fenêtre |
| Porte intérieure 27 | Simple, double, double inégale, coulissante (applique, galandage), accordéon, passage libre | `Master_porte_v2019` | `a`, `b`, `typporte`, `typpo` (huisserie), `gs_open_3d` |
| Etiquette menuiseries 27 | Étiquette de plan, pas de 3D | (aucune) | hors sujet |

S'y ajoutent sept panneaux de remplissage (Panneau occulus 1 à 3, FenX1, FenX2, porteX1, porteX2).
Les fenêtres et les portes partagent les mêmes macros : dormant (`frasui_menuiserie_2019`), vantail
(`frasui_vantail_2019`), poignée, appui et tablette (`frasui_extencadr_2019`), volets et stores,
encadrement, percement (`frasui_wallhole_2022`). Aucune macro appelée ne manque.

La Fenêtre personnalisable a 527 paramètres, la Porte extérieure 520, la Porte intérieure 300.

## 2. Ce qui tourne

- Les 6 menuiseries 3D et les 7 panneaux s'exécutent aux réglages par défaut, sans erreur ni macro
  manquante, en 0,4 à 1,4 s par objet.
- 25 cas essayés (défauts et variantes) : tous donnent des solides et un trou à la largeur et à la
  hauteur demandées. Cela contrôle les dimensions, pas l'aspect de chaque variante.

Il a fallu corriger quatre choses dans l'interpréteur :

| Cause | Effet avant | Correction |
|---|---|---|
| Options générales lues par `LIBRARYGLOBAL` sans réponse | menuiserie invisible, seul l'appui sortait | valeurs par défaut de l'objet d'options (`frasui_globaloptions`) |
| Scripts de paramètres jamais exécutés | la Porte intérieure restait à 0,80 × 2,00 m quelle que soit la demande | exécutés avant la 3D, **pour FRA-SUI seulement** |
| `WALLHOLE` et `WALLNICHE` ignorés | pas de trou | contours et profondeurs relevés (`gdl.scene.ouvertures`) |
| Sens d'une `WALLNICHE` sans fin | trou du mauvais côté | déduit des feuillures et des appuis de ces objets, **pas de la documentation GDL** |

## 3. Ce qui manque encore

- `dimofsx` (instruction inconnue) : sautée, sans effet visible en 3D.
- Composition du mur (`wall_skins_params`) : le mur est traité comme plein, d'une seule couche.
- Constantes IFC (`sash_*`, `optypeid`) : sans effet sur la forme.
- Quelques variables lues avant d'être définies (`rc`, `poigx`, `poigy`, `protz4`, `waysx`) : valent 0.
- Non essayés : murs courbes ou inclinés, fenêtres d'angle, volets et stores, fourrures.
- `ndivv0` au-delà de 3 colonnes, et les types d'ouvrant autres que battant, croisée, coulissant et
  oscillo-battant : non essayés.
- Un vantail est ouvert à 30° par défaut à partir du deuxième : l'outil devra fixer l'angle.

Non-régression : 274 objets des bibliothèques Objets 27 et Doors and Windows (portes, fenêtres et leurs
annexes) ont exactement la même géométrie avant et après ces corrections.

## 4. Pose dans un mur

La pose reprend `rhino/gdl_mur.py` : clic sur la face du mur, allège, percement. Pour FRA-SUI s'ajoutent :
- le trou décrit par l'objet lui-même (cintré, en pente, avec la feuillure et l'appui) au lieu d'une boîte ;
- le cadre en retrait de 10 cm depuis la face cliquée, qui est donc la face extérieure (0 pour la Porte
  intérieure).

Vu dans Rhino 9.2 le 28/12, dans un mur de 30 cm : fenêtre à 2 vantaux (1,40 × 1,25 m), porte extérieure,
porte intérieure (0,90 × 2,10 m), anse de panier et trapézoïdale. Les cinq se posent en 1,4 à 4,2 s et percent le
mur, qui reste un solide valide ; aucune pièce invalide. Captures : `travail/revue/fenetres-portes/frasui_exterieur.png`
et `frasui_interieur.png` (hors git).

Le premier passage avait échoué sur trois des cinq : le trou d'une porte s'arrêtait exactement au pied du mur, et
Rhino rendait un mur ouvert que les percements suivants refusaient. Le trou descend maintenant 2 cm plus bas, et
un mur solide n'est remplacé que par un solide.

La même correction vaut pour les portes déjà dans Curiosity. Quatre d'entre elles (Door, Arch Double Door, Rectangular
Door Opening, Garage Double Door) percent un mur qui reste solide. Cet essai ne contrôlait que le trou : les
portes elles-mêmes sortaient vides, faute des macros d'Objets 27 dans la copie de travail.

Restent visibles : le vitrage n'est pas transparent (couleurs de calque, pas de matière), et la tête de l'anse de
panier est à facettes, comme les courbes GDL à leur résolution par défaut. Les faces isolées dans les vantaux
(8 par vantail) viennent des objets eux-mêmes (`PLANE`), pas d'un défaut.

## 5. Proposition d'outil (Fenêtre : faite, voir 7 ; Portes : à venir)

Deux boutons, **Fenêtres** et **Portes**. Pas de liste de composants : on choisit une petite vignette
de forme, on règle, on clique le mur.

| | Fenêtres | Portes |
|---|---|---|
| Vignettes | rectangulaire, anse de panier, trapézoïdale, vitrage fixe | intérieure, extérieure, coulissante, passage libre |
| Largeur, hauteur | oui | oui |
| Allège | oui (0,90 m) | non (0) |
| Vantaux | 1, 2, 3 | 1, 2 |
| Ouverture | gauche, droite, croisée, coulissante, fixe | gauche, droite ; pousse ou tire |
| Avancé (replié) | retrait dans le mur, oscillo-battant, imposte et sa hauteur, section du cadre, appui, volets, angle d'ouverture | retrait, imposte, huisserie, seconde largeur de vantail, poignée, angle d'ouverture |

Déroulé : clic sur le bouton, petite fenêtre avec ces réglages, clic sur la face extérieure du mur.
Le trou suit l'objet. Modifier plus tard : sélectionner la menuiserie et relancer le bouton, les
réglages reviennent et le trou est refait.

Derrière, une table traduit ces quelques réglages vers les paramètres GDL (par exemple « 2 vantaux,
croisée » devient `typdorm` = d01 et `typopngs[1]` = op06). Les 109 entrées actuelles du sélecteur
resteraient en place jusqu'à ce que l'outil soit validé.

**Étape suivante proposée** : le bouton Fenêtres seul, avec la Fenêtre personnalisable, et la reprise du
trou quand on modifie. C'est ce dernier point le plus délicat : aujourd'hui le mur est percé pour de
bon, il faudra garder le mur d'origine pour pouvoir le repercer. Les Portes viennent ensuite.

## 6. À savoir

- Les objets FRA-SUI ne sont pas un par un dans le sélecteur de Curiosity (exclus dans `rhino/gdl_lib.py`) :
  on y trouve seulement l'outil « Fenêtre dans un mur ».
- **Licences** (`libpartdocs.xml`) : les six menuiseries sont en CC BY 4.0 (auteur ABVENT), mais presque
  toutes les macros qui les dessinent sont en **CC BY-ND** (pas de version modifiée diffusée), et sept
  panneaux n'indiquent rien. Point à trancher avant toute diffusion de l'outil avec ces fichiers. Rien n'est commité.
- Un index de bibliothèque déjà en cache (`cache/index_rhino.json`) ne voit pas FRA-SUI : le refaire.

## 7. L'outil Fenêtre (fait le 28/12/2026)

| Fichier | Rôle |
|---|---|
| `rhino/fenetre.py` | la commande (`CuriosityFenetre` dans le plugin, à la prochaine version du paquet) |
| `rhino/gdl_menuiserie_plan.py` | réglages simples vers paramètres FRA-SUI, élévation de l'aperçu ; sans Rhino |
| `rhino/gdl_menuiserie.py` | fenêtre de réglages, pose, modification, suivi des déplacements |
| `rhino/gdl_mur_hote.py` | mur d'origine et trous |
| `rhino/gdl_menuiserie_lib.py` | copie de travail de la bibliothèque sur le poste (sans elle, chaque session attendrait le serveur près d'une minute) |
| `tools/essai_fenetre.py`, `tools/rhino_essai_fenetre.py` | essais hors Rhino (82 combinaisons) et dans Rhino |

**Le mur.** À la première fenêtre, une copie du mur tel qu'il est (portes et réservations comprises) est rangée
dans l'objet mur lui-même : rien de plus sur les calques, elle suit les copies et l'enregistrement. Ensuite, le mur
visible est toujours refait ainsi : mur d'origine moins les trous des fenêtres qui s'y trouvent.

| Geste | Résultat |
|---|---|
| fenêtre modifiée, déplacée, copiée | l'ancien trou est rebouché, le nouveau percé, à la fin de la commande |
| fenêtre supprimée | trou rebouché ; après la dernière, le mur d'origine revient |
| mur déplacé ou tourné | ses fenêtres suivent |
| mur copié sans ses fenêtres | la copie est pleine (hors ouvertures d'origine) |
| mur retouché à la main, ou percé par un autre outil | la retouche est gardée ; si les trous ne peuvent plus être rebouchés, le mur est laissé tel quel et un message le dit |

**Limites.** Le mur doit être un volume fermé. Le suivi automatique vaut pour la session : après réouverture d'un
fichier, il reprend au premier lancement de Curiosity ou de l'outil. Une fenêtre déplacée puis annulée demande sans
doute deux Ctrl+Z (le trou, puis le déplacement) : pas essayé. Déplacer une fenêtre dans un trou déjà présent dans le
mur d'origine ne la rattache pas au mur.

**Installer la bibliothèque.** Elle n'est ni dans git, ni dans la Release (`tools/release.py` l'exclut). L'outil la
cherche dans `hsf/` (poste de développement), dans le dossier de données de Curiosity
(`~/Library/Application Support/Curiosity`, `%APPDATA%\Curiosity` sous Windows), ou dans le dossier donné par la
variable `CURIOSITY_FRASUI`. Pour la convertir (LP_XMLConverter est dans l'application Archicad) :

    LP_XMLConverter extractcontainer "Bibliotheque FRA-SUI 27.lcf" gsm_frasui
    LP_XMLConverter l2hsf gsm_frasui "Bibliothèque FRA-SUI 27"
