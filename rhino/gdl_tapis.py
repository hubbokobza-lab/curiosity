# -*- coding: utf-8 -*-
"""Tapis : pose, matière, empilement et fenêtre d'options (docs/generateur-tapis.md).

Le calcul est ailleurs, sans Rhino : tapis_plan.py (tissu, poils, franges, superposition), tapis_laine.py (image nouée),
tapis_motifs.py (modèles dessinés), tapis_ensemble.py (assemblages). Ici : lecture d'une image, matériaux, blocs, contour
relu sur sa courbe, tapis posés les uns sur les autres.

Entrée : une courbe fermée (sa forme et sa place), ou un point sur un sol désigné. Un tapis est UN objet Curiosity, un bloc,
origine au centre, au sol. Deux tapis qui se croisent s'empilent : celui dont l'ordre est le plus grand passe dessus, son
tissu suit l'épaisseur de l'autre. remettre() refait ceux dont le voisinage a changé."""
from __future__ import division, print_function, absolute_import
import hashlib
import io
import json
import math
import os
import sys
import time
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import scriptcontext as sc
import rhinoscriptsyntax as rs
import System
from System.Drawing import Color
import gdl_core as core
import gdl_lien
import gdl_teintes
import tapis_laine as LA
import tapis_motifs as MO
import tapis_plan as PL

ID = "TAPIS"
PREFIX = ID + ":"
CATEGORIE = "Tapis"
PROVENANCE = "Curiosity"
VERSION = "3"
APPUI = "Curiosity tapis dessous"      # empreinte de ce qui est sous et sur le tapis, à la dernière construction
IMAGE = "image"                        # « modèle » : une image de l'utilisateur
LIBRE = "libre"
NB_COULEURS = 8
FORMATS = [("120x170", "120 × 170 cm", 1.2, 1.7), ("160x230", "160 × 230 cm", 1.6, 2.3), ("200x300", "200 × 300 cm", 2.0, 3.0),
           ("250x350", "250 × 350 cm", 2.5, 3.5), ("300x400", "300 × 400 cm", 3.0, 4.0), ("80x250", "80 × 250 cm (couloir)", 0.8, 2.5),
           ("c200", "200 × 200 cm (carré ou rond)", 2.0, 2.0), ("c250", "250 × 250 cm (carré ou rond)", 2.5, 2.5)]
ECRU = (226, 214, 190)


def _f(v, n, d=0.0):
    try:
        x = v.get(n)
        return d if x in (None, "") else float(x)
    except (TypeError, ValueError):
        return d


# ----------------------------------------------------------------------------
# Image de l'utilisateur
# ----------------------------------------------------------------------------
_LUES = {}


def _octets(a):
    """Tableau .NET -> bytearray, d'un bloc quand le moteur le permet."""
    try:
        return bytearray(memoryview(a))
    except Exception:
        return bytearray(a)


def lire_image(chemin, cote=1600):
    """(octets, (largeur, hauteur), octets par ligne, rangs du rouge, du vert, du bleu, taille d'un pixel) d'une image, réduite
    à « cote » pixels et remise d'aplomb (photo de téléphone). None si le fichier est absent ou illisible."""
    if not chemin or not os.path.isfile(chemin):
        return None
    cle = (chemin, os.path.getmtime(chemin), cote)
    if cle in _LUES:
        return _LUES[cle]
    import System.Drawing as sd
    import System.Drawing.Imaging as si
    try:
        src = sd.Bitmap(chemin)
    except Exception as ex:
        print("Tapis : image illisible (%s)." % ex)
        return None
    try:
        try:
            sens = src.GetPropertyItem(0x0112).Value[0]
            tour = {3: sd.RotateFlipType.Rotate180FlipNone, 6: sd.RotateFlipType.Rotate90FlipNone, 8: sd.RotateFlipType.Rotate270FlipNone}.get(int(sens))
            if tour is not None:
                src.RotateFlip(tour)
        except Exception:
            pass                              # pas d'orientation notée
        w, h = src.Width, src.Height
        k = min(1.0, float(cote) / max(w, h))
        w, h = max(1, int(round(w * k))), max(1, int(round(h * k)))
        bmp = sd.Bitmap(w, h, si.PixelFormat.Format32bppArgb)
        g = sd.Graphics.FromImage(bmp)
        g.Clear(sd.Color.White)               # image détourée : sur fond blanc
        g.DrawImage(src, sd.Rectangle(0, 0, w, h))
        g.Dispose()
        d = bmp.LockBits(sd.Rectangle(0, 0, w, h), si.ImageLockMode.ReadOnly, si.PixelFormat.Format32bppArgb)
        pas = abs(d.Stride)
        t = System.Array.CreateInstance(System.Byte, pas * h)
        System.Runtime.InteropServices.Marshal.Copy(d.Scan0, t, 0, pas * h)
        bmp.UnlockBits(d)
        bmp.Dispose()
        out = (_octets(t), (w, h), pas, (2, 1, 0, 4))
    finally:
        src.Dispose()
    _LUES.clear()
    _LUES[cle] = out
    return out


# ----------------------------------------------------------------------------
# Le dessin, et son image nouée
# ----------------------------------------------------------------------------
HARMONIES = [("origine", u"Celles du modèle"), ("naturel", u"Laine naturelle"), ("terre", u"Terres et ocres"), ("indigo", u"Indigo"),
             ("sauge", u"Vert sauge"), ("garance", u"Garance"), ("nuit", u"Nuit et or"), (LIBRE, u"À mon goût")]
RAMPES = {"naturel": [(46, 38, 32), (112, 88, 66), (174, 150, 122), (232, 222, 202)],
          "terre": [(66, 34, 24), (150, 72, 42), (204, 144, 78), (238, 220, 186)],
          "indigo": [(20, 28, 54), (48, 74, 118), (132, 158, 184), (234, 230, 216)],
          "sauge": [(38, 48, 40), (94, 112, 90), (160, 170, 142), (234, 230, 212)],
          "garance": [(44, 20, 26), (132, 34, 36), (196, 104, 82), (238, 222, 196)],
          "nuit": [(16, 20, 30), (44, 52, 68), (178, 142, 78), (236, 222, 190)]}


def harmoniser(laines, harmonie):
    """Laines remises dans une autre gamme, chacune à sa place du plus foncé au plus clair."""
    R = RAMPES.get(harmonie)
    if not R:
        return list(laines)
    lum = [0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2] for c in laines]
    rangs = sorted(range(len(laines)), key=lambda i: lum[i])
    a, b, n = min(lum), max(lum), max(1, len(laines) - 1)
    out = [None] * len(laines)
    for r, i in enumerate(rangs):
        # moitié rang, moitié clarté : deux laines proches restent distinctes
        t = 0.5 * r / float(n) + 0.5 * ((lum[i] - a) / (b - a) if b > a else 0.5)
        t = t * (len(R) - 1)
        k = min(len(R) - 2, int(t))
        out[i] = tuple(int(round(R[k][q] + (R[k + 1][q] - R[k][q]) * (t - k))) for q in range(3))
    return out


def par_metre(v):
    return dict((c, n) for c, _l, n in LA.NOUAGES).get(v.get("nouage"), 120)


def tissage(v):
    return {"plat": "plat", "boucle": "boucle"}.get(v.get("poil"), "velours")


def noeuds(v):
    """(nœuds en largeur, en longueur) de l'image du tapis : la couleur d'une mèche est celle d'un nœud entier."""
    b = PL.boite(PL.contour(v.get("forme"), _f(v, "largeur", 2.0), _f(v, "longueur", 3.0), v.get("points")))
    return LA.grille(b[2] - b[0], b[3] - b[1], par_metre(v), MO.noeuds_max(v.get("modele")))


def colorer(r, limite=None):
    """Sous de vrais brins : donne le dessin au calcul, pour que chaque laine ait sa pièce, à sa couleur."""
    if r.get("poil") in ("brins", "boucle") and r.get("affichage") != "ras":
        D = dessin(r, limite)
        r["_cases"], r["_laines"] = (D.nx, D.ny, D.cases), D.laines
        if limite is None:
            r["_dessin"] = D
    return r


def dessin(v, limite=None):
    """Grille de nœuds du tapis réglé. limite : nœuds au mètre au plus (aperçu)."""
    P = PL.contour(v.get("forme"), _f(v, "largeur", 2.0), _f(v, "longueur", 3.0), v.get("points"))
    b = PL.boite(P)
    larg, long_ = b[2] - b[0], b[3] - b[1]
    d = min(par_metre(v), limite or 1e9)
    if v.get("modele") == IMAGE:
        lue = lire_image(v.get("fichier"))
        if lue is None:
            return MO.dessin("uni", larg, long_, 20, [(200, 190, 172)])
        nx, ny = LA.grille(larg, long_, d)
        px = LA.lire(lue[0], lue[1], lue[2], lue[3], LA.reperes(nx, ny, larg, long_, lue[1], v))
        D = LA.nouer(px, nx, ny, int(_f(v, "laines", 12)), 0.8 if v.get("melange") else 0.0)
        D.laines = harmoniser(D.laines, v.get("harmonie"))
        return D
    m = v.get("modele") if v.get("modele") in MO.MODELES else "uni"
    L = MO.MODELES[m]["laines"]
    return MO.dessin(m, larg, long_, d, [tuple(v.get("coul_%d" % (i + 1)) or L[i][1]) for i in range(len(L))],
                     P if v.get("forme") in ("ovale", "courbe") else None, int(_f(v, "graine", 1)),
                     dict((c, v[c]) for c in MO.TR.CLES + ("_metre",) if v.get(c) is not None) if m in MO.TR.MOTIFS else None)


CLES_IMAGE = ("modele", "fichier", "cadrage", "rotation", "zoom", "decal_x", "decal_y", "repetition", "miroir", "nouage", "laines", "melange",
              "harmonie", "graine", "patine", "abrash", "forme", "largeur", "longueur", "points", "poil", "_metre") + MO.TR.CLES


def _dossier():
    import gdl_sync
    d = os.path.join(gdl_sync.dossier(), "tapis")
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


def images(v, limite=None, seule=False):
    """{"velours", "relief"} pour un tapis ras, {"poils", "fond"} sous de vrais brins : chemins des images du tapis, faites une fois par jeu de réglages. seule : le velours
    seulement (aperçu)."""
    q = dict((c, v.get(c)) for c in CLES_IMAGE + tuple("coul_%d" % (i + 1) for i in range(NB_COULEURS)))
    if v.get("modele") == IMAGE and v.get("fichier") and os.path.isfile(v["fichier"]):
        q["date"] = os.path.getmtime(v["fichier"])
    h = hashlib.md5((json.dumps(q, sort_keys=True, ensure_ascii=not core.IRONPYTHON) + "|%s|%s|%s" % (VERSION, MO.VERSION, limite or "")).encode("utf-8")).hexdigest()[:12]
    base = os.path.join(_dossier(), h)
    out = {"velours": base + ".png", "fond": base + "-fond.png", "poils": base + "-poils.png", "relief": base + "-relief.png", "cle": h}
    besoin = ("velours",) if seule else ("poils", "fond") if v.get("poil") in ("brins", "boucle") and v.get("affichage") != "ras" else ("velours", "relief")
    if all(os.path.exists(out[c]) for c in besoin):
        return out
    D = v.get("_dessin") if limite is None and v.get("_dessin") is not None else dessin(v, limite)
    t, g = tissage(v), int(_f(v, "graine", 1))
    fait = lambda f, c, **k: (f(D, c + ".part", **k), _remplacer_fichier(c + ".part", c))
    nu = dict(tissage=t, graine=g, abrash=_f(v, "abrash", 0.05), patine=_f(v, "patine", 0.0))
    # les brins se font de l'ombre entre eux : leur image est éclaircie d'autant, le tissu dessous un peu assombri
    for c in besoin:
        if c == "relief":
            fait(LA.relief, out[c], tissage=t, graine=g)
        else:
            fait(LA.texture, out[c], lumiere={"poils": CLARTE_POILS, "fond": CLARTE_FOND}.get(c, 1.0), **dict(nu, tissage="meche" if c == "poils" else "velours" if c == "fond" else t))
    return out


def _remplacer_fichier(a, b):
    if os.path.exists(b):
        os.remove(b)
    os.rename(a, b)


# ----------------------------------------------------------------------------
# Matériaux
# ----------------------------------------------------------------------------
def _materiau(doc, nom, rgb, image=None, bosses=None):
    i = doc.Materials.Find(nom, True)
    if i >= 0:
        return i
    m = rdo.Material()
    m.Name = nom
    m.DiffuseColor = Color.FromArgb(255, 255, 255) if image else Color.FromArgb(*[int(c) for c in rgb])
    m.ToPhysicallyBased()
    p = m.PhysicallyBased
    c = (1.0, 1.0, 1.0) if image else [q / 255.0 for q in rgb]
    p.BaseColor = Rhino.Display.Color4f(c[0], c[1], c[2], 1.0)
    p.Metallic, p.Roughness, p.Specular = 0.0, 1.0, 0.0
    for f, genre in ((image, rdo.TextureType.PBR_BaseColor), (bosses, rdo.TextureType.Bump)):
        if f:
            try:
                t = rdo.Texture()
                t.FileName = f
                m.SetTexture(t, genre)
                doc.Bitmaps.AddBitmap(f, True)      # l'image voyage avec le fichier
            except Exception as ex:
                print("Tapis : image de matière indisponible (%s)." % ex)
    return doc.Materials.Add(m)


def materiau(doc, v, mat):
    """Index du matériau d'une pièce : velours, poils, fond (le tissu sous les poils), bord, frange, dessous."""
    if mat in ("velours", "fond", "poils"):
        im = images(v)
        return _materiau(doc, "Curiosity tapis - %s %s" % (mat, im["cle"]), (255, 255, 255), im[mat],
                         im["relief"] if mat == "velours" else None)
    rgb = tuple(int(c) for c in couleur(v, mat))
    return _materiau(doc, "Curiosity tapis - laine %02X%02X%02X" % rgb, rgb)


def couleur(v, mat):
    if mat == "bord":
        return v.get("coul_bord") or (120, 90, 70)
    if mat == "frange":
        return v.get("coul_frange") or ECRU
    if mat == "dessous":
        return (176, 164, 142)
    L = v.get("coul_1")                  # hors du mode Rendu : la laine de fond
    return tuple(L) if L and v.get("modele") != IMAGE else (205, 190, 165)


# ----------------------------------------------------------------------------
# Maillages
# ----------------------------------------------------------------------------
def _tableau(genre, nombres, par, code="f"):
    """Suite plate de nombres -> tableau .NET de structures de « par » nombres, copié d'un bloc (des centaines de milliers
    de points un à un prendraient des secondes)."""
    from array import array
    n = len(nombres) // par
    t = System.Array.CreateInstance(genre, n)
    if n == 0:
        return t
    if not core.IRONPYTHON:
        try:
            import ctypes
            a = array(code, nombres)
            h = System.Runtime.InteropServices.GCHandle.Alloc(t, System.Runtime.InteropServices.GCHandleType.Pinned)
            try:
                ctypes.memmove(h.AddrOfPinnedObject().ToInt64(), a.buffer_info()[0], len(a) * a.itemsize)
            finally:
                h.Free()
            return t
        except Exception:
            pass
    for i in range(n):
        t[i] = genre(*nombres[i * par:(i + 1) * par])
    return t


def maillage(p):
    m = rg.Mesh()
    m.Vertices.AddVertices(_tableau(rg.Point3d, p["S"], 3, "d"))
    m.Vertices.UseDoublePrecisionVertices = False      # le double de chaque sommet pèserait autant que tout le reste
    m.TextureCoordinates.AddRange(_tableau(rg.Point2f, p["UV"], 2))
    F = []
    for f in p["F"]:
        F += f if len(f) == 4 else (f[0], f[1], f[2], f[2])
    m.Faces.AddFaces(_tableau(rg.MeshFace, F, 4, "i"))
    if p["N"]:
        m.Normals.AddRange(_tableau(rg.Vector3f, p["N"], 3))
    else:
        m.Normals.ComputeNormals()
    return m


# ----------------------------------------------------------------------------
# Réglages
# ----------------------------------------------------------------------------
PCT = ("abrash", "patine", "poil_desordre", "frange_desordre")       # en pour cent dans la fenêtre, en parts dans le calcul
BORDS = {"persan_medaillon": 1, "persan_botehs": 2, "persan_anguleux": 1, "caucasien": 5, "turkmene": 1, "kilim_losanges": 4,
         "kilim_bandes": 0, "deco_eventails": 0, "deco_composition": 2, "annees70_arrondis": 0, "annees70_vagues": 1}
POILS = [("ras", u"Ras (velours, le relief est dans la matière)"), ("plat", u"Tissé à plat (kilim)"), ("boucle", u"Bouclé"), ("brins", u"Poils (vrais brins)")]
NUS = {"poil": "ras", "epaisseur": 0.012, "poil_hauteur": 0.015, "poil_densite": 260, "poil_largeur": 0.005, "poil_inclinaison": 14, "poil_direction": -90,
       "poil_desordre": 60, "bord": "ourlet", "galon": 0.04, "franges": "aucune", "frange_type": "nouees", "frange_longueur": 0.08, "frange_desordre": 45,
       "irregularite": 0.0, "ondulation": 0.0, "abrash": 4, "patine": 0, "harmonie": "origine", "affichage": "complet"}
PAR_POIL = {"brins": {"poil_hauteur": 0.015, "poil_densite": 260, "poil_largeur": 0.005}, "boucle": {"poil_hauteur": 0.008, "poil_densite": 120, "poil_largeur": 0.0045}}


def reglages_modele(modele):
    """Les réglages que donne un modèle : ses laines, son poil, son bord, ses franges."""
    M = MO.MODELES.get(modele)
    r = dict(NUS)
    if M is None:                        # une image : velours ras, bord sombre
        r.update({"nouage": "fin", "coul_bord": [74, 58, 48], "coul_frange": list(ECRU)})
        return r
    q = dict(M["reglages"])
    if q.get("poil") in PAR_POIL:
        r.update(PAR_POIL[q["poil"]])
    for n in PCT:
        if n in q:
            q[n] = int(round(q[n] * 100))
    r.update(q)
    L = [list(c) for _n, c in M["laines"]]
    for i, c in enumerate(L):
        r["coul_%d" % (i + 1)] = c
    r.update(MO.regles(modele))
    for n in ("largeurs", "hauteurs"):         # en mètres dans la fiche, dans l'unité du dessin à l'écran
        r[n] = _suite(r[n], 1.0 / _metre()) if r.get(n) else r.pop(n, None)
        r.pop(n + "_m", None)
        if r[n] is None:
            del r[n]
    r.update({"nouage": M["densite"], "coul_bord": L[BORDS.get(modele, 0)], "coul_frange": list(ECRU)})
    return r


def _metre():
    """Mètres par unité du dessin (1 sans dessin : catalogue, essais)."""
    try:
        return 1.0 / float(core.unit_factor(sc.doc))
    except (TypeError, AttributeError):
        return 1.0


def _suite(texte, k):
    return ", ".join("%g" % round(x * k, 6) for x in MO.TR.MT.tailles(texte)) or texte


def _format(largeur, longueur):
    for c, _l, a, b in FORMATS:
        if abs(largeur - a) < 6e-4 and abs(longueur - b) < 6e-4:
            return c
    return LIBRE


def calcul(v):
    """Réglages de la fenêtre -> réglages du calcul (tapis_plan, tapis_laine)."""
    if v.get("_calcul"):
        return v
    r = dict(v)
    for n in PCT:
        r[n] = _f(v, n) / 100.0
    r["poil_densite"] = _f(v, "poil_densite", 260) * 100.0      # brins au dm² -> au m²
    r["_metre"] = _f(v, "metre") or _metre()
    r["_noeuds"] = noeuds(r)
    r["_calcul"] = 1
    return r


def contraindre(v, changed=""):
    v = dict(v)
    if abs((_f(v, "metre") or _metre()) - _metre()) > 1e-9 * _metre():       # tapis venu d'un dessin dans une autre unité
        for n in ("largeurs", "hauteurs"):
            v[n] = _suite(v.get(n), v["metre"] / _metre())
    v["metre"] = _metre()
    if changed == "modele":
        v.update(reglages_modele(v.get("modele")))
    elif changed == "poil" and v.get("poil") in PAR_POIL:
        v.update(PAR_POIL[v["poil"]])
    elif changed == "format" and v.get("format") != LIBRE and v.get("forme") != "courbe":
        a, b = [(x, y) for c, _l, x, y in FORMATS if c == v["format"]][0]
        v["largeur"], v["longueur"] = a, b
    elif changed == "harmonie" and v.get("modele") in MO.MODELES and v.get("harmonie") != LIBRE:
        L = [c for _n, c in MO.MODELES[v["modele"]]["laines"]]
        H = harmoniser(L, v["harmonie"])
        for i, c in enumerate(H):
            v["coul_%d" % (i + 1)] = list(c)
        v["coul_bord"] = list(H[BORDS.get(v["modele"], 0)])
    elif changed.startswith("coul_") and changed[5:].isdigit():
        v["harmonie"] = LIBRE
    if v.get("points") and v.get("forme") != "courbe" and changed == "forme":
        v["points"] = v["trous"] = v["relief"] = None               # le dessin n'est plus suivi, seule sa taille reste
    if not v.get("points") and v.get("forme") == "courbe":
        v["forme"] = "rectangle"
    if v.get("forme") == "courbe":
        b = PL.boite(v["points"])
        v["largeur"], v["longueur"] = b[2] - b[0], b[3] - b[1]
    v["format"] = _format(v.get("largeur", 2.0), v.get("longueur", 3.0))
    return v


class ChoixFichier(object):
    """Champ « Fichier image » : chemin et bouton « Choisir… »."""
    @staticmethod
    def creer(dlg, p, v):
        import gdl_cadre
        c = gdl_cadre.ChoixFichier.creer(dlg, p, v)
        c.actualiser = lambda vals: setattr(c, "Enabled", vals.get("modele") == IMAGE)
        return c


def _motif():
    """La trame des motifs réglables : les réglages du mur-rideau, sous les mêmes noms."""
    import gdl_mur_rideau as MR
    P, MT, ul = core.P, MO.TR.MT, core.unit_label(sc.doc)
    return [
        P("permuter", u"Sens du motif", "choice", 0, options=[(0, u"Droit"), (1, u"Tourné d'un quart de tour")]),
        P("largeurs", u"Largeurs (%s), suite qui se répète : ex. %s" % (ul, _suite("0.2, 0.1, 0.1", 1.0 / _metre())), "string", _suite("0.25", 1.0 / _metre())),
        P("hauteurs", u"Hauteurs (%s), suite qui se répète" % ul, "string", _suite("0.25", 1.0 / _metre())),
        P("marge", u"Marge au bord", "length", 0.0, 0.0, 100.0),
        P("figure", u"Taille de la figure dans sa maille (%)", "int", 100, 20, 100),
        P("pente", u"Pente des chevrons (%)", "int", 100, 0, 300),
        P("filets", u"Nombre de filets", "int", 1, 1, 4),
        P("filet_largeur", u"Largeur d'un filet", "length", 0.02, 0.003, 1.0),
        P("filet_ecart", u"Écart entre deux filets", "length", 0.03, 0.0, 1.0),
    ] + MR.params_rythme("u", "Largeurs", 0.05) + MR.params_rythme("v", "Hauteurs", 0.05) + MR.params_decalages() + [
        P("alternance", u"Alternance des couleurs", "choice", MT.UN_SEUL, options=list(MT.ALTERNANCES)),
        P("alternance_suite", u"Suite qui se répète : A, B ou A, A, B ou A, B, C", "string", "A, B"),
    ]


def _tabs():
    P, av = core.P, core.avance
    fil = lambda p: gdl_teintes.marquer(p, image=False)      # un fil n'a qu'une couleur ; l'image d'un tapis est le modèle « Image »
    return [
        ("Motif", _motif()),
        ("Dessin", [
            P("fichier", u"Image (JPEG, PNG…)", "widget", "", options=ChoixFichier.creer),
            P("cadrage", u"Cadrage", "choice", "remplir", options=[("remplir", u"Remplir le tapis"), ("etirer", u"Étirer"), ("repeter", u"Répéter")]),
            P("rotation", u"Orientation", "choice", "0", options=[("0", u"Droite"), ("90", u"Quart de tour"), ("180", u"Tête en bas"), ("270", u"Quart de tour inverse")]),
            P("zoom", u"Agrandissement", "real", 1.0, 1.0, 10.0),
            P("decal_x", u"Décalage en largeur (de −1 à 1)", "real", 0.0, -1.0, 1.0),
            P("decal_y", u"Décalage en longueur (de −1 à 1)", "real", 0.0, -1.0, 1.0),
            P("repetition", u"Largeur d'une image répétée", "length", 0.50, 0.05, 10.0),
            P("miroir", u"Une image sur deux en miroir", "bool", 0),
            P("laines", u"Nombre de laines", "int", 14, 2, 40),
            P("melange", u"Mêler deux laines pour les teintes intermédiaires", "bool", 1),
            P("harmonie", u"Couleurs", "choice", "origine", options=HARMONIES)] +
            [fil(P("coul_%d" % (i + 1), u"Laine %d" % (i + 1), "color", [200, 190, 170])) for i in range(NB_COULEURS)] + [
            av(P("nouage", u"Finesse du nouage", "choice", "moyen", options=[(c, l) for c, l, _n in LA.NOUAGES])),
            av(P("abrash", u"Nuances entre bains de teinture (%)", "int", 4, 0, 40)),
            av(P("patine", u"Couleurs passées (%)", "int", 0, 0, 80)),
            av(P("graine", u"Tirage n° (change le hasard)", "int", 1, 1, 9999)),
        ]),
        ("Poil", [
            P("poil", u"Surface", "choice", "ras", options=POILS),
            P("epaisseur", u"Épaisseur", "length", 0.012, 0.003, 0.05),
            P("poil_hauteur", u"Hauteur des poils", "length", 0.015, 0.004, 0.12),
            P("poil_densite", u"Densité (brins au dm²)", "int", 260, 10, 2000),
            P("poil_inclinaison", u"Inclinaison (degrés)", "int", 14, 0, 65),
            P("poil_direction", u"Sens du poil (degrés)", "int", -90, -180, 180),
            P("poil_desordre", u"Désordre (%)", "int", 60, 0, 100),
            P("affichage", u"Montrer", "choice", "complet", options=[("complet", u"Tous les brins"), ("ras", u"Seulement le ras (fichier léger)")]),
            av(P("poil_largeur", u"Grosseur d'un brin", "length", 0.005, 0.001, 0.03)),
        ]),
        ("Bord et franges", [
            P("bord", u"Bord", "choice", "ourlet", options=[("ourlet", u"Ourlet (fil enroulé)"), ("galon", u"Galon cousu"), ("coupe", u"Franc")]),
            P("galon", u"Largeur du galon", "length", 0.04, 0.01, 0.20),
            fil(P("coul_bord", u"Couleur du bord", "color", [120, 90, 70])),
            P("franges", u"Franges", "choice", "aucune", options=[("aucune", u"Aucune"), ("deux", u"Aux deux bouts"), ("tous", u"Tout autour")]),
            P("frange_type", u"Façon", "choice", "nouees", options=[("nouees", u"Nouées en mèches"), ("libres", u"Libres")]),
            P("frange_longueur", u"Longueur des franges", "length", 0.08, 0.02, 0.40),
            fil(P("coul_frange", u"Couleur des franges", "color", list(ECRU))),
            av(P("frange_desordre", u"Désordre des franges (%)", "int", 45, 0, 100)),
            av(P("irregularite", u"Bords irréguliers (fait main)", "length", 0.0, 0.0, 0.05)),
            av(P("ondulation", u"Ondulation du tissu", "length", 0.0, 0.0, 0.03)),
        ]),
        ("Superposition", [
            P("ordre", u"Rang dans la pile (le plus grand est dessus)", "int", 1, 1, 99),
        ]),
    ]


def _general():
    P = core.P
    return [
        P("modele", u"Modèle", "choice", MO.ORDRE[0], options=[(c, MO.MODELES[c]["nom"]) for c in MO.ORDRE] + [(IMAGE, u"Mon image")]),
        P("forme", u"Forme", "choice", "rectangle", options=[("rectangle", u"Rectangle"), ("ovale", u"Ovale ou rond"), ("courbe", u"D'après le dessin (courbe ou surface)")]),
        P("format", u"Format", "choice", "200x300", options=[(c, l) for c, l, _a, _b in FORMATS] + [(LIBRE, u"Sur mesure")]),
        P("largeur", u"Largeur", "length", 2.0, 0.2, 20.0),
        P("longueur", u"Longueur", "length", 3.0, 0.2, 20.0),
    ]


def spec(modele=None):
    tabs, general = _tabs(), _general()
    modele = modele if modele in MO.MODELES or modele == IMAGE else MO.ORDRE[0]
    r = dict(reglages_modele(modele), modele=modele)
    f = MO.MODELES[modele]["format"] if modele in MO.MODELES else (2.0, 3.0)
    r.update({"largeur": f[0], "longueur": f[1], "format": _format(*f)})
    for p in general + [q for _t, ps in tabs for q in ps]:
        if p.name in r:
            p.default = r[p.name]
    return {"id": ID, "name": u"Tapis : " + nom(modele), "dialog_title": u"Options du tapis", "general": general, "tabs": tabs, "constrain": contraindre, "build": build,
            "creer": creer, "version": "tapis" + VERSION, "habillage": _habillage, "meta": {"source": u"Générateur de tapis de Curiosity"}}


CHOIX = MO.ORDRE + [IMAGE]


def nom(modele):
    return MO.MODELES[modele]["nom"] if modele in MO.MODELES else u"D'après une image"


def _habillage(s):
    import tapis_habillage
    return tapis_habillage.habiller(s, sys.modules[__name__])


def reglages(modele=None, **autres):
    """Réglages complets d'un modèle, sans fenêtre."""
    s = spec(modele)
    v = core.defaults_of(s["tabs"], s["general"])
    v.update(autres)
    return contraindre(v)


def familles():
    """Entrées du sélecteur : {catégorie: {famille: [(variante, choix, dossier, niveau, provenance)]}}"""
    return {CATEGORIE: {"Tapis": [(MO.MODELES[c]["nom"], PREFIX + c, None, "Essentiel", PROVENANCE) for c in MO.ORDRE] + [(u"Mon image", PREFIX + IMAGE, None, "Essentiel", PROVENANCE)]}}


# ----------------------------------------------------------------------------
# Aperçu
# ----------------------------------------------------------------------------
FACES_APERCU = 24000


def build(v):
    """Pièces de l'aperçu [(maillage en mètres, couleur, nom)] : l'image à sa finesse, les brins éclaircis."""
    r = calcul(v)
    c = PL.compte(r)
    if c["faces"] > FACES_APERCU:
        r["poil_densite"] = c["densite"] * FACES_APERCU / float(c["faces"])
    im = images(r, 90 if core.IRONPYTHON else None, True)["velours"]
    colorer(r, 90)
    out = []
    for p in PL.fabriquer(r):
        m = maillage(p)
        m.SetUserString("Curiosity lisse", "1")          # gdl_apercu : ni arêtes ni facettes
        if p["mat"] in ("velours", "fond"):
            m.SetUserString("Curiosity image", im)
        out.append((m, (235, 235, 235) if p["mat"] in ("velours", "fond") else couleur(r, p["mat"]), p["nom"]) if p.get("laine") is None else (m, tuple(int(c) for c in r["_laines"][p["laine"]]), p["nom"]))
    return out


# ----------------------------------------------------------------------------
# Courbe ou surface d'entrée
# ----------------------------------------------------------------------------
PLANE = (u"Une surface de tapis se dessine à plat, ou ondule doucement.")


def lire_entree(g, doc, face=None):
    """Courbe fermée, surface, ou face d'un volume -> (plan, réglages de forme), ou (None, raison du refus). Le contour d'une
    surface est gardé tel quel, avec ses trous ; si elle ondule doucement, son relief est relevé et le tapis la suit."""
    if isinstance(g, rg.Curve):
        plan, q = contour_de(g, doc)
        return plan, (dict(q, trous=None, relief=None) if plan is not None else q)
    k = core.unit_factor(doc)
    b = g if isinstance(g, rg.Brep) else g.ToBrep() if isinstance(g, (rg.Extrusion, rg.Surface)) else None
    if b is None or b.Faces.Count < 1:
        return None, u"Cet objet ne fait pas un tapis : il faut une courbe fermée ou une surface."
    if face is None and b.Faces.Count > 1:
        return None, u"Cet objet a %d faces : désignez la face à couvrir." % b.Faces.Count
    if int(face or 0) >= b.Faces.Count:
        return None, u"La face désignée n'existe plus."
    f = b.Faces[int(face or 0)]
    ext = f.OuterLoop.To3dCurve() if f.OuterLoop is not None else None
    if ext is None:
        return None, u"Le bord de cette surface est illisible."
    vides = [c for c in (l.To3dCurve() for l in f.Loops if l.LoopType == rg.BrepLoopType.Inner) if c is not None]
    if f.IsPlanar(max(doc.ModelAbsoluteTolerance, 1e-4 * k)):
        plan, q = contour_de(ext, doc, bool(vides))
        if plan is None:
            return None, q.replace(u"La courbe", u"La surface")
        return plan, dict(q, trous=_a_plat(vides, plan, k) or None, relief=None)
    # surface gauche : grille de points sur toute la surface porteuse, vue depuis son plan moyen
    n = 41
    U, V = f.Domain(0), f.Domain(1)
    pts = [f.PointAt(U.ParameterAt(i / (n - 1.0)), V.ParameterAt(j / (n - 1.0))) for j in range(n) for i in range(n)]
    bords = _a_plat([ext], None, k)[0]
    ok, moyen = rg.Plane.FitPlaneToPoints([rg.Point3d(*p) for p in bords] + pts[::7])
    if ok == rg.PlaneFitResult.Failure:
        return None, u"La surface est illisible."
    z = moyen.ZAxis if moyen.ZAxis.Z >= 0 else -moyen.ZAxis
    if z.Z < 0.5:
        return None, u"La surface est debout : un tapis se pose sur un sol."
    x = rg.Vector3d.XAxis - z * (z.X)
    x.Unitize()
    P = _a_plat([ext], rg.Plane(moyen.Origin, x, rg.Vector3d.CrossProduct(z, x)), k)[0]
    c = PL.boite(P)
    plan = rg.Plane(moyen.Origin + x * (k * (c[0] + c[2]) / 2.0) + rg.Vector3d.CrossProduct(z, x) * (k * (c[1] + c[3]) / 2.0), x, rg.Vector3d.CrossProduct(z, x))
    if min(c[2] - c[0], c[3] - c[1]) < 0.15 or max(c[2] - c[0], c[3] - c[1]) > 30.0:
        return None, u"La surface est trop petite ou trop grande pour un tapis (de 15 cm à 30 m)."
    P, T = _a_plat([ext], plan, k)[0], _a_plat(vides, plan, k)
    G = []
    for p in pts:
        d = p - plan.Origin
        G.append((d * plan.XAxis / k, d * plan.YAxis / k, d * plan.ZAxis / k))
    relief, raison = PL.relever(G, n, P, T)
    if relief is None:
        return None, raison
    return plan, {"forme": "courbe", "largeur": round(c[2] - c[0], 5), "longueur": round(c[3] - c[1], 5), "points": P, "trous": T or None, "relief": relief}


def _a_plat(courbes, plan, k):
    """Polygones des courbes, dans le repère d'un plan et en mètres ; sans plan : leurs points, tels quels."""
    out = []
    for crv in courbes:
        ok, pl = crv.TryGetPolyline()
        net = _sommets(pl) if ok else _points(crv, k)
        if plan is None:
            out.append([(p.X, p.Y, p.Z) for p in net])
        else:
            out.append([[round((p - plan.Origin) * plan.XAxis / k, 5), round((p - plan.Origin) * plan.YAxis / k, 5)] for p in net])
    return out


def _points(crv, k):
    """Sommets d'une courbe fermée quelconque, à 3 mm près, 260 au plus."""
    pc = crv.ToPolyline(0.003 * k, 0.12, 0.01 * k, 0.5 * k)
    _ok, pl = pc.TryGetPolyline()
    net = [pl[i] for i in range(pl.Count - 1)]
    return net if len(net) <= 260 else [crv.PointAt(t) for t in crv.DivideByCount(260, True)]


def contour_de(crv, doc, libre=False):
    """Courbe fermée -> (plan, {forme, largeur, longueur, points}), ou (None, raison du refus). Rectangle et ellipse sont
    reconnus, sauf si « libre » ; toute autre courbe devient un polygone, dans un repère centré sur sa boîte."""
    k = core.unit_factor(doc)
    if crv is None or not crv.IsClosed:
        return None, u"La courbe n'est pas fermée."
    tol = max(doc.ModelAbsoluteTolerance, 1e-4 * k)
    ok, plan = crv.TryGetPlane(tol * 5)
    if not ok:
        return None, u"La courbe n'est pas plane : un tapis se pose à plat."
    n = plan.ZAxis if plan.ZAxis.Z >= 0 else -plan.ZAxis
    if n.Z < 0.5:
        return None, u"La courbe est debout : un tapis se pose sur un sol."
    croix = rg.Intersect.Intersection.CurveSelf(crv, tol)
    if croix is not None and croix.Count:
        return None, u"La courbe se recoupe elle-même."
    o, x, y, forme, dims, pts = None, None, None, "courbe", None, None
    ok, pl = crv.TryGetPolyline()
    net = _sommets(pl) if ok else []
    if len(net) == 4 and not libre:
        e = [net[(i + 1) % 4] - net[i] for i in range(4)]
        if all(abs(rg.Vector3d.VectorAngle(e[i], e[(i + 1) % 4]) - math.pi / 2) < 0.01 for i in range(4)):
            a, b = e[0], e[1]
            forme, o = "rectangle", (net[0] + net[2]) / 2.0
            x, dims = (rg.Vector3d(a), (a.Length, b.Length)) if a.Length <= b.Length else (rg.Vector3d(b), (b.Length, a.Length))
    if forme == "courbe" and not libre:
        ok, el = crv.TryGetEllipse(tol)
        if ok:
            forme, o = "ovale", el.Plane.Origin
            r1, r2 = el.Radius1, el.Radius2
            x, dims = (el.Plane.XAxis, (2 * r1, 2 * r2)) if r1 <= r2 else (el.Plane.YAxis, (2 * r2, 2 * r1))
            if abs(r1 - r2) < tol:
                x = rg.Vector3d.XAxis
    if x is None:
        x = rg.Vector3d.XAxis
    x = x - n * (x * n)
    x.Unitize()
    if x.X < -1e-9 or (abs(x.X) <= 1e-9 and x.Y < 0):
        x = -x
    y = rg.Vector3d.CrossProduct(n, x)
    if forme == "courbe":
        if not net:
            net = _points(crv, k)
        P = [((p - plan.Origin) * x, (p - plan.Origin) * y) for p in net]
        b = PL.boite(P)
        cx, cy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        o = plan.Origin + x * cx + y * cy
        pts = [[round((p[0] - cx) / k, 5), round((p[1] - cy) / k, 5)] for p in P]
        dims = (b[2] - b[0], b[3] - b[1])
    if min(dims) / k < 0.15:
        return None, u"La courbe est trop petite pour un tapis (15 cm au moins)."
    if max(dims) / k > 30.0:
        return None, u"La courbe est trop grande pour un tapis (30 m au plus)."
    return rg.Plane(o, x, y), {"forme": forme, "largeur": round(dims[0] / k, 5), "longueur": round(dims[1] / k, 5), "points": pts}


def _sommets(pl):
    """Sommets d'une polyligne fermée, sans ceux qui sont alignés."""
    pts = [pl[i] for i in range(pl.Count - 1)]
    out = []
    for i, p in enumerate(pts):
        u, v = p - pts[i - 1], pts[(i + 1) % len(pts)] - p
        if u.Length > 1e-9 and v.Length > 1e-9 and rg.Vector3d.VectorAngle(u, v) > 0.01:
            out.append(p)
    return out


# ----------------------------------------------------------------------------
# Pile : les tapis du document, et ce qu'ils ont dessous
# ----------------------------------------------------------------------------
CLES_FORME = ("forme", "largeur", "longueur", "points", "trous", "relief", "graine", "poil", "poil_hauteur", "epaisseur", "irregularite", "ondulation", "bord", "galon",
              "franges", "frange_longueur")
HORS_BLOC = ("ordre", "format", "harmonie", "_calcul", "modulation")


def plan_de(obj):
    """Plan d'un tapis posé."""
    xf = obj.InstanceXform
    o, x, y = rg.Point3d.Origin, rg.Vector3d.XAxis, rg.Vector3d.YAxis
    o.Transform(xf)
    x.Transform(xf)
    y.Transform(xf)
    return rg.Plane(o, x, y)


def lire(obj):
    return json.loads(obj.Attributes.GetUserString(core.USER_PARAMS) or "{}")


def tapis_poses(doc):
    es = rdo.ObjectEnumeratorSettings()
    es.HiddenObjects = es.LockedObjects = True
    es.ObjectTypeFilter = rdo.ObjectType.InstanceReference
    return [o for o in doc.Objects.GetObjectList(es) if o.Attributes.GetUserString(core.USER_ID) == ID]


class Element(object):
    """Un tapis dans la pile : l'objet posé (None s'il est à poser), ses réglages, son plan."""
    def __init__(self, obj, v, plan, attr=None):
        self.obj, self.v, self.r, self.plan, self.attr = obj, v, calcul(v), plan, attr
        self.pose, self.neuf = None, obj is None


def piles(doc, elements):
    """Range les tapis par sol (même plan), puis par ordre ; chacun reçoit sa Pose."""
    k = core.unit_factor(doc)
    sols = []
    for e in elements:
        for s in sols:
            p = s[0].plan
            if e.v.get("relief") or s[0].v.get("relief"):
                continue                     # sur une surface qui ondule, un tapis est seul
            if p.ZAxis * e.plan.ZAxis > 0.99999 and abs((e.plan.Origin - p.Origin) * p.ZAxis) < 0.004 * k:
                s.append(e)
                break
        else:
            sols.append([e])
    for s in sols:
        ref = s[0].plan
        s.sort(key=lambda e: (int(_f(e.v, "ordre", 1)), str(e.obj.Id) if e.obj is not None else "~"))
        for e in s:
            d = e.plan.Origin - ref.Origin
            e.pose = PL.poser(e.r, d * ref.XAxis / k, d * ref.YAxis / k, math.atan2(e.plan.XAxis * ref.YAxis, e.plan.XAxis * ref.XAxis))
            e.pose.element = e
        PL.empiler([e.pose for e in s])
    return sols


def empreinte(e):
    """Ce qui, autour d'un tapis, change sa géométrie : ceux qui sont dessous (et sous eux), ceux qui sont dessus."""
    p, vus = e.pose, []

    def noter(q, sens):
        x, y = p.local(q.x, q.y)
        a = math.atan2(q.s * p.c - q.c * p.s, q.c * p.c + q.s * p.s)
        vus.append([sens, round(x, 3), round(y, 3), round(a, 3)] + [q.element.v.get(c) for c in CLES_FORME])
        if sens == "sous":
            for z in q.dessous:
                noter(z, "sous")
    for q in p.dessous:
        noter(q, "sous")
    if e.r.get("poil") in ("brins", "boucle") and e.r.get("affichage") != "ras":
        for q in p.dessus:
            noter(q, "sur")
    return hashlib.md5(json.dumps(vus).encode("utf-8")).hexdigest()[:12] if vus else ""


def definition(doc, e, signature, journal=None):
    """Index du bloc d'un tapis (un par jeu de réglages et par voisinage), créé au besoin."""
    v = dict((c, x) for c, x in e.v.items() if c not in HORS_BLOC)
    nom = core._def_name(ID, v, VERSION + MO.VERSION + signature)
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None and not d.IsDeleted:
        return d.Index
    if journal:
        c = PL.compte(e.r)
        journal(u"Tapis : %s" % (u"%s poils, %s faces…" % (milliers(c["brins"]), milliers(c["faces"])) if c["brins"] else u"construction…"))
    k, geoms, attrs = core.unit_factor(doc), [], []
    colorer(e.r)
    for p in PL.fabriquer(e.r, e.pose, e.pose.dessus):
        m = maillage(p)
        m.Scale(k)
        a = attributs(doc, e.r, p, p["nom"])
        geoms.append(m)
        attrs.append(a)
    return doc.InstanceDefinitions.Add(nom, "Tapis", rg.Point3d.Origin, geoms, attrs)


def attributs(doc, r, p, nom):
    """Attributs d'une pièce dans son bloc : nom, couleur, matériau."""
    mat = "poils" if p["nom"] in ("Poils", "Boucles") else p["mat"]
    a = rdo.ObjectAttributes()
    a.Name = nom
    a.ObjectColor = Color.FromArgb(*[int(c) for c in (couleur(r, mat) if p.get("laine") is None else r["_laines"][p["laine"]])])
    a.ColorSource = rdo.ObjectColorSource.ColorFromObject
    a.MaterialIndex = materiau(doc, r, mat)
    a.MaterialSource = rdo.ObjectMaterialSource.MaterialFromObject
    if p["nom"] in ("Poils", "Boucles"):       # l'ombre d'une mèche sur l'autre ferait un pointillé ; celle du tapis sur le sol reste, par son tissu
        a.CastsShadows = a.ReceivesShadows = False
    return a


def milliers(n):
    return u"{:,}".format(int(n)).replace(",", u" ")


def etiqueter(attr, v, signature):
    v = dict((c, x) for c, x in v.items() if c not in ("_calcul", "modulation"))
    attr.SetUserString(core.USER_ID, ID)
    attr.SetUserString(core.USER_PARAMS, json.dumps(v, sort_keys=True, ensure_ascii=not core.IRONPYTHON))
    attr.SetUserString(APPUI, signature or None)
    return attr


def _construire(doc, elements, journal=None):
    """Pose ou refait les tapis dont les réglages, la place ou le voisinage ont changé. -> {élément: identifiant}"""
    out, vieux = {}, []
    piles(doc, elements)
    for e in elements:
        s = empreinte(e)
        if not e.neuf and (e.obj.Attributes.GetUserString(APPUI) or "") == s:
            continue
        idx = definition(doc, e, s, journal)
        if idx < 0:
            continue
        xf = rg.Transform.PlaneToPlane(rg.Plane.WorldXY, e.plan)
        attr = etiqueter(e.attr or (e.obj.Attributes.Duplicate() if e.obj is not None else rdo.ObjectAttributes()), e.v, s)
        if e.obj is None:
            out[e] = gdl_lien.poser(doc, idx, xf, attr)
        else:
            vieux.append(e.obj.InstanceDefinition)
            out[e] = gdl_lien._remplacer(doc, e.obj, idx, xf, attr)
    for d in vieux:
        core.effacer_bloc(doc, d, ID)
    return out


def placer(doc, v, plan, obj=None, attr=None, journal=None):
    """Pose un tapis, ou refait celui-ci (obj), et réempile ceux qu'il touche. Rend son identifiant."""
    moi = Element(obj, v, plan, attr)
    moi.neuf = True
    autres = [Element(o, lire(o), plan_de(o)) for o in tapis_poses(doc) if obj is None or o.Id != obj.Id]
    return _construire(doc, autres + [moi], journal).get(moi)


def placer_tous(doc, neufs, journal=None):
    """Pose plusieurs tapis d'un coup (Element sans objet), empilés entre eux et avec ceux du document. Rend leurs identifiants."""
    faits = _construire(doc, [Element(o, lire(o), plan_de(o)) for o in tapis_poses(doc)] + list(neufs), journal)
    return [faits[e] for e in neufs if e in faits]


def au_dessus(doc, v, plan):
    """Rang d'un tapis qu'on pose : au-dessus de tous ceux qu'il touche."""
    moi = Element(None, dict(v, ordre=9999), plan)
    piles(doc, [Element(o, lire(o), plan_de(o)) for o in tapis_poses(doc)] + [moi])
    return 1 + max([0] + [int(_f(q.element.v, "ordre", 1)) for q in moi.pose.dessous])


def remettre(doc=None):
    """Refait les tapis dont le voisinage a changé (un tapis déplacé, supprimé, glissé dessous). Rend leur nombre."""
    doc = doc or sc.doc
    n = len(_construire(doc, [Element(o, lire(o), plan_de(o)) for o in tapis_poses(doc)]))
    if n:
        doc.Views.Redraw()
    return n


# ----------------------------------------------------------------------------
# Commandes
# ----------------------------------------------------------------------------
def _journal(t):
    Rhino.RhinoApp.WriteLine(t)
    Rhino.RhinoApp.Wait()


def secondes(faces):
    """Durée de construction, d'après les mesures dans Rhino 9 (docs/generateur-tapis.md)."""
    return 0.3 + faces * SECONDES_PAR_FACE


def mega(faces):
    return faces * OCTETS_PAR_FACE / 1e6


CLARTE_POILS, CLARTE_FOND = 1.15, 1.00         # la pointe des mèches, et le tissu qu'on devine entre elles
SECONDES_PAR_FACE, OCTETS_PAR_FACE = 1.5e-6, 40.0


def _point_au_sol(v):
    """Centre et sens d'un tapis posé en un point. Le contour suit la souris ; l'option « Sol » contraint à une surface."""
    from gdl_garde import protege
    k = core.unit_factor(sc.doc)
    P = [rg.Point3d(x * k, y * k, 0) for x, y in PL.contour(v.get("forme"), v["largeur"], v["longueur"], v.get("points"))]
    vue = sc.doc.Views.ActiveView
    base = vue.ActiveViewport.ConstructionPlane() if vue is not None else rg.Plane.WorldXY
    if abs(base.ZAxis.Z) < 0.5:
        base = rg.Plane.WorldXY
    etat = {"plan": base}

    def dessiner(plan, e):
        xf = rg.Transform.PlaneToPlane(rg.Plane.WorldXY, plan)
        Q = [rg.Point3d(p) for p in P + P[:1]]
        for q in Q:
            q.Transform(xf)
        e.Display.DrawPolyline(Q, Color.FromArgb(200, 90, 40), 2)
    gp = Rhino.Input.Custom.GetPoint()
    gp.SetCommandPrompt(u"Centre du tapis, sur le sol")
    sol = gp.AddOption("Sol")
    gp.DynamicDraw += protege(lambda s, e: dessiner(rg.Plane(e.CurrentPoint, etat["plan"].XAxis, etat["plan"].YAxis), e), muet=True)
    while True:
        r = gp.Get()
        if r == Rhino.Input.GetResult.Option and gp.Option().Index == sol:
            go = Rhino.Input.Custom.GetObject()
            go.SetCommandPrompt(u"Sol : une surface, un volume ou un maillage")
            go.GeometryFilter = rdo.ObjectType.Surface | rdo.ObjectType.PolysrfFilter | rdo.ObjectType.Mesh | rdo.ObjectType.Extrusion
            go.EnablePreSelect(False, True)
            if go.Get() == Rhino.Input.GetResult.Object:
                g = go.Object(0).Geometry()
                g = go.Object(0).Brep() or g
                z = _hauteur_sol(g, go.Object(0).SelectionPoint())
                if z is not None:
                    etat["plan"] = rg.Plane(rg.Point3d(0, 0, z), rg.Vector3d.ZAxis)
                    gp.Constrain(etat["plan"], False)
            continue
        if r != Rhino.Input.GetResult.Point:
            return None
        break
    o = gp.Point()
    p0 = etat["plan"]
    gd = Rhino.Input.Custom.GetPoint()
    gd.SetCommandPrompt(u"Sens de la longueur (Entrée : droit)")
    gd.SetBasePoint(o, True)
    gd.DrawLineFromPoint(o, True)
    gd.AcceptNothing(True)
    gd.Constrain(rg.Plane(o, p0.XAxis, p0.YAxis), False)

    def tourne(q):
        d = q - o
        d -= p0.ZAxis * (d * p0.ZAxis)
        if d.Length < 1e-6:
            return rg.Plane(o, p0.XAxis, p0.YAxis)
        d.Unitize()
        return rg.Plane(o, rg.Vector3d.CrossProduct(d, p0.ZAxis), d)
    gd.DynamicDraw += protege(lambda s, e: dessiner(tourne(e.CurrentPoint), e), muet=True)
    r = gd.Get()
    if r == Rhino.Input.GetResult.Point:
        return tourne(gd.Point())
    return rg.Plane(o, p0.XAxis, p0.YAxis) if r == Rhino.Input.GetResult.Nothing else None


def _hauteur_sol(g, pt):
    """Hauteur du dessus d'un sol désigné, à l'aplomb du point cliqué."""
    if pt is None or not pt.IsValid:
        return g.GetBoundingBox(True).Max.Z
    if isinstance(g, rg.Mesh):
        return g.ClosestPoint(pt).Z
    return g.ClosestPoint(pt).Z if isinstance(g, rg.Brep) else pt.Z


def refus(g, doc, face=None):
    """Raison pour laquelle cette courbe ou cette surface ne fait pas un tapis, ou None (gdl_type)."""
    plan, q = lire_entree(g, doc, face)
    return q if plan is None else None


def designer(invite):
    """((identifiant, face ou None), True) d'une courbe ou d'une surface désignée ou déjà sélectionnée ; (None, True) pour Entrée ;
    (None, False) si la commande est annulée."""
    import gdl_disposer
    cid = sc.sticky.get("Curiosity cuisine courbe")   # courbe sélectionnée avant la commande (gdl.py)
    sc.sticky["Curiosity cuisine courbe"] = None
    if cid and sc.doc.Objects.FindId(System.Guid(str(cid))) is not None:
        return (System.Guid(str(cid)), None), True
    r = gdl_disposer.designer(sc.doc, invite, u"Cet objet a plusieurs faces : cliquez celle à couvrir d'un tapis", vide=True)
    return (None, True) if r is False else (r, r is not None)


def creer(spec_, cid=None, values=None):
    """Pose : courbe fermée ou surface, sélectionnée ou désignée (forme et place), sinon un point du sol. cid : un identifiant, ou
    (identifiant, face)."""
    doc = sc.doc
    if cid is None:
        cid, ok = designer(u"Courbe fermée ou surface du tapis (Entrée : poser en un point du sol)")
        if not ok:
            return None
    v = dict(core.defaults_of(spec_["tabs"], spec_["general"]), **(values or {}))
    plan, face = None, None
    if cid:
        if isinstance(cid, (tuple, list)):
            cid, face = cid
        cid = rs.coerceguid(cid)
        o = doc.Objects.FindId(cid)
        plan, q = lire_entree(o.Geometry if o is not None else None, doc, face)
        if plan is None:
            rs.MessageBox(q + u"\nRien n'a été posé.", 0, u"Tapis")
            return None
        v.update(q)
    v = contraindre(v)
    v = core.ask_options(spec_, v, doc)
    if v is None or v == core.SWAP:
        return None
    if plan is None:
        plan = _point_au_sol(v)
        if plan is None:
            return None
    attr = rdo.ObjectAttributes()
    if cid:
        gdl_lien.lier(doc, attr, cid, face=face)
    v["ordre"] = au_dessus(doc, v, plan)
    oid = placer(doc, v, plan, None, attr, _journal)
    _annoncer(v)
    doc.Views.Redraw()
    return oid


def _annoncer(v):
    if v.get("modele") == IMAGE and lire_image(v.get("fichier")) is None:
        print("Tapis : aucune image choisie, ou fichier introuvable : le tapis est uni.")
    c = PL.compte(calcul(v))
    if c["reduit"]:
        print("Tapis : densité ramenée à %d brins au dm² (%s faces au plus)." % (round(c["densite"] / 100.0), milliers(PL.PLAFOND)))
    if v.get("relief"):
        print("Tapis : il suit la surface ; un tapis posé dessus ne tiendrait pas compte de lui.")
    print("Le dessin se voit en mode d'affichage Rendu." if not c["brins"] else "Le dessin se voit en Ombré et en Rendu.")


def modifier(oid, choisir_type=None):
    """Commande Curiosity, tapis sélectionné : rouvre ses réglages, puis réempile ceux qu'il touche."""
    doc = sc.doc
    obj = oid if isinstance(oid, rdo.RhinoObject) else doc.Objects.FindId(oid)
    if obj is None:
        return None
    s = spec()
    avant = core.defaults_of(s["tabs"], s["general"])
    avant.update(lire(obj))
    s, v, remplace = core.options_ou_type(s, avant, doc, choisir_type)
    if v is None:
        return remplace
    attr = obj.Attributes.Duplicate()
    if attr.GetUserString(gdl_lien.CLE_COURBE) and any(v.get(c) != avant.get(c) for c in ("forme", "largeur", "longueur")):
        attr.SetUserString(gdl_lien.CLE_COURBE, None)          # taille choisie à la main : le tapis quitte sa courbe
        attr.SetUserString(gdl_lien.CLE_EMPREINTE, None)
        print("Tapis : la taille a été changée à la main, il ne suit plus sa courbe.")
    new = placer(doc, v, plan_de(obj), obj, attr, _journal)
    if new:
        rs.SelectObject(new)
        _annoncer(v)
    doc.Views.Redraw()
    return new


def regenerer_lien(doc, obj, crv):
    """La courbe ou la surface du tapis a changé : forme et place relues (gdl_lien)."""
    obj = doc.Objects.FindId(obj.Id) or obj
    plan, q = lire_entree(crv, doc, gdl_lien.face(obj))
    if plan is None:
        return False, q
    v = contraindre(dict(lire(obj), **q))
    attr = obj.Attributes.Duplicate()
    attr.SetUserString(gdl_lien.CLE_EMPREINTE, gdl_lien.empreinte(crv))
    new = placer(doc, v, plan, obj, attr)
    return (True, new) if new else (False, u"le tapis n'a pas pu être construit")
