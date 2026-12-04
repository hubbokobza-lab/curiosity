# Publier la bibliothèque et la tenir à jour chez les utilisateurs

Le principe : on sépare le **code** (plugin Rhino) des **données** (objets GDL), parce qu'ils ne se mettent pas à jour au même rythme.

| Quoi | Où | Mise à jour chez l'utilisateur |
|---|---|---|
| Code : `gdl/`, `rhino/` | Rhino Package Manager (Yak) | Le Gestionnaire de paquets signale la nouvelle version. L'utilisateur clique sur « Mettre à jour ». |
| Objets : HSF essentiels, `editeurs/` | Release GitHub (un zip versionné) | Automatique : au lancement, le plugin compare sa version à la dernière Release et télécharge le zip s'il y a plus récent. |
| Objets Archicad (.gsm Rivage) | Même Release GitHub | Téléchargement manuel. Dans l'agence, on peut lier la bibliothèque à un dossier partagé ou synchronisé. |

Avec ce découpage, ajouter un objet (une nouvelle lampe, par exemple) se fait par une simple Release GitHub, sans republier le plugin.

## 1. Dépôt GitHub (fait le 04/12/2026)

Dépôt public : https://github.com/hubbokobza-lab/gdl-rhino

1. Ajouter un `.gitignore` qui exclut `gsm/`, `hsf/`, `travail/`, `cache/`, `old/`, `__pycache__/` et `editeurs/*/_origine/*.gsm`. La bibliothèque GRAPHISOFT pèse à elle seule 1 Go.
2. Créer le dépôt : `git init`, premier commit, puis `gh repo create <nom> --private --source . --push`.
3. Garder les crédits : `NOTICE` (CC BY 4.0 GRAPHISOFT) et la licence des objets Rivage.

## 2. Release des objets (les données)

1. Construire le zip : les HSF de niveau « Essentiel » et « Avancé », plus `editeurs/*/hsf`, plus `catalogue.json` (version, date, liste des objets). Un script `tools/release.py` est à écrire.
2. Publier : `gh release create objets-2026.12.04 objets.zip "editeurs/Boîte à Part/Bibliothèque Rivage/"*.gsm --notes "…"`.
3. Côté plugin (à coder dans `rhino/gdl_lib.py`) :
   - au démarrage, interroger `https://api.github.com/repos/<owner>/<repo>/releases/latest` ;
   - si le tag est plus récent que la version locale, télécharger `objets.zip` dans `%APPDATA%`/`~/Library/Application Support/GDL-Rhino/` ;
   - charger la bibliothèque depuis ce dossier.

   Le dépôt doit être **public** pour que cela marche sans jeton. Avec un dépôt privé, il faudrait distribuer un jeton, ce qui est à éviter.

## 3. Paquet Rhino (Yak)

Avec Rhino 8, la voie la plus simple pour du Python est l'éditeur de scripts :

1. `_ScriptEditor`, puis *File › Create Project*. Ajouter `rhino/gdl.py` comme commande (`GDL`), et `gdl/` et `rhino/*.py` comme bibliothèques.
2. Dans *Project › Publish* : nom du paquet (par ex. `gdl-rhino`), version (semver `1.0.0`), auteur, URL du dépôt et icône. L'éditeur produit le `.rhp` et le paquet `.yak`.
3. En ligne de commande, Yak se trouve dans `"/Applications/Rhino 8.app/Contents/Resources/bin/yak"` sur Mac ou `"C:\Program Files\Rhino 8\System\Yak.exe"` sur Windows :
   - `yak login` ouvre la connexion avec le compte Rhino (McNeel) ;
   - `yak push gdl-rhino-1.0.0-rh8-any.yak` publie le paquet ;
   - pour un essai privé d'abord : `yak push --source https://test.yak.rhino3d.com …`.
4. Chaque nouvelle version demande d'incrémenter le numéro, puis de refaire *Publish* et `yak push`. Une version publiée ne se remplace pas, on en pousse une nouvelle.
5. Les utilisateurs installent le paquet par `_PackageManager` en cherchant `gdl-rhino`, et le Gestionnaire leur signale les mises à jour.

## 4. Ordre conseillé

1. ~~Dépôt GitHub (code + `editeurs/`).~~ Fait.
2. `tools/release.py` et la synchronisation des objets dans le plugin.
3. Projet ScriptEditor, puis paquet Yak, d'abord sur le serveur de test, ensuite en public.
4. Page Hors-Piste : passer le brouillon en publié une fois les liens connus (dépôt, paquet).
