# Publier la bibliothèque et la tenir à jour chez les utilisateurs

Le principe : on sépare le **code** (plugin Rhino) des **données** (objets GDL), parce qu'ils ne se mettent pas à jour au même rythme.

| Quoi | Où | Mise à jour chez l'utilisateur |
|---|---|---|
| Code : `gdl/`, `rhino/`, `plugin/` (commandes, palette), vignettes et matières du mobilier | Rhino Package Manager (Yak) | Le Gestionnaire de paquets signale la nouvelle version. L'utilisateur clique sur « Mettre à jour ». |
| Pièces d'Archicad de la cuisine, du garde-corps et du mur-rideau (0.5 et suivants) | Release GitHub `pieces-AAAA.MM.JJ` (2,5 Mo) | Automatique, à la première utilisation d'un de ces outils, puis vérifiée au plus une fois par heure. |
| Bibliothèque complète (0.4 et précédents) | Release GitHub `objets-AAAA.MM.JJ` | Automatique, au lancement. |
| Objets Archicad (.gsm Rivage) | Même Release GitHub | Téléchargement manuel. Dans l'agence, on peut lier la bibliothèque à un dossier partagé ou synchronisé. |

Avec ce découpage, ajouter un objet (une nouvelle lampe, par exemple) se fait par une simple Release GitHub, sans republier le plugin.

## 1. Dépôt GitHub (fait le 04/12/2026)

Dépôt public : https://github.com/hubbokobza-lab/curiosity

1. Ajouter un `.gitignore` qui exclut `gsm/`, `hsf/`, `travail/`, `cache/`, `__pycache__/` et `editeurs/*/_origine/*.gsm`. La bibliothèque GRAPHISOFT pèse à elle seule 1 Go.
2. Créer le dépôt : `git init`, premier commit, puis `gh repo create <nom> --private --source . --push`.
3. Garder les crédits : `NOTICE` (CC BY 4.0 GRAPHISOFT) et `LICENCE.md`.

## 2. Release des pièces d'Archicad (0.5 et suivants)

La cuisine, le garde-corps et le mur-rideau assemblent 46 objets d'Archicad et leurs 87 macros. `tools/pieces.py` en fait l'inventaire et l'archive (`dist/pieces.zip`, 2,5 Mo) ; il ne publie rien. À relancer dès qu'un générateur emploie un objet de plus.

**Ne jamais publier cette archive sous le préfixe `objets-` ni sous le nom `objets.zip`.** Les plugins 0.3 et 0.4 prennent la dernière Release `objets-…` qui contient `objets.zip` : ils remplaceraient leur bibliothèque complète par ces quelques pièces. Le plugin 0.5 cherche `pieces-…` et `pieces.zip`. **Ne pas supprimer la dernière Release `objets-…`** tant que ces versions sont utilisées.

Sans Release `pieces-…`, les trois outils préviennent, sur un poste neuf, qu'il leur manque des pièces : la publier avant le paquet.

### Ordre pour une version 0.5

Fait pour la 0.5.0, le 28/12/2026 (Release `pieces-2026.12.28`). À refaire seulement si l'inventaire a changé : `tools/pieces.py --verifier` le dit (46 objets et 87 macros à la 0.5.2). Sinon, passer à l'étape 4.

Depuis le dossier principal (celui qui contient `hsf/`), sur `main` à jour. Si l'archive change le même jour, ajouter `-2` au nom de la Release.

1. Contrôler, puis construire l'archive :

```bash
python3 -B tools/pieces.py --verifier
```

```bash
python3 -B tools/pieces.py --archive
```

2. La publier :

```bash
gh release create pieces-AAAA.MM.JJ dist/pieces.zip --repo hubbokobza-lab/curiosity --target main --latest=false --title "Pièces d'Archicad AAAA.MM.JJ" --notes "Pièces employées par la cuisine, le garde-corps et le mur-rideau de Curiosity 0.5. Objets Archicad (c) GRAPHISOFT, CC BY 4.0, convertis en HSF."
```

3. Vérifier que `objets-2026.12.04-2` est toujours là avec `objets.zip`, et que la nouvelle contient `pieces.zip` :

```bash
gh api "repos/hubbokobza-lab/curiosity/releases?per_page=20" --jq '.[] | .tag_name + " : " + ([.assets[].name] | join(", "))'
```

4. Paquet sur le serveur de test, essai dans Rhino, puis publication pour tous (section 3) :

```bash
tools/paquet.sh --test
```

```bash
tools/paquet.sh --public
```

## 2 bis. Release des objets (0.4 et précédents, fait le 04/12/2026)

Versions publiées : https://github.com/hubbokobza-lab/curiosity/releases

**Pour publier une mise à jour des objets** (nouvel objet, correction) :

```bash
python3 tools/release.py --publier
```

Le script construit `objets.zip` (41 Mo : HSF et vignettes, sans portes, fenêtres, escaliers ni textures Archicad) et `catalogue.json`. Il publie ensuite la Release `objets-AAAA.MM.JJ` (suffixe `-2`, `-3`… s'il y en a déjà une le même jour), avec les .gsm Rivage joints pour Archicad.

**Côté utilisateur** (`rhino/gdl_sync.py`, appelé par `rhino/gdl_lib.py`) :
- au premier usage, puis au plus une fois par heure, le plugin interroge l'API GitHub ;
- s'il trouve une Release plus récente, il télécharge `objets.zip` et l'installe dans `~/Library/Application Support/Curiosity/` (Mac) ou `%APPDATA%\Curiosity\` (Windows), puis supprime l'ancienne version ;
- hors ligne, il garde la version déjà installée ;
- la commande `CuriosityMiseAJour` (ou `gdl_lib.mettre_a_jour()`) force la vérification sans attendre ;
- sur le poste de développement (dossier `hsf/` présent), le plugin lit directement le projet. `CURIOSITY_MODE=sync` permet de tester la version téléchargée.

## 3. Paquet Rhino (Yak), pour Rhino 8 et 9

Rhino 7 n'est plus pris en charge depuis le 31/12/2026. Le paquet vise Rhino 8 et 9 :
- **le code Python** est lancé en Python 3 ;
- **le lanceur** `plugin/Curiosity.rhp`, un petit plugin C# compilé sur RhinoCommon 8 (.NET Framework 4.8), déclare les commandes (`Curiosity`, `GDL`, `CuriosityMiseAJour`, `CuriosityRegenerer`, une commande par outil, `CuriosityPalette`…) et la palette, et exécute le code Python installé à côté (`python/`). Depuis la 0.5.2, il est chargé au démarrage de Rhino, sans rien lancer ni télécharger.

Pas besoin de Rhino 8 : on compile avec le kit .NET installé dans `~/.dotnet` et le RhinoCommon 8 de NuGet, puis on empaquette avec le `yak` de Rhino 9. C'est cette version de RhinoCommon qui marque le paquet `rh8` : Rhino 7 ne le propose pas.

**Avant de construire**, sur la branche à publier :

1. relire `AGENTS.md` et `README.md` contre le code, dater la section de la version dans `CHANGELOG.md` ;
2. lancer les essais hors Rhino (`AGENTS.md`, §7) ; `tools/paquet.sh` relance lui-même `verif_py27.py`, `test_gestionnaires.py`, `test_vignettes.py` et `test_palette.py`, et s'arrête au premier échec ;
3. vérifier que la Release `pieces-…` existe (section 2).

**Construire** (version lue dans `plugin/manifest.yml`, recopiée dans `plugin/Curiosity.csproj`) :

```bash
tools/paquet.sh
```

Le paquet est produit dans `dist/paquet/curiosity-<version>-rh8_0-any.yak`. Il contient le lanceur, le code Python (`gdl/`, `rhino/`), les vignettes du sélecteur, les matières du mobilier, la palette (boutons, icônes, macros) et la liste de la banque d'images des cadres.

**Publier** (compte McNeel, `yak login` fait une fois) :

```bash
tools/paquet.sh --test
```

```bash
tools/paquet.sh --public
```

- `--test` publie sur `test.yak.rhino3d.com`, pour l'essayer chez soi.
- `--public` publie sur le Package Manager pour tout le monde.

**Essayer la version de test dans Rhino** : `_PackageManager`, roue dentée *Sources*, ajouter `https://test.yak.rhino3d.com/`, puis chercher `curiosity` en cochant « Inclure les préversions ».

**Nouvelle version du code** :
1. incrémenter `version:` dans `plugin/manifest.yml` (`0.5.2`…) et mettre sa description à jour (nombre de pièces de mobilier, outils) ;
2. lancer `tools/paquet.sh --test`, essayer le paquet dans Rhino ;
3. lancer `tools/paquet.sh --public`.

Une version publiée ne peut pas être remplacée. Le Package Manager signale la mise à jour aux utilisateurs.

Les **pièces d'Archicad** ne passent pas par ce paquet (section 2).

## Modèles 3D figés (Poly Haven…)

1. Ajouter les modèles voulus dans `sources/Poly Haven/selection.json` (identifiant Poly Haven, catégorie, nom français).
2. `python3 tools/polyhaven.py telecharger` (glTF 1k et vignettes dans `travail/polyhaven/`).
3. Dans Rhino 8 ou 9 : `_-RunPythonScript tools/rhino_maillages.py` (conversion en .3dm Rhino 7). Écarter les modèles de plus de 50 Mo.
4. `python3 tools/release.py --maillages N` avec un nouveau numéro de lot (seuls les nouveaux .3dm sont à publier : déplacer les anciens hors de `travail/polyhaven/3dm/`).
5. `python3 tools/polyhaven.py catalogue <adresse de la Release du lot>`, puis `python3 tools/release.py --publier`.

## 4. Ordre conseillé

1. ~~Dépôt GitHub (code + `editeurs/`).~~ Fait.
2. ~~`tools/release.py` et la synchronisation des objets dans le plugin.~~ Fait.
3. ~~Paquet Yak 0.1.1 publié sur yak.rhino3d.com (Rhino 7, 8, 9).~~ Fait.
4. ~~Passage à **Rhinothèque** : dépôt renommé, paquet `rhinotheque` 0.2.0 public, ancien paquet `gdl-rhino` retiré.~~ Fait le 04/12/2026.
5. ~~Passage à **Curiosity** (0.3.0) et modèles Poly Haven : dépôt renommé, Release `maillages-1`, Release d'objets avec les fiches, paquet public.~~ Fait. À vérifier : le retrait de `rhinotheque` (`yak yank rhinotheque 0.2.0`).
6. ~~Versions 0.4.0, 0.4.1, 0.5.0 et 0.5.1 sur le serveur de test (28 et 29/12/2026) ; Release `pieces-2026.12.28`.~~ Fait.
7. **0.5.2, première version 0.5 publique (30/12/2026)** : fusion d'`integration` dans `main`, `tools/paquet.sh --test`, essai dans Rhino, puis `tools/paquet.sh --public`. Ne pas supprimer la Release `objets-…` : la 0.3.0 publique s'en sert encore.
8. **0.5.3 (30/12/2026)** : réunion des huit branches, essais sur l'ensemble, `tools/paquet.sh --test`, essai au clavier dans Rhino, puis `tools/paquet.sh --public`.
9. Page Hors-Piste : passer le brouillon en publié une fois les liens connus (dépôt, paquet).
