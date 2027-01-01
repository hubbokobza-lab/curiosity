# Ferronnerie de garde-corps

Un motif de fer forgé dans chaque travée d'un garde-corps. C'est un type de l'outil **Garde-corps** (pas un outil ni un bouton de plus) : au catalogue, « Construire », « Garde-corps », titre « Ferronnerie » ; par script, `curiosity.poser("garde-corps:fer_volutes_c", courbe)`. Les dessins sont ceux de Curiosity ; aucun ne reprend un modèle édité.

## Un seul motif ?

Oui : **un module, répété**. Il se dessine en élévation, une fois. L'outil le répète d'un poteau à l'autre, en ajustant un peu sa largeur pour tomber juste. Une travée a trois bandes : une frise basse, le milieu, une frise haute ; les frises sont facultatives.

- **Rythme** : répété ; répété avec un barreau entre deux modules ; un seul au milieu, entre des barreaux.
- **Miroir** : un module sur deux retourné, pour les volutes en S et pour vos courbes.
- **Les volutes ne s'écrasent pas** : quand la case change de forme, elles s'étirent de 12 % au plus, puis gardent leur dessin et laissent du vide autour.

## Modèles

Barreaux droits, courts à pointes, ondulés, torsadés ; arceaux, arceaux entrecroisés, ogives ; frise d'anneaux, anneaux entrelacés ; volutes en C, volutes en S, cœurs, lyres, losanges ; et **Mes courbes**.

**Mes courbes.** Dessinez un module, debout ou à plat, puis choisissez ce type : l'outil demande les courbes. Leur largeur se répète, leur hauteur remplit la travée, les proportions sont gardées. Les courbes sont copiées dans l'objet : les modifier ensuite ne le change pas ; cocher « Désigner d'autres courbes » pour en changer. Elles doivent tenir dans un même plan.

## Courbe, pente, bouts

Le motif suit la courbe en plan : ses fers se cintrent, vus de face ils gardent leur dessin. En pente, les fers debout restent d'aplomb et les traverses suivent la pente. Sans poteau, un fer ferme chaque bout. Poteau carré de 30 et main courante moulurée de 40 sont dessinés par Curiosity : aucune pièce d'Archicad n'est nécessaire.

## La teinte

« Teinte du fer » : noir par défaut, blanc, sable, laiton, teinte libre ou image ([teintes.md](teintes.md)). Elle vaut pour le motif, les poteaux et la main courante ; un garde-corps posé avant ce réglage reste noir.

## Le contrôle de la norme

Les vides sont **mesurés sur les fers**, pas supposés : l'outil cherche la plus grande sphère qui passe dans le motif, dans la travée la plus défavorable et avec sa pente. Les limites sont celles de `garde_corps_normes.py` (voir [la note sur la norme](normes-garde-corps.md)) ; la ferronnerie n'en ajoute aucune.

- Réglage par défaut : la largeur du module est réduite tant qu'un vide dépasse la limite.
- Une traverse entre 10 et 60 cm du sol peut servir d'appui. Le motif est donc resserré pour que le pied n'y entre pas ; sinon la hauteur exigée monte.
- Largeur tapée à la main : elle est gardée, et l'écart est signalé avec sa place.
- Volutes, anneaux et fers en biais entre 10 et 60 cm du sol : signalés **« à vérifier »**. L'outil ne sait pas dire s'ils servent d'appui pour grimper.
- La solidité (section des fers, scellement, efforts) n'est **pas** vérifiée.

## Les mots

Volute, collier : [les techniques du fer forgé](https://copeps.fr/actualites/artisanat-fer-forge-alsace/). Sommier : [Larousse](https://www.larousse.fr/dictionnaires/francais/sommier). **Sans source trouvée** pour « fer de lance » et « frise », employés dans leur sens courant.

## Où est quoi

`ferronnerie_plan.py` (motifs, travée, vides, volumes) et `ferronnerie_edit.py` (réglages, mesure, dessin de la fenêtre) sont en Python pur. `gdl_ferronnerie.py` fait les pièces et lit « Mes courbes ». `gdl_garde_corps.py` les emploie comme un panneau, un poteau et une main courante. Un motif nouveau : une fonction `f(L, H, r)` et une ligne dans `ferronnerie_plan.MOTIFS`, puis un modèle dans `MODELES`.

## Vérifié, et pas encore

| Quoi | Comment |
|---|---|
| Fers fermés, rien hors de la travée, proportions des volutes, vides recomptés par une autre méthode | script, `tools/test_ferronnerie.py` |
| Chaque modèle conforme sur tracé droit, en L, en pente, avec palier, pour trois usages | script, `tools/test_garde_corps_normes.py` |
| Pose droite, à angle, courbe, en pente, en hélice, sans poteau, d'après des courbes ; en cm et en m | script avec le vrai RhinoCommon ; la surface de cintrage y est remplacée par un calcul exact |
| Fenêtre : ouverte et manipulée | script avec des contrôles factices |
| Rhino 9, Mac, 31/12/2026, par script : volutes en droit, cœurs sur une courbe libre puis courbe tirée, losanges en pente, ogives en hélice, module d'après deux courbes | vu sur captures, aucune pièce non valide |
| **La fenêtre** | **non essayé à la main** |
