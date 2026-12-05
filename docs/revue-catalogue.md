# Revue du catalogue principal (mobilier, sanitaire, équipement, éclairage) — branche `catalogue`

État : **point d'étape du 05/12, 22 h 15**. Revue à l'œil en cours, voir (c).

Périmètre : les 309 objets « Essentiel » du catalogue (gdl_lib.catalogue() × gdl.niveau).
Tableau objet par objet : [revue-catalogue-controle.csv](revue-catalogue-controle.csv), produit dans Rhino 9 par
`tools/controle_rhino.py`, avec les valeurs par défaut et sans rien ajouter au document. Colonnes : pièces, solides ouverts,
invalides, doublons (même boîte au mm), pièces sous z = 0, pièces isolées (> 5 cm), formes non converties, erreurs GDL, temps.

## Mesures (Rhino 9, 309 objets, 117 s au total)

- Erreurs GDL avalées par `_run` : **0** sur les 309 objets. Aucun objet vide. Cette piste est écartée.
- Cône 27 et Cylindre 27 : ce n'est pas un bug. Leur liste est codée 1 = Détaillé, 2 = Simple, 3 = Sans, et 0 forme en « Sans » est voulu. Défaut d'interface seulement : la liste affichait « 1.0 / 2.0 / 3.0 » (corrigé).
- Formes non converties (`echecs`) : 33 objets, mais la plupart sont des formes **dégénérées** (prisme de hauteur 0,
  bloc ou cylindre de cote 0). Archicad ne les dessine pas non plus, donc c'est sans gravité. Vraies pertes, par famille :
  - **TUBE** (8 objets : Fauteuil de dentiste, Bureau ordinateur, Lustre, Douche rectangulaire, Chaise de bistrot métal,
    Evier Belfast, Traceur) : le chemin contient des points consécutifs confondus, et le balayage Rhino échoue. **Corrigé** (voir a).
  - **Coupes CUTPOLYA** : Table de chevet 03 perd 9 panneaux de tiroir (FurnitureDrawerMacro, 4 petits cylindres
    d'angle de r = 15 mm par panneau). Penderie variable perd 1 bloc. Diagnostic dans Rhino en attente.
  - Isolés : CSG (MacBook, Suspension), REVOLVE (Chaise 1), sphère du **Photocopieur compact : 72 s** de construction.
- Solides ouverts (32 objets) et invalides (25 objets) : surtout le mobilier de bureau (Bureaux linéaires, Îlot de bureaux : 36 à 40),
  les fauteuils de bureau, Chaise longue design (72 invalides) et Lit baldaquin 01 (52 invalides).
- Doublons (22 objets) : surtout les meubles rembourrés (Canapé-lit 02 : 28, Fauteuil 05 : 28, Transat 03 : 23,
  Fauteuil : 16). Il faut regarder à l'écran si ce sont de vraies pièces superposées.
- Sous le sol (11 objets) : les luminaires de plafond (Lustre, Spot 04, Ventilateur de plafond, Lampes fluorescentes,
  Plafonnier 01, Suspension). Ils pendent sous leur origine (convention Archicad : origine au plafond). C'est voulu, mais
  surprenant à la pose dans Rhino.

## (a) Défauts trouvés et corrigés

| Défaut | Correction | Commit |
|---|---|---|
| Fenêtre d'options : 49 réglages par objet (médiane), dont stylos, hachures, types de ligne, symbole 2D, encombrement minimum, listes et métrés, sans effet sur le volume | Ces réglages et onglets sont masqués : la médiane passe à **14** réglages | a513624 |
| A, B, ZZYZX sans libellé (110 objets) | « Largeur / Profondeur / Hauteur » par défaut | a513624 |
| Listes de choix affichées « 1.0 / 2.0 » (195 champs) | « 1 / 2 » | a513624 |
| Sélecteur : « eclairage » ne trouvait pas « Éclairage » ; la recherche ignorait les noms de variantes | Recherche sans accents, qui porte aussi sur les variantes | a513624 |
| TUBE perdu quand le chemin a deux points confondus (8 objets) | Points confondus retirés avant le balayage (`rhino/gdl_scene.py`, `_sweep`) | voir git log |

## (b) Défauts trouvés et non corrigés (pour l'instant)

- Table de chevet 03 : tiroirs absents (coupe CUTPOLYA). **Grave** (pièces manquantes).
- Photocopieur compact : 72 s de construction (sphère + coupes). **Gênant**.
- Meubles de bureau et fauteuils de bureau : solides ouverts ou invalides. **À juger à l'écran**.
- Meubles rembourrés : pièces en double probables. **À juger à l'écran**.
- Lave linge 27 : 3 prismes strictement identiques (mineur).

## (c) Pas encore vérifié

- Comparaison à l'œil avec les vignettes Archicad, catégorie par catégorie. Une première série de captures a été faite,
  mais elle était inexploitable (mauvais cadrage) ; elle est refaite à la prochaine séance Rhino.
- Effet réel des corrections dans Rhino (TUBE) : contrôle à relancer.
- Annulation (Ctrl+Z) et aperçu de la fenêtre d'options après masquage.
