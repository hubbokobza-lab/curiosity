# -*- coding: utf-8 -*-
"""Cadres offerts à la disposition dans une emprise (docs/disposition-interface.md).

gdl_disposer lit la liste DISPOSABLES de ce module : chaque entrée est un modèle de cadre de
gdl_cadre, fabriqué à la taille de la place. La disposition ne transporte que des couleurs ; pour
garder les matériaux et l'image, la fonction rend une seule géométrie : une référence au bloc du
cadre (gdl_cadre.fabriquer), que la disposition imbrique dans le sien.

Limite connue : la disposition fait une définition par élément et par taille. Tous les cadres d'une
même taille montrent donc la même image ; l'image change d'une taille à l'autre.
"""
from __future__ import division, print_function, absolute_import
import Rhino.Geometry as rg
import scriptcontext as sc
import gdl_core as core
import gdl_cadre as C
import gdl_modulation as M

# largeur, épaisseur, hauteur (mètres) : formats courants, portraits et paysages
TAILLES = [(0.30, 0.025, 0.40), (0.40, 0.025, 0.50), (0.50, 0.025, 0.70), (0.24, 0.025, 0.30),
           (0.40, 0.025, 0.30), (0.70, 0.025, 0.50), (0.30, 0.025, 0.30)]


def cadre(dims, reglages):
    """Cadre à la taille de la place : dims["A"] × dims["ZZYZX"] hors tout, face vers -Y.
    L'épaisseur demandée (dims["B"]) donne la profondeur de la baguette, dans ses limites."""
    doc = sc.doc
    A, Z = float(dims.get("A") or 0.3), float(dims.get("ZZYZX") or 0.4)
    r = dict(reglages or {})
    B = dims.get("B")
    if B and r.get("type") != "sousverre":
        r["baguette_profondeur"] = max(C.PROFONDEUR[0], min(C.PROFONDEUR[1], float(B)))
    # une image par taille : le rang du tirage vient de la taille
    rang = int(round(A * 1000)) * 31 + int(round(Z * 1000)) * 17
    f = C.fabriquer(doc, A, Z, r, rang)
    if f["definition"] < 0:
        return []
    k = core.unit_factor(doc)
    # le bloc du cadre est déjà à l'échelle du document ; la disposition multiplie par k : on divise ici
    xf = rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k)
    d = doc.InstanceDefinitions[f["definition"]]
    return [(rg.InstanceReferenceGeometry(d.Id, xf), C._finition(f["valeurs"].get("finition"))[2], "solid")]


def encombrement(dims, reglages):
    l, h, p = C.encombrement(float(dims.get("A") or 0.3), float(dims.get("ZZYZX") or 0.4), reglages)
    return (l, p, h)


def _entree(nom, reglages):
    return {"nom": "Cadre : " + nom, "objet": cadre, "tailles": list(TAILLES), "reglages": dict(reglages),
            "encombrement": encombrement, "libelle": "Cadre : %s (cadres)" % nom}


DISPOSABLES = [_entree(n, dict((k, v) for k, v in C.PRESETS[n].items() if k not in ("format", "largeur", "hauteur")))
               for n in C.ORDRE_PRESETS]


def cibles():
    """Réglages d'un cadre qu'une disposition pourrait moduler, avec bornes et pas
    (docs/modulation-interface.md). Format et finition sont des rangs dans gdl_cadre.FORMATS et
    gdl_cadre.FINITIONS. La disposition dans une emprise ne module aujourd'hui que l'écart et la
    taille : ces cibles attendent qu'elle sache passer des réglages modulés à objet(dims, reglages)."""
    b = C.BORNES
    return [M.cible("baguette_largeur", "Largeur de la baguette", b["baguette_largeur"][0], b["baguette_largeur"][1],
                    b["baguette_largeur"][2], unite="m"),
            M.cible("pp_largeur", "Largeur du passe-partout", b["pp_largeur"][0], b["pp_largeur"][1],
                    b["pp_largeur"][2], unite="m"),
            M.cible("format", "Format (rang dans la liste)", b["format"][0], b["format"][1], entier=True),
            M.cible("finition", "Finition (rang : chêne, noyer, noir, blanc, laiton, doré)", b["finition"][0],
                    b["finition"][1], entier=True)]


def moduler(reglages, vals):
    """Réglages d'un cadre corrigés par des valeurs modulées (clés de cibles()), ramenées dans les
    bornes de gdl_cadre.BORNES. Rend (réglages, rang du format ou None)."""
    r = dict(reglages or {})
    def borne(param, x):
        lo, hi, pas = C.BORNES[param]
        x = max(lo, min(hi, float(x)))
        return max(lo, min(hi, round(x / pas) * pas)) if pas else x
    for cle in ("baguette_largeur", "pp_largeur"):
        if vals.get(cle) is not None:
            r[cle] = borne(cle, vals[cle])
    if vals.get("finition") is not None:
        r["finition"] = C.FINITIONS[int(borne("finition", vals["finition"]))][0]
    rang = int(borne("format", vals["format"])) if vals.get("format") is not None else None
    return r, rang
