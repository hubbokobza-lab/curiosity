Note historique du 05/12/2026.

# Revue de la branche `poignees` (5 décembre 2026)

Prototype : les poignées roses d'Archicad (HOTSPOT éditables du script GDL) deviennent des
poignées Rhino. On sélectionne un objet Curiosity, on lance `CuriosityPoignees`, on tire une
poignée : le paramètre change et l'objet est reconstruit.

Cette revue n'ajoute aucune fonction. Elle cherche seulement à fiabiliser le prototype.

**Ce qui a été vérifié, et comment.** Tout a été vérifié hors Rhino, avec l'interpréteur Python.
Le verrou de Rhino est resté pris par d'autres branches pendant toute la revue : rien n'a été
regardé à l'écran ce soir. Ce qui ne pouvait se voir que dans Rhino est rangé dans la partie (c).

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Commit |
|---|---|---|
| La branche avait 25 commits de retard sur main. Les deux conflits étaient dans `gdl/interp.py` (liste `IGNORED`, `run_2d`). | Fusion. `run_2d` reprend désormais l'initialisation de `run_part` : contexte hôte, style de texte, `garray_of` sur les valeurs. Sans cela, un script 2D appelant TEXT ou une globale d'hôte aurait échoué. **Fichier commun :** à signaler aux autres branches. | `6dce8e6` |
| Certaines poignées étaient **fausses** : les tirer donnait une valeur sans rapport avec le geste. Exemples : Canapé 01, 9 poignées sur 22 (hauteur d'assise du milieu, coin A/B, pieds) ; Armoire 01, la poignée qui règle l'ouverture des portes (angle). | Contrôle `verifier()` dans `gdl/poignees.py`. Lue à sa propre position, une poignée juste doit redonner la valeur actuelle de son paramètre, à 1 mm ou 0,5° près ; sinon elle est écartée. La commande le dit (« N poignée(s) écartée(s)… : legheight, … »). Si plus aucune poignée n'est utilisable, elle répond « n'a pas de poignée utilisable ; régler ses dimensions dans la fenêtre d'options » au lieu d'afficher des points sans effet. Test ajouté dans `tools/test_poignees.py` : sur le Canapé 01, chaque poignée gardée, tirée de 10 cm, est reconstruite exactement là où on l'a lâchée. | `85e2d98` |
| Annulation : la reconstruction et l'écriture des nouvelles positions de poignées se faisaient en deux temps, dont un hors de l'enregistrement d'annulation. | Les deux sont réunies dans un seul enregistrement « Curiosity : poignée ». **Effet attendu, non vérifié dans Rhino** : un Ctrl+Z annule tout le glissement. Voir (c). | `85e2d98` |
| Le plugin se chargeait au démarrage de Rhino (`LoadTime = AtStartup`), y compris chez qui ne se sert pas des poignées. | Retiré : Curiosity se charge comme sur main, à la première commande. Conséquence : dans un fichier rouvert, les poignées ne reviennent qu'après la première commande Curiosity. | `da2734e` |

**Rien ne change pour qui n'utilise pas les poignées.** J'ai généré 300 objets tirés au hasard
avec le code de main puis avec celui de la branche : la géométrie est **identique pour les 300**,
avec les mêmes erreurs et le même temps (460 s contre 452 s).

Dans Rhino, les changements ne s'activent que dans deux cas :
- l'objet porte le texte utilisateur `GDL_POIGNEES`, écrit seulement par `CuriosityPoignees` ;
- la reconstruction d'un objet efface ce texte, ce qui ne fait rien s'il est absent.

### Les 5 objets courants (+ la table), vérifiés hors Rhino

Méthode : chaque poignée est tirée de 10 cm (ou de 15°), l'objet est reconstruit, puis on mesure
l'écart entre la poignée reconstruite et le point lâché.

| Objet | Poignées utilisables | Écartées | Résultat |
|---|---|---|---|
| Table rectangulaire 01 | A, B, coin A+B, hauteur | 0 | juste (écart 0) |
| Chaise 1 | hauteur (×2), hauteur d'assise (×2) | 0 | juste (écart 0) |
| Armoire 01 | A, B, hauteur, coins, hauteur des pieds, position de la poignée de porte | ouverture de porte (angle) ; poignée de porte en double | le reste est juste (écart 0) |
| Lit double 01 | A, B, coin, hauteur du cadre, du matelas, de la tête de lit, hauteur | 0 | juste (écart 0) |
| Canapé 01 | A, B, hauteur d'assise (côtés), dossiers, hauteur | 9 sur 22 | le reste est juste (écart 0) |
| Lampe de bureau 01 | A, hauteur | 0 | juste (écart 0) |

## (b) Défauts trouvés et non corrigés

- **Pas d'aperçu pendant le glissement** (gravité moyenne). On ne voit qu'un trait pointillé ;
  l'objet se reconstruit au lâcher, ce qui prend 1 à 2 s.
- **Poignées écartées** (gravité faible). Le Canapé 01 perd sa hauteur d'assise du milieu et la
  hauteur de ses pieds, l'Armoire 01 l'ouverture de ses portes. Ces paramètres restent réglables
  dans la fenêtre d'options. Les scripts GDL de ces objets placent ces poignées autrement que par
  le simple triplet base / mobile / référence ; les suivre serait une extension.
- **Prise qui porte deux paramètres** (gravité faible). Exemples : un coin haut d'armoire porte A
  et la hauteur ; la poutre courbe porte le rayon et l'angle. Tirer en diagonale change les deux,
  comme dans Archicad, mais sans le choix qu'Archicad propose.
- **Paramètres tableau** (`param[i]`) : ignorés. **Objets sans poignée déclarée** (Table ronde) :
  seulement la poignée de hauteur ajoutée par défaut.
- **Pas de F10.** Les poignées ne s'allument que par `CuriosityPoignees`, pas par F10 (PointsOn).

## (c) Ce que je n'ai pas pu vérifier

Le verrou `rhino.lock` est resté pris toute la soirée (garde-corps, puis cuisine). Je l'ai
obtenu à 23 h 08, mais la séance a échoué, **par ma faute**. Mon script de test a ouvert un
document neuf, écrit au format Rhino 8 : Rhino 9 a affiché l'alerte « fichier d'une version
précédente » et attend un clic. Mon script s'est arrêté avant de poser quoi que ce soit, puisque le
document actif n'était pas le sien, et le document non enregistré n'a pas été touché. Mais Rhino est
resté bloqué sur cette alerte, ce qui explique pourquoi les scripts suivants (`rhinocode`, Almond)
ne s'exécutaient plus. Verrou rendu. Pour la prochaine séance, il faut écrire le document de test au
format de la version en cours (`File3dm.Write(chemin, 0)`) ou le créer avec `_-New`. **Rien de cette
revue n'a été vu à l'écran.** Le 4 décembre, dans Rhino 9, par script et sans souris, j'avais
constaté :
- l'affichage des 4 poignées de la table, même tournée ;
- les glissements simulés par script (coin, hauteur, A), avec reconstruction en un seul bloc et
  suppression de l'ancienne définition.

Non vérifié, ni le 4 ni ce soir :
1. **Un vrai glissement à la souris** (les glissements n'ont été que simulés par script).
2. **Ctrl+Z en une fois** après un glissement. La correction `85e2d98` vise ce comportement, mais
   l'annulation n'a jamais été constatée.
3. **Échap pendant le glissement.** Rhino ne devrait pas appeler la reconstruction ; à voir.
4. **Pas d'ancien bloc laissé dessous**, constaté le 4 décembre sur la table seulement : pas
   revérifié après la fusion de main, ni sur les 5 autres objets.
5. **Les messages de la commande** (poignées écartées, aucune poignée) dans la ligne de commande
   de Rhino : vérifiés en Python, jamais lus dans Rhino.
6. **Rhino 7 / Rhino 8.** Seul Rhino 9 a été essayé ; la compatibilité Python 2.7 n'est contrôlée
   que par `tools/verif_py27.py`.
7. **La revue visuelle des objets eux-mêmes** (pièces doubles, faces manquantes…). Elle n'est pas
   propre à cette branche, qui ne change pas leur géométrie (300/300 identiques à main).

## (d) Tests pour Hubert

Préparation :
- Dans le dossier de la branche, compiler :
  `~/.dotnet/dotnet build plugin/Curiosity.csproj -c Release -o plugin/bin`.
- Le dossier `plugin/bin/python` doit être un lien vers la racine de la branche.
- Curiosity 0.3.0 installé a le même identifiant : le désactiver (Options › Plug-ins), puis
  glisser `plugin/bin/Curiosity.rhp` dans Rhino.
- Travailler dans un document neuf, en cm.

1. **Rien ne change sans les poignées.** Poser une Table rectangulaire 01 avec Curiosity, la
   modifier par la fenêtre d'options (A = 140 cm), puis faire Ctrl+Z.
   → Même comportement que sur main ; l'objet n'a pas de texte utilisateur `GDL_POIGNEES`
   (panneau Propriétés › Attributs utilisateur).
2. **Les poignées de la table.** Sélectionner la table, taper `CuriosityPoignees`.
   → 4 points : bout de A, bout de B, coin, centre du dessus. Ligne de commande : « poignées
   affichées sur 1 objet(s) ».
   Tirer le coin de 40 cm en diagonale (accrochage Ortho désactivé).
   → La table passe à environ 140 × 120 cm.
   - La ligne de commande affiche « A 100 -> 140 cm », puis « B … ».
   - Un `SelBlock` ou le Gestionnaire de blocs ne montre qu'**un** bloc pour cette table.
   - Les poignées se rallument.
3. **Annulation.** Juste après l'essai 2, un seul Ctrl+Z.
   → La table revient à 100 × 100 cm, en une fois. Si un 2ᵉ Ctrl+Z est nécessaire, ou si l'objet
   saute ailleurs, c'est un défaut à me signaler.
4. **Échap.** Commencer à tirer la poignée de hauteur, appuyer sur Échap avant de lâcher.
   → Rien ne change et aucune reconstruction n'a lieu (pas de message « ZZYZX … »).
5. **Poignées écartées.** Poser un Canapé 01, le sélectionner, `CuriosityPoignees`.
   → Message « 9 poignée(s) écartée(s)… : a, b, gs_seat_height, legheight ». Les poignées
   restantes fonctionnent : tirer le bout de A rallonge le canapé.
6. **Sans poignée utilisable.** Poser un objet de visualisation sans HOTSPOT (une plante, par
   exemple), `CuriosityPoignees`.
   → Message « n'a pas de poignée utilisable ; régler ses dimensions dans la fenêtre d'options »,
   et aucun point affiché. Si une poignée de hauteur apparaît, c'est la poignée ajoutée par
   défaut : elle doit fonctionner.
