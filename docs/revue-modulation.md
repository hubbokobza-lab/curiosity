Note historique du 05/12/2026.

# Revue de la branche modulation (05/12/2026, soir)

Consigne : `CONSIGNE-REVUE.md`. Nouveautés en pause (vue patch), on fiabilise.
Fusion de main : `31f4b5d` (conflit `gdl/library.py` : cache `has_3d` de main gardé, la règle des
lisses de garde-corps « script maître seul » passe dans `has_3d`). Corrections : `0e923dc`.
Essais dans Rhino 9 (Python 3.13, document « Untitled » partagé, verrou pris de 21 h 12 à 21 h 21,
piloté par Almond et la ligne de commande). Tout ce qui a été posé a été retiré
(11 objets avant, 11 après, aucune définition restante). Captures : `travail/revue/modulation/`.

**Deuxième passe (22 h 45).**
- Fusions et reprises :
  - fusion de garde-corps, `ace0d7e` : 918f5fd, c5232d3, 4002f1a, et f7baccd, qui reprend la partie
    gdl_repartition de dispositions 44b9ce6 ;
  - dispositions 110b08c reprise en `835b3ed` ;
  - garde-corps d936286 reprise en `1d20246`.
- Point 8 de la revue corrigé (`ace0d7e`, puis `a68226e`).
- Vérifié dans Rhino 9 entre 22 h 33 et 22 h 44, verrou tenu, document propre : 144 objets avant,
  144 après.

## Quel moteur est branché aujourd'hui

- **Fenêtre** : la vue **liste** (premier modèle, `gdl_modulation.py` + `gdl_modulation_fenetre.py`).
  C'est ce qu'Hubert voit en cochant « Activer la modulation ».
- **Pose** : `gdl_modulation.loi()` lit les deux formats. Un réglage version 2 (patch, `gdl_patch.py`)
  est calculé par le moteur patch, tout autre réglage par le premier modèle.
- **Vue patch** (`gdl_patch_fenetre.py`) : **masquée**. Le bouton « Essayer la vue patch » n'apparaît
  qu'avec la variable d'environnement `CURIOSITY_PATCH=1`. Un réglage déjà enregistré en patch s'ouvre
  quand même en patch, pour ne pas le perdre.
- **Code mort** : la classe `_Info` (onglet explicatif des objets seuls), retirée. Le reste sert
  toujours :
  - `depuis_loi` convertit l'ancien onglet Variation ;
  - `depuis_v1` sert au bouton patch masqué ;
  - `gdl_patch` calcule les réglages en patch.

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Vérifié |
|---|---|---|
| Un objet seul avait un onglet Modulation sans effet | Onglet seulement dans les générateurs (`0e923dc`) | À l'écran : la fenêtre « Table rectangulaire 01 » n'a pas l'onglet (`objet_seul_sans_onglet.jpg`) |
| Onglet laissé tel quel : la valeur `modulation` changeait les réglages enregistrés et écrivait un texte utilisateur | Valeur retirée tant qu'elle est vide et inactive ; texte « Modulation » seulement si elle est active (`0e923dc`) | Rhino : même définition `GARDE-CORPS_6058801f09` avec ou sans l'onglet, 87 pièces, même boîte, pas de texte utilisateur |
| Temps de pose | Rien à corriger | Rhino : 1,2 s sur la branche, 1,5 s sur la branche garde-corps (bibliothèque déjà chargée) ; même nombre de pièces (87) et même boîte |
| Amplitude énorme : échelle négative (pièce retournée sous le sol) ou démesurée | Garde-fous : échelles de 0,05 à 20, décalage vertical de −10 à 10 m, rotation bornée, valeur infinie ramenée au neutre (`0e923dc`) | Rhino, profondeur ±1 000 000 sur l'échelle en z : poteaux de 0,05 à 20 m, point le plus bas à 0,000 m |
| Pièce poussée sous le sol par un décalage négatif | Décalage vertical négatif ramené à 0 dans le garde-corps (`0e923dc`) | Rhino, −50 m sur les barreaux : point le plus bas à 0,000 m |
| Hauteur modulée du garde-corps sans limite haute (et 5 cm en bas) | Bornée de 0,3 à 3 m, comme le réglage « Hauteur » (`0e923dc`) | Rhino, patch avec atténuation 1 000 : poteaux de 0,30 à 3,00 m |
| Aucun message quand une valeur est bornée | La ligne de commande affiche « Modulation : valeurs trop fortes ramenées dans les limites (échelle en z : 80) », une fois par réglage et non à chaque aperçu (`0e923dc`) | Rhino : message vu pour les 3 cas |
| LFO sinus à fréquence nulle : il oscillait quand même (`gdl_repartition.evaluer` lit 0 période comme 1) | Le sinus est calculé dans `gdl_modulation` ; le fichier commun n'est pas touché (`0e923dc`) | Test unitaire ; Rhino : poteaux tous à 1,000 m |
| Vue patch visible alors qu'elle n'est pas finie | Bouton masqué (`0e923dc`) | À l'écran : onglet Modulation du garde-corps en liste, sans bouton patch (`onglet_garde_corps.jpg`) |

Fichiers communs touchés :
- `rhino/gdl_core.py` : seulement les deux ajouts de cette branche (`ask_options` accepte un onglet
  absent ; `_tag` n'écrit le texte « Modulation » que si elle est active). Les autres branches n'ont
  rien à reprendre, car ces lignes n'existent que sur `modulation`.
- `gdl/library.py` : seulement la résolution du conflit de fusion.

| Poteaux modulés en « Échelle en z » : la main courante restait à 1 m, des poteaux la dépassaient (0,59 à 1,42 m) | Sur un garde-corps, « Échelle », « Échelle en z », « Décalage vertical » et ZZYZX sortent des cibles des poteaux, barreaux et panneaux. Seule la prise « Garde-corps · Hauteur » fait varier la hauteur, et tout suit. Un réglage ancien qui les vise est ignoré, avec le message « … ignoré(e)s dans un garde-corps ; la hauteur se module par la prise « Garde-corps · Hauteur » » (`ace0d7e`) | Rhino : les cibles proposées n'ont plus ces paramètres ; échelle en z énorme ignorée (poteaux à 1,000 m), message vu |
| Bug introduit par cette correction : la boucle des réglages ignorés écrasait la clé du bloc, et tous les poteaux sortaient à 1,1 m alors que la main courante ondulait | Variable renommée (`a68226e`) | Rhino, réglage d'essai complet : poteaux de 0,59 à 1,42 m, main courante de 0,55 à 1,42 m, barreaux et teintes qui suivent (`travail/modulation_py3.png`) |
| Règle commune d936286 (champs grisés par « Aucune variation ») | Reprise ; l'onglet Modulation n'est pas concerné (son premier champ n'est pas un choix) | Rhino : aucun onglet du garde-corps n'est grisable par cette règle ; Modulation reste actif |

Tests unitaires ajoutés (`tools/test_modulation.py`) : amplitude ±10⁶, fréquence nulle, formule
infinie, couleur d'une valeur infinie, hauteur négative ou énorme, échelle négative dans le patch.

## (b) Défauts trouvés et non corrigés

1. **Faible : nom du bloc différent de la branche garde-corps** à géométrie égale : l'onglet Variation a disparu des réglages, et le nom dépend aussi
   de la version du générateur (c5232d3). Un garde-corps posé
   avec la branche garde-corps seule aura une nouvelle définition à sa prochaine modification. Rien ne
   change à l'écran.
2. **Faible : paramètres GDL modulés non bornés.** Les dimensions d'un composant (A, B, ZZYZX…) ne
   suivent que les min et max du lien. Une profondeur énorme donne un composant énorme, sans message.
3. **Interface : le message des valeurs bornées n'apparaît que dans la ligne de commande,** pas dans
   la fenêtre.

## (c) Ce que je n'ai PAS pu vérifier

- **Incident (22 h 00)** : un essai Rhino est parti sans verrou. J'ai voulu reprendre un verrou
  garde-corps de plus de 15 minutes ; l'écriture a été refusée, mais l'appel Almond, lancé en même
  temps, a tourné. Il n'a rien laissé dans le document (141 objets avant, 141 après), et c'est lui
  qui a révélé le bug des poteaux. Ensuite, le verrou n'a été pris que quand le fichier était absent.

- **Les gestes à la souris dans l'onglet** : ajouter ou retirer un module, ouvrir les listes
  déroulantes, brancher un module. Les listes ne s'ouvrent pas quand on pilote Rhino en arrière-plan.
- **L'annulation (Ctrl+Z)** après la pose d'un garde-corps modulé.
- **IronPython et Rhino 7** pour cette série de corrections. IronPython avait été vérifié avant
  (scénario patch, mêmes valeurs) ; ici, seulement la vérification de syntaxe Python 2.7.
- **La revue visuelle sous plusieurs angles :** une seule capture par cas, vue en perspective
  (`revue_modulation_py3.png`). Je n'ai pas regardé en détail les pièces en double, les faces ou les
  solides : ils viennent du générateur garde-corps, revu par sa propre branche.
- **Le mur-rideau, les dispositions et la cuisine** ne sont pas branchés à la modulation : rien à
  vérifier.

## (d) Tests pour Hubert

1. **Rien ne change sans la modulation.** Poser un garde-corps comme d'habitude, ouvrir l'onglet
   Modulation sans rien cocher, puis OK. On doit voir le même garde-corps qu'avant, sans attente
   supplémentaire, et aucune ligne « Modulation » dans les attributs utilisateur de l'objet.
2. **Hauteur qui ondule.** Dans les options du garde-corps, onglet Modulation : cocher « Activer la
   modulation », choisir « LFO (oscillation) » dans « Ajouter un module… », puis « Brancher un module ».
   Choisir LFO 1 → « Garde-corps » → « Hauteur (m) », profondeur 0,3. L'aperçu doit montrer des poteaux de 0,7 à 1,3 m, avec la main
   courante, les barreaux et les panneaux qui suivent.
3. **Valeur extrême.** Dans l'essai 2, mettre la profondeur à 100, puis OK. Le garde-corps reste
   entre 0,3 et 3 m de haut, rien ne passe sous le sol, et la ligne de commande affiche
   « Modulation : valeurs trop fortes ramenées dans les limites (hauteur : …) ».
4. **Fréquence nulle.** Dans l'essai 2, mettre « Périodes » du LFO à 0. Tous les poteaux ont la même
   hauteur, sans erreur.
5. **Plus d'échelle en z pour les poteaux.** Dans « Brancher un module », choisir « Poteaux » : la
   liste des paramètres ne propose ni « Échelle », ni « Échelle en z », ni « Décalage vertical ».
   La hauteur se règle par « Garde-corps » → « Hauteur (m) ».
6. **Objet seul.** Poser une table (ou tout objet de la bibliothèque) et ouvrir ses options : pas
   d'onglet Modulation.
7. **Annulation.** Après l'essai 2, faire Ctrl+Z une fois. Le garde-corps modulé disparaît en entier,
   et il ne reste aucun bloc « Curiosity teinte … » dans le gestionnaire de blocs (à purger sinon).
