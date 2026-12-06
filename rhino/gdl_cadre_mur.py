# -*- coding: utf-8 -*-
"""Mur d'accrochage : N cadres de formats variés rangés dans un rectangle sélectionné.

DÉMONSTRATION PROVISOIRE, isolée dans ce fichier. La vraie disposition serrée (« nesting ») est
l'outil commun de la branche « dispositions » ; quand son interface sera fixée, elle appellera
gdl_cadre.fabriquer / gdl_cadre.poser (voir docs/generateur-cadres.md) et ce fichier disparaîtra.
Ici le rangement est volontairement simple : des rangées, de gauche à droite et de haut en bas,
centrées dans le rectangle ; les cadres qui ne tiennent pas ne sont pas posés (et c'est dit).

Chaque cadre posé est un cadre Curiosity ordinaire, modifiable seul. Les réglages du mur sont gardés
sur le rectangle : relancer la commande sur le même rectangle les reprend et remplace les cadres.

Modulateurs (onglet Modulation) : rôle « cadre », le long de la suite des cadres (u = 0 pour le
premier, 1 pour le dernier). Cibles : largeur de la baguette, largeur du passe-partout, format,
finition, chacune avec ses bornes et son pas (gdl_cadre.BORNES).
"""
from __future__ import division, print_function, absolute_import
import json, random, time
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import gdl_core as core
import gdl_cadre as C
import gdl_cadre_images as IMG
import gdl_modulation as M

ID = "MUR-CADRES"
PREFIX = ID + ":"
ROLE = "cadre"
REGLAGES = "Curiosity Mur de cadres"   # texte utilisateur du rectangle : réglages du mur (JSON)
MUR = "Curiosity Mur"                  # texte utilisateur des cadres : identifiant du rectangle


def _cibles():
    """Réglages modulables, avec les bornes et le pas de gdl_cadre.BORNES (docs/modulation-interface.md)."""
    b = C.BORNES
    return [M.cible("baguette_largeur", "Largeur de la baguette", b["baguette_largeur"][0], b["baguette_largeur"][1],
                    b["baguette_largeur"][2], unite="m"),
            M.cible("pp_largeur", "Largeur du passe-partout", b["pp_largeur"][0], b["pp_largeur"][1],
                    b["pp_largeur"][2], unite="m"),
            M.cible("format", "Format (rang dans la liste, du 10 × 15 au 50 × 50)", b["format"][0], b["format"][1],
                    entier=True),
            M.cible("finition", "Finition (rang : chêne, noyer, noir, blanc, laiton, doré)", b["finition"][0],
                    b["finition"][1], entier=True)]


ORIENTATIONS = [("mixte", "Portraits et paysages mêlés"), ("portrait", "Portraits"), ("paysage", "Paysages")]


def cibles(values):
    return [(ROLE, "Cadres", _cibles())]


def _tabs():
    P = core.P
    fmts = [(c, l) for c, l, _w, _h in C.FORMATS]
    cadre = [t for t in C._tabs() if t[0] in ("Cadre", "Passe-partout")]
    image = [p for p in dict(C._tabs())["Image"] if p.name != "retourner"]
    return [("Mur", [
        P("nombre", "Nombre de cadres", "int", 9, 1, 60),
        P("ecart", "Écart entre les cadres", "length", 0.06, 0.0, 0.5),
        P("marge", "Marge au bord du rectangle", "length", 0.0, 0.0, 1.0),
        P("fmt_min", "Plus petit format", "choice", "18x24", options=fmts),
        P("fmt_max", "Plus grand format", "choice", "50x70", options=fmts),
        P("orientations", "Orientation", "choice", "mixte", options=ORIENTATIONS),
        P("tirage", "Tirage des formats n°", "int", 1, 1, 9999),
    ])] + cadre + [("Image", image)]


def contraindre(values, changed=""):
    v = dict(values)
    codes = [f[0] for f in C.FORMATS]
    a, b = codes.index(v.get("fmt_min", codes[0])), codes.index(v.get("fmt_max", codes[-1]))
    if a > b:   # bornes croisées : la dernière touchée l'emporte
        if changed == "fmt_min":
            v["fmt_max"] = codes[a]
        else:
            v["fmt_min"] = codes[b]
    return v


def _borner(param, x):
    lo, hi, pas = C.BORNES[param]
    x = max(lo, min(hi, x))
    if pas:
        x = round(x / pas) * pas
    return max(lo, min(hi, x))


def cadres(values):
    """Réglages de chaque cadre, dans l'ordre de pose : [(largeur, hauteur, réglages)] en mètres.
    Formats tirés entre les deux bornes, puis modulés (rang du format, finition, baguette, passe-partout)."""
    n = max(1, int(values.get("nombre") or 1))
    codes = [f[0] for f in C.FORMATS]
    a, b = sorted((codes.index(values.get("fmt_min", codes[0])), codes.index(values.get("fmt_max", codes[-1]))))
    rnd = random.Random(int(values.get("tirage") or 1) * 104729 + 7)
    fins = [f[0] for f in C.FINITIONS]
    regle = {"baguette_largeur": C._f(values, "baguette_largeur", 0.03), "pp_largeur": C._f(values, "pp_largeur", 0.05),
             "finition": float(fins.index(values.get("finition") or fins[0]))}
    loi = M.loi(values, None, lambda role, param: regle.get(param))
    base = dict((k, values.get(k)) for k in ("type", "forme", "profil", "baguette_profondeur", "verre", "pp", "pp_bas",
                                             "pp_couleur", "motif", "graine", "fichier"))
    out = []
    for i in range(n):
        u = i / float(n - 1) if n > 1 else 0.0
        rang = rnd.randint(a, b)
        paysage = {"portrait": False, "paysage": True}.get(values.get("orientations"), rnd.random() < 0.4)
        vals = dict(regle)
        vals["format"] = float(rang)
        vals = loi(ROLE, i, 0, u, 0.0, vals)
        f = C.FORMATS[int(_borner("format", vals["format"]))]
        w, h = (f[3], f[2]) if paysage else (f[2], f[3])
        r = dict(base)
        r.update({"baguette_largeur": _borner("baguette_largeur", vals["baguette_largeur"]),
                  "pp_largeur": _borner("pp_largeur", vals["pp_largeur"]),
                  "finition": fins[int(_borner("finition", vals["finition"]))]})
        out.append((w, h, r))
    return out


def ranger(tailles, largeur, hauteur, ecart):
    """Rangées centrées dans largeur × hauteur. tailles : [(l, h)] dans l'ordre de pose.
    -> [(rang du cadre, x du centre, y du centre)] depuis le centre du rectangle ; les cadres qui ne
    tiennent plus (rangée de trop, cadre trop grand) manquent dans la liste."""
    rangs, courant, x = [], [], 0.0
    for i, (l, h) in enumerate(tailles):
        if l > largeur + 1e-9 or h > hauteur + 1e-9:
            continue
        if courant and x + ecart + l > largeur + 1e-9:
            rangs.append(courant)
            courant, x = [], 0.0
        x += (ecart if courant else 0.0) + l
        courant.append(i)
    if courant:
        rangs.append(courant)
    # rangées gardées tant que la hauteur le permet
    gardes, total = [], 0.0
    for r in rangs:
        hr = max(tailles[i][1] for i in r)
        if total + (ecart if gardes else 0.0) + hr > hauteur + 1e-9:
            break
        total += (ecart if gardes else 0.0) + hr
        gardes.append(r)
    out, y = [], total / 2.0
    for r in gardes:
        hr = max(tailles[i][1] for i in r)
        lr = sum(tailles[i][0] for i in r) + ecart * (len(r) - 1)
        x = -lr / 2.0
        for i in r:
            out.append((i, x + tailles[i][0] / 2.0, y - hr / 2.0))
            x += tailles[i][0] + ecart
        y -= hr + ecart
    return out


def _zone(values):
    z = values.get("zone") or [3.0, 2.0]
    m = C._f(values, "marge")
    return max(0.05, z[0] - 2 * m), max(0.05, z[1] - 2 * m)


def build(values):
    """Aperçu : contour de la zone et de chaque cadre (dans le plan x, z)."""
    L, H = _zone(values)
    cs = cadres(values)
    rect = lambda cx, cz, l, h: rg.Polyline([rg.Point3d(cx - l / 2, 0, cz - h / 2), rg.Point3d(cx + l / 2, 0, cz - h / 2),
                                             rg.Point3d(cx + l / 2, 0, cz + h / 2), rg.Point3d(cx - l / 2, 0, cz + h / 2),
                                             rg.Point3d(cx - l / 2, 0, cz - h / 2)]).ToNurbsCurve()
    z = values.get("zone") or [3.0, 2.0]
    out = [(rect(0, 0, z[0], z[1]), (170, 170, 170), "")]
    for i, x, y in ranger([(w, h) for w, h, _r in cs], L, H, C._f(values, "ecart", 0.06)):
        w, h, r = cs[i]
        out.append((rect(x, y, w, h), C._finition(r["finition"])[2], ""))
        d = r["baguette_largeur"] if r.get("type") != "sousverre" else 0.0
        if d > 0 and w - 2 * d > 0.01 and h - 2 * d > 0.01:
            out.append((rect(x, y, w - 2 * d, h - 2 * d), C._finition(r["finition"])[2], ""))
    return out


def spec(preset=None):
    return {"id": ID, "name": "Mur de cadres", "dialog_title": "Mur d'accrochage (démonstration)",
            "general": [], "tabs": _tabs(), "constrain": contraindre, "build": build, "creer": creer,
            "modulation": cibles, "version": "mur" + C.VERSION,
            "meta": {"source": "Générateur de cadre de Curiosity"}}


def familles():
    return {C.CATEGORIE: {"Mur de cadres": [("Mur d'accrochage", PREFIX, None, "Essentiel", C.PROVENANCE)]}}


def retirer(doc, cid):
    """Supprime les cadres posés par un mur précédent sur ce rectangle. Rend leur nombre."""
    n = 0
    for obj in list(doc.Objects.FindByObjectType(rdo.ObjectType.InstanceReference)):
        if obj.Attributes.GetUserString(MUR) == str(cid):
            ancien = obj.InstanceDefinition
            doc.Objects.Delete(obj, True)
            try:
                if ancien is not None and not ancien.InUse(0):
                    doc.InstanceDefinitions.Delete(ancien.Index, True, True)
            except Exception:
                pass
            n += 1
    return n


def generer(doc, cid, values):
    """Pose les cadres du mur sur le rectangle cid. -> (identifiants posés, nombre demandé, secondes)."""
    t0 = time.time()
    plan, dims = C.rectangle(rs.coercecurve(cid), doc)
    if plan is None:
        return None, dims, 0.0
    k = core.unit_factor(doc)
    values = dict(values)
    values["zone"] = [dims[0] / k, dims[1] / k]
    retirer(doc, cid)
    cs = cadres(values)
    L, H = _zone(values)
    ids = []
    for i, x, y in ranger([(w, h) for w, h, _r in cs], L, H, C._f(values, "ecart", 0.06)):
        w, h, r = cs[i]
        p = rg.Plane(plan.Origin + plan.XAxis * (x * k) + plan.YAxis * (y * k), plan.XAxis, plan.YAxis)
        oid = C.poser(doc, p, w, h, r, i)
        if oid is None:
            continue
        obj = doc.Objects.FindId(oid)
        attr = obj.Attributes.Duplicate()
        attr.SetUserString(MUR, str(cid))
        doc.Objects.ModifyAttributes(obj, attr, True)
        ids.append(oid)
    if ids:
        doc.Groups.Add("Mur de cadres", ids)
    c = doc.Objects.FindId(cid) if not isinstance(cid, rdo.RhinoObject) else cid
    if c is not None:   # réglages gardés sur le rectangle, pour une régénération
        attr = c.Attributes.Duplicate()
        garde = dict(values)
        mod = garde.get("modulation")
        if isinstance(mod, dict) and not mod.get("actif"):
            garde.pop("modulation")
        attr.SetUserString(REGLAGES, json.dumps(garde, sort_keys=True, ensure_ascii=not core.IRONPYTHON))
        doc.Objects.ModifyAttributes(c, attr, True)
    return ids, len(cs), time.time() - t0


def creer(spec_):
    doc = sc.doc
    cid, ok = C.designer_rectangle("Rectangle du mur d'accrochage (les cadres sont rangés dedans)", False)
    if not cid:
        return None
    plan, dims = C.rectangle(rs.coercecurve(cid), doc)
    if plan is None:
        rs.MessageBox(dims + "\nRien n'a été posé.", 0, "Mur de cadres")
        return None
    k = core.unit_factor(doc)
    values = core.defaults_of(spec_["tabs"], spec_["general"])
    try:   # réglages d'un mur déjà posé sur ce rectangle
        values.update(json.loads(doc.Objects.FindId(cid).Attributes.GetUserString(REGLAGES) or "{}"))
    except ValueError:
        pass
    values["zone"] = [dims[0] / k, dims[1] / k]
    values = core.ask_options(spec_, values, doc)
    if values is None or values == core.SWAP:
        return None
    ids, demandes, duree = generer(doc, cid, values)
    if ids is None:
        return None
    print("Mur de cadres : %d cadre(s) posé(s) sur %d demandé(s), en %.1f s." % (len(ids), demandes, duree))
    if len(ids) < demandes:
        print("Les autres ne tiennent pas dans le rectangle : agrandir le rectangle, réduire les formats ou l'écart.")
    print("Les images se voient en mode d'affichage Rendu. Chaque cadre se modifie seul (commande Curiosity).")
    doc.Views.Redraw()
    return ids
