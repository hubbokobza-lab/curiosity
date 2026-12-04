# GDL-Rhino

Reproduction des objets paramétriques Archicad (GDL) sous Rhino (Python).

- `gdl/` : interpréteur GDL en Python pur (lexer, expressions, transformations, primitives), produit une scène neutre.
- `rhino/` : couche Rhino (UI à onglets, blocs, commande `gdl.py`).
- `tools/` : `run_part.py "<objet>"` (test d'un objet), `batch.py` (rapport sur toute la bibliothèque).
- `editeurs/<éditeur>/` : objets hors Archicad (sources HSF dans `hsf/`, générateur, .gsm). Ex. lampes Rivage de Boîte à Part : `python3 "editeurs/Boîte à Part/build_rivage.py" --gsm`.
- `convert.sh` : conversion de la bibliothèque Archicad en HSF (gsm/ et hsf/ ne sont pas versionnés).
- `ref/`, `old/`, `cache/` : aperçus, archives, index et résultats de batch.

Lancer Python avec `-B` pour éviter les __pycache__.
