# -*- coding: utf-8 -*-
"""Index des objets et macros convertis en HSF (dossiers contenant scripts/)."""
from __future__ import division, print_function, absolute_import
import io
import os
import json
import unicodedata
import sys

# Rhino 7 (IronPython 2.7) : son json échoue sur les caractères accentués avec ensure_ascii=True
IRONPYTHON = sys.platform == "cli"


def norm(t):
    return unicodedata.normalize("NFC", t).strip().lower()
from .params import ParamSet


def lire_texte(path, errors="strict"):
    """Contenu d'un fichier texte UTF-8 (marqueur BOM retiré), lu en binaire puis décodé.
    Rhino 7 (IronPython 2.7) plante sur les accents avec io.open en mode texte."""
    with io.open(path, "rb") as f:
        txt = f.read().decode("utf-8", errors)
    return txt[1:] if txt[:1] == u"\ufeff" else txt


class Part(object):
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        self._params = None

    def script(self, name):
        p = os.path.join(self.path, "scripts", name)
        if os.path.exists(p):
            return lire_texte(p, "replace")
        return None

    @property
    def params(self):
        if self._params is None:
            self._params = ParamSet.from_xml(os.path.join(self.path, "paramlist.xml"))
        return self._params

    def __repr__(self):
        return "Part(%s)" % self.name


class Library(object):
    def __init__(self, roots, cache_file=None):
        self.roots = [roots] if isinstance(roots, str) else list(roots)
        self.cache_file = cache_file
        self.index = {}
        self.duplicates = {}
        self._load()

    def _scan(self):
        paths = []
        for root in self.roots:
            for dp, dn, _fn in os.walk(root):
                if "scripts" in dn:
                    paths.append(dp)
                    dn[:] = [d for d in dn if d != "scripts"]
        return sorted(paths)

    def _regle(self):
        """Signature de la règle has_3d : le cache des objets 3D est refait si library.py change."""
        try:
            return "%d" % os.path.getmtime(os.path.abspath(__file__))
        except Exception:
            return ""

    def _load(self):
        paths = None
        self._has3d = {}
        if self.cache_file and os.path.exists(self.cache_file):
            try:
                data = json.loads(lire_texte(self.cache_file))
                if data.get("roots") == self.roots:
                    paths = data["paths"]
                    if data.get("regle") == self._regle():
                        self._has3d = data.get("has3d") or {}
            except Exception:
                paths = None
        self.paths = paths
        if paths is None:
            paths = self.paths = self._scan()
            self._save()
        for p in paths:
            key = norm(os.path.basename(p))
            if key in self.index:
                self.duplicates.setdefault(key, [self.index[key].path]).append(p)
            else:
                self.index[key] = Part(p)

    def find(self, name):
        key = norm(name)
        for cand in (key, key + " 27", key.replace("_", " ")):
            if cand in self.index:
                return self.index[cand]
        return None

    def is_macro(self, part):
        return "macros" in part.path.lower()

    def _save(self):
        if not self.cache_file:
            return
        try:
            d = os.path.dirname(self.cache_file)
            if d and not os.path.isdir(d):
                os.makedirs(d)
            with io.open(self.cache_file, "w", encoding="utf-8") as f:
                f.write(u"" + json.dumps({"roots": self.roots, "paths": self.paths, "regle": self._regle(),
                                          "has3d": self._has3d}, ensure_ascii=not IRONPYTHON))
        except Exception:  # cache facultatif
            pass

    def objects(self):
        # has_3d teste l'existence de fichiers : très lent sur un disque réseau (environ 70 ms par
        # objet sur le serveur de l'agence). Le résultat est gardé dans le cache de l'index.
        out, nouveau = [], False
        for p in self.index.values():
            if self.is_macro(p):
                continue
            v = self._has3d.get(p.path)
            if v is None:
                v = self._has3d[p.path] = bool(self.has_3d(p))
                nouveau = True
            if v:
                out.append(p)
        if nouveau:
            self._save()
        return out

    def has_3d(self, part):
        return os.path.exists(os.path.join(part.path, "scripts", "3d.gdl"))
