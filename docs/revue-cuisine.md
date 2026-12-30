Note historique du 05/12/2026.

# Revue de la branche cuisine (05/12/2026, soir)

Consigne : `CONSIGNE-REVUE.md`. Branche à jour de `origin/main` (fusion e92e289 : conflits dans
`gdl/interp.py` et `gdl/library.py` résolus en gardant les deux côtés ; les 23 meubles de cuisine
restent dans la bibliothèque, 791 objets en tout).

**Revue à l'écran : faite le 05/12 de 22 h 00 à 22 h 22**, après l'accord d'Hubert pour Almond, dans
Rhino 9, sur un calque à part, loin des objets du document. Neuf cuisines ont été posées par
`tools/revue_cuisine_rhino.py` : I, L, U, L à gauche sans hauts, L de 45 cm de profondeur, I de
1 m, L de 1,40 × 1,20 m, mur de 0,80 m et U étroit de 1,60 m. Le script a contrôlé la géométrie et
pris 27 captures dans `travail/revue/cuisine/`. Tout a ensuite été effacé du document (calque, 9
cuisines, 18 éléments), et le verrou a été rendu. Premier calcul : 270 à 470 s, dont le chargement
de la bibliothèque. Les suivants prennent de 2 à 27 s.

Vu à l'écran (captures L, U, mur de 0,80 m, L de 45 cm) : plan de travail continu qui tourne aux
angles (un seul morceau, sans doublon), crédence alignée, façades et poignées côté pièce, socle au
sol, aucun solide ouvert ni invalide, aucun meuble du mauvais côté ni enterré.

## (a) Défauts trouvés et corrigés

| Défaut | Commit | Vérifié comment |
|---|---|---|
| Meuble d'angle sans la place : sur un mur plus court que le meuble d'angle (1 m), il dépassait du bout du tracé ; dans un U étroit (fond < 2 m), les deux meubles d'angle se chevauchaient. Aucun message. Le coin est maintenant laissé vide (les modules s'arrêtent à la profondeur du mur voisin, le plan de travail le recouvre) et le plan l'écrit en rouge. | 2b422e7 | tests unitaires (`tools/test_cuisine.py`) |
| Plan de travail absent sur le meuble d'angle quand le tronçon voisin est vide (mur de 1 m exactement) ; plan de travail « dans le vide » quand rien n'est posé. | 2b422e7 | tests unitaires |
| « Profondeur des meubles bas » ne changeait que le plan de travail : les meubles Archicad restaient à 0,63 m, le plan de travail ne les couvrait plus. La profondeur passe maintenant par `corpusDepth`. | f6f202c | interpréteur hors Rhino : 0,38 → meuble de 0,43 m façade comprise |
| « Hauteur des meubles bas » : les meubles Archicad ne la suivent pas (leurs façades restent à 0,90 m sans le script des paramètres d'Archicad). Le réglage passe en avancé, libellé « (meubles Archicad : 90 cm fixes) ». | f6f202c | interpréteur hors Rhino |
| « Choisir un bloc… » : macOS ajoutait « Remplissage automatique » au menu (le curseur restait dans un champ texte). Le curseur est retiré avant d'ouvrir le menu. **Fichier commun `gdl_fenetre.py`.** | 0d93012 | **pas à l'écran** (voir c) |
| Hotte de 90 cm et évier de 81 cm dans des cases de 60 : ils débordaient sur les armoires et meubles voisins (hotte : 15 cm de chaque côté, 15 cm au-delà du bout du tracé). L'électroménager proposé reçoit maintenant la largeur de sa case (paramètre A). | 9f8cbfd | **vu dans Rhino** (2e passage : hotte 0,52 m et évier 0,60 m dans leur case) |
| Armoire murale de 40 cm sortie à 56 cm (largeur minimale du meuble Archicad) : chevauchait l'armoire d'angle. Un meuble plus large que sa case est maintenant réduit en largeur. | 9f8cbfd | voir plus bas |
| Profondeur réduite : le meuble d'angle bas (60 cm) et la hotte (50 cm) ne suivaient pas et dépassaient du plan de travail au coin. Ils la suivent maintenant (corpusDepthLeft/Right, B). | 84879a6 | **vu dans Rhino** (L de 45 cm : meubles droits et d'angle à 0,45 m) |
| À 45 cm, évier, plaques et lave-vaisselle (56 à 60 cm de profondeur) centrés dans leur case traversaient le mur de 5 à 8 cm. Un élément plus profond que sa case est maintenant posé dos au mur, et la profondeur réglable commence à 55 cm (libellé « 55 cm au moins : électroménager standard »). | 0e1812f | **vu le défaut dans Rhino** ; correction pas revue à l'écran |
| Armoire murale de 40 cm : revue à l'écran, elle fait bien 0,40 m et ne chevauche plus l'armoire d'angle. | 9f8cbfd | **vu dans Rhino** (L de 1,40 × 1,20 m) |
| Correctifs communs repris : fenêtre d'options et onglet Variation 4e1642b ← garde-corps d936286 ; options et sélecteur 6e52c38 ← catalogue a513624 ; TUBE 50458b1 ← catalogue 4b6f67d ; menu « Choisir un bloc… » plus clair et graphe de loi 27a7470 ← dispositions 110b08c, libellés de loi 938a8f9 ← dispositions 44b9ce6 ; fenêtre d'options (aperçu de largeur fixe) 38a98fa ← garde-corps 122eb81 ; `le_long` aux angles vifs b8dd752 ← garde-corps 918f5fd (la cuisine n'utilise pas `le_long` ; détection des coins L et U inchangée, tests). | 38a98fa, b8dd752 | tests unitaires |

Corrigés plus tôt dans la journée (déjà décrits dans `docs/cuisine.md`) : façades des meubles absentes
(GLOB_SCRIPT_TYPE, 0daa07c), fenêtres qui plantaient Rhino sous Python 3 (725fdf3), dépassement d'un
tronçon signalé (35495af), largeur choisie annulée par le recalcul.

## (b) Défauts trouvés et non corrigés

| Défaut | Gravité |
|---|---|
| Hauteur des meubles bas fixe à 90 cm avec les meubles Archicad (voir a). Avec des blocs à soi, le réglage marche. | moyenne |
| Tracé dessiné en courbe libre : chaque sommet du découpage peut devenir un « coin en biais » (les modules s'arrêtent avant). Non essayé. | moyenne, à vérifier |
| Captures « face » du U et du U étroit prises de dos : la caméra suit le premier mur, qui est un retour. Il faut regarder les vues « dessus ». | faible (outil de revue) |
| U par défaut sans lave-vaisselle (l'évier est posé seul sur le premier mur de 1,40 m). | faible |
| Coin « serré » laissé vide : pas de meuble d'angle plus petit proposé. | faible |

## (c) Ce que je n'ai PAS pu vérifier

- La pose « dos au mur » de l'électroménager trop profond et la borne de 55 cm : faites après le
  deuxième passage à l'écran (22 h 47 – 22 h 51), vérifiées par les tests seulement.
- Le mur de 0,80 m (coin « serré ») : la capture de face est prise de profil et ne montre pas bien le
  coin laissé vide. Le contrôle géométrique ne signale rien.
- Le nettoyage d'un premier passage, interrompu par une erreur de mon script : il a peut-être laissé
  dans le document d'Hubert quelques définitions « Curiosity élément … » sans aucun objet posé.
  _Purge les retire.
- Le correctif « Remplissage automatique » (0d93012) : il faut un vrai clic de souris sur
  « Choisir un bloc… » après avoir cliqué dans un champ de la fenêtre.
- Changer un module par clic dans le plan puis Annuler : lu dans le code seulement. La fenêtre du
  module travaille sur une copie ; Annuler ferme sans rien changer au plan.
- Ctrl+Z après la pose d'une cuisine.
- Rhino 7 (IronPython 2.7) : seulement `tools/verif_py27.py`.

## (d) Tests pour Hubert

1. **Revue automatique.** Dans un document neuf, en mètres ou en centimètres : `-RunPythonScript`,
   puis le chemin de `tools/revue_cuisine_rhino.py`. Attendre (premier calcul long : chargement de la
   bibliothèque). On doit voir 7 cuisines alignées à y = −800 m, sur le calque REVUE_CUISINE, et le
   rapport `cache/rapport_revue_cuisine.txt` sans ligne « CHEVAUCHEMENT », « MAUVAIS CÔTÉ »,
   « ENTERRÉ », « TRAVERSE », « EN DOUBLE » ni « ÉLÉMENT VIDE ». Les captures sont dans
   `travail/revue/cuisine/`.
2. **Cuisine en L.** Dessiner une polyligne de 3,60 m puis 2,40 m (coin à droite). Lancer la cuisine,
   OK. On doit voir : un meuble d'angle bas et haut, un plan de travail d'un seul tenant qui tourne
   au coin, des façades côté pièce, le socle au sol.
3. **Mur trop court.** Polyligne de 0,80 m puis 2 m. Ouvrir la cuisine : le plan affiche en rouge
   « Coin 1 : mur trop court pour le meuble d'angle… ». Après OK, rien ne dépasse du bout du tracé
   de 0,80 m.
4. **Menu « Choisir un bloc… ».** Dans la fenêtre de la cuisine, cliquer dans un champ (Épaisseur du
   plan de travail), puis cliquer « Choisir un bloc… » (onglet Meubles). Le menu ne doit montrer que
   les meubles proposés (celui en place coché), « Autre objet de la bibliothèque… », « Bloc de ce
   fichier Rhino », « Géométrie à désigner dans le modèle (après OK)… », sans « Remplissage
   automatique ».
5. **Profondeur.** Onglet Dimensions : la profondeur ne descend pas sous 55 cm. La régler à 70 cm,
   OK. Les meubles bas, le meuble d'angle et le plan de travail ont la même profondeur (le plan
   déborde de 2 cm devant). L'évier, les plaques et le lave-vaisselle touchent le mur sans le
   traverser.
6. **Clic dans le plan puis Annuler.** Cliquer un meuble bas dans le plan, changer sa largeur,
   Annuler : le plan ne change pas. Recommencer avec OK : le module change et porte un point bleu
   (épinglé).
