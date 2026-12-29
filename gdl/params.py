# -*- coding: utf-8 -*-
"""Lecture de paramlist.xml (paramètres d'un objet ou d'une macro)."""
from __future__ import division, print_function, absolute_import
import copy
import xml.etree.ElementTree as ET


class GArray(object):
    """Tableau GDL à une ou deux dimensions, indices à partir de 1."""

    def __init__(self, d1=0, d2=0):
        self.d1, self.d2, self.data = d1, d2, {}

    def __deepcopy__(self, memo):
        n = GArray(self.d1, self.d2)      # copy.deepcopy ordinaire : dix fois plus lent, à chaque appel de macro
        n.data = dict((k, copie(v)) for k, v in self.data.items())
        return n

    def key(self, idx):
        return tuple(int(round(i)) for i in idx)

    def get(self, idx, default=0.0):
        k = self.key(idx)
        if len(k) == 1 and self.d2 and k not in self.data:
            # a[i] sur un tableau 2D : la ligne i (tableau 1D)
            row = GArray()
            for (i, j), v in [(kk, vv) for kk, vv in self.data.items() if len(kk) == 2 and kk[0] == k[0]]:
                row.set([j], v)
            return row if row.data else default
        return self.data.get(k, default)

    def set(self, idx, value):
        k = self.key(idx)
        if len(k) == 1 and isinstance(value, GArray):
            # a[i] = tableau : un élément GDL n'est jamais un tableau, c'est la ligne i d'un 2D
            for kk, v in value.data.items():
                self.set([k[0], kk[0]] if len(kk) == 1 else [k[0]] + list(kk[1:]), v)
            self.d1 = max(self.d1, k[0])
            return
        self.data[k] = value
        self.d1 = max(self.d1, k[0])
        if len(k) > 1:
            self.d2 = max(self.d2, k[1])


def garray_of(v):
    """Liste Python (1 ou 2 dimensions, ex. relue d'un JSON) -> GArray ; autre valeur inchangée."""
    if not isinstance(v, (list, tuple)):
        return v
    a = GArray()
    for i, row in enumerate(v):
        if isinstance(row, (list, tuple)):
            for j, x in enumerate(row):
                a.set((i + 1, j + 1), x)
        else:
            a.set((i + 1,), row)
    return a


class GDict(dict):
    """Dictionnaire GDL (DICT) : clés en minuscules, valeurs nombres, chaînes, GArray ou GDict."""

    def __deepcopy__(self, memo):
        n = GDict()
        for k, v in self.items():
            n[k] = copie(v)
        return n


def copie(v):
    """Copie indépendante d'une valeur GDL ; nombres et chaînes ne se modifient pas, ils sont rendus tels quels."""
    return copy.deepcopy(v) if isinstance(v, (GArray, GDict, list, dict)) else v


def _dict_from_xml(el):
    out = GDict()
    for c in el:
        name = c.get("Name")
        if not name:
            continue
        out[name.lower()] = _dict_from_xml(c) if c.tag == "Dictionary" else _conv(c.tag, c.text)
    return out


_FLOATS = {"Length", "Angle", "RealNum"}
_INTS = {"Integer", "Boolean", "PenColor", "FillPattern", "LineType", "Material",
         "BuildingMaterial", "Profile"}


def _conv(tag, text):
    text = (text or "").strip()
    if tag in _FLOATS:
        try:
            return float(text)
        except ValueError:
            return 0.0
    if tag in _INTS:
        try:
            return int(float(text))
        except ValueError:
            return 0
    if tag != "String":
        try:
            return float(text)
        except ValueError:
            pass
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1]
    return text


class ParamSet(object):
    """name (en minuscules) -> valeur par défaut ; types conservés à part."""

    def __init__(self):
        self.defaults, self.types, self.labels = {}, {}, {}
        self.order = []   # (tag, nom d'origine, libellé, drapeaux) dans l'ordre du fichier

    @classmethod
    def from_xml(cls, path):
        ps = cls()
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError):
            return ps
        params = root.find("Parameters")
        if params is None:
            return ps
        for el in params:
            name = el.get("Name")
            if not name:
                continue
            d = el.find("Description")
            label = d.text.strip().strip('"') if d is not None and d.text else name
            fl = el.find("Flags")
            flags = set(c.tag.replace("ParFlg_", "") for c in fl) if fl is not None else set()
            ps.order.append((el.tag, name, label, flags))
            if el.tag == "Title":
                continue
            key = name.lower()
            ps.types[key] = el.tag
            d = el.find("Description")
            if d is not None and d.text:
                ps.labels[key] = d.text.strip().strip('"')
            av = el.find("ArrayValues")
            if av is not None:
                arr = GArray(int(av.get("FirstDimension", "0") or 0),
                             int(av.get("SecondDimension", "0") or 0))
                for a in av.findall("AVal"):
                    row = int(a.get("Row", "1"))
                    col = a.get("Column")
                    idx = (row,) if col is None else (row, int(col))
                    arr.set(idx, _conv(el.tag, a.text))
                ps.defaults[key] = arr
            elif el.tag == "Dictionary":
                v = el.find("Value")
                ps.defaults[key] = _dict_from_xml(v) if v is not None else GDict()
            else:
                v = el.find("Value")
                ps.defaults[key] = _conv(el.tag, v.text if v is not None else "")
        return ps


KIND = {"Length": "length", "Angle": "real", "RealNum": "real", "Integer": "int",
        "Boolean": "bool", "Material": "int", "PenColor": "int", "FillPattern": "int",
        "LineType": "int", "BuildingMaterial": "int", "Profile": "int", "String": "string"}
GENERAL = ("a", "b", "zzyzx")


def ui_layout(ps):
    """Regroupe les paramètres visibles en (général, [(onglet, [champs])]).

    Champ : (kind, nom, libellé, défaut, enfant). Les titres de premier niveau
    deviennent des onglets, les titres enfants des intertitres.
    Provisoire : l'interface exacte viendra de ui.gdl.
    """
    general, tabs, cur = [], [], None
    for tag, name, label, flags in ps.order:
        key = name.lower()
        if "Hidden" in flags:
            continue
        if tag == "Title":
            if "Child" in flags and cur is not None:
                cur[1].append(("title", name, label, None, True))
            else:
                cur = (label, [])
                tabs.append(cur)
            continue
        if tag not in KIND or isinstance(ps.defaults.get(key), GArray):
            continue
        field = (KIND[tag], name, label, ps.defaults.get(key), "Child" in flags)
        if key in GENERAL:
            general.append(field)
        else:
            if cur is None:
                cur = ("Paramètres", [])
                tabs.insert(0, cur)
            cur[1].append(field)
    return general, [t for t in tabs if any(f[0] != "title" for f in t[1])]
