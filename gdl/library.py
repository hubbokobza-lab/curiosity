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


class Part(object):
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        self._params = None

    def script(self, name):
        p = os.path.join(self.path, "scripts", name)
        if os.path.exists(p):
            with io.open(p, encoding="utf-8-sig", errors="replace") as f:
                return f.read()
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

    def _load(self):
        paths = None
        if self.cache_file and os.path.exists(self.cache_file):
            try:
                with io.open(self.cache_file, encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("roots") == self.roots:
                    paths = data["paths"]
            except Exception:
                paths = None
        if paths is None:
            paths = self._scan()
            if self.cache_file:
                try:
                    with io.open(self.cache_file, "w", encoding="utf-8") as f:
                        json.dump({"roots": self.roots, "paths": paths}, f, ensure_ascii=not IRONPYTHON)
                except Exception:  # cache facultatif
                    pass
        self.paths = paths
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

    def objects(self):
        return [p for p in self.index.values()
                if not self.is_macro(p) and (os.path.exists(os.path.join(p.path, "scripts", "3d.gdl"))
                                             or self.maitre_seul(p))]

    # Objets dont la 3D vient du script maître (1d.gdl appelle une macro 3D), sans 3d.gdl.
    # Garde-corps (lisses, extrémités de lisse), meubles de cuisine (KitchenGeneralMacro) et murs-rideaux
    # (6 cadres, 2 panneaux).
    MAITRE_SEUL = ("garde-corps", u"el\u00e9ments de cuisine", "murs rideaux")

    def maitre_seul(self, part):
        low = unicodedata.normalize("NFC", part.path).lower()
        return any(m in low for m in self.MAITRE_SEUL) and "call" in (part.script("1d.gdl") or "").lower()
