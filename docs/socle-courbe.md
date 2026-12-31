Note historique du 07/12/2026, sauf la section qui suit.

## Annuler (0.5.4, 31/12/2026)

Un geste sur une courbe, un seul Ctrl+Z : la courbe et l'objet reviennent ; un seul Ctrl+Maj+Z les refait.

- **Comment.** `gdl_lien_maj.py` appelle `gdl_menuiserie.suivre_courbes` : les objets sont refaits dans un pas d'annulation à nous. La veille (`gdl_menuiserie.Veille`) l'apparie au pas de l'utilisateur ; quand il annule ou refait l'un, elle enchaîne l'autre. Le plugin ne change pas.
- **Pendant une annulation, rien n'est recalculé.** Le plugin lance le script dès qu'une courbe est remplacée, annulation comprise ; la veille, elle, sait que c'en est une, et le script s'arrête là. Un rideau de 38 s revient donc aussitôt.
- **Avant**, les objets étaient refaits sans enregistrement : après un Ctrl+Z, deux objets superposés si on avait déplacé la courbe et l'objet ensemble, et un objet seul si on remontait avant la pose.
- **Forme refusée, ou Échap** : l'objet reste entier ; Ctrl+Z ne rend que la courbe. Rien ne repart tout seul.
- **Un générateur n'a rien à faire** : ni pas d'annulation, ni coupure de l'enregistrement dans `relire_courbe`, `regenerer_lien` ou `prendre_lien`.
- **Limite** : plusieurs gestes enchaînés sans que Rhino passe au repos (une macro) comptent pour le dernier.
- **Vu dans Rhino 9 (Mac), par script**, dans un document à part, avec les vrais événements : escalier, garde-corps, îlot, tapis, coussin, rideau ; courbe tirée, courbe et objet ensemble, retour avant la pose, tout refait. L'essai appelait lui-même le script et l'enchaînement : restent à voir Ctrl+Z au clavier, le Gumball, et le plugin qui lance le script.
- **Essai** : `tools/test_lien_annuler.py` (six outils), `tools/test_fenetre_annuler.py` (la fenêtre).

## Copies (0.5.4, 31/12/2026)

La copie d'un objet garde ses textes, donc son lien : retoucher la courbe ramenait toutes les copies sur l'original.

| Ce qu'on fait | Ce qui suit la courbe |
|---|---|
| Copier l'objet seul | L'original. La copie reste où elle est, ne suit plus rien, et une ligne le dit. |
| Copier l'objet et sa courbe | Chacun la sienne. |
| Déplacer l'objet seul | Lui, comme avant : il revient sur sa courbe à la modification suivante. |
| Poser deux objets sur une courbe | Les deux. |

- **Reconnaître l'original.** À la pose, l'objet note son identifiant, sa place et des points de sa courbe (`Curiosity courbe place`). Une copie a un autre identifiant et n'est plus à cette place.
- **Reconnaître la courbe copiée.** C'est la seule du dessin qui soit la courbe d'origine, déplacée du même mouvement que l'objet, à 1 mm près. S'il y en a deux, ou aucune, la copie est détachée.
- **Quand.** La veille voit la copie au moment où on la fait, dans un pas enchaîné : un seul Ctrl+Z. Sinon, à la modification suivante de la courbe d'origine ou par `CuriosityRegenerer`.
- **Outils à part.** La fenêtre, la végétation, la disposition, le parterre et le mur-rideau reconnaissent eux-mêmes leurs copies (`gdl_lien.COPIES_A_PART`) ; le socle n'y touche pas.
- **Limites.** Dans un fichier rouvert, la veille ne tourne pas avant la première commande `Curiosity` ou la première courbe suivie retouchée : si on copie avant, puis qu'on retouche d'abord la courbe copiée, la copie ne la suit pas. Un coussin copié et tourné est détaché. Un îlot copié en symétrie aussi. Un rideau copié à une autre hauteur sans son sol aussi. Objet posé avant la 0.5.4 et déjà copié : l'original est le plus proche de la courbe.
- **Pour un générateur** : `lier` puis `gdl_lien.poser` (au lieu de `AddInstanceObject`), et au besoin `separer_copie` (en-tête de `gdl_lien.py`). La fenêtre garde sa propre règle.
- **Clé de texte.** Rhino ignore la casse : « Curiosity Courbe » (anciens outils) et « Curiosity courbe » (lien) sont la même clé. Un objet sans empreinte n'est jamais « modifié », et `CuriosityRegenerer` ne le bouge pas.
- **Essai** : `tools/test_lien_copies.py`. Vu dans Rhino 9 (Mac), par script, pour les six outils : copie seule, copie avec la courbe, un Ctrl+Z, les deux courbes tirées. À la main, rien n'est essayé.

## Moulure, corniche, pieds et cadre (0.5.4, 31/12/2026)

Lien, copies et annulation : ceux des deux sections précédentes. `rhino/gdl_suivi_courbe.py` y ajoute ce que ces quatre outils partagent.

- **Refait avec ses réglages**, sous le même identifiant, et sans laisser l'ancien bloc dans le fichier. Le résultat est celui d'une pose neuve sur la même courbe.
- **Côté de la moulure.** Il ne change pas quand on inverse le sens de la courbe, qu'on ferme ou rouvre un contour, ou qu'on tourne une courbe tracée sur un mur. En miroir avec sa courbe, la moulure est en miroir aussi.
- **Cadre.** Il prend la taille de son rectangle (format « libre ») et garde son image tant que l'orientation (paysage ou portrait) ne change pas.
- **Forme impossible.** L'objet reste, une ligne dit pourquoi ; il se refait dès que la courbe convient.
- **Objet posé avant la 0.5.4.** Il ne bouge pas. `gdl_suivi_courbe.modifier` lui donne son lien quand on valide ses options, s'il est encore à la place de sa courbe. Le cadre y passe déjà ; pour la moulure, la corniche et les pieds, `gdl.py` et `curiosity.py` appellent encore `gdl_core.edit_object`.
- **Temps, Rhino 9 (Mac), Python 3** : 0,03 à 0,16 s par geste, pour un à cinq objets.
- **Essais** : `tools/test_suivi_courbe.py` (vraie annulation, sans ouvrir Rhino, 10 s) ; dans Rhino, `tools/rhino_essai_suivi_moulures.py`.

# Socle courbe : l'objet suit sa courbe (07/12/2026)

Demande d'Hubert : « modifier à postériori ces courbes et que l'objet se mette à jour », pour tous les
générateurs (escalier, garde-corps, cuisine, banquette, mur-rideau…).

## Recommandation : un lien tenu par Curiosity, pas l'Historique de Rhino

| | Historique de Rhino | Lien Curiosity (`rhino/gdl_lien.py`) |
|---|---|---|
| Réglage de Rhino | Il faut que l'enregistrement de l'Historique soit actif. Il est **coupé** dans le Rhino 9 d'Hubert (`RecordingEnabled = False`). | Aucun. |
| Objet déplacé ou modifié à la main | Le lien est rompu (comportement de Rhino). | L'objet revient sur sa courbe à la modification suivante (vu dans Rhino). |
| Généralisation | Une commande C# par générateur (`ReplayHistory`). | Une entrée Python par générateur. |
| Blocs partagés entre objets | Mal géré (une seule géométrie par objet). | Définition propre modifiée sur place, ou définition par valeurs remplacée. |
| Fichier modifié sans le plugin, Rhino 7 | Rien n'est rejoué. | L'empreinte de la courbe le détecte ; `CuriosityRegenerer` rattrape. |
| Annuler | Natif. | Régénération hors annulation : Ctrl+Z annule la courbe, ce qui régénère l'objet. **Non vérifié** (voir Risques). |

`CuriosityEscalier` est passé au lien (commit `6f703fc`) : plus d'Historique, ni de dessin dans la commande.

## Interface de `rhino/gdl_lien.py`

- `lier(doc, attr, curve_id)` — à la pose, avant `AddInstanceObject`. Écrit sur l'objet `Curiosity courbe` (id) et `Curiosity courbe empreinte` (md5 des points de contrôle, nœuds et degré), et ajoute la courbe à l'index `doc.Strings` Curiosity/courbes_liees, que le plugin lit.
- `objets_lies(doc, curve_ids=None)` — objets liés, y compris cachés ou verrouillés.
- `etat(doc, obj, lien)` — « ok », « modifiée », « supprimée » ou « inconnu » (générateur non branché).
- `regenerer(doc, obj, crv)` — `(True, id)` ou `(False, message)`.
- `mettre_a_jour(doc, curve_ids=None)` — régénère ce qui a changé ; renvoie les comptes (régénérés, refus, orphelins).
- Pour brancher un générateur, il suffit d'une ligne dans `GENERATEURS` (id de spec → module). Le module fournit `relire_courbe(doc, crv, values) -> (values, origine)`, qui lève `Refus(message)` si l'objet est impossible, et `spec_lien(values)`. Branchés : `escalier`, `gdl_garde_corps`, `gdl_fenetre_courbe`.
- `gdl_suivi.py` fait ce travail pour les objets à plusieurs supports (végétation, disposition dans une emprise, parterre) : liens, copies, objet déplacé seul, bloc refait sur place pour que Ctrl+Z retrouve l'état d'avant.
- Un objet en plusieurs pièces qui ne porte pas `GDL_ID` se fait reconnaître par `identifiant(obj)` : le mur-rideau y rend « MUR-RIDEAU ». `etat`, `regenerer` et `mettre_a_jour` passent par elle.
- Un module qui a `prendre_lien(doc, curve_ids)` traite lui-même tous ses objets : la fenêtre s'en sert pour que la courbe la suive et que Ctrl+Z ne compte qu'un pas.
- Plugin (`plugin/Curiosity.cs`) :
  - `LienCourbes` écoute `RhinoDoc.ReplaceRhinoObject`. Si l'objet est dans l'index, il est noté, puis `gdl_lien_maj.py` tourne au premier moment libre, enregistrement d'annulation coupé.
  - La commande `CuriosityRegenerer` vérifie tout le document.
  - `rhino/gdl_core.py` n'est pas modifié.

## Résultats dans Rhino 9 (07/12, 6 h 24 – 6 h 31, par Almond)

Document sans nom de 22 464 objets (pas à moi), calque « Revue escaliers », vidé ensuite. L'écoute du plugin a été reproduite telle quelle dans Almond, car le .rhp de la branche ne se charge pas à côté du paquet installé.

- **Pose liée** : un escalier en L (17 hauteurs) et un garde-corps sur un arc (pose en 1,0 s) se posent, et l'index contient les deux courbes.
- **Courbe modifiée (Échelle)** :
  - L'escalier passe de 4,48 à 5,60 m de foulée et de 17 à 18 hauteurs, en 0,43 s ; même définition, modifiée sur place.
  - Le garde-corps prend une nouvelle définition, en 3,7 s la première fois puis 0,43 s.
  - Un seul événement par courbe.
- **Courbe rendue trop courte** (1,34 m) : refus, l'escalier reste tel quel.
- **Garde-corps déplacé à la main, puis sa courbe déplacée** : il revient sur la courbe (x = 1 200 cm, l'arc ayant été déplacé de 2 m).
- **Courbe supprimée** : `mettre_a_jour` la compte comme orpheline, et l'objet reste.
- **Coût**, document de 27 000 objets :
  - écoute : 0,0023 ms par objet remplacé (recherche dans un index de 300 courbes) ;
  - déplacer 5 000 objets : 401 ms au total, dont 4,8 ms d'écoute ;
  - vérification complète des empreintes : 0,035 s.
- **Défaut trouvé et corrigé** : le balayage Python sautait les objets cachés ou verrouillés. Il les inclut maintenant ; correction non revue dans Rhino.

## Risques et non vérifié

- **Annuler / Rétablir non testés** (à cette date ; voir la première section)**.** Ctrl+Z ne se pilote pas de l'intérieur d'Almond : `doc.Undo()` y renvoie False, et `_Undo` ne s'exécute pas.
  - Pendant la séquence, le premier escalier et sa courbe ont disparu, et je n'en ai pas établi la cause. C'est peut-être ce `_Undo` exécuté en différé.
  - À essayer par Hubert : Ctrl+Z après une modification de courbe doit ramener la courbe **et** l'objet.
- Le .rhp de la branche n'a jamais été chargé : même identifiant que le paquet installé.
- L'écoute ne tourne qu'une fois le plugin chargé, c'est-à-dire à la première commande Curiosity. Une courbe modifiée avant est rattrapée par `CuriosityRegenerer`, pas automatiquement.
- Une courbe copiée avec son objet : la copie de l'objet pointe vers la courbe d'origine. (Traité en 0.5.4, voir « Copies ».)
- Rhino 7 : non testé (syntaxe vérifiée par `tools/verif_py27.py`).

## Tests pour Hubert (plugin de la branche `escaliers`)

1. Dessiner une polyligne en L, la sélectionner, `CuriosityEscalier`, OK. Tirer un point de contrôle : l'escalier se recalcule au relâcher.
2. Ctrl+Z : la courbe **et** l'escalier reviennent. Rétablir : les deux repartent.
3. Raccourcir la courbe à 1,50 m : message « non régénéré, impossible : … trop courte … », l'escalier ne bouge pas.
4. Supprimer la courbe, puis `CuriosityRegenerer` : « … dont la courbe a été supprimée ».
