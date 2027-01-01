# -*- coding: utf-8 -*-
"""Générateur « Profil » : pièces tournées (balustre, poteau, pied de table) et moulures, faites d'éléments empilés ou d'une courbe dessinée.

On choisit d'abord « Pièce tournée » ou « Moulure ». La pièce se pose en un point ; avec un nom, elle devient aussi un bloc que le garde-corps, les
pieds de meuble et la moulure emploient à leur taille (gdl_tour_bloc). D'après une courbe, la pièce la suit (gdl_suivi_courbe).
Calcul : tour_plan.py, tour_edit.py. Fenêtre : gdl_tour_options.py. Note : docs/generateur-profil.md. Essai : tools/test_tour.py."""
from __future__ import division, print_function, absolute_import
import math
import sys
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core as core
import gdl_fenetre
import gdl_lien
import gdl_matieres as MA
import gdl_suivi_courbe
import gdl_teintes
import gdl_tour_bloc as B
import gdl_tour_options as O
import tour_edit as E
import tour_plan as T

ID, PREFIX, VERSION = "TOUR", "TOUR:", "1"
BOIS = [("chene", u"Chêne", MA.CHENE), ("chene_clair", u"Chêne clair", MA.CHENE_CLAIR), ("cerisier", u"Cerisier", MA.CERISIER), ("noyer", u"Noyer", MA.NOYER_FIL),
        ("noyer_fonce", u"Noyer foncé", MA.NOYER_FONCE), ("teck", u"Teck", MA.TECK), ("fonce", u"Bois teinté foncé", MA.PIED_FONCE), ("peint", u"Peint en blanc", (238, 236, 230)),
        ("noir", u"Peint en noir", (38, 38, 40))]
TEINTE = gdl_teintes.Table(dict((c, rgb) for c, _n, rgb in BOIS), "bois")
PAS = 200                       # points lus sur une courbe dessinée


# ----------------------------------------------------------------------------
# Réglages
# ----------------------------------------------------------------------------
def recette(v):
    v = E.accorder(v)
    libre = v["modele"] == E.COURBE and v.get("profil")
    return B.recette([] if libre else v["pile"]["es"], None if libre else v["hauteur"], v["usage"],
                     v["bois"] if gdl_teintes.dynamique(v.get("bois")) else TEINTE.get(v.get("bois"), MA.CHENE), v["profil"] if libre else None)


def build(v):
    return B.geometrie(recette(v))


def _enregistrer(v):
    """Bouton de la fenêtre : le bloc est fait tout de suite, « Annuler » ne le retire pas."""
    source, dit = B.enregistrer(sc.doc, v.get("nom"), recette(v))
    if source:
        dit += u" Il est proposé dans " + (u"l'outil Moulure." if v["usage"] == E.MOULURE else u"le garde-corps (poteaux, barreaux) et les pieds de meuble.")
        dit += u" « Annuler » ferme la fenêtre sans poser de pièce ; le bloc reste."
    return {"bloc_dit": dit if source else u"Pas de bloc : " + dit}


def _dit_bloc(v):
    return v.get("bloc_dit") or u"Un nom, puis le bouton. Le même nom met le bloc à jour, et tout ce qui l'emploie. À la validation, le bloc nommé est mis à jour aussi."


def _message(v):
    if v.get("modele") == E.COURBE:
        return u"La pièce suit votre courbe : c'est elle qu'on modifie dans le dessin."
    return v.get("message") or (u"Les points bleus se tirent à la souris. Hauteur changée : seuls les fûts, poires et fuseaux s'allongent." if v.get("usage") != E.MOULURE
                                else u"Les points bleus se tirent à la souris. La saillie est comptée depuis le mur.")


def _croquis(usage):
    """Petit dessin du choix de départ, dans une case de 84 pixels."""
    p = T.piece(T.modele(E.DEPART[usage]), None, "silhouette")
    H, L = p.hauteur, p.large
    if usage == E.MOULURE:
        f = 46.0 / H
        return [("f", [(16, 8), (24, 8), (24, 72), (16, 72)], "dessus", None), ("f", [(24 + f * x, 64 - f * z) for x, z in T.profil_mur(p)], "bois", None)]
    f, g = 68.0 / H, 26.0 / L       # élargi pour se lire à cette taille
    c = [(39 + g * r, 74 - f * z) for r, z in p.contour]
    return [("f", c + [(78 - x, y) for x, y in reversed(c)], "bois", None)]


def _tabs(v):
    P, L = core.P, E.D_MAXI
    pile = P("pile", u"Éléments", "widget", v["pile"], options=lambda dlg, p, x: O.Atelier().configurer(dlg, x))
    pile.pleine_ligne = True
    return [
        (u"Éléments", [
            pile, gdl_fenetre.constat("aide_pile", u"", _message, 430),
            P("e_t", u"Élément choisi", "choice", v["e_t"], options=[(t, T.TYPES[t][0]) for t in T.ORDRE]),
            P("e_h", u"Hauteur", "length", v["e_h"], T.H_MINI, E.H_MAXI), P("e_d", u"Diamètre", "length", v["e_d"], .001, L),
            P("e_d2", u"Second diamètre (col, creux, haut)", "length", v["e_d2"], .001, L), P("e_s", u"Saillie", "length", v["e_s"], .0005, L / 2),
            P("e_s2", u"Seconde saillie (creux, haut)", "length", v["e_s2"], .0005, L / 2), P("e_n", u"Nombre", "int", v["e_n"], 1, 40),
            P("e_ret", u"Retourné", "bool", v["e_ret"]), P("e_decor", u"Décor", "choice", v["e_decor"], options=T.DECORS),
            P("e_dn", u"Nombre de motifs autour", "int", v["e_dn"], 2, 48), P("e_pas", u"Pas de la torsade", "length", v["e_pas"], .01, 2.0)]),
        (u"Pièce", [
            P("hauteur", u"Hauteur totale", "length", v["hauteur"], .01, E.H_MAXI), P("section", u"Section brute", "length", v["section"], .002, L),
            P("saillie", u"Saillie totale", "length", v["saillie"], .001, L / 2),
            P("base", u"Base", "choice", v["base"], options=T.BOUTS[1:]), P("tete", u"Tête", "choice", v["tete"], options=T.BOUTS[1:]),
            P("symetrie", u"Haut et bas symétriques", "bool", 0), gdl_teintes.marquer(P("bois", u"Matière", "choice", v["bois"], options=[(c, n) for c, n, _r in BOIS]), BOIS)]),
        (u"Bloc", [
            P("nom", u"Nom du bloc", "string", ""), gdl_fenetre.bouton("faire_bloc", u"", u"Enregistrer comme bloc", _enregistrer),
            gdl_fenetre.constat("dit_bloc", u"", _dit_bloc, 430)]),
    ]


def habillage(_s):
    el = ["pile", "aide_pile", "e_t", "e_h", "e_d", "e_d2", "e_s", "e_s2", "e_n", "e_ret", "e_decor", "e_dn", "e_pas"]
    return {"images": {"nom": "usage", "choix": [(E.TOURNEE, u"Pièce tournée", None, _croquis(E.TOURNEE)), (E.MOULURE, u"Moulure", None, _croquis(E.MOULURE))],
                       "courant": lambda v: v.get("usage")},
            "dessus": ("modele",), "sans_effet": E.sans_effet, "hauteur": 560,
            "onglets": [(u"Éléments", "forme", [("", el)]), (u"Pièce", "cotes", [("", ["hauteur", "section", "saillie", "base", "tete", "symetrie", "bois"])]),
                        (u"Bloc", "elements", [("", ["nom", "faire_bloc", "dit_bloc"])])]}


def constrain(v, changed=""):
    if changed and changed != "bloc_dit" and v.get("bloc_dit"):
        v = dict(v, bloc_dit="")            # la phrase parlait de la pièce d'avant
    return E.accorder(v, changed)


def apres_options(v, doc):
    """Après OK : le bloc nommé est fait ou mis à jour. La pièce est posée même si le nom est refusé."""
    v = dict(E.accorder(dict(v, pile=dict(v["pile"], i=0))), message="", bloc_dit="")
    v["nom"] = (v.get("nom") or u"").strip()
    if v["nom"]:
        r = recette(v)
        d = doc.InstanceDefinitions.Find(v["nom"])
        import json
        if B.lire(d) is None or json.dumps(B.lire(d), sort_keys=True) != json.dumps(json.loads(json.dumps(r)), sort_keys=True):
            source, dit = B.enregistrer(doc, v["nom"], r)
            Rhino.RhinoApp.WriteLine(u"Curiosity : " + dit)
            if not source:
                rs.MessageBox(u"Le bloc n'a pas été enregistré : " + dit, 0, u"Profil")
    return v


def changer_type(avant, v):
    """« Changer de type… » : le nouveau modèle, avec la matière, le nom du bloc et la hauteur voulue de la pièce d'avant."""
    m, usage = v["modele"], E.usage_de(v["modele"]) if v["modele"] != E.COURBE else avant.get("usage")
    r = dict(v, usage=usage, bois=avant.get("bois") if avant.get("usage") == usage else v.get("bois"), nom=avant.get("nom") or "", bloc_dit="")
    if m == E.COURBE:
        return E.accorder(dict(r, profil=avant.get("profil")))
    r = E.accorder(r, "modele")
    vieux = avant.get("modele")
    if avant.get("usage") == usage and vieux != E.COURBE and abs(avant["hauteur"] - T.piece(T.modele(vieux)).hauteur) > 1e-4:
        r = E.accorder(dict(r, hauteur=avant["hauteur"]), "hauteur")
    return r


def variantes():
    """[(modèle, nom)] : pièces tournées, d'après une courbe, moulures."""
    return E.SUR[E.TOURNEE] + [(E.COURBE, u"D'après votre courbe")] + E.SUR[E.MOULURE]


def spec(modele=None):
    modele = modele or E.DEPART[E.TOURNEE]
    usage = E.usage_de(modele)
    v = E.accorder({"usage": usage, "modele": modele, "bois": "peint" if usage == E.MOULURE else "chene"}, "modele" if modele != E.COURBE else "")
    P = core.P
    general = [P("usage", u"Que faire ?", "choice", usage, options=[(E.TOURNEE, u"Pièce tournée"), (E.MOULURE, u"Moulure")]),
               P("modele", u"Partir de", "choice", v["modele"], options=E.MODELES)]
    return {"id": ID, "name": u"Profil", "dialog_title": u"Profil", "general": general, "tabs": _tabs(v), "constrain": constrain, "build": build, "creer": creer,
            "habiller": MA.habiller, "habillage": habillage, "apres_options": apres_options, "changer_type": changer_type, "version": VERSION,
            "meta": {"source": u"Générateur Profil de Curiosity"}}


def familles():
    vs = lambda L: [(n, PREFIX + c, None, "Essentiel", u"Générateurs") for c, n in L]
    return {u"Pièces tournées": {u"Profil tourné": vs(E.SUR[E.TOURNEE]) + [(u"D'après votre courbe", PREFIX + E.COURBE, None, "Essentiel", u"Générateurs")]},
            u"Moulures et boiseries": {u"Moulures à composer": vs(E.SUR[E.MOULURE])}}


# ----------------------------------------------------------------------------
# D'après une courbe : demi-profil et son axe
# ----------------------------------------------------------------------------
def refus(crv, doc):
    """Raison pour laquelle cette courbe ne peut pas être un demi-profil, ou None."""
    if crv is None or crv.IsClosed:
        return u"le demi-profil est une courbe ouverte, du bas vers le haut"
    if not crv.TryGetPlane(max(doc.ModelAbsoluteTolerance, 1e-6))[0] and not crv.IsLinear():
        return u"la courbe doit être plane"
    n = _normale(crv, doc)
    if n is not None and 1e-3 < abs(n.Z) < 1 - 1e-6:
        return u"la courbe est dans un plan penché : la dessiner debout, ou à plat"
    r, non = _profil(crv, axe_pres(crv, doc, 1.0), doc)         # sa forme seule, vue d'un axe assez loin pour qu'elle ne le croise pas
    if non:
        return non
    if max(q[0] for q in r[0]) - min(q[0] for q in r[0]) > E.D_MAXI / 2.0:
        return u"la courbe s'écarte de plus de %d cm" % round(50 * E.D_MAXI)
    return u"la courbe monte de plus de %g m" % E.H_MAXI if r[0][-1][1] - r[0][0][1] > E.H_MAXI else None


def axe_pres(crv, doc, jeu):
    """Un point d'axe possible : à jeu (m) du bord de la courbe, dans son plan."""
    k, a, n = core.unit_factor(doc), crv.PointAtStart, _normale(crv, doc)
    d = rg.Vector3d.XAxis
    if n is not None and abs(n.Z) < 0.5:
        d = rg.Vector3d.CrossProduct(n, rg.Vector3d.ZAxis)
        d.Unitize()
    bb = crv.GetBoundingBox(rg.Plane(a, d, rg.Vector3d.CrossProduct(rg.Vector3d.ZAxis, d)))
    return a + d * (bb.Min.X - jeu * k)


def _normale(crv, doc):
    """Normale du plan de la courbe ; d'une droite, celle du plan debout qui la contient (None si elle est verticale)."""
    if crv.IsLinear():
        n = rg.Vector3d.CrossProduct(crv.PointAtEnd - crv.PointAtStart, rg.Vector3d.ZAxis)
        return n if n.Unitize() and abs((crv.PointAtEnd - crv.PointAtStart).Z) > 10 * doc.ModelAbsoluteTolerance else None
    ok, pl = crv.TryGetPlane(max(doc.ModelAbsoluteTolerance, 1e-6))
    return pl.Normal if ok else None


def _axe(crv, axe, doc):
    """Le point donné, ramené dans le plan debout de la courbe : un clic à côté ne fausse pas les rayons."""
    n = _normale(crv, doc)
    return axe if n is None or abs(n.Z) > 0.5 else axe - n * ((axe - crv.PointAtStart) * n)


def _repere(crv, axe, doc):
    """(côté, haut) : directions de la saillie et de la hauteur. Une courbe dessinée à plat est lue comme une élévation : y est la hauteur."""
    bb = crv.GetBoundingBox(True)
    a_plat = bb.Max.Z - bb.Min.Z < 10 * doc.ModelAbsoluteTolerance
    haut = rg.Vector3d.YAxis if a_plat else rg.Vector3d.ZAxis
    m = crv.PointAtNormalizedLength(0.5)
    cote = rg.Vector3d(m.X - axe.X, 0 if a_plat else m.Y - axe.Y, 0)
    if cote.Length < 1e-9:
        cote = rg.Vector3d(1, 0, 0)
    cote.Unitize()
    return cote, haut


def _profil(crv, axe, doc):
    """([(r, z)] en mètres, direction du haut) ou (None, refus)."""
    k = core.unit_factor(doc)
    cote, haut = _repere(crv, axe, doc)
    ok, pl = crv.TryGetPolyline()
    if ok:
        pts = list(pl)
    else:
        ts = set(crv.DivideByCount(PAS, True) or [])
        t = crv.Domain.Min
        while True:                                 # les angles vifs du dessin sont gardés
            trouve, t = crv.GetNextDiscontinuity(rg.Continuity.C1_continuous, t, crv.Domain.Max)
            if not trouve:
                break
            ts.add(t)
        pts = [crv.PointAt(t) for t in sorted(ts)]
    lu, non = T.lire_profil([((p - axe) * cote / k, (p - axe) * haut / k) for p in pts])
    return (None, non.rstrip(u".")) if non else ((lu, haut), None)


def lire_courbe(crv, axe, doc):
    """([[r, z]] en mètres, pied de l'axe) d'une courbe et d'un point de l'axe (ou du mur). Lève gdl_lien.Refus."""
    non = refus(crv, doc)
    if non:
        raise gdl_lien.Refus(non)
    k, axe = core.unit_factor(doc), _axe(crv, axe, doc)
    r, non = _profil(crv, axe, doc)
    if non:
        raise gdl_lien.Refus(non)
    lu, haut = r
    if max(q[0] for q in lu) > E.D_MAXI / 2.0:
        raise gdl_lien.Refus(u"la courbe est à plus de %d cm de l'axe" % round(50 * E.D_MAXI))
    if lu[-1][1] - lu[0][1] > E.H_MAXI:
        raise gdl_lien.Refus(u"la courbe monte de plus de %g m" % E.H_MAXI)
    z0 = lu[0][1]
    return [[round(r, 6), round(z - z0, 6)] for r, z in lu], axe + haut * (z0 * k)


def _transform(o):
    return rg.Transform.Translation(o.X, o.Y, o.Z)


def relire_lien(doc, obj, crv, values):
    """La pièce refaite d'après sa courbe. L'axe reste où il est ; si la courbe a seulement été déplacée, il la suit."""
    place = gdl_suivi_courbe.pose(obj)
    if values.get("modele") != E.COURBE:            # un modèle a été choisi depuis : la pièce ne dépend plus de la courbe
        return values, place
    axe, k = place * rg.Point3d.Origin, core.unit_factor(doc)
    depart = values.get("depart_courbe")
    if depart:
        d = [rg.Vector3d(*[(b - a) * k for a, b in zip(p, q)]) for p, q in zip(depart, _bouts(crv, axe, k))]
        if (d[0] - d[1]).Length < 1e-5 * k:
            axe += d[0]
    profil, pied = lire_courbe(crv, axe, doc)
    return dict(values, profil=profil, depart_courbe=_bouts(crv, pied, k)), _transform(pied) * _rotation(place)


def _rotation(xf):
    r = rg.Transform(xf)
    r[0, 3] = r[1, 3] = r[2, 3] = 0.0
    return r


def _bouts(crv, pied, k):
    """Les deux bouts de la courbe vus du pied de la pièce : tous deux décalés d'autant, la courbe a seulement été déplacée."""
    return [[round((q.X - pied.X) / k, 6), round((q.Y - pied.Y) / k, 6), round((q.Z - pied.Z) / k, 6)] for q in (crv.PointAtStart, crv.PointAtEnd)]


def prendre_lien(doc, curve_ids=None):
    return gdl_suivi_courbe.prendre(doc, sys.modules[__name__], curve_ids)


def modifier(oid, choisir_type=None):
    return gdl_suivi_courbe.modifier(oid, sys.modules[__name__], choisir_type)


# ----------------------------------------------------------------------------
# Pose
# ----------------------------------------------------------------------------
def creer(spec_, cid=None, values=None):
    doc = sc.doc
    v = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    pied, angle = None, 0.0
    if cid is None and (v["modele"] == E.COURBE or _courbe_choisie(doc)):          # cid False : pas de courbe, sans regarder la sélection
        cid = _courbe_choisie(doc) or rs.GetObject(u"Demi-profil : une courbe ouverte, du bas vers le haut", rs.filter.curve, preselect=True)
        if not cid:
            return None
    if cid:
        crv = rs.coercecurve(cid)
        non = refus(crv, doc)
        axe = None if non else rs.GetPoint(u"Un point de l'axe de la pièce (ou du mur, pour une moulure)")
        if axe is None and not non:
            return None
        try:
            if non:
                raise gdl_lien.Refus(non)
            v["profil"], pied = lire_courbe(crv, rg.Point3d(axe[0], axe[1], axe[2]), doc)
        except gdl_lien.Refus as ex:
            rs.MessageBox(u"Cette courbe ne donne pas de pièce : %s.\nRien n'a été posé." % (u"%s" % ex).rstrip(u"."), 0, u"Profil")
            return None
        v.update(modele=E.COURBE, depart_courbe=_bouts(crv, pied, core.unit_factor(doc)))
        cote = _repere(crv, pied, doc)[0]
        angle = math.atan2(cote.Y, cote.X)          # moulure : la saillie part du même côté que la courbe
    v = core.ask_options(spec_, E.accorder(v), doc)
    if v is None or v == core.SWAP:
        return None
    v = apres_options(v, doc)
    lie = bool(cid) and v["modele"] == E.COURBE
    if lie and v["usage"] == E.TOURNEE:
        angle = 0.0
    if not lie:
        angle = 0.0
        pied = rs.GetPoint(u"Pied de la pièce, dans son axe" if v["usage"] == E.TOURNEE else u"Bas de la moulure, contre le mur")
        if pied is None:
            return None
        pied = rg.Point3d(pied[0], pied[1], pied[2])
        p2 = rs.GetPoint(u"Direction (Entrée = sans rotation)", base_point=pied)
        if p2 is not None:
            angle = math.atan2(p2[1] - pied.Y, p2[0] - pied.X)
    idx, _nom = core.ensure_definition(doc, spec_, v)
    if idx < 0:
        rs.MessageBox(u"La pièce n'a pas pu être construite avec ces réglages.", 0, u"Profil")
        return None
    xf = _transform(pied) * rg.Transform.Rotation(angle, rg.Vector3d.ZAxis, rg.Point3d.Origin)
    attr = rdo.ObjectAttributes()
    core._tag(attr, spec_, v)
    if lie and gdl_suivi_courbe.lier(doc, attr, cid):
        oid = gdl_lien.poser(doc, idx, xf, attr)
    else:
        oid = doc.Objects.AddInstanceObject(idx, xf, attr)
    doc.Views.Redraw()
    return oid


def _courbe_choisie(doc):
    """La courbe sélectionnée avant la commande, s'il n'y en a qu'une et qu'elle peut être un demi-profil."""
    sel = [o for o in doc.Objects.GetSelectedObjects(False, False) if isinstance(o.Geometry, rg.Curve)]
    return sel[0].Id if len(sel) == 1 and refus(sel[0].Geometry, doc) is None else None
