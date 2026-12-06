# Générateur de pieds et de corniches — rapport

Branche `pieds-corniches`, 06/12/2026. Interface pour les autres branches :
[pieds-corniches-interface.md](pieds-corniches-interface.md).

## Ce qui est livré

- `rhino/gdl_pieds.py` : 14 modèles de pieds, une fonction pour un pied (`pied`), une pour répartir
  sous un contour (`repartir`), une pour le piètement complet en instances de bloc (`pietement`).
- `rhino/gdl_corniches.py` : 12 profils de moulure, balayés le long d'une courbe ouverte ou fermée
  (`corniche`), onglets exacts aux angles, retours en bout, quatre emplois (corniche, couronnement,
  plinthe, cimaise).
- Sélecteur : catégorie « Pieds et corniches », familles **Pieds** (14 variantes) et **Corniche**
  (12 variantes), fenêtre d'options commune avec aperçu et onglet Modulation.
- `tools/rhino_revue_pieds_corniches.py` (et `_py3.py`) : la revue rejouable dans Rhino.

## Références des modèles par défaut

### Pieds

| modèle | style | référence |
|---|---|---|
| Fuseau conique à sabot | années 50 | pieds fuselés à sabot de laiton des meubles italiens des années 50 (Gio Ponti, Ico Parisi) |
| Compas | années 50 | table Compas de Jean Prouvé (1953), jambe en tôle d'acier pliée |
| Sabre | années 30 | pieds sabre d'André Arbus (années 30-40), d'après le klismos grec |
| Tourné à bagues | bohème | tournage en chapelet (« bobbin ») du mobilier anglais du XVIIe siècle |
| Gaine à sabot | Art déco | pieds en gaine à sabot de bronze de Jules Leleu et d'É.-J. Ruhlmann (années 20-30) |
| Gradins | Art déco | meubles « Skyscraper » de Paul T. Frankl (1926) |
| Épingle en fil d'acier | années 50 | pied épingle (« hairpin leg ») de Henry P. Glass, 1941 |
| Rond droit | japandi | buffets de Børge Mogensen (années 50) ; série Hiroshima de Naoto Fukasawa pour Maruni (2008) |
| Boule | années 30, bohème | pieds boule de Jean Royère (canapé Ours polaire, 1947) |
| Bloc massif | années 70 | piètements en orme massif de Pierre Chapo (années 60-70) |
| Tulipe (pied central) | années 50, 70 | piètement Pedestal d'Eero Saarinen pour Knoll (1957) |
| Piètement en X | années 30, 70 | tabouret Barcelona de Mies van der Rohe (1929) ; Maison Jansen (années 70) |
| Patin (cadre en fer plat) | années 70 | cadres de fer plat chromé de Milo Baughman pour Thayer Coggin |
| Plinthe en retrait | Art déco, années 70 | socles en retrait de Ruhlmann ; tables de Willy Rizzo (années 70) |

### Corniches et moulures

| profil | style | référence |
|---|---|---|
| Doucine | bohème | doucine (cyma recta) des ordres classiques d'après Vignole ; staff parisien du XIXe |
| Talon | bohème | talon (cyma reversa) des ordres classiques ; moulures de lambris |
| Quart-de-rond | années 50 | ove classique ; chants arrondis du mobilier de série des années 50 |
| Cavet | années 30 | cavet classique ; corniches creuses simplifiées des années 30 |
| Gorge | années 30 | gorges de plafond à éclairage indirect des intérieurs « paquebot » |
| Gradins | Art déco | Paul T. Frankl ; couronnement du Chrysler Building (William Van Alen, 1930) |
| Paquebot | années 30 | immeuble de Pierre Patout, boulevard Victor à Paris (1934) |
| Bandeau plat | japandi | nageshi, le bandeau de bois qui file autour de la pièce japonaise |
| Biseau | années 50, japandi | chants en sifflet des enfilades scandinaves ; corniches du mobilier Shaker |
| Tore | années 70 | tore des bases classiques ; gros chants arrondis de Pierre Paulin et Joe Colombo |
| Joncs | Art déco, années 70 | frises de joncs (« reeding ») Regency, reprises par l'Art déco |
| Corniche composée | bohème | corniches de staff haussmanniennes (bandeau, doucine, filet, cavet) |

Les cotes par défaut sont des proportions plausibles, pas des relevés : aucune cote n'a été prise sur
un original.

## Modulateurs

Chaque réglage déclare un minimum, un maximum et un pas (`PI.REGLAGES`, `CO.REGLAGES`, tableau dans
l'interface). L'interface définitive de la branche `modulation` (`docs/modulation-interface.md`) n'était
pas publiée au moment d'écrire : le branchement se fait sur le mécanisme actuel (`gdl_modulation.loi`,
cibles déclarées par `spec["modulation"]`).

- Pieds, rôle « pied », le long du contour : inclinaison, section en tête, section au sol, rotation.
  La hauteur n'est pas modulable pied par pied (le meuble doit rester d'aplomb).
- Corniche, rôle « corniche », le long de la courbe : hauteur et saillie du profil (sections tous les
  5 cm, surfaces lissées).

RÉSULTATS_À_COMPLÉTER
