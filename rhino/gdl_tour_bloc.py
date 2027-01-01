# -*- coding: utf-8 -*-
"""Une pièce du tour enregistrée comme bloc, avec sa recette : les outils qui l'emploient la refont à leur taille au lieu de l'étirer.

    r = recette(elements, 0.90)                                balustre, poteau, pied de table : tourné autour de z, pied à z = 0
    r = recette(elements, 0.09, usage=EXTRUSION)               corniche, moulure, plinthe : x le long du mur, y vers la pièce, z en haut
    source, message = enregistrer(doc, u"Balustre 1", r)       crée le bloc, ou le remplace s'il vient du tour ; les objets qui l'emploient suivent
    lire(defn)                                                 la recette d'un bloc, ou None (bloc dessiné, ou retouché depuis)
    a_hauteur(doc, defn, 1.02)                                 définition de la même pièce, plus haute : seul le fût s'allonge
    segments(r)                                                profil à balayer par gdl_corniches.ProfilLibre, avec de vrais onglets

La recette est écrite dans le texte utilisateur du premier objet du bloc : elle suit le bloc d'un fichier à l'autre. Une signature de la
géométrie y est jointe. Si quelqu'un modifie le bloc à la main, elle ne correspond plus : le bloc est alors traité comme n'importe quel bloc
dessiné, et sa retouche est gardée. Calcul : tour_plan.py. Note : docs/generateur-profil.md."""
from __future__ import division, print_function, absolute_import
import json
import math
import Rhino
import Rhino.Geometry as rg
import Rhino.DocObjects as rdo
import natif
import tour_plan as T

CLE = "Curiosity Profil"
REVOLUTION, EXTRUSION = "revolution", "extrusion"
VERSION = "1"
FACES_MAX = 8000              # au-delà, la pièce est faite un cran moins fine
ECHANTILLON = 0.50            # longueur du morceau de moulure montré par un bloc d'extrusion
VIF = math.radians(22.0)      # entre deux segments du profil : au-delà, c'est une arête


def recette(elements, hauteur=None, usage=REVOLUTION, bois=None, profil=None):
    """elements : pile finie (bouts, symétrie et section déjà appliqués). profil : [(r, z)] d'une courbe dessinée, à la place des éléments."""
    import gdl_matieres
    import gdl_teintes
    return {"v": 1, "usage": usage, "elements": [dict(e) for e in elements or []], "hauteur": hauteur,
            "bois": bois if gdl_teintes.dynamique(bois) else list(bois or gdl_matieres.CHENE), "profil": [list(p) for p in profil] if profil else None}


def piece(r, hauteur=None, finesse="complet"):
    h = hauteur or r.get("hauteur")
    return T.depuis_profil(r["profil"], h, finesse) if r.get("profil") else T.piece(r["elements"], h, finesse)


def morceaux(r, hauteur=None):
    """[(sommets, faces)] en mètres, à la finesse que permet FACES_MAX."""
    out = []
    for finesse in ("complet", "intermediaire", "silhouette"):
        out = T.mailler(piece(r, hauteur, finesse), finesse)
        if sum(len(F) for _S, F in out) <= FACES_MAX:
            break
    return out


def _maillage(S, F, rgb):
    import gdl_fil
    import gdl_matieres
    UV = None
    if gdl_matieres.oriente(rgb):
        S, F, UV = gdl_fil.poser(S, F, gdl_fil.DEBOUT)
    n = natif.moteur("Quads", 1)
    if n is not None:
        m = n.Faire(natif.reels([float(c) for p in S for c in p]), natif.entiers([int(k) for f in F for k in (f if len(f) == 4 else (f[0], f[1], f[2], f[2]))]))
    else:
        m = rg.Mesh()
        for x, y, z in S:
            m.Vertices.Add(x, y, z)
        for f in F:
            m.Faces.AddFace(*f)
    if UV is None:
        m.Normals.ComputeNormals()
        m.Unweld(0.4, True)
    else:
        gdl_matieres.coordonner(m, gdl_matieres.a_l_echelle(UV, rgb))
    m.Normals.ComputeNormals()
    return m


def _prisme_libre(profil, L):
    n = len(profil)
    bout = rg.Mesh.CreateFromClosedPolyline(rg.Polyline([rg.Point3d(0, y, z) for y, z in profil + profil[:1]]))
    S = [(x, y, z) for x in (0.0, L) for y, z in profil]
    rang = lambda q: min(range(n), key=lambda i: abs(profil[i][0] - q.Y) + abs(profil[i][1] - q.Z))
    ou = [rang(q) for q in bout.Vertices.ToPoint3dArray()]
    direct = sum((profil[a][0] * profil[(a + 1) % n][1] - profil[(a + 1) % n][0] * profil[a][1]) for a in range(n)) > 0
    F = [(i, i + n, (i + 1) % n + n, (i + 1) % n) if not direct else (i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    for a, b, c in [(ou[f.A], ou[f.B], ou[f.C]) for f in bout.Faces]:
        (y0, z0), (y1, z1), (y2, z2) = profil[a], profil[b], profil[c]
        if (y1 - y0) * (z2 - z0) - (y2 - y0) * (z1 - z0) < 0:
            b, c = c, b                          # sens direct dans le plan (y, z) : face tournée vers +x
        F += [(a, c, b), (a + n, b + n, c + n)]
    return S, F


def _prisme(profil, rgb):
    """Morceau de moulure en maillage fermé : x le long du mur, y = saillie, z = hauteur."""
    import gdl_fil
    import gdl_matieres
    import gdl_quads
    L = ECHANTILLON
    if all(q[1] >= p[1] - 1e-9 for p, q in zip(profil[1:-1], profil[2:])):
        S, F = T.prisme(profil, L)                    # le cas courant : des quadrilatères seuls
    else:                                              # un dessin en contre-dépouille : les bouts sont triangulés par Rhino
        S, F = _prisme_libre(profil, L)
    S2, F2, UV = gdl_fil.poser(S, gdl_quads.reunir_faces(S, F), gdl_fil.COUCHE)
    m = rg.Mesh()
    for q in S2:
        m.Vertices.Add(*q)
    for f in F2:
        m.Faces.AddFace(*f)
    if gdl_matieres.oriente(rgb):
        gdl_matieres.coordonner(m, gdl_matieres.a_l_echelle(UV, rgb))
    m.Normals.ComputeNormals()
    return m


def geometrie(r, hauteur=None):
    """[(géométrie en mètres, couleur, "tour")]."""
    import gdl_teintes
    rgb = gdl_teintes.rgb(r["bois"], "bois")          # une teinte libre ou une image garde son code dans la recette
    if r["usage"] == EXTRUSION:
        return [(_prisme(T.profil_mur(piece(r, hauteur, "intermediaire")), rgb), rgb, "tour")]
    return [(_maillage(S, F, rgb), rgb, "tour") for S, F in morceaux(r, hauteur)]


def contour(r, hauteur=None):
    """Profil fermé d'une moulure, à plat : x = saillie, y = hauteur, dos en x = 0. Une courbe lisse par galbe, une droite par plat."""
    pts = [rg.Point3d(x, y, 0) for x, y in T.profil_mur(piece(r, hauteur, "intermediaire"))]
    runs, q = [], [pts[0], pts[1]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        if rg.Vector3d.VectorAngle(b - a, c - b) > VIF:
            runs.append(q)
            q = [b]
        q.append(c)
    runs.append(q)
    out = rg.PolyCurve()
    for q in runs + [[pts[-1], pts[0]]]:
        c = rg.Curve.CreateInterpolatedCurve(q, 3) if len(q) > 3 else None
        if c is not None:
            out.Append(c)
        else:
            for a, b in zip(q, q[1:]):
                out.Append(rg.LineCurve(a, b))
    return out


def segments(r, hauteur=None):
    import gdl_corniches as CO
    segs, refus = CO.decrire_profil(contour(r, hauteur), rg.Point3d.Origin, 1.0)
    if segs is None:
        raise ValueError(refus)
    return segs


# ----------------------------------------------------------------------------
# Le bloc
# ----------------------------------------------------------------------------
def largeur_mini(defn):
    """Plus petit diamètre d'une pièce tournée du tour, en mètres, ou None. C'est au col, pas à la panse, que passe la sphère de la norme."""
    r = lire(defn)
    if r is None or r.get("usage") != REVOLUTION:
        return None
    return 2.0 * min(x for x, _z in piece(r, None, "intermediaire").contour if x > 2 * T.MINI)


def _signature(geoms):
    """Ce qui change dès qu'on touche à la géométrie : nombre d'objets, de sommets et de faces, somme des coordonnées."""
    n, f, s = 0, 0, [0.0, 0.0, 0.0]
    for g in geoms:
        if isinstance(g, rg.Mesh):
            pts, f = g.Vertices.ToPoint3dArray(), f + g.Faces.Count
        else:
            b = g.ToBrep() if isinstance(g, rg.Extrusion) else g
            if not isinstance(b, rg.Brep):
                return "autre"
            pts, f = [v.Location for v in b.Vertices], f + b.Faces.Count
        n += len(pts)
        for p in pts:
            s[0] += abs(p.X)      # en valeur absolue : la somme d'une pièce symétrique resterait nulle quoi qu'on lui fasse
            s[1] += abs(p.Y)
            s[2] += abs(p.Z)
    return "%d|%d|%d|%s" % (len(geoms), n, f, ",".join("%.6g" % (round(v, 2) + 0.0) for v in s))


def _conforme(a, b):
    """Deux signatures, aux arrondis du fichier près."""
    pa, pb = a.split("|"), b.split("|")
    if len(pa) != 4 or pa[:3] != pb[:3]:
        return False
    tol = 0.02 + 1e-5 * float(pa[1])
    return all(abs(float(x) - float(y)) <= tol + 1e-5 * abs(float(x)) for x, y in zip(pa[3].split(","), pb[3].split(",")))


def lire(defn):
    """La recette d'un bloc du tour, ou None : bloc dessiné par l'utilisateur, ou bloc du tour retouché à la main."""
    if defn is None or defn.IsDeleted:
        return None
    objs = list(defn.GetObjects() or [])
    for o in objs:
        t = o.Attributes.GetUserString(CLE)
        if not t:
            continue
        try:
            r = json.loads(t)
        except ValueError:
            return None
        return r if _conforme(r.pop("signature", ""), _signature([q.Geometry for q in objs])) else None
    return None


def _attributs(doc, rgb):
    from System.Drawing import Color
    import gdl_matieres
    a = rdo.ObjectAttributes()
    a.ObjectColor = Color.FromArgb(int(rgb[0]), int(rgb[1]), int(rgb[2]))
    a.ColorSource = rdo.ObjectColorSource.ColorFromObject
    gdl_matieres.habiller(doc, a, rgb)
    return a


def _contenu(doc, r):
    import gdl_core as core
    import gdl_maillage_leger
    s = rg.Transform.Scale(rg.Point3d.Origin, core.unit_factor(doc))
    geoms, attrs = [], []
    for g, rgb, _k in geometrie(r):
        g.Transform(s)
        geoms.append(g)
        attrs.append(_attributs(doc, rgb))
    gdl_maillage_leger.finir(doc, geoms, attrs)
    attrs[0].SetUserString(CLE, json.dumps(dict(r, signature=_signature(geoms)), sort_keys=True, ensure_ascii=not core.IRONPYTHON))
    return geoms, attrs


def refus_nom(doc, nom):
    """Raison pour laquelle ce nom ne peut pas servir, ou None."""
    import gdl_core as core
    nom = (nom or u"").strip()
    if not nom:
        return u"donner un nom au bloc."
    if core.bloc_de_curiosity(nom) or nom.startswith(u"Curiosity "):
        return u"ce nom est réservé aux blocs que Curiosity fabrique."
    d = doc.InstanceDefinitions.Find(nom)
    if d is not None and not d.IsDeleted and not any(o.Attributes.GetUserString(CLE) for o in d.GetObjects() or []):
        return u"un bloc dessiné porte déjà le nom « %s » : en choisir un autre." % nom
    if d is not None and not d.IsDeleted and lire(d) is None:
        return u"le bloc « %s » a été retouché à la main : choisir un autre nom pour ne pas perdre la retouche." % nom
    return None


def enregistrer(doc, nom, r):
    """Crée le bloc, ou remplace celui du même nom s'il vient du tour. Les objets qui l'emploient sont refaits. Rend ("bloc:Nom", message) ;
    ("", raison) si le nom ne convient pas."""
    import gdl_bloc_source
    import gdl_core as core
    import gdl_repartition as R
    nom = (nom or u"").strip()
    refus = refus_nom(doc, nom)
    if refus:
        return "", refus
    geoms, attrs = _contenu(doc, r)
    d = doc.InstanceDefinitions.Find(nom)
    if d is None or d.IsDeleted:
        i = doc.InstanceDefinitions.Add(nom, u"Pièce de l'outil Profil de Curiosity", rg.Point3d.Origin, geoms, attrs)
        return (R.BLOC + nom, u"Bloc « %s » enregistré." % nom) if i >= 0 else ("", u"Rhino n'a pas pu créer le bloc.")
    if not doc.InstanceDefinitions.ModifyGeometry(d.Index, geoms, attrs):
        return "", u"Rhino n'a pas pu remplacer le bloc."
    res = gdl_bloc_source.mettre_a_jour(doc, bavard=False)
    debut = _nom_taille(nom)
    for q in list(doc.InstanceDefinitions):      # tailles de l'ancienne forme, si plus rien ne s'en sert
        if q is not None and not q.IsDeleted and (q.Name or u"").startswith(debut):
            core.effacer_bloc(doc, q)
    n = len(res["refaits"])
    return R.BLOC + nom, u"Bloc « %s » mis à jour%s." % (nom, u" ; %d objet%s refait%s" % (n, u"s" if n > 1 else u"", u"s" if n > 1 else u"")
                                                         if n else u"")


def _nom_taille(nom):
    import gdl_repartition as R
    return u"%sProfil %s " % (R.PREFIXE_DEF, nom)


def a_hauteur(doc, defn, hauteur):
    """Définition de la même pièce à cette hauteur (mètres), pied à z = 0 sur l'axe ; None si le bloc n'est pas une pièce tournée du tour."""
    import gdl_matieres
    import gdl_repartition as R
    r = lire(defn)
    if r is None or r.get("usage") != REVOLUTION:
        return None
    h = round(float(hauteur), 4)
    if abs(h - piece(r, None, "silhouette").hauteur) < 5e-5:
        return defn
    return R.definition(doc, R.GDL + u"Profil " + defn.Name, lambda _n: geometrie(r, h), [VERSION, json.dumps(r, sort_keys=True), h],
                        gdl_matieres.habiller)
