# Créer un objet Curiosity

Écrit pour une IA à qui l'on dit : « fais-moi un objet Curiosity, une étagère, un claustra… ». Suivre les étapes dans l'ordre : chacune donne une commande et ce qu'on doit lire. Tout se fait depuis la racine du dépôt, en français.

L'objet se fait en deux temps, à ne pas confondre :

- **Chez soi** (étapes 1 à 6) : l'objet vit dans un dossier à part, on l'essaie dans Rhino avec un script. Rien du dépôt ni du plugin n'est modifié. **C'est ce qu'il faut faire par défaut.**
- **Dans le dépôt** (étape 7) : l'objet entre dans le catalogue de Curiosity. Seulement si la personne le demande.

**Droits.** Les fichiers de `modeles/` peuvent être copiés et adaptés par chacun pour fabriquer ses propres objets, que leur auteur peut publier et partager, sans les vendre et en citant Bouchaud Architectes ; tout le reste de Curiosity, moteur compris, garde ses droits réservés et ne se copie pas ([LICENCE.md](../LICENCE.md)). La mention « D'après le modèle d'objet Curiosity de Bouchaud Architectes » est déjà en tête des fichiers et dans `meta` : **ne pas l'enlever**, le contrôle la réclame.

## 1. Demander avant de coder

Lire la demande, puis ne poser que les questions dont la réponse manque, en une fois et en proposant une réponse. Si la personne n'est pas joignable, prendre la réponse proposée et le dire à la fin.

1. **De quoi part-on ?** D'un point (un meuble, un objet seul) ou d'une courbe déjà dessinée (ce qui suit un tracé : claustra, bordure, clôture). C'est la géométrie du dessin qui commande : on ne fait pas saisir des coordonnées.
2. **Quelles dimensions se règlent ?** Deux ou trois, avec leur valeur habituelle, leur minimum et leur maximum. Le reste est calculé ou fixe.
3. **De quoi est-ce fait ?** Les pièces, leur section, ce qui reste constant quand l'objet grandit (épaisseur d'un panneau, écart visé entre deux lames).
   Si une grande dimension demande une pièce de plus (un pied au milieu), la calculer ; sinon borner la dimension.
4. **Y a-t-il des variantes ?** Une variante ne se justifie que si l'objet change vraiment de forme.

Ne pas recopier un meuble existant ni citer de marque, d'éditeur ou de créateur (AGENTS.md, §6 et §10).

## 2. Copier le modèle

[modeles/objet/](../modeles/objet/) contient deux objets complets. En garder un.

| Fichier | Rôle | Objet en un point | Objet sur une courbe |
|---|---|---|---|
| `*_plan.py` | le calcul, en Python pur : des nombres entrent, des faces sortent | `banc_plan.py` | `claire_voie_plan.py` |
| `gdl_*.py` | la fiche, la géométrie Rhino, la pose | `gdl_banc.py` | `gdl_claire_voie.py` |
| `essai.py` | l'essai du calcul | la partie banc | la partie claire-voie |
| `essayer.py` | à lancer dans Rhino ; ne pas le modifier | commun | commun |

Exemple pour une étagère, posée en un point. Le dossier `travail/` est ignoré par git : l'objet y reste personnel.

```bash
mkdir -p travail/etagere
cp modeles/objet/essayer.py modeles/objet/essai.py travail/etagere/
cp modeles/objet/banc_plan.py travail/etagere/etagere_plan.py
cp modeles/objet/gdl_banc.py travail/etagere/gdl_etagere.py
```

Pour un objet sur une courbe, une clôture par exemple :

```bash
mkdir -p travail/cloture
cp modeles/objet/essayer.py modeles/objet/essai.py travail/cloture/
cp modeles/objet/claire_voie_plan.py travail/cloture/cloture_plan.py
cp modeles/objet/gdl_claire_voie.py travail/cloture/gdl_cloture.py
```

Hors du dépôt, le dossier marche aussi dans Rhino, avec le moteur du paquet installé ; mais le contrôle de l'étape 5 se lance depuis le dépôt.

Noms : minuscules, sans accent, sans espace. Le module de pose commence par `gdl_`, le calcul finit par `_plan.py`. Ni un fichier ni un `ID` déjà pris dans `rhino/` : le contrôle le dit.

## 3. Écrire le calcul

Dans `etagere_plan.py`, remplacer la fonction de l'objet. Garder `pave()` si l'objet est fait de boîtes.

- **Tout en mètres.** 45 cm s'écrit `0.45`. Le moteur convertit vers l'unité du dessin.
- **Repère** : X la largeur, Y la profondeur, l'avant en `y = 0`, Z la hauteur, le sol en `z = 0`. Le point d'insertion est l'origine.
- **Une pièce est `(nom, faces)`**, un volume fermé. Deux pièces peuvent se toucher ; éviter qu'elles se traversent. Une face a **4 points**, tournés dans le sens inverse des aiguilles d'une montre quand on la regarde de l'extérieur.
- **Répartir, pas couper** : le nombre d'éléments se déduit de l'écart visé, puis l'écart est recalculé pour tomber juste (`lattes()`, `lames()`).
- **Sur une courbe**, garder tout le calcul de `claire_voie_plan.py` sauf `claire_voie()`, la fonction de l'objet :
  - `balayer(pts, ferme, demi, z0, z1)` fait une barre d'un seul tenant le long du tracé, d'onglet aux angles ; pour une pièce droite entre deux points, `balayer([a, b], False, …)` ;
  - `lames()` répartit des éléments portion par portion : elle repart à chaque angle, et laisse l'angle libre. Un poteau qui doit tomber sur l'angle se pose à part, une seule fois pour les deux portions, et les autres se répartissent entre les angles (`_portions()`) ;
  - `refus(pts, ferme)` ne reçoit que le tracé, pas les réglages : y mettre des limites valables pour tous les réglages ;
  - `ecart_mini()` borne le nombre d'éléments, appelée par `constrain` : garder une borne de ce genre.
- Aucun import de Rhino, ni de `gdl_core`.

Réécrire `essai.py` pour cet objet : son import, les cotes hors tout pour quelques réglages, l'espacement des éléments, un cas refusé s'il y en a.

```bash
python3 -B travail/etagere/essai.py
```

Attendu : la phrase finale de l'essai, sans erreur.

## 4. Écrire la fiche

Dans `gdl_etagere.py`, changer le texte de présentation (entre `"""`, pas la mention du dessus), l'import du calcul, `ID`, `CATEGORIE`, `VARIANTES`, la couleur, `build(v)`, dans `spec()` le titre `dialog_title`, les réglages, et le titre de la famille dans `familles()`. Le reste marche tel quel.

- `ID` est écrit dans chaque objet posé : ne plus le changer ensuite. `PREFIX` vaut `ID + ":"`.
- Dans `spec()`, `"id"` vaut `PREFIX + cle` pour un objet en un point, et `ID` pour un objet qui a sa fonction `creer`. Les deux modèles sont justes, ne pas les mélanger.
- `CATEGORIE` est l'une de : Garde-corps ; Escaliers ; Murs-rideaux, fenêtres et portes ; Moulures et boiseries ; Pièces tournées ; Cuisines ; Banquettes ; Coussins ; Rideaux ; Tapis ; Cadres et tableaux ; Céramiques et verres ; Chaises et tabourets ; Fauteuils ; Canapés ; Tables et bureaux ; Rangements ; Lits et chevets ; Extérieur ; Pieds de meuble ; Luminaires ; Végétation.
- Objet sur une courbe : garder `LIEN`, `PLACE`, `lire_courbe`, `creer`, `modifier` et `EXEMPLE`, la courbe d'essai du contrôle. Changer aussi les textes « Claire-voie » des messages, la forme de `VARIANTES` (ici un nom et un écart), la clé par défaut de `spec()`, l'ordre des entrées dans `familles()`, et `AUTRES_TRACES` si l'objet refuse certains tracés. `constrain(v)` accorde les réglages entre eux : y laisser la borne du nombre d'éléments.

### Les réglages

`P(nom, libellé, sorte, défaut, mini, maxi, options)`. Les valeurs arrivent dans `build(v)` par `v["nom"]`.

| Sorte | Valeur | À savoir |
|---|---|---|
| `length` | nombre, en mètres | toujours un minimum et un maximum ; affiché dans l'unité du dessin |
| `int` | entier | |
| `real` | nombre, 2 décimales | un rapport, un angle : pas une longueur |
| `bool` | 0 ou 1 | défaut `0` ou `1` |
| `choice` | la valeur choisie | `options=[(valeur, libellé), …]` ; le défaut est une des valeurs |
| `color` | `[rouge, vert, bleu]`, de 0 à 255 | |
| `string` | texte | |
| `title` | aucune | un sous-titre dans la fenêtre |
| `widget` | celle du contrôle fabriqué | contrôle écrit à la main ; ne pas l'employer pour un premier objet |

Trois réglages visibles, les autres dans `avance(P(…))` : ils passent sous « Réglages avancés ». `"tabs"` reste vide tant qu'il y a moins de six réglages ; sinon `[("Titre", [P(…), …])]`.

### Les clés de la fiche

| Clé | Contenu |
|---|---|
| `id`, `name`, `dialog_title` | identifiant, nom, titre de la fenêtre |
| `general`, `tabs` | les réglages |
| `constrain` | `f(réglages, réglage modifié)` qui rend les réglages accordés, ou `None` ; la clé est obligatoire |
| `build` | `f(réglages)` qui rend `[(géométrie en mètres, [r, v, b], nom de la pièce), …]` |
| `version` | à augmenter quand la forme change à réglages égaux |
| `creer` | seulement si l'objet se pose autrement qu'en un point |
| `habiller` | la fonction du modèle qui donne à chaque pièce un matériau de sa couleur, pour le mode Rendu ; à garder telle quelle |
| `meta` | écrit sur l'objet posé : `source` porte la mention obligatoire, à laisser ; `author`, `licence`, `comment`, `keywords`. N'y mettre le nom de la personne que si elle le demande |

D'autres clés existent pour les grands outils (`habillage`, `apercu`…) : voir [fenetre-options.md](fenetre-options.md). Un premier objet n'en a pas besoin.

### Des formes plus riches

Le maillage à 4 points par face suffit pour ce qui est droit. Pour un rond ou un profil, écrire les faces du tour en quadrilatères ; un couvercle à plus de 4 côtés se fait en triangles, puis `gdl_quads.reunir(m)` rend `m` en quadrilatères. `gdl_core.box`, `prism`, `pipe_line` et `pipe_path` rendent des solides (Brep) : le contrôle ne sait alors juger la forme qu'avec le vrai RhinoCommon, donc sur un Mac où Rhino 9 est installé.

## 5. Contrôler, sans ouvrir Rhino

```bash
python3 -B tools/controle_objet.py travail/etagere
```

Attendu, en une dizaine de secondes (les nombres sont ceux de l'objet) :

```
Code      4 fichiers, lisibles par Rhino 8 et 9
Fiche     1 entrée(s), fenêtre d'options comprise : ETAGERE:simple
Forme     ETAGERE:simple 48 faces, 0.90 × 0.30 × 1.80 m
Rhino     RhinoCommon, sans ouvrir Rhino
          ETAGERE:simple : posé (90 × 30 × 180 cm), rouvert, réglage largeur porté à 2.4 m (240 × 30 × 180 cm)

Aucune faute. Reste à voir dans Rhino : l'aspect et la fenêtre.
```

Un objet sur courbe a deux lignes de plus : « suit sa courbe déplacée… », puis ce qu'il fait d'un arc, d'un cercle et d'une courbe libre (« suivi », ou « refusé » avec la raison).

Relire la ligne « Forme » : les dimensions sont-elles celles de l'objet voulu ? Chaque ligne `FAUTE` dit quoi corriger ; relancer jusqu'à « Aucune faute ». La ligne « Rhino » charge les bibliothèques de Rhino 9 dans un programme à part : Rhino n'est ni ouvert ni touché, même s'il tourne ; il en reste un dossier `cache/`, ignoré par git. Elle n'existe que sur un Mac avec Rhino 9 et `~/.dotnet`. Ailleurs elle dit `NON PASSÉ` : ce n'est pas une faute, mais la pose et la réouverture n'ont alors pas été vérifiées, et il faut le dire.

Le contrôle ne juge ni les pièces qui se croisent, ni celles qui flottent, ni le contact au sol, ni l'aspect : ce qui compte pour l'objet se vérifie dans `essai.py`.

| Message | Cause habituelle |
|---|---|
| `maillage ouvert` | une face manque, ou deux faces voisines n'ont pas exactement les mêmes points |
| `à l'envers` | les points des faces tournent dans le mauvais sens |
| `hors d'échelle` | cotes en centimètres ou en millimètres |
| `ne se construit pas : ZeroDivisionError` | un réglage à son minimum donne zéro élément : borner avec `max(2, …)` |
| `refusé par IronPython` | f-string, annotation de type, `super()` nu, `pathlib` (AGENTS.md, §6) |
| `division sans from __future__` | en tête de fichier : `from __future__ import division, print_function, absolute_import` |
| `le défaut n'est pas dans options` | `options` attend des couples `(valeur, libellé)` |
| `change sans qu'on y touche` | `constrain` corrige une valeur par défaut : changer le défaut |
| `gestionnaire d'événement sans protege()` | `bouton.Click += protege(f)`, sinon une exception ferme Rhino sur Mac |
| `mention … absente` | remettre « D'après le modèle d'objet Curiosity de Bouchaud Architectes » en commentaire en tête du fichier, et dans `meta` à la clé `source` |
| `un bloc ne s'efface que par…` | passer par `core.remplacer_instance`, qui efface l'ancien bloc |

## 6. Essayer dans Rhino

Il faut le paquet Curiosity (0.5.2 au moins) ou ce dépôt ; rien à installer d'autre. Donner à la personne cette commande, avec le chemin complet, à coller dans la ligne de commande de Rhino :

```
_-RunPythonScript "/chemin/complet/travail/etagere/essayer.py"
```

Elle doit voir : la fenêtre d'options avec l'aperçu, puis la demande d'un point (ou de la courbe), puis l'objet posé. **Pour le rouvrir** : le sélectionner et relancer la même commande. Un alias ou un bouton de barre d'outils rend la chose commode : `! _-RunPythonScript "…"`. Une modification du code est prise en compte au lancement suivant.

Ce que ce chemin ne donne pas :

- l'objet n'est pas dans le catalogue `Curiosity`, et n'a ni vignette ni « Changer de type… » ;
- la commande `Curiosity` sur l'objet posé répond « Objet « … » inconnu » : c'est `essayer.py` qui le rouvre ;
- sur un autre poste, l'objet se voit et s'imprime (c'est un bloc ordinaire), mais ne se règle qu'avec ce dossier.

Ne pas piloter le Rhino de la personne sans son accord (AGENTS.md, §9). Ce qu'elle seule peut dire : l'aspect, la clarté de la fenêtre, l'utilité des réglages.

**Le travail demandé est fini ici**, sauf demande d'intégration.

## 7. Intégrer l'objet au dépôt

Seulement sur demande. Lire d'abord [AGENTS.md](../AGENTS.md) (§2 branches, §5 générateurs, §6 règles, §10 ce qui revient à l'éditeur), et travailler sur une branche à soi partie de `integration`.

Copier les deux modules dans `rhino/` (ni `essai.py`, ni `essayer.py`), puis faire les branchements. `gdl_etagere` est posé en un point ; ce qui est propre à un objet sur courbe est marqué « courbe », avec `gdl_claire_voie` pour exemple.

**`rhino/gdl.py`**, quatre endroits :

```python
# 1. avec les autres imports, avant « import gdl_type »
import etagere_plan
_reload(etagere_plan)
import gdl_etagere
_reload(gdl_etagere)

# 2. dans _spec_du_choix, avant la ligne de gdl_mur_rideau
    if choix.startswith(gdl_etagere.PREFIX):
        return gdl_etagere.spec(choix[len(gdl_etagere.PREFIX):])

# 3. dans _familles : ajouter gdl_etagere au tuple « for gen in (…) », avant gdl_mobilier_pieces

# 4. dans main(), avant « if nom == gdl_menuiserie.ID »
        if nom.startswith(gdl_etagere.PREFIX):
            gdl_core.edit_object(gdl_etagere.spec(nom[len(gdl_etagere.PREFIX):]), oid, changeur(oid))
            return
        # courbe :
        if nom == gdl_claire_voie.ID:
            gdl_claire_voie.modifier(oid, changeur(oid))
            return
```

**`rhino/gdl_catalogue.py`**, dans `OUTILS` : la catégorie, la façon de poser (`POINT` ou `COURBE`), une phrase.

```python
    "ETAGERE": (u"Rangements", POINT, u"Étagère ouverte à tablettes."),
```

**`rhino/gdl_type.py`**, courbe seulement (un objet en un point n'a rien à y faire) :

```python
    "CLAIRE-VOIE": "CLAIRE-VOIE",                                       # dans OUTILS
    # dans refus() : ajouter "CLAIRE-VOIE" au tuple sur_courbe
        if self.outil == "CLAIRE-VOIE":                                 # dans _origine()
            return _mod("gdl_claire_voie").lire_courbe(doc, g)[1]
    if o == "CLAIRE-VOIE":                                              # dans essai(), après le test « nature != COURBE »
        return _mod("gdl_claire_voie").lire_courbe(doc, g)[2] or None
```

**`rhino/gdl_propositions.py`**, courbe ou surface seulement : une ligne dans `REGLES`, pour que l'objet soit proposé d'après la sélection ([propositions.md](propositions.md)).

**`rhino/curiosity.py`**, le pilotage par script : une entrée dans `OUTILS`, le nom dans `ORDRE`, et la reconnaissance dans `_outil_de`.

```python
    "etagere": dict(module="gdl_etagere", entree=u"un point", poser=_poser_point, extras=[DIRECTION],
                    variantes=lambda: sorted(_mod("gdl_etagere").VARIANTES.items())),
    # courbe : poser=_poser_courbe, sans extras ; variantes rend toujours [(clé, nom)]

    # dans _outil_de, avant le cas « GDL_Fauteuil2 » ; courbe : ajouter le nom au tuple de la boucle finale
    if ident.startswith("ETAGERE:"):
        v = ident.partition(":")[2]
        return "etagere", v, _mod("gdl_etagere").spec(v), vals
```

**`tools/rhino_vignettes.py`** : le module dans `noms` (fonction `importer_familles`), et sa scène dans `scene()`.

```python
    if outil == "ETAGERE":
        return "etagere:" + var, pt(0, 0), {}, REGARD, False
    # courbe : ligne((0, 0), (2.2, 0), (2.2, 1.3)) au lieu de pt(0, 0)
```

**La vignette** (`rhino/vignettes/etagere_simple.jpg`) se fait dans Rhino, avec ce même script. Ne pas la remplacer par une autre image : si Rhino n'est pas disponible, laisser l'essai la réclamer et le dire.

**Le bouton de palette** est réservé aux outils : AGENTS.md, §5. **La documentation** : une ligne dans le tableau du `README.md` et dans le `CHANGELOG.md`.

Puis les essais, qui peuvent se lancer en même temps :

```bash
for t in verif_py27 test_gestionnaires test_blocs test_document test_vignettes test_fenetres test_reglages test_type test_palette test_propositions test_quads; do
  ( python3 -B tools/$t.py > /tmp/$t.log 2>&1; echo "$t : $?" ) &
done; wait
```

Attendu : `0` partout en deux à trois minutes, sauf `test_vignettes` tant que la vignette manque (« pas de vignette »), et rien d'autre dans sa liste. `test_quads` pose l'objet avec le vrai RhinoCommon, sur un Mac avec Rhino 9 ; ailleurs il dit « non passé ».

Pour essayer le résultat dans Rhino sans reconstruire le paquet : commande `CuriosityDev`, option `Autre`, et le dossier du dépôt ; `Paquet` pour revenir au plugin installé. C'est à la personne de le faire, le réglage reste d'une séance à l'autre.

**Proposer l'objet** : une demande de fusion vers `integration`, en français, qui dit ce que fait l'objet, d'où vient son dessin, ce qui a été vérifié par script, ce qui a été vu dans Rhino et dans quelle version. La fusion dans `main` et la publication reviennent à l'éditeur. Sans GitHub, écrire à l'adresse de contact du [README](../README.md).

## Avant de rendre la main

- [ ] L'objet part d'un point ou d'une courbe du dessin, et a au plus trois réglages visibles.
- [ ] `essai.py` a été réécrit pour cet objet et passe.
- [ ] `tools/controle_objet.py` dit « Aucune faute » ; la ligne « Rhino » a été passée, ou je dis qu'elle ne l'a pas été.
- [ ] Les dimensions affichées sont celles demandées.
- [ ] Plus rien ne reste du modèle (un mot employé à bon droit peut rester) : `grep -rniE "banc|claire|latte|lame" travail/etagere --include="*.py" --exclude=essayer.py`
- [ ] La mention de Bouchaud Architectes est toujours en tête des fichiers et dans `meta`.
- [ ] Aucune autre marque, aucun nom de client, aucun chemin de serveur, aucune adresse personnelle.
- [ ] `git status` ne montre rien que je n'aie voulu (chemin « chez soi » : rien du tout).
- [ ] Je donne la commande de l'étape 6 avec le chemin complet, et je dis que l'aspect n'a pas été vu dans Rhino.
