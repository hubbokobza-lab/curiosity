# Banquette : pinceau de motif le long d'une courbe

Note du 28/12/2026, complétée le 30/12/2026 (plugin 0.5.2). Demande de départ : l'équivalent du pinceau de motif d'un logiciel de dessin vectoriel, où n'importe quel bloc dessiné au préalable peut servir ; rien n'est obligatoire, et quelques options sont utilisables par défaut : angle arrondi, angle biseauté ; bout net, quart de tour.

## État au 30/12/2026 (plugin 0.5.2)

- **Coussins réguliers** par défaut pour une banquette neuve ; une banquette déjà posée garde son garnissage continu (section « Coussins réguliers »).
- **La banquette suit ses blocs** : bouton « Mettre à jour depuis le bloc » dans ses options, commande `CuriosityRegenerer`, `curiosity.mettre_a_jour()` (section « Blocs sources »).
- **Fenêtre** : schéma coté (une coupe, sept cotes) et pièce réglée en bleu dans l'aperçu (dossier, socle…) ; « Forme » et « Garnissage » montrent leurs réglages sans groupe repliable (`docs/fenetre-options.md`).
- **Commande directe** `CuriosityBanquette` et bouton de la palette ; « Changer de type… » dans les options.
- **Maillages en quadrilatères** (`gdl_quads.reunir`).
- Vu dans Rhino : la revue par script du 28/12 ci-dessous. Les nouveautés du 30/12 ne sont vérifiées que hors Rhino.

## Ce que fait l'outil

On sélectionne une courbe déjà tracée (le **fond de la banquette, côté mur**), on lance Curiosity,
on choisit un modèle dans la catégorie « Banquettes » (ou `CuriosityBanquette`). Valider sans rien désigner donne
une banquette complète.

La banquette est un pinceau à quatre motifs. Chacun est **prédéfini** ou un **bloc du dessin** ;
aucun bloc n'est obligatoire.

| Motif | Choix prédéfinis | Bloc du dessin |
|---|---|---|
| Courant | le modèle choisi (7 modèles : brasserie capitonnée, Art déco cannelée, japandi, fer à cheval et fosse de conversation années 70, dossier haut, vague) | répété le long de la courbe |
| Angle | **Arrondi** (rayon en avancé), **Biseauté** (pan coupé, largeur en avancé), **Vif** (coupe d'onglet) | posé à chaque angle, les travées s'arrêtent de part et d'autre |
| Début, fin (séparés) | **Net**, **Quart de tour** (la section tourne de 90° autour de la verticale, côté mur, et revient mourir contre le mur) | posé au bout, retourné au début |

- **Réglages visibles** : motif courant, angle, début, fin, longueur du motif prédéfini, longueur
  du motif pour un bloc (0 : sa longueur), ajustement du bloc. Onglet « Blocs du dessin » : la
  convention en une phrase et quatre boutons « Choisir un bloc… ». Rayon, largeur du pan coupé,
  joues et accoudoirs sont en réglages avancés (dépliés). Cotes, garnissage, couleurs et coussins
  posés ont leurs onglets, « Forme » et « Garnissage », sans groupe repliable.
- **Convention d'un bloc** : origine au fond, côté mur ; X le long de la courbe, Y vers la salle, Z
  vers le haut. Bloc d'angle : origine à l'angle du mur, la banquette arrive le long de X et repart
  vers Y. Bloc de bout : dessiné pour la fin (il dépasse vers X), retourné au début.
- **Ajustement du bloc courant** : étirer pour tomber juste, espacer, couper le dernier.
- **Sur une courbe cintrée** : le bloc est déformé le long de la courbe (comme Flow) ou seulement
  orienté (instances du bloc, une par motif), au choix en avancé.
- **Désigner un bloc** dans l'onglet passe le choix correspondant sur « Bloc du dessin… ». Un choix
  « Bloc du dessin… » sans bloc désigné se replie sur le prédéfini (motif du modèle, angle vif, bout
  net) et le dit dans « Résultat ».
- **Défauts** : angle **Arrondi** (il marche avec un motif prédéfini comme avec un bloc, et il ne
  laisse ni vide ni recouvrement) ; bouts **Net**. Les modèles à caractère orthogonal (brasserie,
  japandi, fosse) gardent l'angle vif, le dossier haut garde son module d'angle.
- **Repli quand un bloc ne peut pas faire ce que fait un profil** (dit dans « Résultat ») :
  - quart de tour, joue, accoudoir, sifflet avec un bloc en motif courant : bout net ;
  - angle vif ou biseauté avec un bloc en motif courant : pas de coupe d'onglet du bloc, les modules
    s'arrêtent de part et d'autre de l'angle ; préférer Arrondi ou un bloc d'angle.
- Les anciennes options (module d'angle plein, dossier interrompu, joue, accoudoir, retour arrondi,
  sifflet) restent dans les listes, marquées « motif prédéfini » : les banquettes déjà posées se
  régénèrent telles quelles.
- **Coussins posés** (réglage avancé) : coussins libres appuyés au dossier, à écart régulier le
  long de la courbe ; aucun sur un angle.
- **Courbe fermée** : assise à l'intérieur par défaut, quel que soit le sens du tracé.
- **Refus expliqués** : courbe non plane, en pente, de moins de 40 cm, qui se recoupe, rayon plus
  serré que la profondeur, segment trop court entre deux angles, demi-tour sur un point.
- **Régénération** : l'objet garde l'identifiant de sa courbe (texte utilisateur `Curiosity Courbe`)
  et ses réglages. la banquette suit sa courbe toute seule (dernière section) ; `rhino/banquette_maj.py`
  refait aussi celles posées avant ce lien.

## Comment c'est fait

- Motif prédéfini : `rhino/banquette_plan.py` (Python pur), section balayée en maillages fermés.
  Ajouts du 28/12 : `biseauter`, bout `quart`, angle et bouts `bloc` (place laissée et
  emplacements rendus dans `res["blocs"]`), coussins posés, modèle « Fosse de conversation ».
- Bloc en motif courant : `gdl_banquette._plan_bloc` découpe la courbe en parcours entre angles vifs
  et appelle le pinceau commun, `gdl_moulure._repeter` (répétition, ajustement, `FlowSpaceMorph`).
  Les blocs d'angle et de bout sont posés par `gdl_moulure._repere`.
- **`gdl_moulure.py` n'est pas modifié.** Trois limites de ce module, contournées dans
  `gdl_banquette` plutôt que corrigées chez lui :
  1. `moulure()` oriente le motif d'angle sur la bissectrice et lui donne une seule largeur ; un
     angle de banquette a une aile avant et une aile après : j'appelle `_repere` avec la direction
     d'arrivée ;
  2. `moulure()` ne pose qu'un motif de bout, le même aux deux bouts : début et fin sont posés à part ;
  3. pas de mode « seulement orienté » sur une courbe : fait dans `_plan_bloc` (une trentaine de lignes).
- Arrondi, pan coupé et quart de tour sont dans la banquette, pas dans le pinceau commun : la
  moulure et le garde-corps n'en profitent pas encore. Pour cela il faudrait remonter
  `banquette_plan.arrondir` et `biseauter` (tracé, Python pur) dans `gdl_moulure` ; pas fait ici,
  c'est un fichier partagé et l'étape devait rester courte.
- `gdl_ajuste_bloc.py` (mur-rideau, b7acd04) n'est pas repris : il ajuste un bloc à une case ou à
  une barre, pas le long d'une courbe ; l'ajustement utilisé est celui de la moulure.
- Modulateurs : rien de nouveau. Le modèle « Vague » garde ses deux modulateurs (moteur toujours
  présent, onglet retiré de l'interface).

## (a) Vérifié

**Par script, hors Rhino** (`python3 tools/test_banquette.py`) : 1 680 combinaisons (5 tracés × 2
côtés × 6 angles × 7 bouts × motifs), toutes les pièces sont des volumes fermés ; refus attendus
obtenus ; fosse carrée de 4 m : 20 coussins posés.

**Dans Rhino 9.2, par script** (`tools/rhino_revue_banquette.py`, 28/12 de 12 h 19 à 12 h 25, verrou
tenu, à x = −1000 m, calque « banquette-revue », 0 objet avant et après) — Python 3.13 puis
IronPython 2.7, **58 poses dans chaque moteur, aucun défaut, aucun maillage ouvert ni invalide** :

| Cas | Pièces | Temps de pose |
|---|---|---|
| 6 modèles sur une droite de 4 m, un L et une courbe libre de 7,8 m | 4 à 12 | 0,02 à 0,33 s |
| Fosse de conversation, carré fermé de 4,4 m (tracé à l'envers : assise dedans) | 5, 20 coussins | 0,07 s |
| Angles arrondi, biseauté, vif, module, dossier interrompu ; rentrant et sortant | 7 à 13 | 0,2 s |
| Bouts net, quart de tour, joue, accoudoir, retour, sifflet | 6 à 12 | 0,1 s |
| Bloc courant + bloc d'angle + blocs de bout sur un L | 10 (7 modules) | 0,03 s |
| Bloc courant, angle arrondi (déformé dans le congé) | 24 | 0,45 s |
| Bloc courant sur une courbe libre : déformé / seulement orienté | 30 / 10 | 0,65 s / 0,02 s |
| Bloc courant sur un cercle de 1,6 m de rayon | 39 (13 modules) | 0,95 s |
| Étirer, espacer, couper sur une droite de 3,30 m (bloc de 0,80 m) | 4, 4, 5 modules | 0,01 à 0,03 s |
| Motif prédéfini + bloc d'angle + blocs de bout | 9 | 0,17 s |
| « Bloc du dessin… » partout sans bloc désigné : repli annoncé | 6 | 0,2 s |
| Régénération après déplacement de la courbe : même objet, 1 refaite | | 0,23 s |
| 6 refus | | messages conformes |

Total des 58 poses : 9,3 s en Python 3, 5,3 s en IronPython ; la plus longue 0,97 s.

Captures dans `travail/revue/banquette/` (hors dépôt) :
- `pinceau_bloc_angle_bouts_L.png` : banquette faite d'un bloc quelconque, avec angle et bouts ;
- `quatre_cas.png` et `quatre_cas_dessus.png` : angle arrondi, angle biseauté, bout net, quart de tour ;
- `pinceau_bloc_arrondi_L.png`, `pinceau_bloc_libre_deforme.png`, `pinceau_bloc_cercle.png` ;
- `modele_fosse_carre.png`, `bout_quart.png`, et une capture par modèle, par angle et par bout.

Journaux : `journal_py3.txt`, `journal_ipy.txt`. Je n'ai regardé moi-même que cinq captures
(les deux premières lignes ci-dessus, `pinceau_bloc_arrondi_L`, `bout_quart`, `modele_fosse_carre`,
ces deux dernières en filaire avant correction du script).

## (b) Ce qui reste

- Coupe d'onglet d'un bloc quelconque à un angle vif (il faudrait couper la géométrie du bloc sur
  la bissectrice).
- Bloc d'angle : posé tel quel, pensé pour un angle droit rentrant ; pas d'adaptation à un autre angle.
- Bloc déformé : chaque répétition est une géométrie déformée (pas une instance) dès que le
  parcours est courbe ; lourd sur de longues courbes. Blocs imbriqués dans le bloc : ignorés par le
  pinceau commun.
- Arrondi, pan coupé, quart de tour à remonter dans le pinceau commun (voir plus haut).
- Pieds de la branche `pieds-corniches` : toujours le fuseau provisoire (`gdl_banquette._pieds`).
- Lien « l'objet suit sa courbe » : fait le 31/12/2026, voir « La banquette suit sa courbe » en fin de note.
- Images de références par style : pas regardées pour caler les modèles.

## (c) Non vérifié

- **Rien n'a été manipulé à la main.** La fenêtre d'options n'a pas été ouverte : seuls sa liste
  d'onglets et ses réglages visibles ont été lus par script. Le bouton « Choisir un bloc… », le
  passage automatique sur « Bloc du dessin… », « Géométrie sélectionnée… » et l'aperçu ne sont pas
  essayés.
- Rhino 7 lui-même : l'essai IronPython tourne dans Rhino 9.
- Un bloc fait d'autre chose que des polysurfaces simples (maillages, surfaces ouvertes, blocs imbriqués).
- La régénération d'une banquette posée avant le 28/12 : essayée seulement par les réglages par
  défaut (clés absentes), pas sur un vrai objet ancien.

## (d) À essayer à la main

1. Tracer une polyligne en L (4 m puis 3 m), la sélectionner, lancer `Curiosity`, « Banquettes >
   Banquette sur une courbe > Art déco cannelée », valider sans rien toucher : banquette à angle
   arrondi et bouts nets.
2. Resélectionner la banquette, relancer `Curiosity` : « Aux angles » sur « Biseauté », « Fin de
   la courbe » sur « Quart de tour », valider.
3. Dessiner un module : une boîte de 0,80 × 0,55 × 0,42 m et un dossier, le coin arrière gauche à
   l'origine, le dossier du côté y = 0. En faire un bloc (commande `Block`, point de base à
   l'origine).
4. Sur une autre courbe : `Curiosity`, un modèle de banquette, onglet « Blocs du dessin », « Motif
   courant > Choisir un bloc… », prendre le bloc. Essayer les trois ajustements, puis « Longueur du
   motif pour un bloc » à 1 m avec « Espacer ».
5. Même chose sur une courbe libre : comparer « Déformé le long de la courbe » et « Seulement
   orienté » (réglages avancés).
6. Dessiner un bloc d'angle (origine à l'angle du mur, une aile vers −X, une aile vers +Y) et un
   bloc de bout, les désigner dans « Motif d'angle », « Motif de début », « Motif de fin ».
7. Déplacer un point de la courbe, resélectionner la banquette, relancer `Curiosity` : elle suit.

## Fichiers

| Fichier | Rôle |
|---|---|
| `rhino/banquette_plan.py` | calcul du motif prédéfini : tracé, refus, section, balayage, angles, bouts |
| `rhino/gdl_banquette.py` | courbe, fenêtre, modèles, pinceau de blocs, pose, régénération |
| `rhino/banquette_maj.py` | commande de régénération |
| `tools/test_banquette.py` | essai hors Rhino |
| `tools/rhino_revue_banquette.py`, `_ipy.py` | revue dans Rhino (Python 3, IronPython) |

Fichiers communs : aucun modifié le 28/12 (`rhino/gdl.py` porte l'entrée « Banquettes » depuis le 06/12).

## Coussins réguliers (30/12/2026)

Retour de l'éditeur : plutôt que des coussins d'assise uniques, à la forme balancée comme un
escalier, privilégier des coussins réguliers rectangulaires.

Réglage « Coussins d'assise et de dossier » (onglet Garnissage, avancé) : **Coussins rectangulaires
réguliers, séparés par un joint** (défaut de tous les modèles) ou **Garnissage continu le long de la
courbe** (l'ancien dessin). Avec lui : « Longueur visée d'un coussin » et « Joint entre deux
coussins » (1 cm). Le socle et la caisse restent continus ; l'assise, le dossier et leurs passepoils
sont découpés aux mêmes endroits.

| Endroit | Choix | Pourquoi |
|---|---|---|
| Portion droite | coussins rectangulaires, tous de la même longueur : la plus proche de la longueur visée qui tombe juste | demandé |
| Angle vif de 60° ou plus | un coussin d'angle (carré à 90°), les coussins voisins restent rectangulaires | une coupe d'onglet ferait deux coussins en pointe de part et d'autre de l'angle |
| Angle plus ouvert (pan coupé) | joint coupé d'onglet, sans coussin d'angle | un coussin d'angle n'y serait qu'un coin de quelques centimètres |
| Angle arrondi (arc plus serré que la profondeur) | un seul coussin d'angle sur tout l'arc | c'est le découpage de l'arc en parts qui donnait l'éventail |
| Arc ample, courbe libre | coussins égaux à joints rayonnants, donc légèrement trapézoïdaux et suivant la courbe | des rectangles posés en facettes ouvriraient un joint en coin et décolleraient du mur |

Dans chaque coussin, le motif (cannelures, capitonnage) tombe sur un nombre entier ; le motif
« coussins séparés par des coutures » devient lisse, le joint remplaçant la couture.

Ce qui change par modèle, pour une banquette neuve (longueur visée) : Brasserie capitonnée 0,64 m,
Art déco cannelée 0,66 m, Japandi 0,75 m, Fer à cheval 0,72 m, Fosse de conversation 0,85 m, Dossier
haut 0,60 m, Vague 0,60 m. Angles des modèles inchangés.

Une banquette déjà posée n'a pas ce réglage enregistré : elle se régénère en garnissage continu, et
sa fenêtre s'ouvre sur « continu ».

Vérifié hors Rhino seulement : `python3 tools/test_banquette_coussins.py` (droite, L, U, arc, droite
+ arc, carré fermé ; 720 cas : volumes fermés, coussins droits rectangulaires et de même longueur par
portion droite) et `tools/test_banquette.py` (1 680 cas, inchangé). **Rien n'est vu dans Rhino** :
ni la pose, ni la fenêtre, ni la régénération d'une ancienne banquette. Les sept vignettes
`rhino/vignettes/banquette_*.jpg` montrent encore l'ancien dessin (elles se font dans Rhino).

## Blocs sources : empreinte et mise à jour (30/12/2026)

Question de départ : si on dessine une banquette à partir d'un bloc et qu'on modifie le bloc, la
banquette se met-elle à jour ? Avant le 30/12 (d'après le code, pas essayé dans Rhino) :

| Après un BlockEdit du bloc source | Bloc posé tel quel (droite, « seulement orienté », angle, bouts) | Bloc déformé le long d'une courbe |
|---|---|---|
| Sans rien faire | la forme suit (ce sont des instances du bloc), mais le nombre, le pas, l'étirement et la place laissée à l'angle restent ceux de l'ancienne boîte : trous ou chevauchements si la longueur a changé | rien ne bouge : ce sont des copies déformées |
| Rouvrir les options et valider | refaite juste | refaite juste |
| `CuriosityRegenerer` | rien (il ne traitait que l'escalier et le garde-corps liés à leur courbe) | rien |

Maintenant : la banquette écrit dans son texte utilisateur « Curiosity blocs » l'empreinte de chaque
bloc qu'elle utilise vraiment (nombre d'objets, boîte, somme de contrôle des points, des couleurs et
des blocs imbriqués). `rhino/gdl_bloc_source.py` (nouveau, commun) compare et refait :

- `gdl_bloc_source.mettre_a_jour(doc, ids=None, bavard=True)` : refait, tous réglages gardés, les
  objets dont un bloc n'a plus l'empreinte de la pose ; dit « rien n'a changé » sinon ; si un bloc a
  disparu du fichier, ne touche à rien et le dit. Rend `refaits`, `a_jour`, `disparus`, `refus`,
  `phrases`, `phrase`.
- Fenêtre d'options : `gdl_banquette.mettre_a_jour_blocs(objet=None, doc=None)` (même résultat) et
  `gdl_banquette.etat_blocs(objet, doc=None)` → `{rôle: inchangé | modifié | disparu | inconnu}`.
- `CuriosityRegenerer` : `rhino/gdl_lien_maj.py` appelle `mettre_a_jour(doc)` après les courbes.
- Script : `curiosity.mettre_a_jour(objet=None)`.

Une banquette posée avant ce suivi n'a pas d'empreinte : elle est refaite une fois « par précaution ».
Pour brancher un autre générateur : une ligne dans `GENERATEURS`, `ROLES_BLOCS`,
`refaire_blocs(doc, obj)` et l'écriture de l'empreinte dans son `texte_utilisateur`. Le garde-corps, la
moulure et le mur-rideau passent par `blocs_sources` (voir l'en-tête de `gdl_bloc_source.py`).

Vérifié hors Rhino : `python3 tools/test_bloc_source.py` (empreinte, « rien n'a changé », bloc
retouché sans changer de boîte, bloc disparu). **Pas vu dans Rhino** : la lecture d'un vrai bloc,
l'écriture de l'empreinte à la pose, la régénération, `CuriosityRegenerer`.

## La banquette suit sa courbe (31/12/2026)

Lien commun `rhino/gdl_lien.py` (`"BANQUETTE"` dans `GENERATEURS`, `gdl_banquette.regenerer_lien`). Tirer un point,
déplacer, tourner, agrandir la courbe : la banquette est refaite avec ses réglages, son bloc et son identifiant.

| Cas | Ce qui se passe |
|---|---|
| **Côté du mur** | L'assise reste du même côté. Courbe retournée (`Flip`) : elle ne bouge pas (réglage interne `sens`). Miroir : l'assise passe au miroir avec la courbe. Courbe fermée qu'on ouvre, ou l'inverse : l'assise reste où elle était. |
| Miroir de la courbe **seule** | Reconnu si aucun sommet n'est resté en place. Sinon c'est une déformation : l'assise garde son côté par rapport au sens de la courbe. Une droite passée seule au miroir ne se distingue pas d'un déplacement. |
| **Nombre de coussins, de motifs** | Recalculé. La banquette n'a pas de réglage propre à une travée : motif courant, angle, début, fin et leurs blocs sont des règles pour toute la courbe. Rien n'est donc perdu quand le nombre change ; un angle ajouté reçoit le motif d'angle. |
| Forme impossible | La banquette reste telle quelle, une ligne dit pourquoi ; elle se refait quand la courbe redevient bonne. |
| Banquette déplacée seule | Elle reste où on l'a mise, puis revient sur sa courbe au changement suivant (comme le garde-corps). |
| Deux banquettes sur une courbe | Toutes deux refaites. |
| **Courbe et banquette copiées ensemble** | La copie reste liée à la courbe **d'origine** : la courbe copiée ne pilote rien, et au prochain changement de la courbe d'origine la copie vient se poser sur la première. Limite du socle, commune à tous les outils (`docs/socle-courbe.md`). |
| Courbe effacée | La banquette reste. |
| Banquette d'avant | Elle ne bouge pas ; elle reçoit le lien quand on valide ses options, si sa courbe existe encore. |
| **Coussins de l'outil Coussins posés dessus** | Ils ne bougent pas : ils ne suivent que leur forme de départ. Après un changement de la banquette ils peuvent flotter ou s'y enfoncer ; les refaire par leurs options. Les coussins du réglage « Coussins posés » font partie de la banquette et suivent. |

Un seul Ctrl+Z rend la courbe et la banquette, un seul Ctrl+Maj+Z les refait : tenu par le socle, vérifié par
`tools/test_lien_annuler.py banquette`. Tirée, une banquette est identique à une pose neuve avec les mêmes réglages.

Temps, Rhino 9.2, Python 3 : de 0,02 à 0,53 s par changement selon le modèle (U de 9 à 11 m) ; courbe libre de 7 m : 0,26 s.
Essais : `tools/test_banquette_suit.py` (hors de Rhino) et `tools/rhino_essai_banquette_suit.py` (dans Rhino).
