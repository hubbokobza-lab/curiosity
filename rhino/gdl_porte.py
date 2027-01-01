# -*- coding: utf-8 -*-
"""Bouton « Porte » : un clic au pied d'un mur, ou une courbe fermée posée dessus, devient une porte ; le mur est percé jusqu'au sol.

Calcul (pièces, jeux, sens, passage libre) : porte_plan.py. Ici : les volumes, la pose et la modification. Le moteur est celui de la fenêtre :
lecture de la courbe et du mur, et suivi de la courbe, dans gdl_fenetre_courbe ; trou tenu par gdl_mur_hote ; veille et annulation dans gdl_menuiserie."""
from __future__ import division, print_function, absolute_import
import json
import math
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import rhinoscriptsyntax as rs
import scriptcontext as sc
import gdl_core as core
import gdl_ajuste_bloc
import gdl_bloc_source
import gdl_catalogue
import gdl_finitions as FI
import gdl_lien
import gdl_mur
import gdl_mur_hote
import gdl_menuiserie as veille
import gdl_menuiserie_plan
import gdl_fenetre_courbe as G
import fenetre_contour as C
import fenetre_mur as M
import fenetre_baie as B
import porte_plan as P

ID = "PORTE"
PREFIX = "PORTE:"
CATEGORIE = u"Portes"
DERNIERS = "Curiosity derniers réglages de porte"
CALQUE_PLAN = u"Curiosity débattement des portes"
SOL = 0.30              # m : une courbe dont le bas est à moins que cela du pied du mur est prolongée jusqu'à lui
TRAIT = (90, 90, 92)
_PEINTS = [("blanc", u"Laqué blanc", "LAQUE_BLANCHE"), ("bois_peint", u"Bois peint", G.BOIS_PEINT)] + FI.LAQUES[1:] + FI.BOIS + FI.METAUX + [G._TEINTE]
MATIERES = {"mat_bati": _PEINTS, "mat_vantail": _PEINTS, "mat_chambranle": [("", u"Comme le bâti", None)] + _PEINTS, "mat_vitrage": gdl_menuiserie_plan.MATIERES["mat_vitrage"],
            "mat_quincaillerie": [("metal", u"Métal brossé", "METAL")] + FI.METAUX[1:] + [("laque_noire", u"Laqué noir", "ACIER_NOIR"), G._TEINTE]}
TEINTES = {"mat_bati": "coul_bati", "mat_vantail": "coul_vantail", "mat_chambranle": "coul_chambranle", "mat_quincaillerie": "coul_quincaillerie"}
ROLES = {"bati": "mat_bati", "battue": "mat_bati", "ebrasement": "mat_bati", "cache": "mat_bati", "chambranle": "mat_chambranle", "vitrage": "mat_vitrage",
         "paumelle": "mat_quincaillerie", "poignee": "mat_quincaillerie", "rail": "mat_quincaillerie", "seuil": "mat_quincaillerie"}
Refus = P.Refus
MOT = u"la porte"


def normaliser(v, change=""):
    r = P.normaliser(v, dict((c, [q[0] for q in L]) for c, L in MATIERES.items()), change)
    for c in TEINTES.values():
        r[c] = list(v.get(c) or (160, 60, 50))
    return r


_CALCULS = {}


def calcul(reg):
    """porte_plan.calculer, gardé pour les derniers réglages ; lève Refus."""
    cle = json.dumps(reg, sort_keys=True)
    if cle not in _CALCULS:
        if len(_CALCULS) > 40:
            _CALCULS.clear()
        _CALCULS[cle] = P.calculer(reg)
    return _CALCULS[cle]


def couleur(role, reg):
    c = ROLES.get(role, "mat_vantail")
    if c == "mat_chambranle" and not reg[c]:
        c = "mat_bati"
    return G.couleur(c, reg, MATIERES, TEINTES)


def couleur_de(reglage, code):
    """Couleur d'un choix de matière, pour sa pastille."""
    return G.couleur(reglage, {reglage: code}, MATIERES, TEINTES)


# ----------------------------------------------------------------------------
# Volumes
# ----------------------------------------------------------------------------
def _tourner(a, b, c):
    """Transformation dont les images des axes X, Y, Z sont les axes de rang a, b, c."""
    t = rg.Transform.Identity
    for j, i in enumerate((a, b, c)):
        for q in range(3):
            t[q, j] = 1.0 if q == i else 0.0
    return t


def _plaque(p):
    if p["axe"] == "y":
        return G.solide(p["contour"], p["trous"], p["a1"], p["a0"])          # vers l'arrière : dans l'autre sens, Rhino refuse les trous
    # le contour (u, v) est tendu en Y par G.solide, ses axes échangés, puis les trois axes tournent ensemble : pas de symétrie
    envers = lambda L: C.orienter(C.transformer(L, lambda u, v: (v, u)))
    b = G.solide(envers(p["contour"]), [envers(t) for t in p["trous"]], p["a1"], p["a0"])
    if b is not None:
        b.Transform(_tourner(1, 2, 0) if p["axe"] == "z" else _tourner(2, 0, 1))
    return b


def _tournee(p):
    (x, z), P_ = p["centre"], p["profil"]
    c = rg.PolylineCurve([rg.Point3d(x + r, y, z) for r, y in P_])
    b = rg.Brep.CreateFromRevSurface(rg.RevSurface.Create(c, rg.Line(rg.Point3d(x, 0, z), rg.Point3d(x, 1, z))), True, True)
    if b is not None and b.SolidOrientation == rg.BrepSolidOrientation.Inward:
        b.Flip()
    return b


def _bloc(p, reg, k):
    """Bloc du dessin mis à sa place ; None s'il a disparu. Un vantail prend la taille du vantail, épaisseur comprise ; une poignée garde la sienne."""
    nom = gdl_bloc_source.nom_de(reg[p["bloc"]])
    d = sc.doc.InstanceDefinitions.Find(nom)
    bb = gdl_ajuste_bloc.boite(d) if d is not None and not d.IsDeleted else None
    if bb is None:
        return None
    x0, y0, z0, x1, y1, z1 = p["boite"]
    demi = rg.Transform.Rotation(math.pi, rg.Vector3d.ZAxis, rg.Point3d.Origin)         # un bloc se dessine vu de face, le dehors en Y négatif
    if p["role"] == "vantail":
        l, h, e = [q or 1.0 for q in (bb.Diagonal.X, bb.Diagonal.Z, bb.Diagonal.Y)]
        t = rg.Transform.Scale(rg.Plane.WorldXY, (x1 - x0) / l, (y1 - y0) / e, (z1 - z0) / h) * rg.Transform.Translation(-bb.Center.X, -bb.Center.Y, -bb.Min.Z)
        t = rg.Transform.Translation((x0 + x1) / 2, (y0 + y1) / 2, z0) * demi * t
    else:                                      # dessinée autour de son axe, la prise vers la gauche
        t = rg.Transform.Scale(rg.Point3d.Origin, 1.0 / k)
        if p["face"] * p["sens"] == 1:
            t = rg.Transform.Scale(rg.Plane.WorldXY, -1.0, 1.0, 1.0) * t
        y = y0 if p["face"] > 0 else y1
        t = rg.Transform.Translation((x0 + x1) / 2, y, (z0 + z1) / 2) * (demi if p["face"] > 0 else rg.Transform.Identity) * t
    return rg.InstanceReferenceGeometry(d.Id, t)


def _mouvement(m):
    if m is None or abs(m[-1]) < 1e-12:
        return None
    if m[0] == "glisse":
        return rg.Transform.Translation(m[1], 0, 0)
    return rg.Transform.Rotation(m[2], rg.Vector3d.ZAxis, rg.Point3d(m[1][0], m[1][1], 0))


def traits(r):
    """Le débattement, en courbes posées au sol."""
    p3 = lambda q: rg.Point3d(q[0], q[1], 0.0)
    out = []
    for t in r["traits"]:
        out.append(rg.LineCurve(p3(t[1]), p3(t[2])) if t[0] == "ligne" else rg.ArcCurve(rg.Arc(p3(t[3]), p3(t[4]), p3(t[5]))))
    return out


def pieces(reg, axes=None):
    """[(volume, couleur, rôle)] en mètres, dans le repère du bloc (porte_plan). axes : liste où ranger la ligne du fil de chaque pièce."""
    r, out, rates, axes = calcul(reg), [], 0, axes if axes is not None else []
    k = core.unit_factor(sc.doc)
    for p in r["pieces"]:
        rgb = couleur(p["role"], reg)
        if p["genre"] == "bloc":
            b, rgb = _bloc(p, reg, k), (200, 200, 200)
            if b is None and p["role"] == "vantail":          # bloc disparu : un vantail plan plutôt qu'un trou
                x0, y0, z0, x1, y1, z1 = p["boite"]
                b, rgb = G.solide(P.rect(x0, z0, x1, z1), [], y0, y1), couleur("vantail", reg)
        else:
            b = {"plaque": _plaque, "barre": lambda q: G.barre(q["rives"]), "tournee": _tournee}[p["genre"]](p)
        if b is None:
            rates += 1
            continue
        t, fil = _mouvement(r["mouvements"].get(p["vantail"])) if p["vantail"] is not None else None, p.get("fil")
        if t is not None:
            b.Transform(t)
            fil = fil and [P.deplacer(r["mouvements"][p["vantail"]], q) for q in fil]
        out.append((b, rgb, p["role"]))
        axes.append(G._maigre(fil) if fil else None)
    if reg["plan2d"]:
        for c in traits(r):
            out.append((c, TRAIT, "plan"))
            axes.append(None)
    if rates:
        print("Curiosity : porte incomplète, %d pièce(s) non dessinée(s)." % rates)
    return out


def _pieces_ou_rien(vals, axes=None):
    try:
        return pieces(normaliser(vals), axes)
    except Refus as ex:
        print(u"Curiosity : %s" % ex)
        return []


def habiller(doc, attr, rgb):
    """Matériau et calque de chaque pièce ; le débattement a son calque, pour le masquer d'un geste."""
    if tuple(rgb) != TRAIT:
        return veille.habiller(doc, attr, rgb)
    i = doc.Layers.FindByFullPath(CALQUE_PLAN, -1)
    if i < 0:
        c = rdo.Layer()
        c.Name = CALQUE_PLAN
        i = doc.Layers.Add(c)
    if i >= 0:
        attr.LayerIndex = i
    return attr


def trou(reg, k, pied, debords=(0.0, 0.0)):
    """Volumes à retirer du mur, dans le repère du bloc, en unités du document."""
    out = []
    for b, y0, y1 in P.trou(reg, calcul(reg), pied, debords):
        v = G.solide(b, [], y0, y1)
        if v is not None:
            v.Transform(rg.Transform.Scale(rg.Point3d.Origin, k))
            out.append(v)
    return out


# ----------------------------------------------------------------------------
# Interface attendue par gdl_mur_hote et par le suivi de gdl_fenetre_courbe
# ----------------------------------------------------------------------------
def est_porte(obj):
    return obj is not None and obj.ObjectType == rdo.ObjectType.InstanceReference and obj.Attributes.GetUserString(core.USER_ID) == ID


def reglages(obj):
    return normaliser(json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}"))


def hauteur(obj):
    return reglages(obj)["h"]


def demi_largeur(obj):
    b = C.boite(calcul(reglages(obj))["baie"])
    return min(-b[0], b[2])


def volumes(obj, k, pied, debords=(0.0, 0.0)):
    return trou(reglages(obj), k, pied, debords)


def _normale(obj):
    n = rg.Vector3d(0, 1, 0)
    n.Transform(obj.InstanceXform)
    n.Unitize()
    return n


def ajuster(doc, obj, epaisseur, retrait, _pied=None):
    """La porte a changé de mur, ou a été poussée dans le sien. Une autre épaisseur : elle reprend sa place dans ce mur. Seulement poussée : on
    la laisse où elle est, tant que son bâti tient dans l'épaisseur."""
    reg = reglages(obj)
    try:
        t = calcul(reg)["retrait"]
        if abs(reg["mur"] - epaisseur) < 1e-3 and abs(t - retrait) < 1e-3:
            return obj
        if abs(reg["mur"] - epaisseur) >= 1e-3:
            reg = normaliser(dict(reg, mur=round(epaisseur, 4)))
        elif reg["type"] not in P.COULISSANTES:
            reg = normaliser(dict(reg, place="libre", retrait=max(round(retrait, 4), 0.0)))
        t = calcul(reg)["retrait"]
        obj = remplacer(doc, obj, reg)
    except Refus:
        return obj
    if abs(t - retrait) > 1e-5:
        doc.Objects.Transform(obj.Id, rg.Transform.Translation(_normale(obj) * ((retrait - t) * core.unit_factor(doc))), True)
    return doc.Objects.FindId(obj.Id)


# ----------------------------------------------------------------------------
# Pose
# ----------------------------------------------------------------------------
def blocs_sources(values):
    """{rôle: bloc} des blocs du dessin que la porte emploie vraiment."""
    return dict((c, values.get(c)) for c, genre in (("bloc_vantail", "decor"), ("bloc_poignee", "poignee")) if values.get(c) and values.get(genre) == "bloc")


def apres_options(values, doc):
    """Après OK : un vantail ou une poignée « à désigner dans le modèle » devient un bloc ; None si l'utilisateur abandonne."""
    import gdl_repartition
    return gdl_repartition.resoudre_selections(doc, values, ("bloc_vantail", "bloc_poignee"))


def refaire_blocs(doc, obj):
    """Porte refaite depuis ses blocs actuels, à sa place. Rend (identifiant, "") ou (None, raison)."""
    return gdl_bloc_source.reposer(doc, obj, spec(), reglages(obj))


def spec(type_=""):
    """Fiche de la porte ; type_ : celui qu'elle propose d'abord (porte_plan.TYPES)."""
    import gdl_porte_options as O
    general, tabs = O.champs()
    if type_:
        general[0].default = type_
    axes = []                                  # fil de chaque pièce du dernier bloc construit, dans l'ordre

    def construire(vals):
        del axes[:]
        return _pieces_ou_rien(vals, axes)

    def fil(g, attr, k):
        a = axes.pop(0) if axes else None
        if a is not None:
            FI.fil(g, attr, k, [rg.Point3d(*p) * k for p in a])
    return {"id": ID, "name": u"Porte", "dialog_title": u"Porte", "general": general, "tabs": tabs, "constrain": O.contraindre, "build": construire, "fil": fil,
            "habiller": habiller, "version": P.VERSION, "habillage": O.habillage, "blocs_sources": blocs_sources, "apres_options": apres_options, "creer": lambda _s: commande(),
            "regard": tuple(s * c for s, c in zip((-1, -1, 1), gdl_catalogue.REGARD))}      # l'aperçu montre la face d'où le sens est dit : elle est du côté +y


def familles():
    return {CATEGORIE: {u"Porte dans un mur": [("", PREFIX, None, "Essentiel", "Curiosity")]}}


def repere(p, n, reg, k):
    return gdl_mur.repere(p - n * (calcul(reg)["retrait"] * k), n)


def poser(doc, reg, p, n, courbe_id=None):
    """Pose une porte sans toucher au mur ; p : milieu de la porte au pied du mur, sur la face ; n : normale de la face. Lève Refus."""
    reg = normaliser(reg)
    xf = repere(p, n, reg, core.unit_factor(doc))          # un refus doit arriver avant de créer quoi que ce soit
    s = spec()
    idx, _nom = core.ensure_definition(doc, s, reg)
    attr = G._attributs(rdo.ObjectAttributes(), s, reg)
    if courbe_id is not None:
        gdl_lien.lier(doc, attr, courbe_id)
        attr.SetUserString(G.POSE, G._texte(xf))
    return doc.Objects.AddInstanceObject(idx, xf, attr)


def remplacer(doc, obj, reg):
    """Refait la porte avec d'autres réglages, à la même place et en gardant son identifiant."""
    calcul(reg)
    return G.refaire_bloc(doc, obj, spec(), reg, ID)


def _lue(doc, crv, brep, face):
    """Courbe lue sur la face du mur, prolongée ou coupée au pied : (réglages, point au pied du mur, normale). Lève Refus."""
    k = core.unit_factor(doc)
    lu, p, n = G.lire_courbe(doc, crv, brep, face)
    b, sol = B.decouper(B._droits(C.orienter(C.decoder(lu["contour"])))), lu["sol"]
    if sol > SOL:
        raise Refus(u"le bas de la courbe est à %.0f cm du pied du mur : une porte descend au sol. La prolonger, ou employer l'outil Fenêtre." % (100 * sol))
    if sol > 1e-4:
        b = B._pied(b, sol)
        if b is None:
            raise Refus(u"le bas de la courbe doit être droit et horizontal : c'est le sol de la porte.")
    elif sol < -1e-4:
        b = P.couper(b, 1, -sol, 1)
    b = B._droits(C.orienter(b))
    x0, y0, x1, y1 = C.boite(b)
    return {"forme": M.COURBE, "contour": C.coder(C.deplacer(b, 0.0, -y0)), "guide": lu["guide"], "mur": lu["mur"], "l": x1 - x0, "h": y1 - y0}, p - rg.Vector3d(0, 0, sol * k), n


def _dans_le_mur(brep, reg, p, n, k, tol):
    """Lève Refus si la baie, ou la poche d'une porte à galandage, sort du mur."""
    r, g = calcul(reg), M.Guide(reg["guide"])
    b = P.contour_face(reg)
    x0, _y0, x1, _y1 = C.boite(b)
    L = [(u"d'un côté", q[0] + (2e-3 if q[0] > 0 else -2e-3), q[1]) for z in (0.05, 0.5) for q in ((x0, z), (x1, z))]
    L += [(u"en haut", q[0], q[1] + 2e-3) for q in [max(C.points(b), key=lambda q: q[1])]]
    if r["caisson"]:
        c = r["caisson"]
        L += [(u"du côté où le vantail se range", c[1] + 0.01 if c[1] > x1 else c[0] - 0.01, z) for z in (0.05, c[5] - 0.02)]
    xf = gdl_mur.repere(p, n)
    for quoi, s, z in L:
        (x, y), (nx, ny) = g.en(s)
        m = rg.Point3d((x - nx * reg["mur"] / 2) * k, (y - ny * reg["mur"] / 2) * k, z * k)
        m.Transform(xf)
        if not brep.IsPointInside(m, tol, False):
            raise Refus(u"la porte sort du mur %s." % quoi)


def poser_sur_courbe(doc, courbe_id, reglages_=None, murs=()):
    """Une courbe fermée sur un mur, son bas au sol -> la porte, et le mur percé. Rend l'identifiant ; lève Refus."""
    crv = doc.Objects.FindId(rs.coerceguid(courbe_id)).Geometry
    brep, face, _mur = G.trouver_mur(doc, crv, murs)
    lu, p, n = _lue(doc, crv, brep, face)
    reg = normaliser(dict(reglages_ or {}, **lu))
    _dans_le_mur(brep, reg, p, n, core.unit_factor(doc), doc.ModelAbsoluteTolerance)
    return G._en_un_pas(doc, u"Porte", lambda: poser(doc, reg, p, n, rs.coerceguid(courbe_id)))


def _projeter(face, pt):
    _ok, u, v = face.ClosestPoint(pt)
    return face.PointAt(u, v)


def poser_au_point(doc, reglages_, mur, pt):
    """Porte centrée sur un point de la face du mur ; elle descend à son pied. Lève Refus."""
    k = core.unit_factor(doc)
    brep = gdl_mur_hote._brep(rs.coercegeometry(mur))
    o = doc.Objects.FindId(rs.coerceguid(mur)) if not isinstance(mur, rg.GeometryBase) else None
    d = gdl_mur_hote.lire(o) if o is not None else None
    if d is not None:
        brep = gdl_mur_hote._brep(d["origine"])              # déjà percé : on lit le mur plein
    pt = rg.Point3d(pt)
    bb = brep.GetBoundingBox(True)
    pt.Z = min(max(pt.Z, bb.Min.Z + 0.01 * k), bb.Max.Z - 0.01 * k)          # un point pris sur l'arête du pied est sur deux faces
    face = G.face_sous(brep, rg.Circle(rg.Plane(pt, rg.Vector3d.ZAxis), 0.001 * k).ToNurbsCurve())[1]
    q = _projeter(face, pt)
    lu = gdl_mur.mur_solide(brep, q)
    if lu is None:
        raise Refus(u"cliquer sur une face verticale du mur.")
    _o, n, _e = lu
    reg = normaliser(dict(reglages_, guide="", contour="", forme=reglages_.get("forme") if reglages_.get("forme") != M.COURBE else "rectangle"))
    # un rectangle de la taille voulue, posé sur la face, donne le guide
    x, h = rg.Vector3d.CrossProduct(n, rg.Vector3d.ZAxis) * (reg["l"] * k / 2), rg.Vector3d(0, 0, reg["h"] * k)
    o = rg.Point3d(q.X, q.Y, bb.Min.Z)
    L = [o - x, o + x, o + x + h, o - x + h]
    lu, p, n = G.lire_courbe(doc, rg.PolylineCurve(L + [L[0]]), brep, face)
    reg = normaliser(dict(reg, guide=lu["guide"], mur=lu["mur"]))
    _dans_le_mur(brep, reg, p, n, k, doc.ModelAbsoluteTolerance)
    return G._en_un_pas(doc, u"Porte", lambda: poser(doc, reg, p, n))


def relire_courbe(doc, crv, values):
    """Pour gdl_lien : (réglages, place) d'après la courbe d'aujourd'hui. Lève gdl_lien.Refus."""
    k = core.unit_factor(doc)
    try:
        brep, face, _mur = G.trouver_mur(doc, crv)
        lu, p, n = _lue(doc, crv, brep, face)
        reg = normaliser(dict(values, **lu))
        _dans_le_mur(brep, reg, p, n, k, doc.ModelAbsoluteTolerance)
        return reg, repere(p, n, reg, k)
    except Refus as ex:
        raise gdl_lien.Refus(u"%s" % ex)


def spec_lien(_values):
    return spec()


def prendre_lien(doc, curve_ids=None):
    return G.prendre_lien(doc, curve_ids)


# ----------------------------------------------------------------------------
# Commandes
# ----------------------------------------------------------------------------
def _dire(ex):
    rs.MessageBox(u"Porte impossible : %s" % ex, 0, u"Porte")


def dire(reg):
    """Ce qu'on vient de poser, en ligne de commande : le sens et le passage libre."""
    r = calcul(reg)
    Rhino.RhinoApp.WriteLine(u"Curiosity : porte, %s ; passage libre de %.1f cm." % (P.dire_sens(reg), 100 * r["passage"]["largeur"]))
    for t in r["constats"] + r["notes"]:
        Rhino.RhinoApp.WriteLine(u"  " + t)


def commande(choisis=None):
    """Courbes fermées sélectionnées : une porte sur chacune, tout de suite. Sinon les réglages, puis un clic au pied du mur pour chaque porte."""
    doc = sc.doc
    choisis = list(choisis or rs.SelectedObjects() or [])
    courbes = [o for o in choisis if rs.IsCurve(o) and rs.IsCurveClosed(o)]
    murs = [o for o in choisis if veille._mur_volume(o) is not None]
    veille.veiller()
    base = dict((c, v) for c, v in (sc.sticky.get(DERNIERS) or {}).items() if c not in ("contour", "guide", "l", "h", "mur"))
    if not courbes:
        return _au_clic(doc, murs, base)
    rs.UnselectAllObjects()
    poses, refus = [], []
    for c in courbes:
        try:
            oid = poser_sur_courbe(doc, c, base, murs)
            poses.append(oid)
            dire(reglages(doc.Objects.FindId(oid)))
        except Refus as ex:
            refus.append(u"%s" % ex)
    if poses:
        rs.SelectObjects(poses)
    if refus:
        _dire(u"\n".join(sorted(set(refus))))


def _au_clic(doc, murs, base):
    mur = murs[0] if murs else None
    if mur is not None:                        # l'épaisseur du mur choisi : l'aperçu et les contrôles portent sur le vrai mur
        e = _epaisseur(mur)
        if e:
            base["mur"] = e
    vals = core.ask_options(spec(), normaliser(base), doc)
    if not vals or vals == core.SWAP:
        return
    vals = apres_options(vals, doc)
    if not vals:
        return
    sc.sticky[DERNIERS] = dict(vals)
    while mur is None:
        mur = rs.GetObject(u"Mur (volume fermé)", rs.filter.polysurface | rs.filter.extrusion)
        if mur is None:
            return
        if veille._mur_volume(mur) is None:
            Rhino.RhinoApp.WriteLine(u"Curiosity : ce mur n'est pas un volume fermé, il ne peut pas être percé.")
            mur = None
    rs.UnselectAllObjects()
    while True:
        gp = Rhino.Input.Custom.GetPoint()
        gp.SetCommandPrompt(u"Milieu de la porte, sur la face du mur d'où on la regarde (Entrée pour finir)")
        gp.Constrain(gdl_mur_hote._brep(rs.coercegeometry(mur)), -1, -1, False)
        gp.AcceptNothing(True)
        if gp.Get() != Rhino.Input.GetResult.Point:
            return
        try:
            dire(reglages(doc.Objects.FindId(poser_au_point(doc, vals, mur, gp.Point()))))
        except Refus as ex:
            Rhino.RhinoApp.WriteLine(u"Curiosity : %s" % ex)


def _epaisseur(mur):
    """Épaisseur d'un mur, mesurée au milieu de sa plus grande face verticale ; None si elle ne se lit pas."""
    b = gdl_mur_hote._brep(rs.coercegeometry(mur))
    L = [(f.GetBoundingBox(True).Diagonal.Length, i, f) for i, f in G._faces(b)]
    if not L:
        return None
    f = max(L, key=lambda q: q[:2])[2]
    r = gdl_mur.mur_solide(b, f.PointAt(f.Domain(0).Mid, f.Domain(1).Mid))
    return round(r[2] / core.unit_factor(sc.doc), 4) if r else None


def reglages_poses(_doc, obj):
    return reglages(obj)


def modifier(oid):
    """Rouvre les réglages d'une porte posée et la refait ; le mur est repercé."""
    doc, oid = sc.doc, rs.coerceguid(oid)
    veille.actualiser(doc)
    avant = reglages(doc.Objects.FindId(oid))
    vals = core.ask_options(spec(), dict(avant), doc)
    veille.veiller()
    if not vals or vals == core.SWAP:
        return
    vals = apres_options(vals, doc)
    if not vals:
        return
    try:
        appliquer(doc, oid, avant, vals)
    except Refus as ex:
        _dire(ex)
        return
    rs.SelectObject(oid)
    dire(reglages(doc.Objects.FindId(oid)))


def appliquer(doc, oid, avant, vals):
    """Réglages modifiés -> porte refaite, déplacée dans l'épaisseur s'il le faut, mur repercé. Lève Refus sans rien changer."""
    k = core.unit_factor(doc)
    reg = normaliser(dict(vals, mur=avant["mur"], guide=avant["guide"]))
    t0, t1 = calcul(avant)["retrait"], calcul(reg)["retrait"]
    posee = doc.Objects.FindId(oid)
    n = _normale(posee)
    mur = G._mur_de(doc, posee)
    if mur is not None:
        q = rg.Point3d(0, t0 * k, 0)
        q.Transform(posee.InstanceXform)
        _dans_le_mur(mur, reg, q, n, k, doc.ModelAbsoluteTolerance)

    def f():
        if abs(t0 - t1) > 1e-6:
            doc.Objects.Transform(oid, rg.Transform.Translation(n * ((t0 - t1) * k)), True)
        obj = remplacer(doc, doc.Objects.FindId(oid), reg)
        G.garder_lien(doc, obj, avant["forme"] == M.COURBE and reg["forme"] != M.COURBE)
        return oid
    return G._en_un_pas(doc, u"Modifier la porte", f)
