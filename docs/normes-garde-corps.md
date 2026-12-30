# Garde-corps et mur-rideau : ce que la norme change dans le dessin

État au 30/12/2026 (plugin 0.5.2). Règles : `rhino/garde_corps_normes.py` (Python pur). Fenêtre : `rhino/garde_corps_habillage.py`. Essai : `tools/test_garde_corps_normes.py`. **Vérifié par calcul, hors Rhino ; cette note ne consigne aucun essai dans Rhino.**

## Sources

| Source | Ce qui en vient |
|---|---|
| NF P01-012, édition de novembre 2024, art. 5.1.2 à 5.1.4, 5.2, 6.1, 6.2 | hauteur selon l'épaisseur, appuis, marche proche, vides, escalier |
| Code de la construction et de l'habitation, R134-59 | étages d'habitation : 1,00 m (0,80 m au-delà de 50 cm d'épaisseur) ; fenêtre dont le bas est à moins de 0,90 m |
| Arrêté du 20/04/2017, art. 7-1 ; arrêté du 24/12/2015, art. 6-1 | main courante d'escalier (ERP neufs ; parties communes d'habitation) |
| Code du travail, R4227-10 et R4224-5 | escaliers munis de rampe ou de main courante ; protection contre les chutes, sans valeur chiffrée |

Le texte de l'AFNOR n'est pas dans le dépôt et **n'a pas été consulté**. Les valeurs viennent d'un relevé interne de ses articles et de sources publiques, comparés règle par règle le 30/12/2026.

## Relecture règle par règle

Confiance : **officiel** = lu dans le texte en vigueur (code, arrêté) ; **recoupé** = au moins deux sources concordantes sur l'édition 2024 ; **une source** ; **non vérifié**. Aucune valeur de la norme ne peut être « officielle » ici.

| Règle | Dans le code | Valeur vérifiée | Sources | Confiance |
|---|---|---|---|---|
| Hauteur, étages d'habitation | 1,00 m ; 0,80 m si plus de 50 cm d'épaisseur | la même | CCH R134-59 b | officiel |
| Fenêtre d'étage, partie basse sous 0,90 m | barre d'appui et protection jusqu'à 1,00 m | la même | CCH R134-59 a | officiel |
| Main courante d'escalier, ERP neufs | de 0,80 à 1,00 m ; une seconde si le garde-corps dépasse 1,00 m | la même | arrêté du 20/04/2017, art. 7-1 | officiel |
| Main courante d'escalier, parties communes d'habitation | obligatoire ; le garde-corps peut en tenir lieu, à sa propre hauteur | la même | arrêté du 24/12/2015, art. 6-1 | officiel |
| Escalier, lieux de travail | rampe ou main courante | la même, des deux côtés à partir de 1,50 m de large (non contrôlé) | code du travail, R4227-10 | officiel |
| Hauteur selon l'épaisseur, hors habitation | 1,00 m jusqu'à 25 cm, puis 0,975, 0,95, 0,925, 0,90, 0,85 par tranche de 5 cm ; 0,80 m au-delà de 50 cm | la même ; un renvoi « (b) » sur 0,85 et 0,80 m n'est expliqué nulle part | relevé interne, A, D, E | recoupé |
| Appui entre 10 et 60 cm | sa hauteur s'ajoute | la même (60 cm exclus) | relevé interne, A, B, C, D, E | recoupé |
| Appui sous 10 cm | compté seulement au-delà de 25 cm d'épaisseur | la même | relevé interne, E | recoupé |
| Vide de moins de 5 cm au-dessus d'une lisse : pas d'appui | 5 cm | la même | B, C | recoupé |
| Lisse basse à 10 cm ou plus : appui si le vide entre barreaux atteint 10 cm | 10 cm | la même | B, C, D | recoupé |
| Marche proche, de hauteur x à la distance y | **corrigé** : h + x tant que y < 1,60 − h, puis 1,60 + x − y, jamais moins que h | avant, une marche à moins de 60 cm demandait trop (1,77 m au lieu de 1,17 m pour 17 cm contre le garde-corps) | formule : B, C, E ; cas très proche : E, figure de A | recoupé |
| Limites de la marche | comptée à moins de 1,60 m ; 1 m de haut au plus | la même | distance : relevé interne, A, B, C, E ; 1 m : B | recoupé ; 1 m : une source |
| Vides | moins de 11 cm jusqu'à 0,80 m, moins de 18 cm au-dessus | la même, bornes exclues | relevé interne, A, B, C, D, E | recoupé |
| Jour sous la lisse basse | **corrigé** : 11 cm comme les autres vides ; plus de réserve entre 5 et 11 cm | moins de 11 cm (9 cm conseillés au dessin) | C, D, E | recoupé |
| Écart en plan avec le nez de dalle, pose en applique | non contrôlé, laissé au dessinateur | 5 cm au plus : c'est le « vide horizontal en pied » du relevé interne | E, F | recoupé, édition non précisée |
| Escalier : hauteur | 0,90 m à l'aplomb des nez | la même | relevé interne, E | recoupé |
| Escalier : vide entre barreaux | moins de 11 cm | la même | relevé interne | une source sur l'escalier |
| Escalier sans limon : de la première lisse aux nez de marche | **ajouté** : au-delà de 5 cm en travers de la pente, « à vérifier » | 5 cm au plus | édition 1988 : H ; édition 2024 : E (G mêle les deux) | une source pour 2024 |
| Escalier : autres vides | sphère de 11 cm jusqu'à 0,80 m, 18 cm au-dessus, en travers de la pente | 18 cm admis entre lisses parallèles à la pente : l'outil est plus sévère | édition 1988 : H ; édition 2024 : E (G mêle les deux) | une source pour 2024 |
| Escalier : appuis pour grimper | non comptés si tout le tracé est en pente | aucune source n'en parle | aucune | non vérifié |
| Escalier et rampe : limite à 30 % de pente | au-delà, 0,90 m ; en deçà, 1,00 m | convention de l'outil | aucune | non vérifié |
| Dates d'application | non contrôlées, rappelées plus bas | autorisations déposées depuis le 1er juin 2025 ; sinon marchés depuis le 1er janvier 2026 | relevé interne, A, B, D | recoupé |

Sources publiques :
- **A** : [présentation d'un bureau de contrôle, 7 novembre 2024](https://capeb.fr/www/capeb/media//somme/document/apave-presentation-webinaire-garde-corps-7-novembre-2024.pptx.pdf), par le président de la commission de norme. C'est la plus sûre.
- **B** et **C** : guides de deux fabricants ([B](https://www.horizal.com/data/medias/2413/style/default/HORIZAL_NORME_NF.pdf), [C](https://www.bugal.fr/wp-content/uploads/Norme-format-web-20-mai-2025.pdf)).
- **D** : [outil d'un bureau d'études](https://www.guyenne-etudes.fr/outils/hauteur-garde-corps/).
- **E** : [outil de calcul en ligne](https://calculpro.fr/outils/structure-metallique/garde-corps-metallique), qui dit avoir comparé ses valeurs au texte.
- **F** : [guide d'une agence d'architecture](https://www.architecte-paca.com/realiser-votre-projet-immobilier/comment-engager-des-travaux/suivre-les-travaux-de-construction/normes-francaises-du-batiment/garde-corps-securite-norme/), qui ne dit pas si l'écart se mesure en plan.
- **G** : [fiche technique d'un fabricant d'escaliers](https://www.escaliers-creadesign.fr/wp-content/uploads/2026/09/DOCUMENT-TECHNIQUE-GARDE-CORPS-1.pdf).
- **H** : [document du fabricant B sur l'édition 1988](https://www.horizal.com/data/medias/1815/style/default/NORMES.pdf), pour savoir ce qui vient de l'ancien texte.

Ces sources disent toutes suivre la même norme : leur accord écarte une faute de recopie, il ne remplace pas la lecture du texte.

**Zones de stationnement normal et précaire** : elles ont disparu de l'édition 2024, remplacées par une seule « zone d'activité », le sol fini (A, B, C). L'outil n'en a jamais tenu compte ; il n'y a rien à corriger.

### À faire relire, norme en main

1. **5.1.4** : le renvoi « (b) » sur les hauteurs de 0,85 et 0,80 m.
2. **5.1.3 et 5.1.4** : la hauteur exigée quand la marche est à moins de 60 cm, et quand il y a à la fois une marche et un appui (l'outil prend la plus forte des deux, sans les ajouter).
3. **6.1** : les 5 cm « en pied » sont bien l'écart en plan avec la dalle, et non le jour sous la lisse basse.
4. **6.2** : ce que l'édition 2024 garde pour l'escalier (5 cm jusqu'aux nez sans limon, 18 cm avec limon et entre lisses parallèles), et si les gabarits de 11 et 18 cm s'y appliquent.
5. **5.2** : les appuis pour grimper comptent-ils sur une volée, et à partir de quelle pente une rampe devient-elle un escalier ?
6. **5.1.1** : l'épaisseur se mesure par rapport à ce qui dépasse à 0,70 m de haut ou plus ; l'outil prend la profondeur de la main courante.
7. **Article 1** : quels lieux de travail sont exclus (locaux industriels et techniques : NF E 85-015).

## Audit des types (droite de 4 m, habitation)

| Type | Avant | Après |
|---|---|---|
| À panneaux | conforme | conforme, jour en pied de 5 cm |
| À lisses | **non conforme** : lisse à 0,47 m servant d'appui (il faudrait 1,47 m de haut), vides de 29 cm | conforme : 9 lisses, vides de moins de 5 cm jusqu'à 60 cm, puis de 9 cm |
| À barreaux | conforme, plus serré que nécessaire (vide de 6 cm) | conforme, vide de 9 cm |
| En fonte ornée | **selon la longueur** : travée de 1,10 m, vide de 10 cm juste, la lisse basse devient un appui (il faudrait 1,14 m) | conforme, lisse basse sous 10 cm |
| Rampant (les quatre) | hauteur suffisante (1,00 m pour 0,90 m) ; « À lisses » : vides de 25 cm | conformes |
| Panneau de mur 27, pilastre | comme les panneaux et les barreaux | conformes |
| Poteau par révolution, bloc du dessin | non jugés | non jugés : le constat le dit |

Les bornes des réglages laissent sortir de la norme, et c'est voulu (existant, cas particuliers) : hauteur sous 1,00 m, écart de barreaux jusqu'à 1 m, garde au sol ou jour sous la main courante au-delà de 11 cm, moins de lisses. Chaque cas est signalé. Le générateur n'a pas de type « câbles » ni « tôle » : des câbles se font avec un bloc comme lisse, une tôle avec un bloc comme panneau ; ses perforations ne sont pas jugées.

## Dans l'outil

- **Constat** sous l'aperçu, toujours visible : ce qui est à corriger, la valeur exigée et l'article. La faute s'écrit aussi sous le champ qui la cause, et un point rouge signale son onglet. Après OK, la même phrase sort en ligne de commande s'il y a une faute. Rien n'est bloqué.
- **Schéma coté** (onglet « Cotes ») : une élévation où chaque cote porte la lettre de son champ ; la pièce qu'on règle passe en bleu dans l'aperçu.
- **Bâtiment** (placé dans le constat) : habitation, établissement recevant du public, bureaux et lieux de travail, sans contrôle.
- **Hauteur** : « Celle que la norme exige » ou « Réglée à la main ». Taper une hauteur passe à la main.
- **Barreaux et lisses** : « Espacés d'après les vides admis » ou « Réglés à la main », même principe. L'entraxe vient de la largeur du barreau : vide visé de 10,5 cm, ou 9,5 cm si la lisse basse est à 10 cm ou plus.
- Réglages avancés : muret ou seuil sous le tracé, marche ou estrade proche (hauteur, distance).
- Un tracé à plus de 30 % est lu comme un escalier : 0,90 m au-dessus du tracé, **à condition que la courbe passe par les nez de marche**. S'il a un palier, 1,00 m partout.
- Un garde-corps déjà posé garde ses réglages (tout « à la main »), avec le constat.
- **Élément retiré** (« Aucun », onglet « Éléments ») : poteaux, barreaux, panneaux, main courante et lisses ont chacun « Aucun » dans leur liste ; tout retirer est refusé. les vides se jugent sans lui et, sans main courante, la hauteur se prend en haut de ce qui reste. Poteaux retirés : un barreau à la place de chacun, l'écart reste conforme. Un remplissage retiré n'est pas remplacé : le vide est signalé.
- **Mur-rideau** : la hauteur des fenêtres au-dessus du bas du mur, et ce qu'elle demande.

## Ce qui reste au dessinateur

- Résistance et fixations (NF P01-013, charges d'exploitation, essais de choc) ; en toiture-terrasse, fixation hors des relevés (NF DTU 43.1, 8.7.2.2).
- Vitrages : type de verre et tenue aux chocs (CCH R134-60), y compris le vitrage fixe d'un mur-rideau devant un vide.
- La présence même d'un garde-corps : demandé au-delà de 1 m de chute (A, D). Le long d'un cheminement accessible neuf, une protection est due dès 25 cm de dénivelé à moins de 90 cm (arrêtés du 24/12/2015 et du 20/04/2017).
- Ce qui entoure le garde-corps : appuis à moins de 60 cm devant et de 30 cm sur les côtés (mobilier, seuil de porte-fenêtre), muret accessible à travers les barreaux ; 11 cm au plus avec un mur ; 5 cm au plus en plan avec le nez de dalle, pour une pose en applique.
- Main courante interrompue : 5 cm au plus (A, B, C).
- Escaliers : jour entre la lisse basse et les marches ; main courante des deux côtés, prolongée d'un giron, préhensible ; seconde main courante entre 0,80 et 1,00 m quand un garde-corps d'ERP dépasse 1,00 m (signalée, pas dessinée).
- Grillages, mailles et tôles perforées (moins de 5 cm jusqu'à 0,60 m : A, B, C, D, E) et perforations d'un bloc ; éléments modulés.
- Date du dossier : l'édition 2024 vaut pour les autorisations déposées depuis le 1er juin 2025 et, sans autorisation, pour les marchés passés depuis le 1er janvier 2026.
- Planchers surélevés d'ERP : le règlement (AM 17) cite encore l'édition de juillet 1988.
- Tribunes (règlement ERP, CO 61), chantiers et accès de maintenance : règles propres, non traitées.
