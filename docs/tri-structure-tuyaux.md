Note historique du 06/12/2026.

# Modules de structure et tuyaux : comptage et générateurs possibles

Comptage du 06/12/2026 sur le périmètre de la branche `catalogue`, fusionnée avec `recette` (667 objets paramétriques, sans les modèles figés Poly Haven). Tous les objets ci-dessous sont au niveau **Avancé**. C'est une proposition : rien n'est codé.

## Structure : 105 objets

| Famille (catégorie Archicad) | Objets | Exemples |
|---|---:|---|
| Poutres aciers EN | 18 | HEA, HEAA, HEB, HEM, IPE, IPN, UPN, UAP, T, Z, cornières, sections creuses |
| Profilés verticaux EN | 18 | les mêmes sections en poteau, tube acier ×2 |
| Poutres aciers BS | 5 | poutre universelle, UPN… |
| Profilés verticaux BS | 5 | poteau universel, UPE… |
| Poutres courbes EN / BS | 6 + 3 | HEA… courbes |
| Poutres / poteaux métalliques légers | 3 + 3 | sections C, C à retours, Z |
| Poutres préfabriquées (béton) | 9 | rectangulaire, T, double T, L, T inversé |
| Poteaux préfabriqués + semelle | 2 + 1 | avec ou sans goussets |
| Structures spatiales | 8 | poutres tridimensionnelles, treillis droits, courbes, inclinés |
| Fermes en bois | 7 | ferme triangulée, arrondie, shed, poutrelle treillis |
| Cadres acier | 5 | portiques à pente simple, double, appentis |
| Éléments de toiture (bois) | 11 | chevrons, panne, liteaux, tirant, jambes de support |
| Tôle profilée | 1 | |

Hubert a raison : c'est un sixième du périmètre, avec presque toujours le même objet sous plusieurs noms (la même section en poutre, en poteau, en courbe, en norme EN et BS).

## Tuyaux : 7 objets seulement

| Objet | Catégorie |
|---|---|
| Tuyau descente complexe | Accessoires |
| Gouttière d'angle | Accessoires |
| Coude, Coude creux, Tube évidé | Formes basiques |
| Conduit | Foyers, fours, cheminées |

Les tubes acier sont comptés dans les profilés. Les 16 objets de **Chauffage et ventilation** sont des appareils (chaudières, radiateurs, climatiseurs, aérateurs), pas des tuyaux. Ils restent des objets.

## Générateurs proposés

1. **Profilé** : remplace 61 objets (les profilés EN, BS, légers et courbes).
   - Une section choisie dans un catalogue (HEA/HEB/HEM/IPE/IPN/UPN/UAP/UPE, cornière, T, Z, C, tube rond, rectangulaire ou carré) avec ses dimensions normalisées.
   - Un tracé : deux points (poutre, poteau, inclinée) ou une courbe Rhino (poutre courbe).
   - Une rotation de la section et des coupes d'about (droite ou d'onglet).
2. **Pièce de bois** : remplace 11 objets (les éléments de toiture). C'est le même moteur que Profilé avec une section rectangulaire et des coupes d'about (faîtière, sablière). Couplé à `gdl_repartition` pour les chevrons et les liteaux répartis sur un pan.
3. **Élément préfabriqué béton** : remplace 12 objets. Section (rectangulaire, T, double T, L, T inversé), longueur, goussets ou consoles, semelle.
4. **Treillis et portique** : remplace 20 objets (les structures spatiales, les fermes et les cadres acier).
   - Une silhouette : droite, inclinée, courbe, arrondie, shed, triangulée, portique à une ou deux pentes, appentis.
   - Un motif de diagonales : Pratt, Warren, Howe.
   - En plan ou en tridimensionnel (triangulaire).
   - Membrures et diagonales tirées du générateur Profilé.
5. **Réseau de tuyaux** : remplace 7 objets. Il suit une polyligne ou une courbe, avec un diamètre, une épaisseur de paroi et des coudes au rayon. La section peut être ronde ou rectangulaire (gaine) et la descente peut se terminer par un dauphin. Il couvre la descente d'eaux pluviales, le conduit de fumée, les coudes et les tubes.

Au total, 5 générateurs remplaceraient 111 des 112 objets comptés (105 de structure et 7 tuyaux) : seule la tôle profilée resterait. Les objets remplacés passeraient en « Écarté » quand le générateur sera recetté. Les colonnes décoratives (Éléments de construction : dorique, antique, cône, ronde, pilier) ne sont pas comptées : ce sont des objets de forme, pas des profils.
