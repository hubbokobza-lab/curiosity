# Générateur de cadres — rapport de la branche `cadres`

Branche `cadres`, partie de `recette` le 06/12/2026. Rien n'est fusionné dans `main`, rien n'est publié.

## Décision attendue d'Hubert : mise en ligne de la banque d'images

La banque compte **63 images, 24 Mo**, rangées en 7 motifs (photographie 8, peinture 9, abstrait 12,
cinéma 8, architecture 10, botanique 8, affiche 8). Elles sont dans `travail/images/` (non versionné) ;
seule la liste est dans le dépôt : `data/images/sources.csv` (titre, auteur, date, source, licence,
page d'origine, adresse de téléchargement, taille en pixels). Une planche de contrôle se regarde dans
un navigateur : `travail/images/planche.html`.

À la pose d'un cadre, l'image tirée est cherchée dans cet ordre : `travail/images/` du poste de
développement, puis le dossier des objets de Curiosity (image déjà téléchargée), puis la Release GitHub
`images-1`, puis l'adresse d'origine notée dans la liste (musée de Cleveland, Wikimedia Commons).

**Aujourd'hui, sans Release, un poste qui n'a pas `travail/images/` télécharge donc chaque image à son
adresse d'origine**, la première fois qu'un cadre la montre. Cela marche sans rien publier, mais
dépend de deux sites tiers, et Wikimedia limite le débit (deux refus « 429 » pendant la constitution
de la banque).

La publication proposée, à décider par Hubert :

```bash
gh release create images-1 travail/images/*.jpg --repo hubbokobza-lab/curiosity --title "Banque d'images des cadres" --notes-file data/images/sources.csv
```

- Ce que cela publie : 63 fichiers JPEG (1 400 pixels au plus grand côté) sur le dépôt, visibles de
  tous si le dépôt est public.
- Licences : 38 images du Cleveland Museum of Art, programme Open Access, marquées **CC0** par le
  musée ; 25 images de Wikimedia Commons (24 marquées **domaine public**, 1 CC0), retenues seulement pour des
  auteurs morts avant 1956 (domaine public en France aussi : Méliès, Muybridge, Marey, af Klint,
  Kandinsky, Malevitch, Klee, Mondrian, Delaunay, Taeuber-Arp, Blossfeldt, Haeckel, Redouté).
- Points à regarder avant de publier : la mention « domaine public » de Commons est déclarative
  (je n'ai pas vérifié chaque notice une à une) ; l'image de *Caligari* a pour auteur indiqué le
  studio Decla-Bioscop (film de 1920, réalisateur mort en 1938, scénaristes morts en 1944 et 1954) ;
  les deux affiches du Cinématographe Lumière viennent de Gallica (Brispot mort en 1928, Auzolle en 1942).
- **Unsplash est écarté** : sa licence n'est plus CC0 depuis 2017 et interdit de rassembler ses
  photos pour constituer un service d'images. L'Art Institute of Chicago (CC0) est écarté pour une
  raison technique : son API est derrière un contrôle anti-robot.
- Pour refaire ou agrandir la banque : `python3 tools/banque_images.py` (les recherches par motif sont
  en tête du fichier), puis relire la planche.

## Ce qui est fait

| Fichier | Rôle |
|---|---|
| `rhino/gdl_cadre.py` | Le générateur : tracé, profils, pièces, matériaux, bloc, pose, modification, mise à jour sur rectangle. |
| `rhino/gdl_cadre_images.py` | La banque : liste, tirage par motif et graine, téléchargement, recadrage. Sans Rhino. |
| `rhino/gdl_cadre_mur.py` | Mur d'accrochage, **démonstration provisoire** (voir « Disposition »). |
| `rhino/cadre_maj.py` | Script qui remet tous les cadres sur leur rectangle modifié. |
| `rhino/gdl.py` | Entrées « Cadre » et « Mur de cadres » au sélecteur, catégorie « Cadres et tableaux ». |
| `tools/banque_images.py` | Constitution de la banque et de sa liste. |
| `tools/rhino_revue_cadres.py` | Revue dans Rhino : pose, contrôles, captures, ménage. |

### Le cadre

- **Entrée** : un rectangle déjà tracé donne le format hors tout et la position (rectangle debout sur
  un mur : la face regarde vers la caméra de la vue active ; rectangle à plat : cadre posé face en
  l'air). Sans rectangle (Entrée) : un point au mur, puis un point côté pièce. Tout refus est expliqué
  (courbe ouverte, parties courbes, pas 4 sommets, angles non droits).
- **Format** : 13 formats courants (10 × 15 à 70 × 100, A4, A3, deux carrés) ou sur mesure, portrait
  ou paysage ; les dimensions sont au choix hors tout ou celles de la feuille (le cadre s'ajoute autour).
- **Type** : cadre à baguette, ou sous-verre à pinces (carton de fond, verre, 4 pinces, 6 ou 8 au-delà
  de 60 cm).
- **Baguette** : largeur 1 à 15 cm, profondeur 1,5 à 10 cm, six profils : plat, caisse américaine
  (toile flottante, sans verre ni passe-partout), doucine, dorée à gorge, jonc demi-rond, Art déco à
  gradins. Références : baguette plate des cadres d'atelier, caisse américaine des toiles sur châssis,
  doucine des encadrements classiques, cadre à gorge Louis XVI simplifié, jonc des années 50, cadres à
  ressauts des années 30.
- **Finitions** (matériaux Rhino) : chêne et noyer (veinage fabriqué par le code, dans le sens de la
  baguette), noir et blanc laqués, laiton et doré (métaux). Verre facultatif.
- **Passe-partout** facultatif : largeur 0 à 30 cm, supplément en bas (image décentrée vers le haut,
  comme le font les encadreurs), quatre couleurs de carton, biseau.
- **Image** : motif (ou « tous motifs »), tirage n° (la graine), ou « Mon fichier… » (JPEG, PNG), ou
  aucune. L'image remplit la vue **sans déformation** : l'excédent est rogné, centré. Le tirage préfère
  une image de même orientation que la vue. Titre, auteur, source, licence et page d'origine sont écrits
  sur l'objet (Propriétés > Texte utilisateur).
- **Mise à jour** : le cadre garde l'identifiant de son rectangle et ses réglages. Commande Curiosity,
  cadre sélectionné : il se remet sur son rectangle s'il a changé, puis rouvre ses réglages.
  `rhino/cadre_maj.py` le fait pour tous les cadres du modèle.
- **Légèreté** : un cadre à baguette = 3 à 5 pièces (baguette : un seul solide fermé ; dos ; image : un
  maillage d'un quadrilatère ; passe-partout ; verre : une surface). Un bloc par jeu de réglages,
  réutilisé. La baguette est faite de surfaces réglées entre les coupes d'onglet, sans opération
  booléenne.

### Disposition : l'interface offerte à la branche `dispositions`

`docs/disposition-interface.md` n'existait pas encore sur `origin/dispositions` au moment d'écrire.
Le générateur offre donc trois fonctions, à adapter quand l'interface sera fixée :

```python
import gdl_cadre
gdl_cadre.encombrement(largeur, hauteur, reglages=None)   # -> (largeur, hauteur, profondeur) en mètres, sans Rhino ouvert
gdl_cadre.fabriquer(doc, largeur, hauteur, reglages=None, rang=0)
# -> {"definition": index du bloc, "nom": ..., "encombrement": (l, h, p), "origine": "centre, au mur", "valeurs": {...}}
gdl_cadre.poser(doc, plan, largeur, hauteur, reglages=None, rang=0, courbe=None)   # -> identifiant de l'objet posé
```

- `largeur`, `hauteur` : hors tout, en mètres. L'encombrement rendu est exactement cette taille
  (sauf les pinces d'un sous-verre, qui débordent de 0,8 mm).
- `reglages` : les réglages de la fenêtre (`type`, `profil`, `baguette_largeur`, `baguette_profondeur`,
  `finition`, `verre`, `pp`, `pp_largeur`, `pp_bas`, `pp_couleur`, `motif`, `graine`, `fichier`).
- `rang` : numéro du cadre dans la disposition ; il tire une image différente par cadre.
- `plan` : centre du cadre sur le mur, X vers la droite, Y vers le haut, Z vers la pièce.
- Le bloc a son origine au centre du cadre, au nu du mur ; le cadre est dans les y négatifs.

Le mur d'accrochage de `rhino/gdl_cadre_mur.py` est une démonstration isolée : N cadres de formats
tirés entre deux bornes, rangés en rangées centrées dans le rectangle sélectionné ; ceux qui ne tiennent
pas ne sont pas posés, et la ligne de commande le dit. Chaque cadre reste un cadre ordinaire, modifiable
seul. Les réglages du mur sont gardés sur le rectangle : relancer sur le même rectangle les reprend et
remplace les cadres. Ce fichier est à supprimer quand `dispositions` appellera `fabriquer`.

### Modulateurs

Rôle « cadre », le long de la suite des cadres du mur (u = 0 pour le premier, 1 pour le dernier).
`docs/modulation-interface.md` n'existait pas encore sur `origin/modulation` ; j'utilise l'onglet
Modulation actuel (`spec["modulation"]`) et je déclare les bornes dans `gdl_cadre.BORNES` :

| Cible | Minimum | Maximum | Pas |
|---|---|---|---|
| Largeur de la baguette | 0,01 m | 0,12 m | 0,005 m |
| Largeur du passe-partout | 0 m | 0,20 m | 0,005 m |
| Format (rang dans la liste des 13 formats) | 0 | 12 | 1 |
| Finition (rang : chêne, noyer, noir, blanc, laiton, doré) | 0 | 5 | 1 |

L'utilisateur resserre ces bornes par lien dans l'onglet (Min., Max., Arrondi). Ce qui manque à
l'interface commune : un moyen pour le générateur de **proposer** ses bornes et son pas dans l'onglet
(aujourd'hui ils sont appliqués après coup, sans y être affichés).

RESULTATS
